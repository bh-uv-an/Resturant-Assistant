import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogDescription } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import { api, fmtDate } from "@/lib/api";
import { PageTitle } from "@/pages/admin/AdminLayout";

export default function AdminLogs() {
  const [tool, setTool] = useState("");
  const [status, setStatus] = useState("");
  const [open, setOpen] = useState(null);
  const { data } = useQuery({
    queryKey: ["admin", "logs", tool, status],
    queryFn: async () => (await api.get("/admin/tool-logs", { params: { tool_name: tool || undefined, status: status || undefined, limit: 100 } })).data,
    refetchInterval: 15000,
  });
  return (
    <div className="space-y-5">
      <PageTitle title="Agent tool logs" subtitle={`${data?.total ?? 0} executions recorded`}>
        <div className="flex gap-2">
          <Input value={tool} onChange={(e) => setTool(e.target.value.trim())} placeholder="tool name" className="w-44 bg-white" data-testid="logs-tool-filter" />
          {["", "success", "error", "denied"].map((s) => <Button key={s || "all"} size="sm" variant={status === s ? "default" : "outline"} data-testid={`logs-status-${s || "all"}`} onClick={() => setStatus(s)}>{s || "all"}</Button>)}
        </div>
      </PageTitle>
      <div className="no-scrollbar flex gap-2 overflow-x-auto" data-testid="logs-stats">
        {["success", "error", "denied"].map((logStatus) => (
          <button type="button" key={logStatus} onClick={() => setStatus(status === logStatus ? "" : logStatus)} className={`shrink-0 rounded-xl border bg-white px-3 py-2 text-left text-xs hover:border-primary ${status === logStatus ? "border-primary" : ""}`}>
            <p className="font-mono font-semibold">{logStatus}</p><p className="text-muted-foreground">{data?.stats?.[logStatus] ?? 0} executions</p>
          </button>
        ))}
      </div>
      <div className="overflow-x-auto rounded-2xl border bg-white">
        <table className="w-full text-sm" data-testid="logs-table">
          <thead className="border-b bg-muted/40 text-left text-xs uppercase tracking-wider text-muted-foreground"><tr><th className="p-3">Time</th><th className="p-3">Tool</th><th className="p-3">Role</th><th className="p-3">Arguments</th><th className="p-3">Status</th><th className="p-3 text-right">Latency</th></tr></thead>
          <tbody className="divide-y">{data?.items?.map((l) => (
            <tr key={l.id} className="cursor-pointer hover:bg-muted/20" onClick={() => setOpen(l)} data-testid={`log-row-${l.id}`}>
              <td className="whitespace-nowrap p-3 text-xs">{fmtDate(l.created_at)}</td>
              <td className="p-3 font-mono text-xs font-semibold">{l.tool_name}</td>
              <td className="p-3 text-xs">{l.user_role}</td>
              <td className="max-w-[260px] truncate p-3 font-mono text-xs text-muted-foreground">{JSON.stringify(l.arguments)}</td>
              <td className="p-3"><span className={`rounded-full px-2 py-0.5 text-[11px] font-semibold ${l.status === "success" ? "bg-emerald-100 text-emerald-800" : l.status === "denied" ? "bg-stone-200" : "bg-red-100 text-red-800"}`}>{l.status}</span></td>
              <td className="p-3 text-right tabular text-xs">{l.latency_ms} ms</td>
            </tr>
          ))}
          {!data?.items?.length && <tr><td colSpan={6} className="p-8 text-center text-muted-foreground">No tool executions yet. Chat with the AI waiter to generate some.</td></tr>}</tbody>
        </table>
      </div>
      <Dialog open={!!open} onOpenChange={(o) => !o && setOpen(null)}>
        <DialogContent className="max-w-2xl" data-testid="log-dialog">
          {open && (<>
            <DialogHeader><DialogTitle className="font-mono">{open.tool_name}</DialogTitle><DialogDescription>{fmtDate(open.created_at)} · {open.provider} · session {open.session_id}</DialogDescription></DialogHeader>
            <p className="text-xs font-semibold uppercase text-muted-foreground">Arguments</p>
            <pre className="max-h-40 overflow-auto rounded-lg bg-muted p-3 text-xs">{JSON.stringify(open.arguments, null, 2)}</pre>
            <p className="text-xs font-semibold uppercase text-muted-foreground">{open.error ? "Error" : "Result (truncated)"}</p>
            <pre className="max-h-56 overflow-auto whitespace-pre-wrap rounded-lg bg-muted p-3 text-xs">{open.error || open.result_summary}</pre>
          </>)}
        </DialogContent>
      </Dialog>
    </div>
  );
}
