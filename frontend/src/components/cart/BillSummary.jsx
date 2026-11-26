import { inr } from "@/lib/api";

export function BillSummary({ cart, testid = "bill" }) {
  if (!cart) return null;
  const rows = [
    ["Item subtotal", cart.subtotal],
    cart.discount > 0 && [`Discount${cart.coupon_code ? ` (${cart.coupon_code})` : ""}`, -cart.discount],
    [`GST (${cart.tax_rate_percent}%)`, cart.tax],
    ["Delivery", cart.delivery_fee],
  ].filter(Boolean);
  return (
    <div className="space-y-1.5 text-sm" data-testid={`${testid}-summary`}>
      {rows.map(([label, v]) => (
        <div key={label} className="flex justify-between text-muted-foreground">
          <span>{label}</span>
          <span className="tabular">{v < 0 ? `− ${inr(-v)}` : v === 0 && label === "Delivery" ? "Free" : inr(v)}</span>
        </div>
      ))}
      <div className="flex justify-between border-t pt-2 text-base font-bold">
        <span>Total</span>
        <span className="tabular" data-testid={`${testid}-total`}>{inr(cart.total)}</span>
      </div>
    </div>
  );
}