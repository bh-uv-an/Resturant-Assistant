import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { ShieldCheck, ShieldAlert, Sparkles, Clock } from "lucide-react";
import { Dialog, DialogContent, DialogTitle, DialogDescription } from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { api, inr } from "@/lib/api";
import { useShell } from "@/context/ShellContext";
import { useCart } from "@/hooks/useCart";
import { QtyStepper, SpiceBadge, VegMark } from "@/components/common/Badges";

function Facts({ d }) {
  return (
    <div className="space-y-4 text-sm">
      <section>
        <h4 className="mb-2 text-xs font-semibold uppercase tracking-wider text-muted-foreground">Ingredients</h4>
        <div className="flex flex-wrap gap-1.5">
          {d.ingredients.map((i) => (
            <span key={i.name} className={`rounded-full border px-2.5 py-0.5 text-xs ${i.is_allergen ? "border-amber-300 bg-amber-50" : "bg-muted/60"}`}>{i.name}</span>
          ))}
        </div>
      </section>
      <section data-testid="dish-allergens" className="flex gap-2 rounded-xl border bg-muted/40 p-3">
        {d.allergen_info_verified ? <ShieldCheck className="text-[hsl(var(--veg))] shrink-0" size={18} /> : <ShieldAlert className="text-amber-600 shrink-0" size={18} />}
        <p>{d.allergen_info_verified
          ? <>Verified allergens: <strong>{d.allergens.length ? d.allergens.join(", ") : "none recorded"}</strong></>
          : "Allergen information has not been verified for this dish. Please ask our staff."}</p>
      </section>
      <section>
        <h4 className="mb-1 text-xs font-semibold uppercase tracking-wider text-muted-foreground">Nutrition</h4>
        {d.nutrition ? (
          <p className="tabular">{d.nutrition.calories_kcal} kcal · Protein {d.nutrition.protein_g}g · Carbs {d.nutrition.carbs_g}g · Fat {d.nutrition.fat_g}g</p>
        ) : <p className="text-muted-foreground">Verified nutritional information is not available.</p>}
      </section>
      {d.preparation && <p className="text-muted-foreground"><span className="font-medium text-foreground">How it's made: </span>{d.preparation}</p>}
    </div>
  );
}

export function DishDialog() {
  const { dishId, setDishId, askAI } = useShell();
  const { addItem, setQty, qtyOf } = useCart();
  const [qty, setLocalQty] = useState(1);
  const { data: d, isLoading } = useQuery({
    queryKey: ["dish", dishId], enabled: !!dishId, queryFn: async () => (await api.get(`/menu/${dishId}`)).data,
  });
  const inCart = d ? qtyOf(d.id) : 0;

  return (
    <Dialog open={!!dishId} onOpenChange={(o) => { if (!o) { setDishId(null); setLocalQty(1); } }}>
      <DialogContent className="max-w-2xl overflow-hidden p-0 max-h-[92vh] overflow-y-auto" data-testid="dish-dialog">
        {isLoading || !d ? <div className="p-6 space-y-3"><Skeleton className="h-56 w-full" /><Skeleton className="h-6 w-1/2" /></div> : (
          <>
            <img src={d.image_url} alt={d.name} className="h-56 w-full object-cover sm:h-64" />
            <div className="space-y-5 p-6">
              <div>
                <div className="mb-2 flex flex-wrap items-center gap-3 text-xs text-muted-foreground">
                  <VegMark veg={d.is_vegetarian} /> <span>{d.category}</span> <SpiceBadge label={d.spice_label} />
                  <span className="inline-flex items-center gap-1"><Clock size={12} />{d.prep_time_minutes} min</span>
                  {d.serving_size && <span>{d.serving_size}</span>}
                </div>
                <DialogTitle className="font-display text-3xl font-semibold">{d.name}</DialogTitle>
                <DialogDescription className="mt-2 text-[15px] text-muted-foreground">{d.description}</DialogDescription>
              </div>
              <Facts d={d} />
              <div className="flex flex-wrap items-center justify-between gap-3 border-t pt-4">
                <span className="text-2xl font-bold tabular">{inr(d.price)}</span>
                <div className="flex items-center gap-2">
                  <Button variant="ghost" data-testid="dish-ask-ai" onClick={() => { setDishId(null); askAI(`Tell me more about ${d.name}`); }}>
                    <Sparkles size={16} className="mr-1.5 text-primary" /> Ask AI
                  </Button>
                  {inCart > 0 ? (
                    <QtyStepper qty={inCart} testid="dialog" onChange={(q) => setQty.mutate({ id: d.id, quantity: q })} />
                  ) : (
                    <>
                      <QtyStepper qty={qty} testid="dialog-select" onChange={(q) => setLocalQty(Math.max(1, q))} />
                      <Button data-testid="dish-dialog-add" disabled={!d.is_available} className="rounded-full"
                        onClick={() => addItem(d.id, qty, d.name)}>
                        {d.is_available ? `Add · ${inr(d.price * qty)}` : "Sold out"}
                      </Button>
                    </>
                  )}
                </div>
              </div>
            </div>
          </>
        )}
      </DialogContent>
    </Dialog>
  );
}
