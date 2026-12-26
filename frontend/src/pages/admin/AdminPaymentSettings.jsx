import { useRef, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { PageTitle } from "@/pages/admin/AdminLayout";
import { api, errorMessage } from "@/lib/api";
import { useUpiQrImage } from "@/hooks/useUpiQrImage";

const QR_QUERY_KEY = ["tenant-payment-qr"];

function downloadName(contentType) {
  const extension = { "image/jpeg": "jpg", "image/png": "png", "image/webp": "webp" }[contentType] || "png";
  return `hotel-upi-qr.${extension}`;
}

export default function AdminPaymentSettings() {
  const queryClient = useQueryClient();
  const fileInput = useRef(null);
  const [file, setFile] = useState(null);
  const { data: qr, isLoading, error } = useQuery({
    queryKey: QR_QUERY_KEY,
    queryFn: async () => (await api.get("/admin/tenant/upi-qr")).data,
  });
  const { url, loading: imageLoading, error: imageError } = useUpiQrImage(qr?.configured, qr?.updated_at);
  const upload = useMutation({
    mutationFn: async () => {
      const body = new FormData();
      body.append("file", file);
      return (await api.post("/admin/tenant/upi-qr", body)).data;
    },
    onSuccess: async () => {
      toast.success("Hotel UPI QR uploaded");
      setFile(null);
      if (fileInput.current) fileInput.current.value = "";
      await queryClient.invalidateQueries({ queryKey: QR_QUERY_KEY });
      await queryClient.invalidateQueries({ queryKey: ["restaurant"] });
    },
    onError: (e) => toast.error(errorMessage(e)),
  });
  const remove = useMutation({
    mutationFn: async () => (await api.delete("/admin/tenant/upi-qr")).data,
    onSuccess: async () => {
      toast.success("Hotel UPI QR removed");
      await queryClient.invalidateQueries({ queryKey: QR_QUERY_KEY });
      await queryClient.invalidateQueries({ queryKey: ["restaurant"] });
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  return (
    <div>
      <PageTitle title="Payment QR" subtitle="Manage the UPI QR customers use at your hotel and in dine-in checkout." />
      <div className="max-w-2xl space-y-6 rounded-2xl border bg-white p-6">
        <div className="space-y-2">
          <h2 className="font-semibold">Hotel UPI QR</h2>
          <p className="text-sm text-muted-foreground">
            Upload a PNG, JPEG, or WebP image up to 2 MB. This is separate from table-order QR codes.
            UPI transfers are not verified automatically; staff must verify the transfer before confirming payment.
          </p>
          <div className="flex flex-wrap items-center gap-3">
            <input
              ref={fileInput}
              type="file"
              accept="image/png,image/jpeg,image/webp"
              onChange={(event) => setFile(event.target.files?.[0] || null)}
              data-testid="upi-qr-file"
            />
            <Button type="button" disabled={!file || upload.isPending} onClick={() => upload.mutate()}>
              {upload.isPending ? "Uploading…" : "Upload QR"}
            </Button>
          </div>
        </div>
        {isLoading && <p className="text-sm text-muted-foreground">Loading payment QR settings…</p>}
        {error && <p role="alert" className="text-sm text-destructive">{errorMessage(error)}</p>}
        {qr?.configured && (
          <div className="space-y-3 border-t pt-5">
            <p className="text-sm font-medium">Current customer-facing QR</p>
            {imageLoading && <p className="text-sm text-muted-foreground">Loading QR image…</p>}
            {imageError && <p role="alert" className="text-sm text-destructive">Could not load the saved QR image.</p>}
            {url && <img src={url} alt="Hotel UPI payment QR code" className="max-h-80 max-w-full object-contain" />}
            <div className="flex flex-wrap gap-3">
              {url && <a className="inline-flex h-10 items-center rounded-md border px-4 text-sm font-medium" href={url} download={downloadName(qr.content_type)}>
                Download for printing
              </a>}
              <Button type="button" variant="outline" disabled={remove.isPending} onClick={() => remove.mutate()}>
                {remove.isPending ? "Removing…" : "Remove QR"}
              </Button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
