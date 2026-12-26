import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { ArrowUp, Check, History, Loader2, Plus, Sparkles, AlertCircle } from "lucide-react";
import { Sheet, SheetContent, SheetTitle, SheetDescription } from "@/components/ui/sheet";
import { Button } from "@/components/ui/button";
import { api, fmtDate } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import { useShell } from "@/context/ShellContext";
import { useChat } from "@/hooks/useChat";
import { ChatBlock } from "@/components/chat/ChatBlocks";
import { tenantPath } from "@/lib/tenant";

const SUGGESTIONS = ["Show me the full menu", "Mild vegetarian dishes under ₹350", "Does Chicken Dum Biryani contain dairy?",
  "Recommend dishes without peanuts", "Paneer Butter Masala vs Palak Paneer", "What offers do you have?"];

function RichText({ text }) {
  return (
    <div className="space-y-1.5">
      {text.split("\n").filter((l, i, a) => l.trim() || (i > 0 && a[i - 1].trim())).map((line, i) => {
        const bullet = /^\s*[-*•]\s+/.test(line);
        const parts = line.replace(/^\s*[-*•]\s+/, "").split(/(\*\*[^*]+\*\*)/g).map((p, j) =>
          p.startsWith("**") ? <strong key={j}>{p.slice(2, -2)}</strong> : <span key={j}>{p.replaceAll("*", "")}</span>);
        return bullet ? <div key={i} className="flex gap-2"><span className="text-primary">•</span><span>{parts}</span></div> : <p key={i}>{parts}</p>;
      })}
    </div>
  );
}

function Bubble({ m, last }) {
  if (m.role === "user") {
    return <div className="ml-10 self-end rounded-2xl rounded-br-md bg-primary px-4 py-2.5 text-sm text-white fade-up" data-testid="chat-user-message">{m.content}</div>;
  }
  return (
    <div className="mr-4 space-y-2 fade-up" data-testid="chat-assistant-message">
      {m.tools?.length > 0 && (
        <div className="flex flex-wrap gap-1.5" data-testid="chat-tool-indicators">
          {m.tools.map((t, i) => (
            <span key={t.id || i} className="inline-flex items-center gap-1 rounded-full bg-[hsl(var(--accent)/0.1)] px-2.5 py-1 text-[11px] font-medium text-[hsl(var(--accent))]">
              {!t.done ? <Loader2 size={11} className="animate-spin" /> : t.ok === false ? <AlertCircle size={11} /> : <Check size={11} />}
              {t.label || "Working"}
            </span>
          ))}
        </div>
      )}
      {(m.content || m.pending) && (
        <div className={`rounded-2xl rounded-bl-md border px-4 py-3 text-sm leading-relaxed ${m.error ? "border-destructive/30 bg-destructive/5" : "bg-white"}`}>
          {m.content ? <RichText text={m.content} /> : <span className="inline-flex gap-1 text-muted-foreground"><Loader2 size={14} className="animate-spin" /> Thinking…</span>}
          {m.pending && last && m.content && <span className="typing-caret" />}
        </div>
      )}
      {m.blocks?.map((b, i) => <ChatBlock key={i} block={b} />)}
    </div>
  );
}

function SessionList({ onPick, onClose }) {
  const { data = [] } = useQuery({ queryKey: ["chat-sessions"], queryFn: async () => (await api.get("/chat/sessions")).data });
  return (
    <div className="flex-1 space-y-1 overflow-y-auto p-4" data-testid="chat-session-list">
      <button type="button" onClick={onClose} className="mb-2 text-xs font-medium text-primary">← Back to chat</button>
      {data.length === 0 && <p className="text-sm text-muted-foreground">No saved conversations yet.</p>}
      {data.map((s) => (
        <button type="button" key={s.id} data-testid={`chat-session-${s.id}`} onClick={() => onPick(s.id)} className="block w-full rounded-lg border bg-white p-3 text-left hover:border-primary transition-colors">
          <p className="truncate text-sm font-medium">{s.title}</p>
          <p className="text-xs text-muted-foreground">{fmtDate(s.last_message_at)} · {s.message_count} messages</p>
        </button>
      ))}
    </div>
  );
}

function ChatBody() {
  const { chatPrefill, setChatPrefill } = useShell();
  const { messages, send, streaming, openSession } = useChat();
  const [text, setText] = useState("");
  const [showHistory, setShowHistory] = useState(false);
  const endRef = useRef(null);

  useEffect(() => { endRef.current?.scrollIntoView({ behavior: "smooth", block: "end" }); }, [messages]);
  useEffect(() => {
    if (chatPrefill) { send(chatPrefill); setChatPrefill(""); }
  }, [chatPrefill, send, setChatPrefill]);

  const submit = (e) => { e.preventDefault(); send(text); setText(""); };

  return (
    <>
      <div className="flex items-center justify-between border-b px-5 py-4">
        <div className="flex items-center gap-2.5">
          <span className="grid h-9 w-9 place-items-center rounded-full bg-primary text-white"><Sparkles size={17} /></span>
          <div><SheetTitle className="text-base font-semibold">AI Waiter</SheetTitle>
            <SheetDescription className="text-xs">{streaming ? "Thinking…" : "Menu answers, cart & orders"}</SheetDescription></div>
        </div>
        <div className="mr-9 flex gap-1">
          <Button size="icon" variant="ghost" data-testid="chat-history-button" onClick={() => setShowHistory(!showHistory)}><History size={17} /></Button>
          <Button size="icon" variant="ghost" data-testid="chat-new-button" onClick={() => { openSession(null); setShowHistory(false); }}><Plus size={17} /></Button>
        </div>
      </div>
      {showHistory ? <SessionList onClose={() => setShowHistory(false)} onPick={(id) => { openSession(id); setShowHistory(false); }} /> : (
        <div className="flex flex-1 flex-col gap-4 overflow-y-auto bg-muted/30 p-4" data-testid="chat-messages">
          {messages.length === 0 && (
            <div className="space-y-3 pt-6">
              <p className="font-display text-2xl">Namaste! What are you craving?</p>
              <p className="text-sm text-muted-foreground">Ask about ingredients, allergens or spice, get recommendations, or just say “add 2 butter naan”.</p>
              <div className="flex flex-wrap gap-2 pt-2">{SUGGESTIONS.map((s) => (
                <button type="button" key={s} onClick={() => send(s)} data-testid="chat-suggestion" className="rounded-full border bg-white px-3 py-1.5 text-xs hover:border-primary hover:text-primary transition-colors">{s}</button>
              ))}</div>
            </div>
          )}
          {messages.map((m, i) => <Bubble key={i} m={m} last={i === messages.length - 1} />)}
          <div ref={endRef} />
        </div>
      )}
      <form onSubmit={submit} className="flex items-end gap-2 border-t bg-white p-3">
        <textarea data-testid="chat-input" rows={1} value={text} maxLength={2000} onChange={(e) => setText(e.target.value)}
          onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) submit(e); }}
          placeholder="Ask the AI waiter…" className="max-h-28 flex-1 resize-none rounded-2xl border bg-muted/40 px-4 py-2.5 text-sm outline-none focus:border-primary" />
        <Button type="submit" size="icon" className="h-10 w-10 rounded-full" disabled={streaming || !text.trim()} data-testid="chat-send-button"><ArrowUp size={18} /></Button>
      </form>
    </>
  );
}

export function ChatPanel() {
  const { chatOpen, setChatOpen } = useShell();
  const { user } = useAuth();
  return (
    <Sheet open={chatOpen} onOpenChange={setChatOpen}>
      <SheetContent className="flex w-full flex-col gap-0 p-0 sm:max-w-[440px]" data-testid="chat-panel">
        {user ? <ChatBody /> : (
          <div className="grid flex-1 place-items-center p-8 text-center">
            <div className="space-y-3">
              <SheetTitle className="font-display text-2xl">Meet your AI waiter</SheetTitle>
              <SheetDescription>Sign in to chat, get recommendations and order conversationally.</SheetDescription>
              <Button asChild className="rounded-full" data-testid="chat-signin"><Link to={tenantPath("/login")} onClick={() => setChatOpen(false)}>Sign in</Link></Button>
            </div>
          </div>
        )}
      </SheetContent>
    </Sheet>
  );
}
