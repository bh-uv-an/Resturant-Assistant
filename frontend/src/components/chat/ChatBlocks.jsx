import { useState } from "react";
import { Link } from "react-router-dom";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, Plus } from "lucide-react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { api, errorMessage, inr } from "@/lib/api";
import { useCart } from "@/hooks/useCart";
import { useShell } from "@/context/ShellContext";
import { BillSummary } from "@/components/cart/BillSummary";
import { StatusBadge, VegMark } from "@/components/common/Badges";
import { useRestaurantInfo } from "@/hooks/useRestaurantInfo";
import { payWithRazorpay, switchToCashAtTable } from "@/lib/razorpay";
import { UpiPaymentPanel } from "@/components/payments/UpiPaymentPanel";
import { tenantPath } from "@/lib/tenant";

const TERMINAL_ORDER_STATUSES = ["SERVED", "DELIVERED", "CANCELLED"];

function PlacedOrderStatus({ order }) {
  const { data: currentOrder = order, isError } = useQuery({
    queryKey: ["orders", order.order_number],
    queryFn: async () => (await api.get(`/orders/${order.order_number}`)).data,
    initialData: order,
    refetchInterval: (query) => {
      const current = query.state.data;
      const orderFinished = TERMINAL_ORDER_STATUSES.includes(current?.status);
      const paymentFinished = current?.payment_status !== "pending";
      return orderFinished && paymentFinished ? false : 10000;
    },
  });
  const statusText = {
    PENDING: "Waiting for the restaurant to confirm your order.",
    CONFIRMED: "The restaurant confirmed your order.",
    PREPARING: "The kitchen is preparing your order.",
    READY: "Your order is ready.",
    OUT_FOR_DELIVERY: "Your order is on the way.",
    DELIVERED: "Your order was delivered.",
    SERVED: "Your order has been served.",
    CANCELLED: "This order was cancelled.",
  }[currentOrder.status] || "Your order status is being updated.";

  return (
    <div className="space-y-3 rounded-xl border bg-white p-3" data-testid="chat-confirmation-placed">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="flex items-center gap-2 text-sm font-semibold text-[hsl(var(--veg))]">
          <CheckCircle2 size={16} /> Order {currentOrder.order_number}
        </p>
        <StatusBadge status={currentOrder.status} />
      </div>
      <p className="text-sm">{statusText}</p>
      <p className="text-xs text-muted-foreground">
        Payment: {currentOrder.payment_status || "pending"} · {inr(currentOrder.total)}
      </p>
      {isError && <p role="alert" className="text-xs text-destructive">Could not refresh the order status. The last received status is shown.</p>}
      {currentOrder.payment_method === "upi_qr"
        && currentOrder.payment_status !== "paid"
        && currentOrder.status !== "CANCELLED"
        && <UpiPaymentPanel orderNumber={currentOrder.order_number} total={currentOrder.total} />}
    </div>
  );
}

function DishCards({ block }) {
  const { addItem } = useCart();
  const { setDishId } = useShell();
  return (
    <div data-testid="chat-dish-cards">
      {block.title && <p className="mb-1.5 text-xs font-semibold uppercase tracking-wider text-muted-foreground">{block.title}</p>}
      <div className="no-scrollbar -mx-1 flex gap-2.5 overflow-x-auto px-1 pb-1">
        {block.items.map((d) => (
          <div key={d.id} className="w-40 shrink-0 overflow-hidden rounded-xl border bg-white" data-testid={`chat-dish-${d.id}`}>
            <button type="button" onClick={() => setDishId(d.id)} className="block w-full">
              <img src={d.image_url} alt={d.name} className="h-20 w-full object-cover" />
            </button>
            <div className="space-y-1 p-2">
              <div className="flex items-center gap-1"><VegMark veg={d.is_vegetarian} size={11} /><p className="truncate text-xs font-semibold">{d.name}</p></div>
              <div className="flex items-center justify-between">
                <span className="text-xs font-bold tabular">{inr(d.price)}</span>
                <button type="button" disabled={!d.is_available} data-testid={`chat-dish-add-${d.id}`} onClick={() => addItem(d.id, 1, d.name)}
                  className="inline-flex items-center rounded-full bg-primary px-2 py-0.5 text-[11px] font-semibold text-white disabled:opacity-40">
                  {d.is_available ? <><Plus size={11} />Add</> : "Sold out"}
                </button>
              </div>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

function CartBlock({ cart }) {
  if (!cart.items?.length) return <p className="rounded-xl border bg-white p-3 text-sm text-muted-foreground" data-testid="chat-cart-block">Cart is empty.</p>;
  return (
    <div className="rounded-xl border bg-white p-3" data-testid="chat-cart-block">
      <ul className="mb-2 space-y-1 text-sm">{cart.items.map((l) => (
        <li key={l.menu_item_id} className="flex justify-between gap-2"><span className="truncate">{l.quantity} × {l.name}</span><span className="tabular">{inr(l.line_total)}</span></li>
      ))}</ul>
      <BillSummary cart={cart} testid="chat-cart" />
    </div>
  );
}

function Confirmation({ block }) {
  const { data: restaurant } = useRestaurantInfo();
  const qc = useQueryClient();
  const [address, setAddress] = useState(block.delivery_address || "");
  const [phone, setPhone] = useState(block.phone || "");
  const [placed, setPlaced] = useState(null);
  const [pendingOrder, setPendingOrder] = useState(null);
  const [busy, setBusy] = useState(false);
  const [paymentMethod, setPaymentMethod] = useState(block.dine_in ? "cash_at_table" : "cash_on_delivery");
  const confirm = async () => {
    setBusy(true);
    try {
      if (pendingOrder && paymentMethod === "cash_at_table") {
        await switchToCashAtTable(pendingOrder.order_number);
        setPlaced(pendingOrder);
        setPendingOrder(null);
        toast.success(`Order ${pendingOrder.order_number} will be paid at the table`);
        return;
      }
      const data = pendingOrder || (await api.post("/orders", {
        idempotency_key: block.token,
        delivery_address: block.dine_in ? undefined : address,
        phone,
        source: "agent",
        payment_method: block.dine_in ? paymentMethod : undefined,
      })).data;
      if (paymentMethod === "upi_qr" && block.dine_in) {
        setPlaced(data);
        qc.invalidateQueries({ queryKey: ["cart"] });
        qc.invalidateQueries({ queryKey: ["orders"] });
        toast.success(`Order ${data.order_number} placed. Complete payment using the UPI QR.`);
        return;
      }
      if (paymentMethod === "razorpay" && block.dine_in) {
        setPendingOrder(data);
        await payWithRazorpay(data);
      }
      setPendingOrder(null);
      setPlaced(data);
      qc.invalidateQueries({ queryKey: ["cart"] });
      qc.invalidateQueries({ queryKey: ["orders"] });
      toast.success(`Order ${data.order_number} placed`);
    } catch (e) { toast.error(errorMessage(e)); } finally { setBusy(false); }
  };
  return (
    <div className="space-y-3 rounded-xl border-2 border-primary/30 bg-white p-3" data-testid="chat-order-confirmation">
      <p className="text-sm font-semibold">Review & confirm</p>
      {pendingOrder ? <div className="rounded-xl border bg-muted/30 p-3 text-sm">
        Order {pendingOrder.order_number} is placed; finish payment or switch to paying at the table.
        <p className="mt-1 font-semibold">{inr(pendingOrder.total)}</p>
      </div> : <CartBlock cart={block.cart} />}
      {placed ? <PlacedOrderStatus order={placed} /> : (
        <>
          {!block.dine_in && <>
            <Input data-testid="chat-confirm-address" placeholder="Delivery address" value={address} onChange={(e) => setAddress(e.target.value)} />
            <Input data-testid="chat-confirm-phone" placeholder="Phone" value={phone} onChange={(e) => setPhone(e.target.value)} />
          </>}
          {block.dine_in && <fieldset className="space-y-2" data-testid="dine-in-payment-options">
            <legend className="text-sm font-medium">Payment</legend>
            {[
              ["cash_at_table", "Pay staff at the table"],
              ["razorpay", "Pay online with Razorpay"],
              ...(restaurant?.upi_qr_enabled ? [["upi_qr", "Pay using the hotel's UPI QR"]] : []),
            ].map(([value, label]) => (
              <label key={value} className="flex items-center gap-2 rounded-lg border bg-white p-3 text-sm">
                <input type="radio" name="chat-dine-in-payment" value={value} checked={paymentMethod === value}
                  onChange={() => setPaymentMethod(value)} />
                {label}
              </label>
            ))}
          </fieldset>}
          <Button className="w-full rounded-full" data-testid="chat-confirm-order-button" disabled={busy} onClick={confirm}>
            {busy ? "Processing…" : pendingOrder && paymentMethod === "cash_at_table" ? "Switch to pay at the table" : `Confirm order · ${inr(pendingOrder?.total ?? block.cart.total)}`}
          </Button>
        </>
      )}
    </div>
  );
}

function OrderBlock({ order }) {
  return (
    <Link to={tenantPath(`/orders/${order.order_number}`)} data-testid="chat-order-block" className="flex items-center justify-between rounded-xl border bg-white p-3 hover:border-primary transition-colors">
      <div><p className="text-sm font-semibold">{order.order_number}</p><p className="text-xs text-muted-foreground tabular">{inr(order.total)}</p></div>
      <StatusBadge status={order.status} />
    </Link>
  );
}

export function ChatBlock({ block }) {
  if (block.type === "dish_cards") return block.items?.length ? <DishCards block={block} /> : null;
  if (block.type === "cart") return <CartBlock cart={block.cart} />;
  if (block.type === "order_confirmation") return <Confirmation block={block} />;
  if (block.type === "order") return <OrderBlock order={block.order} />;
  if (block.type === "orders") return <div className="space-y-1.5">{block.orders.map((o) => <OrderBlock key={o.order_number} order={o} />)}</div>;
  return null;
}
