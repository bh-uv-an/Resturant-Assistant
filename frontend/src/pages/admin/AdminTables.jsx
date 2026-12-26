import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { QrCode, RotateCw, Printer } from "lucide-react";
import { QRCodeSVG } from "qrcode.react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { api, errorMessage } from "@/lib/api";
import { tenantPath } from "@/lib/tenant";
import { PageTitle } from "@/pages/admin/AdminLayout";

export default function AdminTables() {
  const [tableNumber, setTableNumber] = useState("");
  const qc = useQueryClient();
  const { data = [], isLoading } = useQuery({
    queryKey: ["admin", "tables"],
    queryFn: async () => (await api.get("/admin/tables")).data,
  });
  const create = useMutation({
    mutationFn: async () => (await api.post("/admin/tables", { table_number: tableNumber })).data,
    onSuccess: () => {
      setTableNumber("");
      qc.invalidateQueries({ queryKey: ["admin", "tables"] });
      toast.success("Table created. Print its QR code and place it on the table.");
    },
    onError: (error) => toast.error(errorMessage(error)),
  });
  const update = useMutation({
    mutationFn: async ({ id, is_active }) => (await api.patch(`/admin/tables/${id}`, { is_active })).data,
    onSuccess: () => qc.invalidateQueries({ queryKey: ["admin", "tables"] }),
    onError: (error) => toast.error(errorMessage(error)),
  });
  const rotate = useMutation({
    mutationFn: async (id) => (await api.post(`/admin/tables/${id}/rotate-qr`)).data,
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["admin", "tables"] });
      toast.success("QR code rotated. Replace the old printed code.");
    },
    onError: (error) => toast.error(errorMessage(error)),
  });

  return (
    <div className="space-y-5">
      <PageTitle title="Tables & QR codes" subtitle="Create a unique AI waiter QR code for each dining table">
        <Button variant="outline" className="print:hidden" onClick={() => window.print()}><Printer size={16} /> Print</Button>
      </PageTitle>
      <form className="flex max-w-sm gap-2 print:hidden" onSubmit={(event) => {
        event.preventDefault();
        if (tableNumber.trim()) create.mutate();
      }}>
        <Input aria-label="Table number" value={tableNumber} onChange={(event) => setTableNumber(event.target.value)}
          placeholder="e.g. 1 or A1" maxLength={30} data-testid="table-number-input" />
        <Button type="submit" disabled={!tableNumber.trim() || create.isPending} data-testid="table-create">
          <QrCode size={16} /> Add table
        </Button>
      </form>
      {isLoading ? <p className="text-sm text-muted-foreground">Loading tables…</p> : data.length === 0 ? (
        <div className="rounded-2xl border bg-white p-8 text-center text-sm text-muted-foreground">No tables yet. Add a table to generate its QR code.</div>
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {data.map((table) => {
            const url = `${window.location.origin}${table.qr_url}`;
            return (
              <article key={table.id} className="break-inside-avoid rounded-2xl border bg-white p-5 text-center" data-testid={`table-card-${table.table_number}`}>
                <h2 className="font-display text-2xl font-semibold">Table {table.table_number}</h2>
                <p className={`mb-3 text-xs ${table.is_active ? "text-emerald-700" : "text-muted-foreground"}`}>
                  {table.is_active ? "QR active" : "Inactive"}
                </p>
                <div className={`mx-auto mb-3 inline-block rounded-xl border p-3 ${table.is_active ? "" : "opacity-30"}`}>
                  <QRCodeSVG value={url} size={176} level="M" includeMargin />
                </div>
                <p className="mb-3 break-all text-[10px] text-muted-foreground">{url}</p>
                <div className="flex justify-center gap-2 print:hidden">
                  <Button size="sm" variant="outline" onClick={() => update.mutate({ id: table.id, is_active: !table.is_active })}>
                    {table.is_active ? "Deactivate" : "Activate"}
                  </Button>
                  <Button size="sm" variant="outline" disabled={rotate.isPending} onClick={() => {
                    if (window.confirm(`Rotate Table ${table.table_number}'s QR? Its current printed code will stop working.`)) {
                      rotate.mutate(table.id);
                    }
                  }}>
                    <RotateCw size={14} /> Rotate
                  </Button>
                </div>
              </article>
            );
          })}
        </div>
      )}
    </div>
  );
}
