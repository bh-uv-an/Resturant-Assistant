import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { currentTenantSlug } from "@/lib/tenant";

export function useRestaurantInfo() {
  return useQuery({
    queryKey: ["restaurant", currentTenantSlug()],
    queryFn: async () => (await api.get("/restaurant")).data,
  });
}
