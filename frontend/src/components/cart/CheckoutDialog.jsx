import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogDescription } from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { api, errorMessage, inr, newKey } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import { useShell } from "@/context/ShellContext";
import { useCart } from "@/hooks/useCart";
import { useRestaurantInfo } from "@/hooks/useRestaurantInfo";
import { BillSummary } from "@/components/cart/BillSummary";
import { UpiPaymentPanel } from "@/components/payments/UpiPaymentPanel";
import { payWithRazorpay, switchToCashAtTable } from "@/lib/razorpay";
import { tenantPath } from "@/lib/tenant";

export function CheckoutDialog() {
  const { checkoutOpen, setCheckoutOpen } = useShell();
  const { user } = useAuth();
  const { cart } = useCart();
  const { data: restaurant } = useRestaurantInfo();
  const qc = useQueryClient();
  const navigate = useNavigate();
  const [form, setForm] = useState({ address: "", phone: "", notes: "" });
  const [key, setKey] = useState(newKey());
  const [busy, setBusy] = useState(false);
  const [paymentMethod, setPaymentMethod] = useState("cash_on_delivery");
  const [pendingOrder, setPendingOrder] = useState(null);

  useEffect(() => {
    if (checkoutOpen) {
      setKey(newKey());
      setForm({ address: user?.default_address || "", phone: user?.phone || "", notes: "" });
      setPaymentMethod(user?.is_guest ? "cash_at_table" : "cash_on_delivery");
    }
  }, [checkoutOpen, user]);

  const place = async () => {
    setBusy(true);
    try {
      if (pendingOrder?.payment_method === "upi_qr") {
        const orderNumber = pendingOrder.order_number;
        setPendingOrder(null);
        setCheckoutOpen(false);
        navigate(tenantPath(`/orders/${orderNumber}`));
        return;
      }
      if (pendingOrder && paymentMethod === "cash_at_table") {
        await switchToCashAtTable(pendingOrder.order_number);
        setPendingOrder(null);
        qc.invalidateQueries({ queryKey: ["orders"] });
        setCheckoutOpen(false);
        toast.success(`Order ${pendingOrder.order_number} will be paid at the table`);
        return;
      }
      const data = pendingOrder || (await api.post("/orders", {
        idempotency_key: key,
        delivery_address: user?.is_guest ? undefined : form.address,
        phone: form.phone,
        notes: form.notes,
        payment_method: user?.is_guest ? paymentMethod : undefined,
      })).data;
      if (paymentMethod === "upi_qr" && user?.is_guest) {
        setPendingOrder(data);
        qc.invalidateQueries({ queryKey: ["cart"] });
        qc.invalidateQueries({ queryKey: ["orders"] });
        toast.success(`Order ${data.order_number} placed. Complete payment using the UPI QR.`);
        return;
      }
      if (paymentMethod === "razorpay" && user?.is_guest) {
        setPendingOrder(data);
        await payWithRazorpay(data);
      }
      setPendingOrder(null);
      qc.invalidateQueries({ queryKey: ["cart"] });
      qc.invalidateQueries({ queryKey: ["orders"] });
      setCheckoutOpen(false);
      toast.success(`Order ${data.order_number} placed`);
      if (!user?.is_guest) navigate(tenantPath(`/orders/${data.order_number}`));
    } catch (e) {
      toast.error(errorMessage(e));
    } finally {
      setBusy(false);
    }
  };
  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value });

  return (
    <Dialog open={checkoutOpen} onOpenChange={(open) => {
      if (!open) setPendingOrder(null);
      setCheckoutOpen(open);
    }}>
      <DialogContent className="max-w-lg" data-testid="checkout-dialog">
        <DialogHeader>
          <DialogTitle className="font-display text-2xl">Confirm your order</DialogTitle>
          <DialogDescription>{user?.is_guest ? `Dine-in · Table ${user.dine_in_table_number || ""}. Review your order before placing.` : "Cash on delivery. Please review before placing."}</DialogDescription>
        </DialogHeader>
        <div className="space-y-3">
          {!user?.is_guest && <div><Label htmlFor="co-address">Delivery address</Label>
            <Textarea id="co-address" data-testid="checkout-address" rows={2} value={form.address} onChange={set("address")} placeholder="Flat, street, area, city" /></div>}
          <div className="grid grid-cols-2 gap-3">
            {!user?.is_guest && <div><Label htmlFor="co-phone">Phone</Label><Input id="co-phone" data-testid="checkout-phone" value={form.phone} onChange={set("phone")} placeholder="10-digit mobile" /></div>}
            <div><Label htmlFor="co-notes">Kitchen note</Label><Input id="co-notes" data-testid="checkout-notes" value={form.notes} onChange={set("notes")} placeholder="Optional" /></div>
          </div>
          {user?.is_guest && !pendingOrder?.payment_method && <fieldset className="space-y-2" data-testid="dine-in-payment-options">
            <legend className="text-sm font-medium">Payment</legend>
            {[
              ["cash_at_table", "Pay staff at the table"],
              ["razorpay", "Pay online with Razorpay"],
              ...(restaurant?.upi_qr_enabled ? [["upi_qr", "Pay using the hotel's UPI QR"]] : []),
            ].map(([value, label]) => (
              <label key={value} className="flex items-center gap-2 rounded-lg border bg-white p-3 text-sm">
                <input type="radio" name="dine-in-payment" value={value} checked={paymentMethod === value}
                  onChange={() => setPaymentMethod(value)} />
                {label}
              </label>
            ))}
          </fieldset>}
          {pendingOrder?.payment_method === "upi_qr" ? (
            <UpiPaymentPanel orderNumber={pendingOrder.order_number} total={pendingOrder.total} />
          ) : pendingOrder ? <div className="rounded-xl border bg-muted/30 p-4 text-sm">
            Order {pendingOrder.order_number} is placed; finish payment or switch to paying at the table.
            <p className="mt-1 font-semibold">{inr(pendingOrder.total)}</p>
          </div> : <div className="rounded-xl border bg-muted/30 p-4">
            <ul className="mb-3 space-y-1 text-sm">{cart?.items?.map((l) => (
              <li key={l.menu_item_id} className="flex justify-between"><span>{l.quantity} × {l.name}</span><span className="tabular">{inr(l.line_total)}</span></li>
            ))}</ul>
            <BillSummary cart={cart} testid="checkout" />
          </div>}
          <Button className="h-12 w-full rounded-full text-base" data-testid="checkout-place-order" disabled={busy || (!pendingOrder && !cart?.items?.length)} onClick={place}>
            {busy ? "Processing…" : pendingOrder?.payment_method === "upi_qr" ? "Track order" : pendingOrder && paymentMethod === "cash_at_table" ? "Switch to pay at the table" : paymentMethod === "razorpay" ? `Pay with Razorpay · ${inr(pendingOrder?.total ?? cart?.total)}` : `Place order · ${inr(cart?.total)}`}
          </Button>
        </div>
      </DialogContent>
    </Dialog>
  );
}
