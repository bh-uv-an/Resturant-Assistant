import { useQuery } from "@tanstack/react-query";
import { Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Bot, IndianRupee, Flame, ShoppingBag } from "lucide-react";
import { api, inr } from "@/lib/api";
import { PageTitle } from "@/pages/admin/AdminLayout";
import { OrdersTable } from "@/pages/admin/AdminOrders";

function Kpi({ label, value, icon: Icon, testid }) {
  return (
    <div className="rounded-2xl border bg-white p-5" data-testid={testid}>
      <div className="flex items-center justify-between text-muted-foreground"><span className="text-sm">{label}</span><Icon size={17} /></div>
      <p className="mt-3 text-3xl font-bold tabular">{value}</p>
    </div>
  );
}

export function RevenueChart({ series, height = 260 }) {
  return (
    <ResponsiveContainer width="100%" height={height}>
      <AreaChart data={series} margin={{ left: -10, right: 8, top: 8 }}>
        <defs><linearGradient id="rev" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor="hsl(var(--chart-1))" stopOpacity={0.35} /><stop offset="100%" stopColor="hsl(var(--chart-1))" stopOpacity={0} /></linearGradient></defs>
        <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--border))" />
        <XAxis dataKey="date" tickFormatter={(d) => d.slice(5)} fontSize={11} />
        <YAxis fontSize={11} tickFormatter={(v) => `₹${v}`} />
        <Tooltip formatter={(v) => inr(v)} />
        <Area type="monotone" dataKey="revenue" stroke="hsl(var(--chart-1))" strokeWidth={2} fill="url(#rev)" />
      </AreaChart>
    </ResponsiveContainer>
  );
}

export default function AdminOverview() {
  const { data } = useQuery({ queryKey: ["admin", "stats"], queryFn: async () => (await api.get("/admin/stats")).data, refetchInterval: 15000 });
  const { data: report } = useQuery({ queryKey: ["admin", "report", 7], queryFn: async () => (await api.get("/admin/reports/sales", { params: { days: 7 } })).data });
  return (
    <div className="space-y-6">
      <PageTitle title="Overview" subtitle="Live kitchen pulse" />
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <Kpi testid="kpi-today-revenue" label="Today's revenue" value={inr(data?.today_revenue)} icon={IndianRupee} />
        <Kpi testid="kpi-total-orders" label="Total orders" value={data?.total_orders ?? "–"} icon={ShoppingBag} />
        <Kpi testid="kpi-active-orders" label="Active in kitchen" value={data?.active_orders ?? "–"} icon={Flame} />
        <Kpi testid="kpi-agent-share" label="AI agent orders" value={`${data?.agent_order_share ?? 0}%`} icon={Bot} />
      </div>
      <div className="grid gap-4 lg:grid-cols-3">
        <div className="rounded-2xl border bg-white p-5 lg:col-span-2"><p className="mb-3 font-semibold">Revenue · last 7 days</p><RevenueChart series={report?.series || []} /></div>
        <div className="rounded-2xl border bg-white p-5" data-testid="overview-summary">
          <p className="mb-3 font-semibold">All-time</p>
          <dl className="space-y-3 text-sm">
            <div className="flex justify-between"><dt className="text-muted-foreground">Revenue</dt><dd className="font-semibold tabular">{inr(data?.total_revenue)}</dd></div>
            <div className="flex justify-between"><dt className="text-muted-foreground">Avg order value</dt><dd className="font-semibold tabular">{inr(data?.average_order_value)}</dd></div>
            <div className="flex justify-between"><dt className="text-muted-foreground">Awaiting acceptance</dt><dd className="font-semibold">{data?.pending_orders ?? 0}</dd></div>
          </dl>
        </div>
      </div>
      <div><p className="mb-3 font-semibold">Recent orders</p><OrdersTable orders={data?.recent_orders} /></div>
    </div>
  );
}
