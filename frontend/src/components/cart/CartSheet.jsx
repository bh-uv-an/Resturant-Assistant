import { useState } from "react";
import { ShoppingBag, Trash2, TicketPercent } from "lucide-react";
import { Sheet, SheetContent, SheetHeader, SheetTitle, SheetDescription } from "@/components/ui/sheet";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { inr } from "@/lib/api";
import { useCart } from "@/hooks/useCart";
import { useShell } from "@/context/ShellContext";
import { QtyStepper, VegMark } from "@/components/common/Badges";
import { BillSummary } from "@/components/cart/BillSummary";

function CartLine({ line, setQty }) {
  return (
    <li className="flex items-start gap-3 py-3" data-testid={`cart-line-${line.menu_item_id}`}>
      <img src={line.image_url} alt="" className="h-14 w-14 rounded-lg object-cover" />
      <div className="min-w-0 flex-1">
        <div className="flex items-center gap-1.5"><VegMark veg={line.is_vegetarian} size={12} />
          <p className="truncate font-medium">{line.name}</p></div>
        <p className="text-xs text-muted-foreground tabular">{inr(line.unit_price)} each</p>
        {!line.is_available && <p className="text-xs font-medium text-destructive">Currently unavailable</p>}
        <div className="mt-2 flex items-center gap-2">
          <QtyStepper qty={line.quantity} testid={`cart-${line.menu_item_id}`} onChange={(q) => setQty.mutate({ id: line.menu_item_id, quantity: q })} />
          <button type="button" data-testid={`cart-remove-${line.menu_item_id}`} onClick={() => setQty.mutate({ id: line.menu_item_id, quantity: 0 })}
            className="rounded-full p-1.5 text-muted-foreground hover:bg-muted hover:text-destructive transition-colors"><Trash2 size={15} /></button>
        </div>
      </div>
      <span className="font-semibold tabular">{inr(line.line_total)}</span>
    </li>
  );
}

export function CartSheet() {
  const { cartOpen, setCartOpen, setCheckoutOpen } = useShell();
  const { cart, setQty, coupon } = useCart();
  const [code, setCode] = useState("");
  const empty = !cart?.items?.length;

  return (
    <Sheet open={cartOpen} onOpenChange={setCartOpen}>
      <SheetContent className="flex w-full flex-col sm:max-w-md" data-testid="cart-sheet">
        <SheetHeader>
          <SheetTitle className="font-display text-2xl">Your order</SheetTitle>
          <SheetDescription>Prices and taxes are calculated by the restaurant.</SheetDescription>
        </SheetHeader>
        {empty ? (
          <div className="grid flex-1 place-items-center text-center" data-testid="cart-empty">
            <div><ShoppingBag className="mx-auto mb-3 text-muted-foreground" size={36} />
              <p className="font-medium">Your thali is empty</p>
              <p className="text-sm text-muted-foreground">Add a few dishes to start your feast.</p></div>
          </div>
        ) : (
          <>
            <ul className="-mx-1 flex-1 divide-y overflow-y-auto px-1">{cart.items.map((l) => <CartLine key={l.menu_item_id} line={l} setQty={setQty} />)}</ul>
            <div className="space-y-4 border-t pt-4">
              {cart.coupon_code ? (
                <div className="flex items-center justify-between rounded-lg bg-[hsl(var(--veg)/0.08)] px-3 py-2 text-sm">
                  <span className="font-medium text-[hsl(var(--veg))]">{cart.coupon_code} applied</span>
                  <button type="button" data-testid="coupon-remove" className="text-xs underline" onClick={() => coupon.mutate(null)}>Remove</button>
                </div>
              ) : (
                <form className="flex gap-2" onSubmit={(e) => { e.preventDefault(); if (code.trim()) coupon.mutate(code.trim()); }}>
                  <div className="relative flex-1"><TicketPercent size={15} className="absolute left-3 top-1/2 -translate-y-1/2 text-muted-foreground" />
                    <Input data-testid="coupon-input" value={code} onChange={(e) => setCode(e.target.value.toUpperCase())} placeholder="Coupon code" className="pl-9" /></div>
                  <Button type="submit" variant="outline" data-testid="coupon-apply" disabled={coupon.isPending}>Apply</Button>
                </form>
              )}
              <BillSummary cart={cart} testid="cart" />
              <Button className="h-12 w-full rounded-full text-base" data-testid="cart-checkout-button" disabled={cart.unavailable?.length > 0}
                onClick={() => { setCartOpen(false); setCheckoutOpen(true); }}>
                Proceed to checkout · {inr(cart.total)}
              </Button>
            </div>
          </>
        )}
      </SheetContent>
    </Sheet>
  );
}
