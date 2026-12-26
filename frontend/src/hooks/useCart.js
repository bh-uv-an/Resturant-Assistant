import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { api, errorMessage } from "@/lib/api";
import { currentTenantSlug, tenantPath } from "@/lib/tenant";
import { useAuth } from "@/context/AuthContext";

export function useCart() {
  const { user } = useAuth();
  const qc = useQueryClient();
  const navigate = useNavigate();
  const canOrder = !!user && user.role !== "staff";
  const cartKey = ["cart", currentTenantSlug(), user?.id];

  const query = useQuery({
    queryKey: cartKey,
    queryFn: async () => (await api.get("/cart")).data,
    enabled: canOrder,
    staleTime: 5_000,
  });

  const onSuccess = (data) => qc.setQueryData(cartKey, data);
  const onError = (e) => toast.error(errorMessage(e));

  const add = useMutation({
    mutationFn: async ({ id, quantity = 1, notes = "" }) =>
      (await api.post("/cart/items", { menu_item_id: id, quantity, notes })).data,
    onSuccess, onError,
  });
  const setQty = useMutation({
    mutationFn: async ({ id, quantity }) => (await api.patch(`/cart/items/${id}`, { quantity })).data,
    onSuccess, onError,
  });
  const coupon = useMutation({
    mutationFn: async (code) => (await api.post("/cart/coupon", { code: code || null })).data,
    onSuccess, onError,
  });

  const addItem = (id, quantity = 1, name) => {
    if (!user) {
      toast("Sign in to start your order");
      navigate(tenantPath("/login"));
      return;
    }
    add.mutate({ id, quantity }, { onSuccess: (d) => { onSuccess(d); if (name) toast.success(`${name} added`); } });
  };

  const qtyOf = (id) => query.data?.items?.find((l) => l.menu_item_id === id)?.quantity || 0;

  return { cart: query.data, isLoading: query.isLoading, addItem, setQty, coupon, qtyOf, canOrder, busy: add.isPending };
}
