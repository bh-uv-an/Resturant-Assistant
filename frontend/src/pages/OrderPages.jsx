import { Link, useParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, ChefHat, PackageCheck, Bike, Home, Sparkles, XCircle } from "lucide-react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { api, errorMessage, fmtDate, inr } from "@/lib/api";
import { useShell } from "@/context/ShellContext";
import { StatusBadge, VegMark } from "@/components/common/Badges";
import { BillSummary } from "@/components/cart/BillSummary";
import { UpiPaymentPanel } from "@/components/payments/UpiPaymentPanel";
import { tenantPath } from "@/lib/tenant";

const STEPS = [
  { key: "PENDING", label: "Placed", icon: Check },
  { key: "CONFIRMED", label: "Confirmed", icon: PackageCheck },
  { key: "PREPARING", label: "In kitchen", icon: ChefHat },
  { key: "OUT_FOR_DELIVERY", label: "On the way", icon: Bike },
  { key: "DELIVERED", label: "Delivered", icon: Home },
];

function Stepper({ status, dineIn }) {
  const steps = dineIn
    ? [
      { key: "PENDING", label: "Placed", icon: Check },
      { key: "CONFIRMED", label: "Confirmed", icon: PackageCheck },
      { key: "PREPARING", label: "In kitchen", icon: ChefHat },
      { key: "READY", label: "Ready", icon: PackageCheck },
      { key: "SERVED", label: "Served", icon: Home },
    ]
    : STEPS;
  const idx = status === "READY" && !dineIn ? 2.5 : steps.findIndex((s) => s.key === status);
  return (
    <ol className="grid grid-cols-5 gap-2" data-testid="order-stepper">
      {steps.map((s, i) => {
        const done = i <= idx;
        const Icon = s.icon;
        return (
          <li key={s.key} className="flex flex-col items-center gap-2 text-center">
            <span className={`grid h-10 w-10 place-items-center rounded-full border-2 transition-colors ${done ? "border-primary bg-primary text-white" : "bg-white text-muted-foreground"}`}><Icon size={17} /></span>
            <span className={`text-[11px] font-medium sm:text-xs ${done ? "text-foreground" : "text-muted-foreground"}`}>{s.label}</span>
          </li>
        );
      })}
    </ol>
  );
}

export function OrderDetailPage() {
  const { orderId } = useParams();
  const qc = useQueryClient();
  const { askAI } = useShell();
  const { data: o, isLoading } = useQuery({
    queryKey: ["orders", orderId], queryFn: async () => (await api.get(`/orders/${orderId}`)).data,
    refetchInterval: (q) => (["DELIVERED", "SERVED", "CANCELLED"].includes(q.state.data?.status) ? false : 10000),
  });
  const cancel = useMutation({
    mutationFn: async () => (await api.post(`/orders/${orderId}/cancel`, { reason: "Cancelled by customer" })).data,
    onSuccess: (d) => { qc.setQueryData(["orders", orderId], d); qc.invalidateQueries({ queryKey: ["orders"] }); toast.success("Order cancelled"); },
    onError: (e) => toast.error(errorMessage(e)),
  });
  if (isLoading) return <div className="mx-auto max-w-3xl p-6"><Skeleton className="h-96" /></div>;
  if (!o) return <p className="p-10 text-center">Order not found.</p>;
  return (
    <div className="mx-auto max-w-3xl space-y-6 px-4 py-10 sm:px-6" data-testid="order-detail">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div><p className="text-sm text-muted-foreground">{fmtDate(o.created_at)} · {o.source === "agent" ? "Ordered via AI waiter" : "Ordered online"}</p>
          <h1 className="font-display text-4xl font-semibold" data-testid="order-number">{o.order_number}</h1></div>
        <StatusBadge status={o.status} />
      </div>
      {o.status === "CANCELLED" ? (
        <div className="flex items-center gap-2 rounded-2xl border bg-white p-5 text-sm"><XCircle className="text-destructive" size={18} />This order was cancelled{o.cancel_reason ? `: ${o.cancel_reason}` : "."}</div>
      ) : <div className="rounded-2xl border bg-white p-6"><Stepper status={o.status} dineIn={o.fulfillment_type === "dine_in"} /></div>}
      <div className="rounded-2xl border bg-white p-6">
        <ul className="mb-4 divide-y">{o.items.map((i) => (
          <li key={i.menu_item_id} className="flex justify-between py-2.5 text-sm">
            <span className="flex items-center gap-2"><VegMark veg={i.is_vegetarian} size={12} />{i.quantity} × {i.name}</span>
            <span className="tabular">{inr(i.line_total)}</span>
          </li>
        ))}</ul>
        <BillSummary cart={o} testid="order" />
        <p className="mt-4 text-sm text-muted-foreground">{o.fulfillment_type === "dine_in" ? `Dine-in · Table ${o.table_number} · ${o.payment_status} via ${o.payment_method?.replaceAll("_", " ")}` : `Deliver to: ${o.delivery_address} · ${o.phone}`}</p>
      </div>
      {o.payment_method === "upi_qr" && o.payment_status !== "paid" && o.status !== "CANCELLED" && (
        <UpiPaymentPanel orderNumber={o.order_number} total={o.total} />
      )}
      <div className="flex flex-wrap gap-3">
        <Button variant="outline" className="rounded-full" data-testid="order-ask-ai" onClick={() => askAI(`What's the status of order ${o.order_number}?`)}><Sparkles size={15} className="mr-1.5" />Ask AI about this order</Button>
        {["PENDING", "CONFIRMED"].includes(o.status) && (
          <Button variant="ghost" className="rounded-full text-destructive" data-testid="order-cancel-button" disabled={cancel.isPending} onClick={() => cancel.mutate()}>Cancel order</Button>
        )}
      </div>
    </div>
  );
}

export function OrdersPage() {
  const { data = [], isLoading } = useQuery({ queryKey: ["orders"], queryFn: async () => (await api.get("/orders")).data, refetchInterval: 20000 });
  const active = data.filter((o) => !["DELIVERED", "SERVED", "CANCELLED"].includes(o.status));
  return (
    <div className="mx-auto max-w-4xl px-4 py-10 sm:px-6">
      <h1 className="mb-6 font-display text-4xl font-semibold">Your orders</h1>
      {active.length > 0 && (
        <Link to={tenantPath(`/orders/${active[0].order_number}`)} data-testid="active-order-banner" className="mb-6 flex items-center justify-between rounded-2xl bg-primary p-5 text-white">
          <span><span className="text-sm opacity-80">Live order</span><br /><span className="text-lg font-semibold">{active[0].order_number} · {active[0].status.replaceAll("_", " ").toLowerCase()}</span></span>
          <span className="font-semibold">Track →</span>
        </Link>
      )}
      {isLoading ? <Skeleton className="h-40" /> : data.length === 0 ? (
        <div className="rounded-2xl border bg-white p-10 text-center" data-testid="orders-empty"><p>No orders yet.</p><Link to={tenantPath("/")} className="text-sm text-primary underline">Browse the menu</Link></div>
      ) : (
        <ul className="space-y-3" data-testid="orders-list">{data.map((o) => (
          <li key={o.id}><Link to={tenantPath(`/orders/${o.order_number}`)} data-testid={`order-row-${o.order_number}`} className="card-lift flex items-center justify-between gap-4 rounded-2xl border bg-white p-5">
            <div className="min-w-0"><p className="font-semibold">{o.order_number}</p>
              <p className="truncate text-sm text-muted-foreground">{o.items.map((i) => `${i.quantity}× ${i.name}`).join(", ")}</p>
              <p className="text-xs text-muted-foreground">{fmtDate(o.created_at)}</p></div>
            <div className="flex flex-col items-end gap-2"><span className="font-bold tabular">{inr(o.total)}</span><StatusBadge status={o.status} /></div>
          </Link></li>
        ))}</ul>
      )}
    </div>
  );
}
