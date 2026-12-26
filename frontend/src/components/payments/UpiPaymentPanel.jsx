import { inr } from "@/lib/api";
import { useUpiQrImage } from "@/hooks/useUpiQrImage";

export function UpiPaymentPanel({ orderNumber, total }) {
  const { url, loading, error } = useUpiQrImage();
  return (
    <section className="space-y-3 rounded-xl border bg-white p-4 text-center" data-testid="upi-payment-panel">
      <h2 className="font-semibold">Pay using the hotel’s UPI QR</h2>
      <p className="text-sm text-muted-foreground">
        Scan with your UPI app and pay {inr(total)}. Include order {orderNumber} in the payment note.
        Ask hotel staff to verify the transfer; payment will remain pending until staff confirms it.
      </p>
      {loading && <p className="text-sm text-muted-foreground">Loading hotel QR…</p>}
      {error && <p role="alert" className="text-sm text-destructive">Could not load the hotel’s UPI QR. Please ask hotel staff for the payment QR.</p>}
      {url && <img src={url} alt="Hotel UPI payment QR code" className="mx-auto max-h-72 max-w-full object-contain" />}
    </section>
  );
}
