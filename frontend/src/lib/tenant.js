export function currentTenantSlug() {
  const match = window.location.pathname.match(/^\/r\/([a-z0-9-]+)/);
  return match?.[1] || process.env.REACT_APP_DEFAULT_TENANT_SLUG || "default";
}

export function tenantPath(path) {
  const slug = currentTenantSlug();
  return `/r/${slug}${path === "/" ? "" : path}`;
}
