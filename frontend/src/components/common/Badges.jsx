import { Flame } from "lucide-react";

export function VegMark({ veg, size = 14 }) {
  const color = veg ? "hsl(var(--veg))" : "hsl(var(--nonveg))";
  return (
    <span
      data-testid={veg ? "veg-mark" : "nonveg-mark"}
      title={veg ? "Vegetarian" : "Non-vegetarian"}
      className="inline-flex items-center justify-center rounded-[3px] border-[1.5px] bg-white shrink-0"
      style={{ width: size, height: size, borderColor: color }}
    >
      <span className="rounded-full" style={{ width: size / 2.3, height: size / 2.3, background: color }} />
    </span>
  );
}

export function SpiceBadge({ label }) {
  if (!label || label === "Not spicy") return null;
  const n = { Mild: 1, Medium: 2, Hot: 3 }[label] || 1;
  return (
    <span className="inline-flex items-center gap-0.5 text-[11px] font-medium text-[hsl(var(--nonveg))]">
      {Array.from({ length: n }).map((_, i) => <Flame key={i} size={11} strokeWidth={2.4} />)}
      <span className="ml-0.5">{label}</span>
    </span>
  );
}

const STATUS_STYLES = {
  PENDING: "bg-amber-100 text-amber-800 border-amber-200",
  CONFIRMED: "bg-sky-100 text-sky-800 border-sky-200",
  PREPARING: "bg-orange-100 text-orange-800 border-orange-200",
  READY: "bg-violet-100 text-violet-800 border-violet-200",
  OUT_FOR_DELIVERY: "bg-teal-100 text-teal-800 border-teal-200",
  DELIVERED: "bg-emerald-100 text-emerald-800 border-emerald-200",
  SERVED: "bg-emerald-100 text-emerald-800 border-emerald-200",
  CANCELLED: "bg-stone-200 text-stone-700 border-stone-300",
};

export function StatusBadge({ status }) {
  return (
    <span
      data-testid="order-status-badge"
      className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-[11px] font-semibold tracking-wide ${STATUS_STYLES[status] || ""}`}
    >
      {String(status).replaceAll("_", " ")}
    </span>
  );
}

export function QtyStepper({ qty, onChange, testid = "qty", disabled }) {
  return (
    <div className="inline-flex items-center rounded-full border border-primary/40 bg-white overflow-hidden" data-testid={`${testid}-stepper`}>
      <button type="button" disabled={disabled} data-testid={`${testid}-decrement`} onClick={() => onChange(qty - 1)}
        className="px-3 py-1.5 text-primary font-bold hover:bg-primary/10 transition-colors">−</button>
      <span className="min-w-6 text-center text-sm font-semibold tabular" data-testid={`${testid}-value`}>{qty}</span>
      <button type="button" disabled={disabled || qty >= 20} data-testid={`${testid}-increment`} onClick={() => onChange(qty + 1)}
        className="px-3 py-1.5 text-primary font-bold hover:bg-primary/10 transition-colors">+</button>
    </div>
  );
}
