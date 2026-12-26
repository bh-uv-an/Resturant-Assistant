import { useState } from "react";
import { Link, NavLink, Outlet } from "react-router-dom";
import { Bot, ChartLine, CreditCard, LayoutDashboard, ListOrdered, Menu as MenuIcon, QrCode, Store, Tags, UtensilsCrossed } from "lucide-react";
import { Sheet, SheetContent, SheetTitle } from "@/components/ui/sheet";
import { useAuth } from "@/context/AuthContext";
import { useRestaurantInfo } from "@/hooks/useRestaurantInfo";
import { tenantPath } from "@/lib/tenant";

const LINKS = [
  { path: "/admin", label: "Overview", icon: LayoutDashboard, end: true },
  { path: "/admin/orders", label: "Orders", icon: ListOrdered },
  { path: "/admin/menu", label: "Menu", icon: UtensilsCrossed },
  { path: "/admin/categories", label: "Categories", icon: Tags, admin: true },
  { path: "/admin/reports", label: "Sales reports", icon: ChartLine },
  { path: "/admin/logs", label: "Agent tool logs", icon: Bot, admin: true },
  { path: "/admin/tables", label: "Tables & QR codes", icon: QrCode, admin: true },
  { path: "/admin/payments", label: "Payment QR", icon: CreditCard, admin: true },
];

function Nav({ onNavigate }) {
  const { user } = useAuth();
  return (
    <nav className="flex flex-col gap-1 p-3">
      {LINKS.filter((l) => !l.admin || user?.role === "admin").map(({ path, label, icon: Icon, end }) => (
        <NavLink key={path} to={tenantPath(path)} end={end} onClick={onNavigate} data-testid={`admin-nav-${label.split(" ")[0].toLowerCase()}`}
          className={({ isActive }) => `flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-colors ${isActive ? "bg-white/10 text-white" : "text-white/60 hover:bg-white/5 hover:text-white"}`}>
          <Icon size={17} />{label}
        </NavLink>
      ))}
      <Link to={tenantPath("/")} className="mt-4 flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm text-white/60 hover:text-white" data-testid="admin-nav-store"><Store size={17} />View storefront</Link>
    </nav>
  );
}

export default function AdminLayout() {
  const [open, setOpen] = useState(false);
  const { user } = useAuth();
  const { data: restaurant } = useRestaurantInfo();
  const restaurantName = restaurant?.name || "Restaurant";
  return (
    <div className="flex min-h-screen">
      <aside className="sticky top-0 hidden h-screen w-60 shrink-0 bg-[hsl(var(--sidebar))] md:block">
        <div className="border-b border-white/10 px-5 py-5"><p className="font-display text-lg text-white">{restaurantName}</p><p className="text-xs text-white/50">Operations · {user?.role}</p></div>
        <Nav />
      </aside>
      <div className="flex min-w-0 flex-1 flex-col">
        <div className="flex items-center gap-3 border-b bg-white px-4 py-3 md:hidden">
          <button type="button" onClick={() => setOpen(true)} data-testid="admin-mobile-menu"><MenuIcon size={20} /></button>
          <span className="font-display">{restaurantName} · Admin</span>
        </div>
        <Sheet open={open} onOpenChange={setOpen}>
          <SheetContent side="left" className="w-64 border-0 bg-[hsl(var(--sidebar))] p-0"><SheetTitle className="px-5 pt-5 text-white">Admin</SheetTitle><Nav onNavigate={() => setOpen(false)} /></SheetContent>
        </Sheet>
        <main className="flex-1 bg-muted/30 p-4 sm:p-8"><Outlet /></main>
      </div>
    </div>
  );
}

export function PageTitle({ title, subtitle, children }) {
  return (
    <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
      <div><h1 className="font-display text-3xl font-semibold">{title}</h1>{subtitle && <p className="text-sm text-muted-foreground">{subtitle}</p>}</div>
      {children}
    </div>
  );
}
