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
import { BillSummary } from "@/components/cart/BillSummary";

export function CheckoutDialog() {
  const { checkoutOpen, setCheckoutOpen } = useShell();
  const { user } = useAuth();
  const { cart } = useCart();
  const qc = useQueryClient();
  const navigate = useNavigate();
  const [form, setForm] = useState({ address: "", phone: "", notes: "" });
  const [key, setKey] = useState(newKey());
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (checkoutOpen) {
      setKey(newKey());
      setForm({ address: user?.default_address || "", phone: user?.phone || "", notes: "" });
    }
  }, [checkoutOpen, user]);

  const place = async () => {
    setBusy(true);
    try {
      const { data } = await api.post("/orders", { idempotency_key: key, delivery_address: form.address, phone: form.phone, notes: form.notes });
      qc.invalidateQueries({ queryKey: ["cart"] });
      qc.invalidateQueries({ queryKey: ["orders"] });
      setCheckoutOpen(false);
      toast.success(`Order ${data.order_number} placed`);
      navigate(`/orders/${data.order_number}`);
    } catch (e) {
      toast.error(errorMessage(e));
    } finally {
      setBusy(false);
    }
  };
  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value });

  return (
    <Dialog open={checkoutOpen} onOpenChange={setCheckoutOpen}>
      <DialogContent className="max-w-lg" data-testid="checkout-dialog">
        <DialogHeader>
          <DialogTitle className="font-display text-2xl">Confirm your order</DialogTitle>
          <DialogDescription>Cash on delivery. Please review before placing.</DialogDescription>
        </DialogHeader>
        <div className="space-y-3">
          <div><Label htmlFor="co-address">Delivery address</Label>
            <Textarea id="co-address" data-testid="checkout-address" rows={2} value={form.address} onChange={set("address")} placeholder="Flat, street, area, city" /></div>
          <div className="grid grid-cols-2 gap-3">
            <div><Label htmlFor="co-phone">Phone</Label><Input id="co-phone" data-testid="checkout-phone" value={form.phone} onChange={set("phone")} placeholder="10-digit mobile" /></div>
            <div><Label htmlFor="co-notes">Kitchen note</Label><Input id="co-notes" data-testid="checkout-notes" value={form.notes} onChange={set("notes")} placeholder="Optional" /></div>
          </div>
          <div className="rounded-xl border bg-muted/30 p-4">
            <ul className="mb-3 space-y-1 text-sm">{cart?.items?.map((l) => (
              <li key={l.menu_item_id} className="flex justify-between"><span>{l.quantity} × {l.name}</span><span className="tabular">{inr(l.line_total)}</span></li>
            ))}</ul>
            <BillSummary cart={cart} testid="checkout" />
          </div>
          <Button className="h-12 w-full rounded-full text-base" data-testid="checkout-place-order" disabled={busy || !cart?.items?.length} onClick={place}>
            {busy ? "Placing order…" : `Place order · ${inr(cart?.total)}`}
          </Button>
        </div>
      </DialogContent>
    </Dialog>
  );
}
