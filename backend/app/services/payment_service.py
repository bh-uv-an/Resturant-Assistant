import hashlib
import hmac
import logging

import httpx

from app.core.config import settings
from app.core.error import AppError, ConflictError, NotFoundError
from app.core.security import STAFF_ROLES
from app.core.tenant_context import current_tenant
from app.models.documents import User
from app.repositories import logs as logs_repo
from app.repositories import orders as orders_repo
from app.services.order_service import get_order_for
from app.services.pricing import to_paise
from app.services import tenant_service

logger = logging.getLogger(__name__)


def _require_razorpay_settings(webhook: bool = False) -> tuple[str, str]:
    tenant = current_tenant()
    try:
        if tenant:
            return tenant_service.razorpay_credentials(tenant, webhook)
        if settings.razorpay_key_id and settings.razorpay_key_secret:
            secret = settings.razorpay_webhook_secret if webhook else settings.razorpay_key_secret
            if secret:
                return settings.razorpay_key_id, secret
    except RuntimeError as exc:
        raise AppError(str(exc), status_code=503, code="payment_not_configured") from exc
    raise AppError("Razorpay credentials are not configured", status_code=503, code="payment_not_configured")


async def create_razorpay_order(user: User, order_number: str) -> dict:
    order = await get_order_for(user, order_number)
    if order.user_id != user.id:
        raise NotFoundError("Order not found")
    if order.payment_method != "razorpay" or order.fulfillment_type != "dine_in":
        raise ConflictError("This order is not awaiting Razorpay payment")
    if order.payment_status == "paid":
        raise ConflictError("This order has already been paid")
    key_id, key_secret = _require_razorpay_settings()
    payment = await orders_repo.payment_for_order(order.id)
    if not payment:
        raise NotFoundError("Payment record not found")
    if not payment.gateway_order_id:
        payload = {
            "amount": to_paise(order.total),
            "currency": order.currency,
            "receipt": order.order_number,
            "notes": {"order_number": order.order_number},
        }
        try:
            async with httpx.AsyncClient(timeout=15) as client:
                response = await client.post(
                    "https://api.razorpay.com/v1/orders", auth=(key_id, key_secret), json=payload)
                response.raise_for_status()
                gateway_order_id = response.json()["id"]
        except (httpx.HTTPError, KeyError, ValueError) as exc:
            logger.exception("Razorpay order creation failed for %s", order.order_number)
            raise AppError("Could not start online payment. Please retry or pay at the table.",
                           status_code=502, code="payment_gateway_error") from exc
        await orders_repo.set_gateway_order(order.id, gateway_order_id)
    else:
        gateway_order_id = payment.gateway_order_id
    return {
        "key_id": key_id,
        "gateway_order_id": gateway_order_id,
        "amount": to_paise(order.total),
        "currency": order.currency,
        "order_number": order.order_number,
        "restaurant_name": current_tenant().name if current_tenant() else settings.restaurant_name,
    }


async def verify_razorpay_payment(user: User, order_number: str, gateway_order_id: str,
                                 gateway_payment_id: str, signature: str) -> dict:
    key_id, secret = _require_razorpay_settings()
    order = await get_order_for(user, order_number)
    if order.user_id != user.id:
        raise NotFoundError("Order not found")
    payment = await orders_repo.payment_for_order(order.id)
    if not payment or payment.method != "razorpay" or payment.gateway_order_id != gateway_order_id:
        raise ConflictError("Payment does not match this order")
    if order.status == "CANCELLED":
        raise ConflictError("This order was cancelled and cannot be paid")
    if payment.status == "paid":
        return {"ok": True, "payment_status": "paid"}
    expected = hmac.new(secret.encode(), f"{gateway_order_id}|{gateway_payment_id}".encode(),
                        hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, signature):
        raise ConflictError("Payment signature verification failed")
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            response = await client.get(
                f"https://api.razorpay.com/v1/payments/{gateway_payment_id}", auth=(key_id, secret))
            response.raise_for_status()
            gateway_payment = response.json()
    except (httpx.HTTPError, ValueError) as exc:
        logger.exception("Razorpay payment verification request failed for %s", order.order_number)
        raise AppError("Could not verify the payment with Razorpay. Please retry.",
                       status_code=502, code="payment_gateway_error") from exc
    if not isinstance(gateway_payment, dict):
        raise AppError("Razorpay returned an invalid payment response", status_code=502,
                       code="payment_gateway_error")
    if (gateway_payment.get("order_id") != gateway_order_id
            or gateway_payment.get("amount") != to_paise(order.total)
            or gateway_payment.get("currency") != order.currency
            or gateway_payment.get("status") != "captured"):
        raise ConflictError("Razorpay has not confirmed the full payment for this order")
    if not await orders_repo.mark_payment_paid(order.id, gateway_order_id, gateway_payment_id):
        raise ConflictError("Order payment status changed. Refresh the order and try again.")
    return {"ok": True, "payment_status": "paid"}


async def handle_razorpay_webhook(body: bytes, signature: str | None) -> dict:
    _, secret = _require_razorpay_settings(webhook=True)
    if not signature:
        raise ConflictError("Missing Razorpay webhook signature")
    expected = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, signature):
        raise ConflictError("Razorpay webhook signature verification failed")
    try:
        import json
        event = json.loads(body)
    except (ValueError, UnicodeDecodeError) as exc:
        raise ConflictError("Invalid Razorpay webhook payload") from exc
    if not isinstance(event, dict):
        raise ConflictError("Invalid Razorpay webhook payload")
    event_type = event.get("event")
    payload = event.get("payload", {})
    payment_payload = payload.get("payment", {}) if isinstance(payload, dict) else {}
    entity = payment_payload.get("entity", {}) if isinstance(payment_payload, dict) else {}
    if not isinstance(entity, dict):
        return {"ok": True, "ignored": True}
    gateway_order_id = entity.get("order_id")
    gateway_payment_id = entity.get("id")
    if event_type != "payment.captured" or not gateway_order_id or not gateway_payment_id:
        return {"ok": True, "ignored": True}
    payment = await orders_repo.payment_by_gateway_order(gateway_order_id)
    if payment and payment.status != "paid":
        order = await orders_repo.get(payment.order_id)
        if (order and entity.get("status") == "captured"
                and entity.get("amount") == to_paise(order.total)
                and entity.get("currency") == order.currency):
            await orders_repo.mark_payment_paid(payment.order_id, gateway_order_id, gateway_payment_id)
        else:
            logger.warning("Razorpay webhook did not match expected order amount for %s", gateway_order_id)
    return {"ok": True}


async def mark_staff_payment_received(actor: User, order_number: str) -> dict:
    order = await orders_repo.get(order_number)
    if not order:
        raise NotFoundError("Order not found")
    if actor.role not in STAFF_ROLES:
        raise AppError("Only staff can mark payments as received", status_code=403, code="forbidden")
    if order.payment_method not in {"cash_at_table", "upi_qr"} or order.fulfillment_type != "dine_in":
        raise ConflictError("This order does not use a manual dine-in payment method")
    if order.status == "CANCELLED":
        raise ConflictError("A cancelled order cannot be marked as paid")
    if order.payment_status == "paid":
        return {"ok": True, "payment_status": "paid"}
    await orders_repo.update_payment_status(order.id, "paid")
    await orders_repo.update_order_payment_status(order.id, "paid")
    await logs_repo.add_audit(actor.id, actor.role, "payment.received", "order", order.id,
                              {"order_number": order.order_number, "method": order.payment_method})
    return {"ok": True, "payment_status": "paid"}


async def switch_to_cash_at_table(user: User, order_number: str) -> dict:
    order = await orders_repo.get(order_number)
    if not order or order.user_id != user.id:
        raise NotFoundError("Order not found")
    if (not user.is_guest or order.fulfillment_type != "dine_in"
            or order.payment_method != "razorpay"):
        raise ConflictError("This order cannot switch to payment at the table")
    if order.payment_status == "paid" or order.status not in {"PENDING", "CONFIRMED"}:
        raise ConflictError("This order can no longer change its payment method")
    payment = await orders_repo.payment_for_order(order.id)
    if not payment:
        raise NotFoundError("Payment record not found")
    if payment.gateway_order_id:
        key_id, key_secret = _require_razorpay_settings()
        try:
            async with httpx.AsyncClient(timeout=15) as client:
                response = await client.get(
                    f"https://api.razorpay.com/v1/orders/{payment.gateway_order_id}/payments",
                    auth=(key_id, key_secret))
                response.raise_for_status()
                gateway_payments = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            logger.exception("Razorpay payment status request failed for %s", order.order_number)
            raise AppError("Could not confirm payment status with Razorpay. Please retry.",
                           status_code=502, code="payment_gateway_error") from exc
        items = gateway_payments.get("items") if isinstance(gateway_payments, dict) else None
        if not isinstance(items, list) or not all(isinstance(item, dict) for item in items):
            raise AppError("Razorpay returned an invalid payment status response",
                           status_code=502, code="payment_gateway_error")
        if any(item.get("status") not in {"failed", "cancelled"} for item in items):
            raise ConflictError("A Razorpay payment is still processing. Wait for its result before switching.")
    if not await orders_repo.switch_to_cash_at_table(order.id):
        raise ConflictError("Order payment status changed. Refresh and try again.")
    await logs_repo.add_audit(user.id, user.role, "payment.method_change", "order", order.id,
                              {"order_number": order.order_number, "method": "cash_at_table"})
    return {"ok": True, "payment_method": "cash_at_table", "payment_status": "pending"}
