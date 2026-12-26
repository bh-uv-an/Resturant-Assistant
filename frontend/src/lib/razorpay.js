import { api } from "@/lib/api";

function loadRazorpay() {
  if (window.Razorpay) return Promise.resolve();
  return new Promise((resolve, reject) => {
    let script = document.querySelector('script[src="https://checkout.razorpay.com/v1/checkout.js"]');
    const shouldAppend = !script;
    if (!script) {
      script = document.createElement("script");
      script.src = "https://checkout.razorpay.com/v1/checkout.js";
      script.async = true;
    }
    script.addEventListener("load", resolve, { once: true });
    script.addEventListener("error", () => reject(new Error("Could not load Razorpay checkout.")), { once: true });
    if (shouldAppend) document.body.appendChild(script);
  });
}

export async function payWithRazorpay(order) {
  await loadRazorpay();
  const { data: checkout } = await api.post(`/orders/${order.order_number}/razorpay`);
  return new Promise((resolve, reject) => {
    const widget = new window.Razorpay({
      key: checkout.key_id,
      amount: checkout.amount,
      currency: checkout.currency,
      name: checkout.restaurant_name,
      description: `Dine-in order ${checkout.order_number}`,
      order_id: checkout.gateway_order_id,
      handler: async (result) => {
        try {
          const { data } = await api.post("/payments/razorpay/verify", {
            order_number: checkout.order_number,
            razorpay_order_id: result.razorpay_order_id,
            razorpay_payment_id: result.razorpay_payment_id,
            razorpay_signature: result.razorpay_signature,
          });
          resolve(data);
        } catch (error) {
          reject(error);
        }
      },
      modal: { ondismiss: () => reject(new Error("Payment was not completed. You can retry or pay at the table.")) },
    });
    widget.on("payment.failed", (event) => {
      reject(new Error(event.error?.description || "Payment failed. Please retry or pay at the table."));
    });
    widget.open();
  });
}

export async function switchToCashAtTable(orderNumber) {
  return (await api.post(`/orders/${orderNumber}/switch-to-cash-at-table`)).data;
}
