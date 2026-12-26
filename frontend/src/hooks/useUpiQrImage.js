import { useEffect, useState } from "react";
import { api } from "@/lib/api";

export function useUpiQrImage(enabled = true, refreshKey = null) {
  const [image, setImage] = useState({ url: null, loading: false, error: false });

  useEffect(() => {
    if (!enabled) {
      setImage({ url: null, loading: false, error: false });
      return undefined;
    }

    let active = true;
    let objectUrl;
    setImage({ url: null, loading: true, error: false });
    api.get("/restaurant/upi-qr", { responseType: "blob" })
      .then(({ data }) => {
        objectUrl = URL.createObjectURL(data);
        if (active) setImage({ url: objectUrl, loading: false, error: false });
        else URL.revokeObjectURL(objectUrl);
      })
      .catch(() => {
        if (active) setImage({ url: null, loading: false, error: true });
      });

    return () => {
      active = false;
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [enabled, refreshKey]);

  return image;
}
