import "@/App.css";
import { BrowserRouter, Navigate, Outlet, Route, Routes } from "react-router-dom";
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

function Guard({ roles }) {
  const { user } = useAuth();
  if (user === null) return <div className="grid min-h-[50vh] place-items-center text-muted-foreground">Loading…</div>;
  if (!user) return <Navigate to="/login" replace />;
  if (roles && !roles.includes(user.role)) return <Navigate to="/" replace />;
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

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <ShellProvider>
          <Routes>
            <Route element={<CustomerShell />}>
              <Route path="/" element={<HomePage />} />
              <Route path="/login" element={<LoginPage />} />
              <Route path="/register" element={<RegisterPage />} />
              <Route element={<Guard />}>
                <Route path="/orders" element={<OrdersPage />} />
                <Route path="/orders/:orderId" element={<OrderDetailPage />} />
              </Route>
            </Route>
            <Route element={<Guard roles={["admin", "staff"]} />}>
              <Route path="/admin" element={<AdminLayout />}>
                <Route index element={<AdminOverview />} />
                <Route path="orders" element={<AdminOrders />} />
                <Route path="menu" element={<AdminMenu />} />
                <Route path="reports" element={<AdminReports />} />
                <Route element={<Guard roles={["admin"]} />}>
                  <Route path="categories" element={<AdminCategories />} />
                  <Route path="logs" element={<AdminLogs />} />
                </Route>
              </Route>
            </Route>
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
          <CartSheet />
          <CheckoutDialog />
          <DishDialog />
          <ChatPanel />
          <Toaster position="top-center" richColors />
        </ShellProvider>
      </AuthProvider>
    </BrowserRouter>
  );
}
