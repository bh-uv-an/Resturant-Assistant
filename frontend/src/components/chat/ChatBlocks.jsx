import { useState } from "react";
import { Link } from "react-router-dom";
import { useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, Plus } from "lucide-react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { api, errorMessage, inr } from "@/lib/api";
import { useCart } from "@/hooks/useCart";
import { useShell } from "@/context/ShellContext";
import { BillSummary } from "@/components/cart/BillSummary";
import { StatusBadge, VegMark } from "@/components/common/Badges";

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
  const qc = useQueryClient();
  const [address, setAddress] = useState(block.delivery_address || "");
  const [phone, setPhone] = useState(block.phone || "");
  const [placed, setPlaced] = useState(null);
  const [busy, setBusy] = useState(false);
  const confirm = async () => {
    setBusy(true);
    try {
      const { data } = await api.post("/orders", { idempotency_key: block.token, delivery_address: address, phone, source: "agent" });
      setPlaced(data);
      qc.invalidateQueries({ queryKey: ["cart"] });
      qc.invalidateQueries({ queryKey: ["orders"] });
      toast.success(`Order ${data.order_number} placed`);
    } catch (e) { toast.error(errorMessage(e)); } finally { setBusy(false); }
  };
  return (
    <div className="space-y-3 rounded-xl border-2 border-primary/30 bg-white p-3" data-testid="chat-order-confirmation">
      <p className="text-sm font-semibold">Review & confirm</p>
      <CartBlock cart={block.cart} />
      {placed ? (
        <Link to={`/orders/${placed.order_number}`} data-testid="chat-confirmation-placed" className="flex items-center gap-2 text-sm font-semibold text-[hsl(var(--veg))]">
          <CheckCircle2 size={16} /> Placed {placed.order_number} — track it
        </Link>
      ) : (
        <>
          <Input data-testid="chat-confirm-address" placeholder="Delivery address" value={address} onChange={(e) => setAddress(e.target.value)} />
          <Input data-testid="chat-confirm-phone" placeholder="Phone" value={phone} onChange={(e) => setPhone(e.target.value)} />
          <Button className="w-full rounded-full" data-testid="chat-confirm-order-button" disabled={busy} onClick={confirm}>
            {busy ? "Placing…" : `Confirm order · ${inr(block.cart.total)}`}
          </Button>
        </>
      )}
    </div>
  );
}

function OrderBlock({ order }) {
  return (
    <Link to={`/orders/${order.order_number}`} data-testid="chat-order-block" className="flex items-center justify-between rounded-xl border bg-white p-3 hover:border-primary transition-colors">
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
