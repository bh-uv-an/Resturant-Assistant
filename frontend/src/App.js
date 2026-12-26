import "@/App.css";
import { BrowserRouter, Navigate, Outlet, Route, Routes, useLocation, useParams } from "react-router-dom";
import { useEffect, useRef } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Toaster } from "@/components/ui/sonner";
import { AuthProvider, useAuth } from "@/context/AuthContext";
import { ShellProvider } from "@/context/ShellContext";
import { MobileCartBar, SiteHeader } from "@/components/layout/SiteHeader";
import { CartSheet } from "@/components/cart/CartSheet";
import { CheckoutDialog } from "@/components/cart/CheckoutDialog";
import { DishDialog } from "@/components/menu/DishDialog";
import { ChatPanel } from "@/components/chat/ChatPanel";
import HomePage from "@/pages/Homepage";
import { LoginPage, RegisterPage } from "@/pages/AuthPages";
import { OrderDetailPage, OrdersPage } from "@/pages/OrderPages";
import AdminLayout from "@/pages/admin/AdminLayout";
import AdminOverview from "@/pages/admin/AdminOverview";
import AdminOrders from "@/pages/admin/AdminOrders";
import AdminMenu from "@/pages/admin/AdminMenu";
import AdminCategories from "@/pages/admin/AdminCategories";
import AdminReports from "@/pages/admin/AdminReports";
import AdminLogs from "@/pages/admin/AdminLogs";
import AdminTables from "@/pages/admin/AdminTables";
import AdminPaymentSettings from "@/pages/admin/AdminPaymentSettings";
import DineInPage from "@/pages/DineInPage";
import PlatformAdmin from "@/pages/PlatformAdmin";
import { tenantPath } from "@/lib/tenant";
import { api } from "@/lib/api";

function Guard({ roles }) {
  const { user } = useAuth();
  if (user === null) return <div className="grid min-h-[50vh] place-items-center text-muted-foreground">Loading…</div>;
  if (!user) return <Navigate to={tenantPath("/login")} replace />;
  if (roles && !roles.includes(user.role)) return <Navigate to={tenantPath("/")} replace />;
  return <Outlet />;
}

function CustomerShell() {
  return (
    <>
      <SiteHeader />
      <Outlet />
      <MobileCartBar />
    </>
  );
}

function TenantRoutes() {
  const { restaurantSlug } = useParams();
  const queryClient = useQueryClient();
  const previousSlug = useRef(restaurantSlug);
  const { isLoading, isError } = useQuery({
    queryKey: ["tenant-info", restaurantSlug],
    queryFn: async () => (await api.get(`/tenants/${restaurantSlug}`)).data,
  });
  useEffect(() => {
    if (previousSlug.current !== restaurantSlug) {
      queryClient.resetQueries();
      previousSlug.current = restaurantSlug;
      window.dispatchEvent(new Event("auth:session-changed"));
    }
  }, [queryClient, restaurantSlug]);
  if (isLoading) return <div className="grid min-h-screen place-items-center text-muted-foreground">Loading restaurant…</div>;
  if (isError) return <div className="grid min-h-screen place-items-center text-muted-foreground">Restaurant not found.</div>;
  return (
    <>
      <Routes>
        <Route path="dine-in/:qrToken" element={<DineInPage />} />
        <Route element={<CustomerShell />}>
          <Route index element={<HomePage />} />
          <Route path="login" element={<LoginPage />} />
          <Route path="register" element={<RegisterPage />} />
          <Route element={<Guard />}>
            <Route path="orders" element={<OrdersPage />} />
            <Route path="orders/:orderId" element={<OrderDetailPage />} />
          </Route>
        </Route>
        <Route element={<Guard roles={["admin", "staff"]} />}>
          <Route path="admin" element={<AdminLayout />}>
            <Route index element={<AdminOverview />} />
            <Route path="orders" element={<AdminOrders />} />
            <Route path="menu" element={<AdminMenu />} />
            <Route path="reports" element={<AdminReports />} />
            <Route element={<Guard roles={["admin"]} />}>
              <Route path="categories" element={<AdminCategories />} />
              <Route path="logs" element={<AdminLogs />} />
              <Route path="tables" element={<AdminTables />} />
              <Route path="payments" element={<AdminPaymentSettings />} />
            </Route>
          </Route>
        </Route>
        <Route path="*" element={<Navigate to={`/r/${restaurantSlug}`} replace />} />
      </Routes>
      <CartSheet />
      <CheckoutDialog />
      <DishDialog />
      <ChatPanel />
      <Toaster position="top-center" richColors />
    </>
  );
}

function LegacyDineInRedirect() {
  const { qrToken } = useParams();
  const slug = process.env.REACT_APP_DEFAULT_TENANT_SLUG || "default";
  return <Navigate to={`/r/${slug}/dine-in/${qrToken}`} replace />;
}

function LegacyTenantRedirect() {
  const location = useLocation();
  const slug = process.env.REACT_APP_DEFAULT_TENANT_SLUG || "default";
  return <Navigate to={`/r/${slug}${location.pathname}${location.search}${location.hash}`} replace />;
}

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <ShellProvider>
          <Routes>
            <Route path="/platform/*" element={<PlatformAdmin />} />
            <Route path="/dine-in/:qrToken" element={<LegacyDineInRedirect />} />
            <Route path="/login" element={<LegacyTenantRedirect />} />
            <Route path="/register" element={<LegacyTenantRedirect />} />
            <Route path="/orders/*" element={<LegacyTenantRedirect />} />
            <Route path="/admin/*" element={<LegacyTenantRedirect />} />
            <Route path="/r/:restaurantSlug/*" element={<TenantRoutes />} />
            <Route path="/" element={<Navigate to={tenantPath("/")} replace />} />
            <Route path="*" element={<Navigate to={tenantPath("/")} replace />} />
          </Routes>
        </ShellProvider>
      </AuthProvider>
    </BrowserRouter>
  );
}
