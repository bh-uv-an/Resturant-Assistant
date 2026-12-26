import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogDescription } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import { api, errorMessage, fmtDate, inr } from "@/lib/api";
import { StatusBadge } from "@/components/common/Badges";
import { BillSummary } from "@/components/cart/BillSummary";
import { PageTitle } from "@/pages/admin/AdminLayout";

export const TRANSITIONS = {
  PENDING: ["CONFIRMED", "CANCELLED"], CONFIRMED: ["PREPARING", "CANCELLED"], PREPARING: ["READY", "CANCELLED"],
  READY: ["OUT_FOR_DELIVERY", "DELIVERED", "SERVED"], OUT_FOR_DELIVERY: ["DELIVERED"], DELIVERED: [], SERVED: [], CANCELLED: [],
};
const TABS = ["ALL", "PENDING", "CONFIRMED", "PREPARING", "READY", "OUT_FOR_DELIVERY", "DELIVERED", "SERVED", "CANCELLED"];

export function StatusSelect({ order }) {
  const qc = useQueryClient();
  const m = useMutation({
    mutationFn: async (status) => (await api.patch(`/admin/orders/${order.order_number}/status`, { status })).data,
    onSuccess: (d) => { toast.success(`${d.order_number} → ${d.status.replaceAll("_", " ")}`); qc.invalidateQueries({ queryKey: ["admin"] }); },
    onError: (e) => toast.error(errorMessage(e)),
  });
  const next = [...(TRANSITIONS[order.status] || [])].filter((status) => (
    order.fulfillment_type === "dine_in" ? !["OUT_FOR_DELIVERY", "DELIVERED"].includes(status) : status !== "SERVED"
  ));
  if (!next.length) return <span className="text-xs text-muted-foreground">—</span>;
  return (
    <Select onValueChange={(v) => m.mutate(v)} disabled={m.isPending}>
      <SelectTrigger className="h-8 w-40 text-xs" data-testid={`status-select-${order.order_number}`}><SelectValue placeholder="Move to…" /></SelectTrigger>
      <SelectContent>{next.map((s) => <SelectItem key={s} value={s} data-testid={`status-option-${s}`}>{s.replaceAll("_", " ")}</SelectItem>)}</SelectContent>
    </Select>
  );
}

function PaymentReceivedButton({ order }) {
  const qc = useQueryClient();
  const mutation = useMutation({
    mutationFn: async () => (await api.post(`/admin/orders/${order.order_number}/payment-received`)).data,
    onSuccess: () => {
      toast.success(`Payment received for ${order.order_number}`);
      qc.invalidateQueries({ queryKey: ["admin"] });
    },
    onError: (error) => toast.error(errorMessage(error)),
  });
  if (order.fulfillment_type !== "dine_in" || !["cash_at_table", "upi_qr"].includes(order.payment_method) || order.payment_status === "paid") {
    return null;
  }
  return <Button size="sm" variant="outline" disabled={mutation.isPending} onClick={() => mutation.mutate()}>
    {mutation.isPending ? "Saving…" : order.payment_method === "upi_qr" ? "Confirm UPI received" : "Mark paid"}
  </Button>;
}

export function OrdersTable({ orders }) {
  const [open, setOpen] = useState(null);
  return (
    <>
      <div className="overflow-x-auto rounded-2xl border bg-white">
        <table className="w-full text-sm" data-testid="admin-orders-table">
          <thead className="border-b bg-muted/40 text-left text-xs uppercase tracking-wider text-muted-foreground">
            <tr><th className="p-3">Order</th><th className="p-3">Customer / table</th><th className="p-3">Items</th><th className="p-3">Source</th><th className="p-3 text-right">Total</th><th className="p-3">Status</th><th className="p-3">Action</th></tr>
          </thead>
          <tbody className="divide-y">
            {orders?.map((o) => (
              <tr key={o.id} className="hover:bg-muted/20" data-testid={`admin-order-row-${o.order_number}`}>
                <td className="p-3"><button type="button" className="font-semibold hover:text-primary" onClick={() => setOpen(o)} data-testid={`admin-order-open-${o.order_number}`}>{o.order_number}</button><p className="text-xs text-muted-foreground">{fmtDate(o.created_at)}</p></td>
                <td className="p-3">{o.fulfillment_type === "dine_in" ? `Table ${o.table_number}` : o.customer_name}<p className="text-xs text-muted-foreground">{o.payment_status || "pending"} · {o.payment_method?.replaceAll("_", " ")}</p></td>
                <td className="max-w-[220px] truncate p-3 text-muted-foreground">{o.items.map((i) => `${i.quantity}× ${i.name}`).join(", ")}</td>
                <td className="p-3"><span className={`rounded-full px-2 py-0.5 text-[11px] font-semibold ${o.source === "agent" ? "bg-[hsl(var(--accent)/0.12)] text-[hsl(var(--accent))]" : "bg-muted"}`}>{o.source === "agent" ? "AI agent" : "Web"}</span></td>
                <td className="p-3 text-right font-semibold tabular">{inr(o.total)}</td>
                <td className="p-3"><StatusBadge status={o.status} /></td>
                <td className="space-y-2 p-3"><StatusSelect order={o} /><PaymentReceivedButton order={o} /></td>
              </tr>
            ))}
            {!orders && <tr><td colSpan={7} className="p-8 text-center text-muted-foreground">Loading…</td></tr>}
            {orders?.length === 0 && <tr><td colSpan={7} className="p-8 text-center text-muted-foreground">No orders.</td></tr>}
          </tbody>
        </table>
      </div>
      <Dialog open={!!open} onOpenChange={(o) => !o && setOpen(null)}>
        <DialogContent className="max-w-lg" data-testid="admin-order-dialog">
          {open && (<>
            <DialogHeader><DialogTitle>{open.order_number}</DialogTitle><DialogDescription>{open.fulfillment_type === "dine_in" ? `Dine-in · Table ${open.table_number}` : `${open.customer_name} · ${open.phone} · ${open.delivery_address}`}</DialogDescription></DialogHeader>
            <ul className="space-y-1 text-sm">{open.items.map((i) => <li key={i.menu_item_id} className="flex justify-between"><span>{i.quantity} × {i.name}{i.notes ? ` (${i.notes})` : ""}</span><span className="tabular">{inr(i.line_total)}</span></li>)}</ul>
            {open.notes && <p className="text-sm">Note: {open.notes}</p>}
            <BillSummary cart={open} testid="admin-order" />
            <div className="space-y-1 text-xs text-muted-foreground">{open.status_history.map((h, i) => <p key={i}>{fmtDate(h.at)} — {h.status}{h.note ? ` · ${h.note}` : ""}</p>)}</div>
          </>)}
        </DialogContent>
      </Dialog>
    </>
  );
}

export default function AdminOrders() {
  const [tab, setTab] = useState("ALL");
  const [search, setSearch] = useState("");
  const { data } = useQuery({
    queryKey: ["admin", "orders", tab, search],
    queryFn: async () => (await api.get("/admin/orders", { params: { status: tab === "ALL" ? undefined : tab, search: search || undefined, limit: 100 } })).data,
    refetchInterval: 15000,
  });
  return (
    <div>
      <PageTitle title="Orders" subtitle={`${data?.total ?? 0} orders · auto-refreshing`}>
        <Input data-testid="admin-order-search" value={search} onChange={(e) => setSearch(e.target.value)} placeholder="ORD-100001" className="w-44 bg-white" />
      </PageTitle>
      <div className="no-scrollbar mb-4 flex gap-2 overflow-x-auto">
        {TABS.map((t) => (
          <Button key={t} size="sm" variant={tab === t ? "default" : "outline"} className="shrink-0 rounded-full" data-testid={`admin-orders-tab-${t}`} onClick={() => setTab(t)}>{t.replaceAll("_", " ")}</Button>
        ))}
      </div>
      <OrdersTable orders={data?.items} />
    </div>
  );
}
