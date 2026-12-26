import { useCallback, useEffect, useRef, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { API_BASE, api, tokenStore } from "@/lib/api";
import { currentTenantSlug } from "@/lib/tenant";
import { useAuth } from "@/context/AuthContext";

const CART_TOOLS = ["add_item_to_order", "remove_item_from_order", "update_item_quantity", "create_order", "calculate_order_total", "confirm_order", "cancel_order"];

function patchLast(setMessages, fn) {
  setMessages((ms) => {
    const copy = [...ms];
    const last = { ...copy[copy.length - 1] };
    fn(last);
    copy[copy.length - 1] = last;
    return copy;
  });
}

export function useChat() {
  const { user } = useAuth();
  const qc = useQueryClient();
  const tenantSlug = currentTenantSlug();
  const storageKey = user ? `rasoi_chat_${user.id}` : null;
  const chatStorage = user?.is_guest ? sessionStorage : localStorage;
  const [sessionId, setSessionId] = useState(() => (storageKey ? chatStorage.getItem(storageKey) : null));
  const [messages, setMessages] = useState([]);
  const [streaming, setStreaming] = useState(false);
  const loadedFor = useRef(null);

  useEffect(() => {
    loadedFor.current = null;
    setMessages([]);
    setSessionId(storageKey ? chatStorage.getItem(storageKey) : null);
  }, [storageKey, chatStorage]);

  useEffect(() => {
    if (!sessionId || loadedFor.current === sessionId || streaming) return;
    loadedFor.current = sessionId;
    api.get(`/chat/sessions/${sessionId}`)
      .then((r) => setMessages(r.data.messages.map((m) => ({ ...m, blocks: m.ui_blocks, tools: (m.tool_calls || []).map((t) => ({ ...t, done: true })) }))))
      .catch(() => { chatStorage.removeItem(storageKey); setSessionId(null); });
  }, [sessionId, storageKey, streaming, chatStorage]);

  const openSession = (id) => {
    loadedFor.current = null;
    setMessages([]);
    setSessionId(id);
    if (id) chatStorage.setItem(storageKey, id); else chatStorage.removeItem(storageKey);
  };

  const send = useCallback(async (text) => {
    if (!text.trim() || streaming) return;
    setStreaming(true);
    setMessages((ms) => [...ms, { role: "user", content: text }, { role: "assistant", content: "", tools: [], blocks: [], pending: true }]);
    let touchedCart = false;
    try {
      const accessToken = tokenStore.get(tenantSlug);
      const res = await fetch(`${API_BASE}/chat/message`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-Restaurant-Slug": tenantSlug,
          ...(accessToken ? { Authorization: `Bearer ${accessToken}` } : {}),
        },
        body: JSON.stringify({ message: text, session_id: sessionId }),
      });
      if (!res.ok) {
        const body = await res.json().catch(() => ({}));
        throw new Error(typeof body.detail === "string" ? body.detail : "The assistant is unavailable right now.");
      }
      const reader = res.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";
      for (;;) {
        const { value, done } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const parts = buffer.split("\n\n");
        buffer = parts.pop();
        for (const part of parts) {
          if (!part.startsWith("data: ")) continue;
          const ev = JSON.parse(part.slice(6));
          if (ev.type === "session") {
            loadedFor.current = ev.session_id;
            setSessionId(ev.session_id);
            chatStorage.setItem(storageKey, ev.session_id);
          } else if (ev.type === "token") patchLast(setMessages, (m) => { m.content += ev.text; });
          else if (ev.type === "tool_start") patchLast(setMessages, (m) => { m.tools = [...m.tools, { id: ev.id, name: ev.name, label: ev.label }]; });
          else if (ev.type === "tool_end") {
            if (CART_TOOLS.includes(ev.name)) touchedCart = true;
            patchLast(setMessages, (m) => { m.tools = m.tools.map((t) => (t.id === ev.id ? { ...t, done: true, ok: ev.ok } : t)); });
          } else if (ev.type === "ui") patchLast(setMessages, (m) => { m.blocks = [...m.blocks, ev.block]; });
          else if (ev.type === "error") patchLast(setMessages, (m) => { m.content += (m.content ? "\n\n" : "") + ev.message; m.error = true; });
        }
      }
    } catch (e) {
      patchLast(setMessages, (m) => { m.content = e.message; m.error = true; });
    } finally {
      patchLast(setMessages, (m) => { m.pending = false; });
      setStreaming(false);
      if (touchedCart) {
        qc.invalidateQueries({ queryKey: ["cart"] });
        qc.invalidateQueries({ queryKey: ["orders"] });
      }
    }
  }, [sessionId, streaming, storageKey, qc, chatStorage, tenantSlug]);

  return { messages, send, streaming, sessionId, openSession };
}
