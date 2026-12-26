import axios from "axios";
import { currentTenantSlug } from "@/lib/tenant";

export const API_BASE = `${process.env.REACT_APP_BACKEND_URL}/api/v1`;
const defaultTenantSlug = process.env.REACT_APP_DEFAULT_TENANT_SLUG || "default";

export const tokenStore = {
  get: (slug = currentTenantSlug()) => sessionStorage.getItem(`rasoi_guest_token:${slug}`)
    || localStorage.getItem(`rasoi_token:${slug}`)
    || (slug === defaultTenantSlug
      ? sessionStorage.getItem("rasoi_guest_token") || localStorage.getItem("rasoi_token") : null),
  set: (t, slug = currentTenantSlug()) => {
    sessionStorage.removeItem(`rasoi_guest_token:${slug}`);
    localStorage.setItem(`rasoi_token:${slug}`, t);
    if (slug === defaultTenantSlug) {
      sessionStorage.removeItem("rasoi_guest_token");
      localStorage.removeItem("rasoi_token");
    }
  },
  setGuest: (t, slug = currentTenantSlug()) => {
    sessionStorage.setItem(`rasoi_guest_token:${slug}`, t);
    if (slug === defaultTenantSlug) sessionStorage.removeItem("rasoi_guest_token");
  },
  clearGuest: (slug = currentTenantSlug()) => {
    sessionStorage.removeItem(`rasoi_guest_token:${slug}`);
    if (slug === defaultTenantSlug) sessionStorage.removeItem("rasoi_guest_token");
  },
  clearActive: (slug = currentTenantSlug()) => {
    if (sessionStorage.getItem(`rasoi_guest_token:${slug}`)) sessionStorage.removeItem(`rasoi_guest_token:${slug}`);
    else localStorage.removeItem(`rasoi_token:${slug}`);
    if (slug === defaultTenantSlug) {
      sessionStorage.removeItem("rasoi_guest_token");
      localStorage.removeItem("rasoi_token");
    }
  },
  clear: (slug = currentTenantSlug()) => {
    sessionStorage.removeItem(`rasoi_guest_token:${slug}`);
    localStorage.removeItem(`rasoi_token:${slug}`);
    if (slug === defaultTenantSlug) {
      sessionStorage.removeItem("rasoi_guest_token");
      localStorage.removeItem("rasoi_token");
    }
  },
};

export const api = axios.create({ baseURL: API_BASE, timeout: 20000 });

api.interceptors.request.use((cfg) => {
  const slug = currentTenantSlug();
  cfg.tenantSlug = slug;
  cfg.headers["X-Restaurant-Slug"] = slug;
  const t = tokenStore.get(slug);
  if (t) cfg.headers.Authorization = `Bearer ${t}`;
  return cfg;
});

api.interceptors.response.use(
  (r) => r,
  (err) => {
    if (err.response?.status === 401 && tokenStore.get(err.config?.tenantSlug)) {
      tokenStore.clearActive(err.config?.tenantSlug);
      if (err.config?.tenantSlug === currentTenantSlug()) {
        window.dispatchEvent(new Event("auth:logout"));
      }
    }
    return Promise.reject(err);
  },
);

export function errorMessage(e) {
  const detail = e?.response?.data?.detail;
  if (detail == null) return e?.message || "Something went wrong. Please try again.";
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) return detail.map((d) => d?.msg || JSON.stringify(d)).join(" ");
  return detail.msg || String(detail);
}

export const inr = (n) => {
  const v = Number(n || 0);
  const frac = Number.isInteger(v) ? 0 : 2;
  return `₹${v.toLocaleString("en-IN", { minimumFractionDigits: frac, maximumFractionDigits: 2 })}`;
};

export const newKey = () =>
  window.crypto?.randomUUID ? window.crypto.randomUUID() : `${Date.now()}-${Math.random().toString(16).slice(2)}`;

export const fmtDate = (d) =>
  new Date(d).toLocaleString("en-IN", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
