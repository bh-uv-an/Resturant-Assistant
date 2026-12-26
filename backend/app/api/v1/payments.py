from fastapi import APIRouter, Depends, File, Request, UploadFile

from app.core.deps import get_current_user, require_permission
from app.core.error import AppError, NotFoundError, ValidationFailed
from app.models.documents import User
from app.core.tenant_context import current_tenant
from app.schemas.requests import RazorpayCredentialsUpdate, RazorpayVerifyRequest
from app.services import tenant_service
from app.services import payment_service

router = APIRouter(tags=["payments"])
manage_tenant = require_permission("tenant:manage")
MAX_UPI_QR_BYTES = 2 * 1024 * 1024


@router.get("/admin/tenant/upi-qr", summary="Get this hotel's UPI QR configuration")
async def upi_qr_settings(_: User = Depends(manage_tenant)):
    qr = await tenant_service.get_upi_qr()
    return {
        "configured": qr is not None,
        "content_type": qr.get("content_type") if qr else None,
        "updated_at": qr.get("updated_at") if qr else None,
    }


@router.post("/admin/tenant/upi-qr", summary="Upload this hotel's UPI QR image")
async def upload_upi_qr(file: UploadFile = File(...), _: User = Depends(manage_tenant)):
    tenant = current_tenant()
    if not tenant:
        raise AppError("Restaurant context is missing", status_code=400, code="tenant_required")
    try:
        image = await file.read(MAX_UPI_QR_BYTES + 1)
    finally:
        await file.close()
    if len(image) > MAX_UPI_QR_BYTES:
        raise AppError("UPI QR image must be 2 MB or smaller", status_code=413, code="file_too_large")
    actual_type = tenant_service.upi_qr_content_type(image)
    if not actual_type or actual_type != file.content_type:
        raise ValidationFailed("Upload a valid PNG, JPEG, or WebP QR image")
    await tenant_service.set_upi_qr(tenant, image, actual_type)
    return {"ok": True, "configured": True, "content_type": actual_type}


@router.delete("/admin/tenant/upi-qr", summary="Remove this hotel's UPI QR image")
async def remove_upi_qr(_: User = Depends(manage_tenant)):
    tenant = current_tenant()
    if not tenant:
        raise AppError("Restaurant context is missing", status_code=400, code="tenant_required")
    await tenant_service.delete_upi_qr(tenant)
    return {"ok": True, "configured": False}


@router.put("/admin/tenant/payment-settings", summary="Set this hotel's encrypted Razorpay credentials")
async def update_payment_settings(body: RazorpayCredentialsUpdate, user: User = Depends(manage_tenant)):
    tenant = current_tenant()
    if not tenant:
        raise AppError("Restaurant context is missing", status_code=400, code="tenant_required")
    try:
        await tenant_service.set_razorpay_credentials(
            tenant, body.key_id, body.key_secret, body.webhook_secret)
    except RuntimeError as exc:
        raise AppError(str(exc), status_code=503, code="tenant_secrets_not_configured") from exc
    return {"ok": True, "configured": True}


@router.post("/orders/{order_number}/razorpay", summary="Create or retrieve the Razorpay checkout order")
async def create_razorpay_order(order_number: str, user: User = Depends(get_current_user)):
    return await payment_service.create_razorpay_order(user, order_number)


@router.post("/payments/razorpay/verify", summary="Verify a Razorpay checkout signature")
async def verify_razorpay_payment(body: RazorpayVerifyRequest, user: User = Depends(get_current_user)):
    return await payment_service.verify_razorpay_payment(
        user, body.order_number, body.razorpay_order_id, body.razorpay_payment_id, body.razorpay_signature)


@router.post("/orders/{order_number}/switch-to-cash-at-table",
             summary="Switch a failed Razorpay payment to payment at the table")
async def switch_to_cash_at_table(order_number: str, user: User = Depends(get_current_user)):
    return await payment_service.switch_to_cash_at_table(user, order_number)


@router.post("/tenants/{slug}/payments/razorpay/webhook", summary="Receive signed hotel Razorpay payment events")
async def razorpay_webhook(slug: str, request: Request):
    if slug != (current_tenant().slug if current_tenant() else None):
        raise AppError("Restaurant slug does not match webhook route", status_code=400, code="tenant_mismatch")
    return await payment_service.handle_razorpay_webhook(
        await request.body(), request.headers.get("X-Razorpay-Signature"))


@router.post("/admin/orders/{order_number}/payment-received", summary="Confirm a manual dine-in payment")
async def mark_payment_received(order_number: str, user: User = Depends(require_permission("orders:manage"))):
    return await payment_service.mark_staff_payment_received(user, order_number)
