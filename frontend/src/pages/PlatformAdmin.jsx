import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { PLATFORM_TOKEN_KEY, platformApi } from "@/lib/platformApi";

const PLANS = ["starter", "growth", "enterprise"];
const STATUSES = ["trial", "active", "past_due", "cancelled"];

function messageFrom(error) {
  return error.response?.data?.detail || error.message || "Request failed.";
}

function SubscriptionControls({ tenant, onSave }) {
  const [draft, setDraft] = useState({});
  useEffect(() => {
    setDraft({
      plan: tenant.plan,
      subscription_status: tenant.subscription_status,
      subscription_ends_at: tenant.subscription_ends_at
        ? new Date(tenant.subscription_ends_at).toISOString().slice(0, 10)
        : "",
    });
  }, [tenant.plan, tenant.subscription_status, tenant.subscription_ends_at]);

  return (
    <form className="flex min-w-[20rem] flex-wrap gap-2" onSubmit={(event) => {
      event.preventDefault();
      onSave({
        ...draft,
        subscription_ends_at: draft.subscription_ends_at
          ? new Date(`${draft.subscription_ends_at}T23:59:59.000Z`).toISOString()
          : null,
      });
    }}>
      <select aria-label={`${tenant.name} plan`} value={draft.plan || tenant.plan}
        onChange={(event) => setDraft({ ...draft, plan: event.target.value })}
        className="rounded border px-2 py-1">
        {PLANS.map((plan) => <option key={plan} value={plan}>{plan}</option>)}
      </select>
      <select aria-label={`${tenant.name} subscription status`} value={draft.subscription_status || tenant.subscription_status}
        onChange={(event) => setDraft({ ...draft, subscription_status: event.target.value })}
        className="rounded border px-2 py-1">
        {STATUSES.map((status) => <option key={status} value={status}>{status}</option>)}
      </select>
      <input aria-label={`${tenant.name} subscription end date`} type="date"
        value={draft.subscription_ends_at || ""}
        onChange={(event) => setDraft({ ...draft, subscription_ends_at: event.target.value })}
        className="rounded border px-2 py-1" />
      <button className="rounded bg-slate-900 px-3 py-1 text-white" type="submit">Save plan</button>
    </form>
  );
}

function Login({ onLogin, error }) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const submit = async (event) => {
    event.preventDefault();
    setBusy(true);
    try {
      await onLogin(email, password);
    } finally {
      setBusy(false);
    }
  };
  return (
    <main className="grid min-h-screen place-items-center bg-slate-100 p-6">
      <form onSubmit={submit} className="w-full max-w-sm space-y-4 rounded-xl bg-white p-8 shadow">
        <p className="text-sm font-semibold uppercase tracking-wide text-slate-500">Restaurant platform</p>
        <h1 className="text-2xl font-bold">Platform admin sign in</h1>
        <label className="block text-sm">Email
          <input required type="email" autoComplete="username" value={email}
            onChange={(event) => setEmail(event.target.value)} className="mt-1 w-full rounded border p-2" />
        </label>
        <label className="block text-sm">Password
          <input required type="password" autoComplete="current-password" value={password}
            onChange={(event) => setPassword(event.target.value)} className="mt-1 w-full rounded border p-2" />
        </label>
        {error && <p role="alert" className="text-sm text-red-700">{error}</p>}
        <button disabled={busy} className="w-full rounded bg-slate-900 p-2 font-semibold text-white disabled:opacity-50">
          {busy ? "Signing in..." : "Sign in"}
        </button>
      </form>
    </main>
  );
}

export default function PlatformAdmin() {
  const navigate = useNavigate();
  const [token, setToken] = useState(() => sessionStorage.getItem(PLATFORM_TOKEN_KEY));
  const [admin, setAdmin] = useState(null);
  const [tenants, setTenants] = useState([]);
  const [activity, setActivity] = useState([]);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);
  const [createForm, setCreateForm] = useState({
    slug: "", name: "", admin_email: "", admin_name: "", admin_password: "",
  });
  const [resetSlug, setResetSlug] = useState("");
  const [resetForm, setResetForm] = useState({ email: "", name: "", password: "" });
  const [tenantData, setTenantData] = useState(null);

  useEffect(() => {
    const handleLogout = () => {
      setToken(null);
      setAdmin(null);
    };
    window.addEventListener("platform:logout", handleLogout);
    return () => window.removeEventListener("platform:logout", handleLogout);
  }, []);

  useEffect(() => {
    if (!token) return undefined;
    let active = true;
    const load = async () => {
      try {
        const [adminResponse, tenantResponse, activityResponse] = await Promise.all([
          platformApi.get("/platform/auth/me"),
          platformApi.get("/platform/tenants"),
          platformApi.get("/platform/activity"),
        ]);
        if (!active) return;
        setAdmin(adminResponse.data);
        setTenants(tenantResponse.data.items);
        setActivity(activityResponse.data);
      } catch (requestError) {
        if (active) setError(messageFrom(requestError));
      }
    };
    load();
    return () => { active = false; };
  }, [token]);

  const login = async (email, password) => {
    setError("");
    try {
      const { data } = await platformApi.post("/platform/auth/login", { email, password });
      sessionStorage.setItem(PLATFORM_TOKEN_KEY, data.access_token);
      setToken(data.access_token);
      setAdmin(data.admin);
      navigate("/platform", { replace: true });
    } catch (requestError) {
      setError(messageFrom(requestError));
    }
  };

  const refresh = async () => {
    const [tenantResponse, activityResponse] = await Promise.all([
      platformApi.get("/platform/tenants"),
      platformApi.get("/platform/activity"),
    ]);
    setTenants(tenantResponse.data.items);
    setActivity(activityResponse.data);
  };

  const runAction = async (action, successMessage) => {
    setBusy(true);
    setError("");
    setNotice("");
    try {
      await action();
      await refresh();
      setNotice(successMessage);
    } catch (requestError) {
      setError(messageFrom(requestError));
    } finally {
      setBusy(false);
    }
  };

  const createTenant = (event) => {
    event.preventDefault();
    runAction(async () => {
      await platformApi.post("/platform/tenants", createForm);
      setCreateForm({ slug: "", name: "", admin_email: "", admin_name: "", admin_password: "" });
    }, "Hotel created.");
  };

  const saveTenant = (slug, fields) => runAction(
    () => platformApi.patch(`/platform/tenants/${slug}`, fields),
    "Hotel settings saved.",
  );

  const resetHotelAdmin = (event) => {
    event.preventDefault();
    runAction(async () => {
      await platformApi.patch(`/platform/tenants/${resetSlug}/admin-account`, resetForm);
      setResetSlug("");
      setResetForm({ email: "", name: "", password: "" });
    }, "Hotel admin account updated.");
  };

  const inspectTenant = async (slug, resource, skip = 0) => {
    setError("");
    setTenantData({ slug, resource, items: [], loading: true, skip });
    try {
      const { data } = await platformApi.get(`/platform/tenants/${slug}/${resource}`, {
        params: { skip, limit: 50 },
      });
      setTenantData({ slug, resource, ...data, loading: false });
    } catch (requestError) {
      setTenantData(null);
      setError(messageFrom(requestError));
    }
  };

  const logout = () => {
    sessionStorage.removeItem(PLATFORM_TOKEN_KEY);
    setToken(null);
    setAdmin(null);
    setTenants([]);
    navigate("/platform/login", { replace: true });
  };

  if (!token) {
    return <Login onLogin={login} error={error} />;
  }

  if (!admin) {
    return <main className="grid min-h-screen place-items-center text-slate-600">Loading platform dashboard...</main>;
  }

  return (
    <main className="min-h-screen bg-slate-100 p-4 text-slate-900 sm:p-8">
      <div className="mx-auto max-w-7xl space-y-6">
        <header className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <p className="text-sm font-semibold uppercase tracking-wide text-slate-500">Restaurant platform</p>
            <h1 className="text-3xl font-bold">Hotel management</h1>
            <p className="text-sm text-slate-600">Signed in as {admin.email}</p>
          </div>
          <button onClick={logout} className="rounded border bg-white px-4 py-2">Sign out</button>
        </header>

        {error && <p role="alert" className="rounded border border-red-300 bg-red-50 p-3 text-red-800">{error}</p>}
        {notice && <p role="status" className="rounded border border-green-300 bg-green-50 p-3 text-green-800">{notice}</p>}

        <section className="rounded-xl bg-white p-5 shadow-sm">
          <h2 className="mb-4 text-xl font-semibold">Provision a hotel</h2>
          <form onSubmit={createTenant} className="grid gap-3 md:grid-cols-3">
            <input required placeholder="URL slug (e.g. harbor-cafe)" value={createForm.slug}
              onChange={(event) => setCreateForm({ ...createForm, slug: event.target.value })}
              className="rounded border p-2" />
            <input required placeholder="Hotel name" value={createForm.name}
              onChange={(event) => setCreateForm({ ...createForm, name: event.target.value })}
              className="rounded border p-2" />
            <input required type="email" placeholder="Initial admin email" value={createForm.admin_email}
              onChange={(event) => setCreateForm({ ...createForm, admin_email: event.target.value })}
              className="rounded border p-2" />
            <input required placeholder="Initial admin name" value={createForm.admin_name}
              onChange={(event) => setCreateForm({ ...createForm, admin_name: event.target.value })}
              className="rounded border p-2" />
            <input required type="password" minLength={12} placeholder="Temporary admin password (12+ characters)"
              value={createForm.admin_password}
              onChange={(event) => setCreateForm({ ...createForm, admin_password: event.target.value })}
              className="rounded border p-2" />
            <button disabled={busy} className="rounded bg-slate-900 p-2 font-semibold text-white disabled:opacity-50">
              Create hotel
            </button>
          </form>
        </section>

        <section className="overflow-x-auto rounded-xl bg-white p-5 shadow-sm">
          <h2 className="mb-4 text-xl font-semibold">Hotels ({tenants.length})</h2>
          <table className="w-full min-w-[1050px] border-collapse text-left text-sm">
            <thead><tr className="border-b text-slate-500">
              <th className="p-2">Hotel</th><th className="p-2">Status</th><th className="p-2">Usage</th>
              <th className="p-2">Subscription</th><th className="p-2">Primary admin</th><th className="p-2">Actions</th>
            </tr></thead>
            <tbody>{tenants.map((tenant) => (
              <tr key={tenant.slug} className="border-b align-top">
                <td className="p-2"><strong>{tenant.name}</strong><br /><span className="text-slate-500">/r/{tenant.slug}</span></td>
                <td className="p-2">
                  <span>{tenant.is_active ? "Active" : "Suspended"}</span><br />
                  <button disabled={busy} onClick={() => saveTenant(tenant.slug, { is_active: !tenant.is_active })}
                    className="mt-2 text-blue-700 underline">{tenant.is_active ? "Suspend" : "Reactivate"}</button>
                </td>
                <td className="p-2 whitespace-nowrap">
                  Customers: {tenant.usage.customers}<br />Orders: {tenant.usage.orders}<br />
                  Tables: {tenant.usage.tables} · Menu: {tenant.usage.menu_items}
                </td>
                <td className="p-2"><SubscriptionControls tenant={tenant}
                  onSave={(fields) => saveTenant(tenant.slug, fields)} /></td>
                <td className="p-2">{tenant.primary_admin_email || "Not recorded"}</td>
                <td className="p-2">
                  <div className="flex flex-col items-start gap-2">
                    <button onClick={() => {
                      setResetSlug(tenant.slug);
                      setResetForm({ email: tenant.primary_admin_email || "", name: "", password: "" });
                    }} className="text-blue-700 underline">Reset hotel admin</button>
                    <button onClick={() => inspectTenant(tenant.slug, "orders")} className="text-blue-700 underline">View orders</button>
                    <button onClick={() => inspectTenant(tenant.slug, "customers")} className="text-blue-700 underline">View customers</button>
                  </div>
                </td>
              </tr>
            ))}</tbody>
          </table>
        </section>

        {resetSlug && (
          <section className="rounded-xl bg-white p-5 shadow-sm">
            <h2 className="mb-4 text-xl font-semibold">Reset {resetSlug} hotel admin</h2>
            <form onSubmit={resetHotelAdmin} className="grid gap-3 md:grid-cols-4">
              <input required type="email" placeholder="Admin email" value={resetForm.email}
                onChange={(event) => setResetForm({ ...resetForm, email: event.target.value })}
                className="rounded border p-2" />
              <input required placeholder="Admin name" value={resetForm.name}
                onChange={(event) => setResetForm({ ...resetForm, name: event.target.value })}
                className="rounded border p-2" />
              <input required type="password" minLength={12} placeholder="New password (12+ characters)"
                value={resetForm.password}
                onChange={(event) => setResetForm({ ...resetForm, password: event.target.value })}
                className="rounded border p-2" />
              <div className="flex gap-2">
                <button disabled={busy} className="rounded bg-slate-900 px-4 py-2 text-white">Save admin</button>
                <button type="button" onClick={() => setResetSlug("")} className="rounded border px-4 py-2">Cancel</button>
              </div>
            </form>
          </section>
        )}

        {tenantData && (
          <section className="overflow-x-auto rounded-xl bg-white p-5 shadow-sm">
            <div className="mb-4 flex items-center justify-between">
              <h2 className="text-xl font-semibold">{tenantData.slug} · {tenantData.resource}</h2>
              <button onClick={() => setTenantData(null)} className="rounded border px-3 py-1">Close</button>
            </div>
            {tenantData.loading ? <p>Loading...</p> : tenantData.resource === "orders" ? (
              <table className="w-full min-w-[850px] text-left text-sm">
                <thead><tr className="border-b text-slate-500"><th className="p-2">Order</th><th className="p-2">Customer</th>
                  <th className="p-2">Contact / address</th><th className="p-2">Total</th><th className="p-2">Status</th></tr></thead>
                <tbody>{tenantData.items.map((order) => <tr key={order.id} className="border-b">
                  <td className="p-2">{order.order_number}<br />{order.created_at}</td>
                  <td className="p-2">{order.customer_name || "Guest"}</td>
                  <td className="p-2">{order.phone}<br />{order.delivery_address || "Dine-in"}</td>
                  <td className="p-2">{order.currency} {order.total}</td>
                  <td className="p-2">{order.status}</td>
                </tr>)}</tbody>
              </table>
            ) : (
              <table className="w-full min-w-[700px] text-left text-sm">
                <thead><tr className="border-b text-slate-500"><th className="p-2">Customer</th><th className="p-2">Email</th>
                  <th className="p-2">Phone</th><th className="p-2">Address</th></tr></thead>
                <tbody>{tenantData.items.map((customer) => <tr key={customer.id} className="border-b">
                  <td className="p-2">{customer.name}</td><td className="p-2">{customer.email}</td>
                  <td className="p-2">{customer.phone}</td><td className="p-2">{customer.default_address}</td>
                </tr>)}</tbody>
              </table>
            )}
            <div className="mt-3 flex flex-wrap items-center justify-between gap-3 text-xs text-slate-500">
              <p>Showing {tenantData.total ? tenantData.skip + 1 : 0}–{tenantData.skip + (tenantData.items?.length || 0)} of {tenantData.total || 0}. Access is recorded in platform activity.</p>
              <div className="flex gap-2">
                <button disabled={tenantData.loading || tenantData.skip === 0}
                  onClick={() => inspectTenant(tenantData.slug, tenantData.resource, Math.max(0, tenantData.skip - tenantData.limit))}
                  className="rounded border px-3 py-1 disabled:opacity-40">Previous</button>
                <button disabled={tenantData.loading || tenantData.skip + tenantData.items.length >= tenantData.total}
                  onClick={() => inspectTenant(tenantData.slug, tenantData.resource, tenantData.skip + tenantData.limit)}
                  className="rounded border px-3 py-1 disabled:opacity-40">Next</button>
              </div>
            </div>
          </section>
        )}

        <section className="rounded-xl bg-white p-5 shadow-sm">
          <h2 className="mb-4 text-xl font-semibold">Recent platform activity</h2>
          <div className="space-y-2">
            {activity.map((event) => (
              <div key={event.id} className="border-b py-2 text-sm">
                <strong>{event.action}</strong> · {event.admin_email} · {event.tenant_slug || "platform"} · {new Date(event.created_at).toLocaleString()}
              </div>
            ))}
            {!activity.length && <p className="text-sm text-slate-500">No platform activity recorded yet.</p>}
          </div>
        </section>
      </div>
    </main>
  );
}
