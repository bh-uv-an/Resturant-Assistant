import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Pencil, Plus, Trash2 } from "lucide-react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Switch } from "@/components/ui/switch";
import { Textarea } from "@/components/ui/textarea";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogDescription } from "@/components/ui/dialog";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { api, errorMessage, inr } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import { VegMark } from "@/components/common/Badges";
import { PageTitle } from "@/pages/admin/AdminLayout";

const EMPTY = { name: "", category_id: "", price: "", description: "", image_url: "", is_vegetarian: true, is_vegan: false, spice_level: 1,
  ingredients: "", allergens: "", allergen_info_verified: false, preparation: "", serving_size: "", is_featured: false, is_available: true };
const list = (s) => s.split(",").map((x) => x.trim()).filter(Boolean);

function DishForm({ initial, cats, onDone }) {
  const [f, setF] = useState(initial);
  const [busy, setBusy] = useState(false);
  const set = (k) => (e) => setF({ ...f, [k]: e?.target ? e.target.value : e });
  const save = async (e) => {
    e.preventDefault();
    setBusy(true);
    const allergenSet = list(f.allergens).map((a) => a.toLowerCase());
    const body = { ...f, price: Number(f.price), spice_level: Number(f.spice_level), allergens: list(f.allergens), image_url: f.image_url || null,
      ingredients: list(f.ingredients).map((name) => ({ name, is_allergen: allergenSet.some((a) => name.toLowerCase().includes(a)) })) };
    delete body.id;
    try {
      if (initial.id) await api.patch(`/admin/menu/${initial.id}`, body); else await api.post("/admin/menu", body);
      toast.success("Dish saved");
      onDone();
    } catch (err) { toast.error(errorMessage(err)); } finally { setBusy(false); }
  };
  return (
    <form onSubmit={save} className="grid gap-3 sm:grid-cols-2" data-testid="dish-form">
      <div className="sm:col-span-2"><Label>Name</Label><Input required data-testid="dish-form-name" value={f.name} onChange={set("name")} /></div>
      <div><Label>Category</Label>
        <Select value={f.category_id} onValueChange={set("category_id")}><SelectTrigger data-testid="dish-form-category"><SelectValue placeholder="Choose" /></SelectTrigger>
          <SelectContent>{cats.map((c) => <SelectItem key={c.id} value={c.id}>{c.name}</SelectItem>)}</SelectContent></Select></div>
      <div><Label>Price (₹)</Label><Input required type="number" min="1" step="1" data-testid="dish-form-price" value={f.price} onChange={set("price")} /></div>
      <div className="sm:col-span-2"><Label>Description</Label><Textarea required rows={2} data-testid="dish-form-description" value={f.description} onChange={set("description")} /></div>
      <div className="sm:col-span-2"><Label>Image URL</Label><Input data-testid="dish-form-image" value={f.image_url || ""} onChange={set("image_url")} placeholder="/images/… or https://…" /></div>
      <div className="sm:col-span-2"><Label>Ingredients (comma separated)</Label><Input data-testid="dish-form-ingredients" value={f.ingredients} onChange={set("ingredients")} /></div>
      <div><Label>Allergens (comma separated)</Label><Input data-testid="dish-form-allergens" value={f.allergens} onChange={set("allergens")} /></div>
      <div><Label>Spice level (0-3)</Label><Input type="number" min="0" max="3" data-testid="dish-form-spice" value={f.spice_level} onChange={set("spice_level")} /></div>
      <div className="sm:col-span-2"><Label>Preparation</Label><Input data-testid="dish-form-preparation" value={f.preparation} onChange={set("preparation")} /></div>
      <div className="flex flex-wrap gap-5 sm:col-span-2 text-sm">
        {[["is_vegetarian", "Vegetarian"], ["is_vegan", "Vegan"], ["allergen_info_verified", "Allergens verified"], ["is_featured", "Chef's pick"], ["is_available", "Available"]].map(([k, l]) => (
          <label key={k} className="flex items-center gap-2"><Switch data-testid={`dish-form-${k}`} checked={!!f[k]} onCheckedChange={(v) => setF({ ...f, [k]: v })} />{l}</label>
        ))}
      </div>
      <Button type="submit" className="sm:col-span-2 rounded-full" disabled={busy || !f.category_id} data-testid="dish-form-save">{busy ? "Saving…" : "Save dish"}</Button>
    </form>
  );
}

export default function AdminMenu() {
  const qc = useQueryClient();
  const { user } = useAuth();
  const isAdmin = user?.role === "admin";
  const [editing, setEditing] = useState(null);
  const { data: items = [] } = useQuery({ queryKey: ["admin", "menu"], queryFn: async () => (await api.get("/admin/menu")).data });
  const { data: cats = [] } = useQuery({ queryKey: ["admin", "categories"], queryFn: async () => (await api.get("/admin/categories")).data });
  const refresh = () => { qc.invalidateQueries({ queryKey: ["admin"] }); qc.invalidateQueries({ queryKey: ["menu"] }); };
  const toggle = useMutation({
    mutationFn: async ({ id, v }) => (await api.patch(`/admin/menu/${id}/availability`, { is_available: v })).data,
    onSuccess: (d) => { toast.success(`${d.name} ${d.is_available ? "back in stock" : "marked sold out"}`); refresh(); },
    onError: (e) => toast.error(errorMessage(e)),
  });
  const remove = useMutation({
    mutationFn: async (id) => api.delete(`/admin/menu/${id}`),
    onSuccess: () => { toast.success("Dish removed"); refresh(); }, onError: (e) => toast.error(errorMessage(e)),
  });
  const openEdit = async (id) => {
    const d = (await api.get(`/menu/${id}`)).data;
    setEditing({ ...EMPTY, ...d, ingredients: d.ingredients.map((i) => i.name).join(", "), allergens: d.allergens.join(", "), preparation: d.preparation || "" });
  };

  return (
    <div>
      <PageTitle title="Menu" subtitle="Availability changes reach the AI waiter instantly">
        {isAdmin && <Button className="rounded-full" data-testid="add-dish-button" onClick={() => setEditing({ ...EMPTY })}><Plus size={16} className="mr-1" />Add dish</Button>}
      </PageTitle>
      <div className="overflow-x-auto rounded-2xl border bg-white">
        <table className="w-full text-sm" data-testid="admin-menu-table">
          <thead className="border-b bg-muted/40 text-left text-xs uppercase tracking-wider text-muted-foreground"><tr><th className="p-3">Dish</th><th className="p-3">Category</th><th className="p-3">Spice</th><th className="p-3 text-right">Price</th><th className="p-3">Available</th><th className="p-3" /></tr></thead>
          <tbody className="divide-y">{items.map((d) => (
            <tr key={d.id} data-testid={`admin-menu-row-${d.slug}`}>
              <td className="p-3"><div className="flex items-center gap-3"><img src={d.image_url} alt="" className="h-10 w-10 rounded-lg object-cover" /><VegMark veg={d.is_vegetarian} size={12} /><span className="font-medium">{d.name}</span></div></td>
              <td className="p-3 text-muted-foreground">{d.category}</td>
              <td className="p-3 text-xs">{d.spice_label}</td>
              <td className="p-3 text-right font-semibold tabular">{inr(d.price)}</td>
              <td className="p-3"><Switch data-testid={`availability-toggle-${d.slug}`} checked={d.is_available} onCheckedChange={(v) => toggle.mutate({ id: d.id, v })} /></td>
              <td className="p-3 text-right">{isAdmin && (<>
                <Button size="icon" variant="ghost" data-testid={`edit-dish-${d.slug}`} onClick={() => openEdit(d.id)}><Pencil size={15} /></Button>
                <Button size="icon" variant="ghost" data-testid={`delete-dish-${d.slug}`} onClick={() => { if (window.confirm(`Remove ${d.name} from the menu?`)) remove.mutate(d.id); }}><Trash2 size={15} /></Button>
              </>)}</td>
            </tr>
          ))}</tbody>
        </table>
      </div>
      <Dialog open={!!editing} onOpenChange={(o) => !o && setEditing(null)}>
        <DialogContent className="max-h-[90vh] max-w-2xl overflow-y-auto" data-testid="dish-form-dialog">
          <DialogHeader><DialogTitle>{editing?.id ? "Edit dish" : "New dish"}</DialogTitle><DialogDescription>Prices are stored in INR; GST is added at checkout.</DialogDescription></DialogHeader>
          {editing && <DishForm initial={editing} cats={cats} onDone={() => { setEditing(null); refresh(); }} />}
        </DialogContent>
      </Dialog>
    </div>
  );
}
