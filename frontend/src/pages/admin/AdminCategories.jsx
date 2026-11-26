import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Trash2 } from "lucide-react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Switch } from "@/components/ui/switch";
import { api, errorMessage } from "@/lib/api";
import { PageTitle } from "@/pages/admin/AdminLayout";

export default function AdminCategories() {
  const qc = useQueryClient();
  const [name, setName] = useState("");
  const { data: cats = [] } = useQuery({ queryKey: ["admin", "categories"], queryFn: async () => (await api.get("/admin/categories")).data });
  const done = (msg) => () => { toast.success(msg); qc.invalidateQueries({ queryKey: ["admin"] }); qc.invalidateQueries({ queryKey: ["categories"] }); };
  const onError = (e) => toast.error(errorMessage(e));
  const create = useMutation({ mutationFn: () => api.post("/admin/categories", { name, sort_order: cats.length + 1 }), onSuccess: () => { setName(""); done("Category added")(); }, onError });
  const update = useMutation({ mutationFn: ({ id, body }) => api.patch(`/admin/categories/${id}`, body), onSuccess: done("Category updated"), onError });
  const remove = useMutation({ mutationFn: (id) => api.delete(`/admin/categories/${id}`), onSuccess: done("Category removed"), onError });

  return (
    <div className="max-w-3xl">
      <PageTitle title="Categories" subtitle="Order controls how the menu is grouped" />
      <form className="mb-5 flex gap-2" onSubmit={(e) => { e.preventDefault(); if (name.trim()) create.mutate(); }}>
        <Input data-testid="category-name-input" value={name} onChange={(e) => setName(e.target.value)} placeholder="New category name" className="bg-white" />
        <Button type="submit" data-testid="category-add-button" disabled={create.isPending}>Add</Button>
      </form>
      <ul className="divide-y rounded-2xl border bg-white" data-testid="category-list">
        {cats.map((c) => (
          <li key={c.id} className="flex items-center gap-3 p-3" data-testid={`category-row-${c.slug}`}>
            <Input type="number" className="w-16" defaultValue={c.sort_order} data-testid={`category-order-${c.slug}`}
              onBlur={(e) => Number(e.target.value) !== c.sort_order && update.mutate({ id: c.id, body: { sort_order: Number(e.target.value) } })} />
            <Input defaultValue={c.name} data-testid={`category-rename-${c.slug}`} onBlur={(e) => e.target.value.trim() && e.target.value !== c.name && update.mutate({ id: c.id, body: { name: e.target.value.trim() } })} />
            <label className="flex items-center gap-2 text-xs"><Switch checked={c.is_active} data-testid={`category-active-${c.slug}`} onCheckedChange={(v) => update.mutate({ id: c.id, body: { is_active: v } })} />Visible</label>
            <Button size="icon" variant="ghost" data-testid={`category-delete-${c.slug}`} onClick={() => remove.mutate(c.id)}><Trash2 size={15} /></Button>
          </li>
        ))}
      </ul>
    </div>
  );
}
