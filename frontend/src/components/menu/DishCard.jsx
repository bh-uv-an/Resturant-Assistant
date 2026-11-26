import { Plus } from "lucide-react";
import { inr } from "@/lib/api";
import { useCart } from "@/hooks/useCart";
import { useShell } from "@/context/ShellContext";
import { QtyStepper, SpiceBadge, VegMark } from "@/components/common/Badges";

export function DishCard({ dish, index = 0 }) {
  const { addItem, setQty, qtyOf, canOrder } = useCart();
  const { setDishId } = useShell();
  const qty = qtyOf(dish.id);

  return (
    <article
      data-testid={`dish-card-${dish.slug}`}
      className="card-lift fade-up group flex flex-col overflow-hidden rounded-2xl bg-card border"
      style={{ animationDelay: `${Math.min(index, 12) * 40}ms` }}
    >
      <button type="button" onClick={() => setDishId(dish.id)} className="relative aspect-[4/3] overflow-hidden bg-muted"
        data-testid={`dish-open-${dish.slug}`}>
        <img src={dish.image_url} alt={dish.name} loading="lazy"
          className="h-full w-full object-cover transition-transform duration-500 group-hover:scale-105" />
        {dish.is_featured && (
          <span className="absolute left-3 top-3 rounded-full bg-white/90 px-2.5 py-1 text-[11px] font-semibold text-primary backdrop-blur">
            Chef's pick
          </span>
        )}
        {!dish.is_available && (
          <span className="absolute inset-0 grid place-items-center bg-black/45 text-sm font-semibold text-white">Sold out today</span>
        )}
      </button>
      <div className="flex flex-1 flex-col gap-2 p-4">
        <div className="flex items-center gap-2">
          <VegMark veg={dish.is_vegetarian} />
          <SpiceBadge label={dish.spice_label} />
          {dish.is_vegan && <span className="text-[11px] font-medium text-[hsl(var(--veg))]">Vegan</span>}
        </div>
        <button type="button" onClick={() => setDishId(dish.id)} className="text-left">
          <h3 className="text-[17px] font-semibold leading-snug hover:text-primary transition-colors">{dish.name}</h3>
        </button>
        <p className="line-clamp-2 text-sm text-muted-foreground">{dish.description}</p>
        <div className="mt-auto flex items-center justify-between pt-2">
          <span className="text-lg font-bold tabular" data-testid={`dish-price-${dish.slug}`}>{inr(dish.price)}</span>
          {qty > 0 ? (
            <QtyStepper qty={qty} testid={`dish-${dish.slug}`} onChange={(q) => setQty.mutate({ id: dish.id, quantity: q })} />
          ) : (
            <button type="button" disabled={!dish.is_available || (!canOrder && dish === null)}
              data-testid={`dish-add-${dish.slug}`} onClick={() => addItem(dish.id, 1, dish.name)}
              className="inline-flex items-center gap-1 rounded-full border border-primary px-4 py-1.5 text-sm font-semibold text-primary transition-colors hover:bg-primary hover:text-white disabled:opacity-40 disabled:hover:bg-transparent disabled:hover:text-primary">
              <Plus size={15} strokeWidth={2.6} /> Add
            </button>
          )}
        </div>
      </div>
    </article>
  );
}
