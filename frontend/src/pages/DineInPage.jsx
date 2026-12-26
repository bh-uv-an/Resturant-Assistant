import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { MessageCircle, ShoppingBag, Sparkles } from "lucide-react";
import { Button } from "@/components/ui/button";
import { api, tokenStore } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import { useShell } from "@/context/ShellContext";

function guestStorageKey(qrToken) {
  return `rasoi_dine_in_${qrToken}`;
}

export default function DineInPage() {
  const { qrToken } = useParams();
  const { user } = useAuth();
  const { setChatOpen, setCartOpen } = useShell();
  const [table, setTable] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    const startSession = async () => {
      const key = guestStorageKey(qrToken);
      const saved = sessionStorage.getItem(key);
      if (saved) {
        try {
          const cached = JSON.parse(saved);
          tokenStore.setGuest(cached.accessToken);
          const { data: restoredUser } = await api.get("/auth/me");
          if (restoredUser.is_guest && restoredUser.dine_in_table_id === cached.table.id) {
            if (active) {
              setTable(cached.table);
              window.dispatchEvent(new Event("auth:session-changed"));
            }
            return;
          }
        } catch {
          sessionStorage.removeItem(key);
          tokenStore.clearGuest();
        }
      }

      const { data } = await api.post("/dine-in/session", { qr_token: qrToken });
      if (!active) return;
      tokenStore.setGuest(data.access_token);
      sessionStorage.setItem(key, JSON.stringify({ accessToken: data.access_token, table: data.table }));
      setTable(data.table);
      window.dispatchEvent(new Event("auth:session-changed"));
    };
    startSession().catch((e) => {
      if (active) setError(e.response?.data?.detail || "This table QR code is invalid or inactive. Ask staff for help.");
    });
    return () => { active = false; };
  }, [qrToken]);

  useEffect(() => {
    if (user?.is_guest && user.dine_in_table_id === table?.id) setChatOpen(true);
  }, [user, table, setChatOpen]);

  return (
    <main className="grain flex min-h-screen flex-col items-center justify-center bg-background px-5 py-10 text-center">
      <div className="w-full max-w-md space-y-6">
        <div className="mx-auto grid h-16 w-16 place-items-center rounded-full bg-primary text-white">
          <Sparkles size={28} />
        </div>
        <div className="space-y-2">
          <p className="text-xs font-semibold uppercase tracking-[0.2em] text-primary">Your AI waiter</p>
          <h1 className="font-display text-4xl font-semibold">Welcome to the table</h1>
          {table && <p className="text-sm text-muted-foreground">Dine-in · Table {table.table_number}</p>}
        </div>
        {error ? (
          <p role="alert" className="rounded-xl border border-destructive/30 bg-white p-4 text-sm text-destructive">{error}</p>
        ) : (
          <>
            <p className="text-sm text-muted-foreground">Ask for recommendations, check ingredients, or tell your AI waiter what you’d like to order.</p>
            <div className="grid gap-3">
              <Button className="h-12 rounded-full" onClick={() => setChatOpen(true)} disabled={!table || !user?.is_guest}>
                <MessageCircle size={17} /> Chat with the AI waiter
              </Button>
              <Button variant="outline" className="h-11 rounded-full" onClick={() => setCartOpen(true)} disabled={!user?.is_guest}>
                <ShoppingBag size={17} /> View your order
              </Button>
            </div>
          </>
        )}
      </div>
    </main>
  );
}
