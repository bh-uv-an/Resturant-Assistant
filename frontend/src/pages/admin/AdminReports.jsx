import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Cell, Pie, PieChart, ResponsiveContainer, Tooltip } from "recharts";
import { Button } from "@/components/ui/button";
import { api, inr } from "@/lib/api";
import { PageTitle } from "@/pages/admin/AdminLayout";
import { RevenueChart } from "@/pages/admin/AdminOverview";

const COLORS = ["hsl(var(--chart-1))", "hsl(var(--chart-2))", "hsl(var(--chart-3))", "hsl(var(--chart-4))", "hsl(var(--chart-5))", "hsl(var(--muted-foreground))"];

export default function AdminReports() {
  const [days, setDays] = useState(7);
  const { data: r } = useQuery({ queryKey: ["admin", "report", days], queryFn: async () => (await api.get("/admin/reports/sales", { params: { days } })).data });
  return (
    <div className="space-y-6">
      <PageTitle title="Sales reports" subtitle="Excludes cancelled orders">
        <div className="flex gap-2">{[7, 30, 90].map((d) => (
          <Button key={d} size="sm" variant={days === d ? "default" : "outline"} className="rounded-full" data-testid={`report-range-${d}`} onClick={() => setDays(d)}>{d} days</Button>
        ))}</div>
      </PageTitle>
      <div className="grid gap-4 sm:grid-cols-3">
        {[["Revenue", inr(r?.total_revenue), "report-revenue"], ["Orders", r?.total_orders ?? 0, "report-orders"], ["Avg order value", inr(r?.average_order_value), "report-aov"]].map(([l, v, t]) => (
          <div key={l} className="rounded-2xl border bg-white p-5" data-testid={t}><p className="text-sm text-muted-foreground">{l}</p><p className="mt-2 text-2xl font-bold tabular">{v}</p></div>
        ))}
      </div>
      <div className="rounded-2xl border bg-white p-5"><p className="mb-3 font-semibold">Revenue trend</p><RevenueChart series={r?.series || []} height={300} /></div>
      <div className="grid gap-4 lg:grid-cols-2">
        <div className="rounded-2xl border bg-white p-5" data-testid="report-top-dishes">
          <p className="mb-3 font-semibold">Top dishes</p>
          {r?.top_dishes?.length ? <ol className="space-y-2.5">{r.top_dishes.map((d, i) => (
            <li key={d.name} className="flex items-center gap-3 text-sm"><span className="grid h-7 w-7 place-items-center rounded-full bg-muted text-xs font-bold">{i + 1}</span>
              <span className="flex-1">{d.name}</span><span className="text-muted-foreground">{d.quantity} sold</span><span className="w-20 text-right font-semibold tabular">{inr(d.revenue)}</span></li>
          ))}</ol> : <p className="text-sm text-muted-foreground">No sales in this period.</p>}
        </div>
        <div className="rounded-2xl border bg-white p-5" data-testid="report-category-split">
          <p className="mb-3 font-semibold">Revenue by category</p>
          {r?.category_split?.length ? (
            <div className="flex items-center gap-4">
              <ResponsiveContainer width="50%" height={200}><PieChart><Pie data={r.category_split} dataKey="revenue" nameKey="category" innerRadius={50} outerRadius={85}>
                {r.category_split.map((_, i) => <Cell key={i} fill={COLORS[i % COLORS.length]} />)}</Pie><Tooltip formatter={(v) => inr(v)} /></PieChart></ResponsiveContainer>
              <ul className="space-y-1.5 text-sm">{r.category_split.map((c, i) => <li key={c.category} className="flex items-center gap-2"><span className="h-2.5 w-2.5 rounded-full" style={{ background: COLORS[i % COLORS.length] }} />{c.category}</li>)}</ul>
            </div>
          ) : <p className="text-sm text-muted-foreground">No sales in this period.</p>}
        </div>
      </div>
    </div>
  );
}
