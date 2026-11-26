import { useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { ArrowRight, Clock, Search, Sparkles, TicketPercent } from "lucide-react";
import { Input } from "@/components/ui/input";
import { Switch } from "@/components/ui/switch";
import { Skeleton } from "@/components/ui/skeleton";
import { api } from "@/lib/api";
import { useShell } from "@/context/ShellContext";
import { DishCard } from "@/components/menu/DishCard";
import { RESTAURANT_NAME } from "@/components/layout/SiteHeader";

function Hero() {
  const { askAI } = useShell();
  const [q, setQ] = useState("");
  const { data: info } = useQuery({ queryKey: ["restaurant"], queryFn: async () => (await api.get("/restaurant")).data });
  return (
    <section className="grain relative overflow-hidden border-b">
      <div className="mx-auto grid max-w-7xl gap-10 px-4 py-12 sm:px-6 md:grid-cols-[1.1fr_1fr] md:py-20">
        <div className="fade-up flex flex-col justify-center">
          <span className="mb-5 inline-flex w-fit items-center gap-2 rounded-full border bg-white px-3 py-1 text-xs font-medium text-muted-foreground">
            <Clock size={13} className={info?.is_open_now ? "text-[hsl(var(--veg))]" : "text-destructive"} />
            {info ? (info.is_open_now ? "Open now · delivering in 35–45 min" : "Closed now · opens 11:00") : "Fresh from the tandoor"}
          </span>
          <h1 className="font-display text-4xl font-semibold leading-[1.05] sm:text-5xl lg:text-6xl">
            Slow-cooked Indian classics, <em className="text-primary">ordered by conversation.</em>
          </h1>
          <p className="mt-5 max-w-lg text-base text-muted-foreground md:text-lg">
            Browse the menu or tell our AI waiter what you feel like. It knows every ingredient, allergen and spice level in {RESTAURANT_NAME}'s kitchen.
          </p>
          <form className="mt-8 flex max-w-lg items-center gap-2 rounded-full border bg-white p-1.5 pl-5 shadow-sm focus-within:border-primary transition-colors"
            onSubmit={(e) => { e.preventDefault(); askAI(q || "What do you recommend today?"); setQ(""); }}>
            <Sparkles size={17} className="text-primary shrink-0" />
            <input data-testid="hero-ai-input" value={q} onChange={(e) => setQ(e.target.value)} placeholder="“Something mild and vegetarian for two”"
              className="flex-1 bg-transparent text-sm outline-none" />
            <button type="submit" data-testid="hero-ai-submit" className="grid h-10 w-10 place-items-center rounded-full bg-primary text-white hover:bg-primary/90 transition-colors"><ArrowRight size={17} /></button>
          </form>
        </div>
        <div className="relative fade-up" style={{ animationDelay: "120ms" }}>
          <img src="/images/hero.jpg" alt="Indian dishes on a table" className="h-72 w-full rounded-[28px] object-cover md:h-full md:min-h-[420px]" />
          <div className="absolute -bottom-4 left-4 rounded-2xl border bg-white/95 px-4 py-3 shadow-lg backdrop-blur">
            <p className="text-xs text-muted-foreground">Free delivery above</p><p className="font-bold tabular">₹499</p>
          </div>
        </div>
      </div>
    </section>
  );
}

function Offers() {
  const { data = [] } = useQuery({ queryKey: ["offers"], queryFn: async () => (await api.get("/restaurant/offers")).data });
  if (!data.length) return null;
  return (
    <div className="mx-auto flex max-w-7xl flex-wrap gap-3 px-4 pt-8 sm:px-6" data-testid="offers-strip">
      {data.map((o) => (
        <div key={o.code} className="flex items-center gap-3 rounded-xl border border-dashed border-primary/40 bg-primary/5 px-4 py-2.5 text-sm">
          <TicketPercent size={17} className="text-primary" /><span className="font-bold tracking-wide">{o.code}</span>
          <span className="text-muted-foreground">{o.description}</span>
        </div>
      ))}
    </div>
  );
}

export default function HomePage() {
  const [cat, setCat] = useState("all");
  const [search, setSearch] = useState("");
  const [vegOnly, setVegOnly] = useState(false);
  const { data: cats = [] } = useQuery({ queryKey: ["categories"], queryFn: async () => (await api.get("/menu/categories")).data });
  const { data: menu, isLoading } = useQuery({ queryKey: ["menu"], queryFn: async () => (await api.get("/menu")).data });

  const items = useMemo(() => {
    const s = search.trim().toLowerCase();
    return (menu || []).filter((d) => (cat === "all" || d.category_id === cat) && (!vegOnly || d.is_vegetarian)
      && (!s || `${d.name} ${d.description} ${d.category}`.toLowerCase().includes(s)));
  }, [menu, cat, search, vegOnly]);

  return (
    <div className="pb-24">
      <Hero />
      <Offers />
      <section className="mx-auto max-w-7xl px-4 pt-10 sm:px-6" id="menu">
        <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
          <div><p className="text-xs font-semibold uppercase tracking-[0.2em] text-primary">The menu</p>
            <h2 className="font-display text-3xl font-semibold">Today's kitchen</h2></div>
          <div className="flex items-center gap-4">
            <div className="relative w-56 sm:w-72"><Search size={15} className="absolute left-3 top-1/2 -translate-y-1/2 text-muted-foreground" />
              <Input data-testid="menu-search-input" value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Search dishes, ingredients" className="rounded-full bg-white pl-9" /></div>
            <label className="flex items-center gap-2 text-sm font-medium"><Switch data-testid="veg-only-switch" checked={vegOnly} onCheckedChange={setVegOnly} />Veg only</label>
          </div>
        </div>
        <div className="sticky top-16 z-20 -mx-4 mb-6 bg-background/90 px-4 py-3 backdrop-blur sm:mx-0 sm:px-0">
          <div className="no-scrollbar flex gap-2 overflow-x-auto" data-testid="category-bar">
            {[{ id: "all", name: "All dishes" }, ...cats].map((c) => (
              <button type="button" key={c.id} data-testid={`category-pill-${c.slug || "all"}`} onClick={() => setCat(c.id)}
                className={`shrink-0 rounded-full border px-4 py-2 text-sm font-medium transition-colors ${cat === c.id ? "border-foreground bg-foreground text-background" : "bg-white hover:border-foreground/40"}`}>
                {c.name}
              </button>
            ))}
          </div>
        </div>
        {isLoading ? (
          <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">{Array.from({ length: 8 }).map((_, i) => <Skeleton key={i} className="h-80 rounded-2xl" />)}</div>
        ) : items.length ? (
          <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4" data-testid="menu-grid">
            {items.map((d, i) => <DishCard key={d.id} dish={d} index={i} />)}
          </div>
        ) : (
          <div className="rounded-2xl border bg-white p-10 text-center" data-testid="menu-empty">
            <p className="font-medium">No dishes match “{search}”.</p>
            <button type="button" className="mt-2 text-sm text-primary underline" onClick={() => { setSearch(""); setCat("all"); setVegOnly(false); }}>Clear filters</button>
          </div>
        )}
      </section>
    </div>
  );
}
