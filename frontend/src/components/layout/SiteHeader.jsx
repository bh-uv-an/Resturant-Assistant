import { Link, NavLink, useNavigate } from "react-router-dom";
import { LayoutDashboard, LogOut, Receipt, ShoppingBag, Sparkles, UserRound } from "lucide-react";
import { Button } from "@/components/ui/button";
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuLabel, DropdownMenuSeparator, DropdownMenuTrigger } from "@/components/ui/dropdown-menu";
import { useAuth } from "@/context/AuthContext";
import { useShell } from "@/context/ShellContext";
import { useCart } from "@/hooks/useCart";
import { useRestaurantInfo } from "@/hooks/useRestaurantInfo";
import { inr } from "@/lib/api";
import { tenantPath } from "@/lib/tenant";

function UserMenu() {
  const { user, logout, isStaff } = useAuth();
  const navigate = useNavigate();
  if (!user) return <Button asChild variant="ghost" data-testid="header-login-link"><Link to={tenantPath("/login")}>Sign in</Link></Button>;
  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <Button variant="ghost" size="icon" className="rounded-full" data-testid="header-user-menu"><UserRound size={19} /></Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" className="w-52">
        <DropdownMenuLabel className="truncate">{user.name}<p className="text-xs font-normal text-muted-foreground">{user.email}</p></DropdownMenuLabel>
        <DropdownMenuSeparator />
        <DropdownMenuItem data-testid="menu-orders" onClick={() => navigate(tenantPath("/orders"))}><Receipt size={15} className="mr-2" />My orders</DropdownMenuItem>
        {isStaff && <DropdownMenuItem data-testid="menu-admin" onClick={() => navigate(tenantPath("/admin"))}><LayoutDashboard size={15} className="mr-2" />Admin dashboard</DropdownMenuItem>}
        <DropdownMenuItem data-testid="menu-logout" onClick={() => { logout(); navigate(tenantPath("/")); }}><LogOut size={15} className="mr-2" />Sign out</DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}

export function SiteHeader() {
  const { setCartOpen, setChatOpen } = useShell();
  const { cart, canOrder } = useCart();
  const { data: restaurant } = useRestaurantInfo();
  const count = cart?.item_count || 0;
  return (
    <header className="sticky top-0 z-40 border-b bg-background/85 backdrop-blur-xl">
      <div className="mx-auto flex h-16 max-w-7xl items-center gap-4 px-4 sm:px-6">
        <Link to={tenantPath("/")} className="min-w-0 truncate font-display text-lg font-semibold sm:text-xl" data-testid="header-brand">{restaurant?.name || "Restaurant"}</Link>
        <nav className="ml-6 hidden gap-5 text-sm font-medium text-muted-foreground md:flex">
          <NavLink to={tenantPath("/")} end className={({ isActive }) => (isActive ? "text-foreground" : "hover:text-foreground")}>Menu</NavLink>
          <NavLink to={tenantPath("/orders")} data-testid="nav-orders" className={({ isActive }) => (isActive ? "text-foreground" : "hover:text-foreground")}>Orders</NavLink>
        </nav>
        <div className="ml-auto flex items-center gap-1.5">
          <Button variant="outline" className="rounded-full border-primary/40 text-primary hover:bg-primary hover:text-white" data-testid="header-ai-button" onClick={() => setChatOpen(true)}>
            <Sparkles size={16} className="mr-1.5" /><span className="hidden sm:inline">Ask AI waiter</span><span className="sm:hidden">AI</span>
          </Button>
          {canOrder && (
            <Button variant="ghost" className="relative rounded-full" data-testid="header-cart-button" onClick={() => setCartOpen(true)}>
              <ShoppingBag size={19} />
              {count > 0 && <span className="ml-1.5 hidden text-sm tabular sm:inline">{inr(cart.total)}</span>}
              {count > 0 && <span data-testid="header-cart-count" className="absolute -right-0.5 -top-0.5 grid h-5 min-w-5 place-items-center rounded-full bg-primary px-1 text-[11px] font-bold text-white">{count}</span>}
            </Button>
          )}
          <UserMenu />
        </div>
      </div>
    </header>
  );
}

export function MobileCartBar() {
  const { setCartOpen } = useShell();
  const { cart, canOrder } = useCart();
  if (!canOrder || !cart?.item_count) return null;
  return (
    <button type="button" data-testid="mobile-cart-bar" onClick={() => setCartOpen(true)}
      className="fixed inset-x-3 bottom-3 z-30 flex items-center justify-between rounded-2xl bg-primary px-5 py-3.5 text-white shadow-xl md:hidden">
      <span className="text-sm font-semibold">{cart.item_count} {cart.item_count === 1 ? "item" : "items"} · {inr(cart.total)}</span>
      <span className="text-sm font-bold">View cart →</span>
    </button>
  );
}
