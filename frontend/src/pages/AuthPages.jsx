import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { errorMessage } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import { tenantPath } from "@/lib/tenant";

function AuthShell({ title, subtitle, children }) {
  return (
    <div className="grid min-h-[calc(100vh-4rem)] md:grid-cols-2">
      <div className="hidden md:block"><img src="/images/chicken-biryani.jpg" alt="" className="h-full w-full object-cover" /></div>
      <div className="flex items-center justify-center p-6">
        <div className="w-full max-w-sm fade-up">
          <h1 className="font-display text-4xl font-semibold">{title}</h1>
          <p className="mb-8 mt-2 text-muted-foreground">{subtitle}</p>
          {children}
        </div>
      </div>
    </div>
  );
}

function useAuthForm(initial, action) {
  const [form, setForm] = useState(initial);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const navigate = useNavigate();
  const submit = async (e) => {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      const user = await action(form);
      toast.success(`Welcome, ${user.name}`);
      navigate(tenantPath(["admin", "staff"].includes(user.role) ? "/admin" : "/"));
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };
  const bind = (k) => ({ value: form[k], onChange: (e) => setForm({ ...form, [k]: e.target.value }) });
  return { submit, bind, busy, error };
}

export function LoginPage() {
  const { login } = useAuth();
  const { submit, bind, busy, error } = useAuthForm({ email: "", password: "" }, (f) => login(f.email, f.password));
  return (
    <AuthShell title="Welcome back" subtitle="Sign in to order and chat with the AI waiter.">
      <form onSubmit={submit} className="space-y-4" data-testid="login-form">
        <div><Label htmlFor="email">Email</Label><Input id="email" type="email" required data-testid="login-email" {...bind("email")} /></div>
        <div><Label htmlFor="password">Password</Label><Input id="password" type="password" required data-testid="login-password" {...bind("password")} /></div>
        {error && <p className="text-sm text-destructive" data-testid="login-error">{error}</p>}
        <Button type="submit" className="h-11 w-full rounded-full" disabled={busy} data-testid="login-submit">{busy ? "Signing in…" : "Sign in"}</Button>
        <p className="text-center text-sm text-muted-foreground">New here? <Link to={tenantPath("/register")} className="font-medium text-primary" data-testid="go-register">Create an account</Link></p>
      </form>
    </AuthShell>
  );
}

export function RegisterPage() {
  const { register } = useAuth();
  const { submit, bind, busy, error } = useAuthForm({ name: "", email: "", password: "", phone: "" },
    (f) => register({ ...f, phone: f.phone || null }));
  return (
    <AuthShell title="Create account" subtitle="Takes 20 seconds. Your first order gets WELCOME10.">
      <form onSubmit={submit} className="space-y-4" data-testid="register-form">
        <div><Label htmlFor="name">Name</Label><Input id="name" required data-testid="register-name" {...bind("name")} /></div>
        <div><Label htmlFor="remail">Email</Label><Input id="remail" type="email" required data-testid="register-email" {...bind("email")} /></div>
        <div><Label htmlFor="rphone">Phone (optional)</Label><Input id="rphone" data-testid="register-phone" {...bind("phone")} /></div>
        <div><Label htmlFor="rpass">Password</Label><Input id="rpass" type="password" minLength={8} required data-testid="register-password" {...bind("password")} /></div>
        {error && <p className="text-sm text-destructive" data-testid="register-error">{error}</p>}
        <Button type="submit" className="h-11 w-full rounded-full" disabled={busy} data-testid="register-submit">{busy ? "Creating…" : "Create account"}</Button>
        <p className="text-center text-sm text-muted-foreground">Have an account? <Link to={tenantPath("/login")} className="font-medium text-primary">Sign in</Link></p>
      </form>
    </AuthShell>
  );
}
