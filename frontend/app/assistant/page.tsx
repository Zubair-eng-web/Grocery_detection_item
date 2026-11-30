"use client";
import { useEffect, useRef, useState } from "react";
import { Send, Trash2 } from "lucide-react";
import { api } from "@/lib/api";
import { useApi } from "@/hooks/useApi";
import type { ChatHistory } from "@/types";
import { Badge, Button, Card, ErrorState, Skeleton } from "@/components/ui/primitives";
import { useToast } from "@/components/ui/toast";
import { cn } from "@/lib/utils";

const IDEAS = ["What is expiring soon?", "What is low in stock?", "How much did I spend this month?", "How much food did I waste?", "What can I cook?", "How many items do I have?"];

export default function AssistantPage() {
  const toast = useToast();
  const { data, error, loading, reload } = useApi(() => api<ChatHistory>("/api/assistant/history"), []);
  const [text, setText] = useState("");
  const [useAi, setUseAi] = useState(false);
  const [busy, setBusy] = useState(false);
  const [pending, setPending] = useState<string | null>(null);
  const endRef = useRef<HTMLDivElement>(null);
  const aiOk = !!data?.gemini_configured;
  useEffect(() => { endRef.current?.scrollIntoView({ behavior: "smooth" }); }, [data, pending]);

  async function send(msg: string) {
    const m = msg.trim();
    if (!m || busy) return;
    setBusy(true); setPending(m); setText("");
    try {
      await api("/api/assistant/chat", { method: "POST", body: JSON.stringify({ message: m, use_ai: useAi && aiOk }), timeoutMs: 120000 });
      reload();
    } catch (e) { toast.push("error", (e as Error).message); setText(m); }
    finally { setBusy(false); setPending(null); }
  }
  async function clear() {
    try { await api("/api/assistant/history", { method: "DELETE" }); reload(); } catch (e) { toast.push("error", (e as Error).message); }
  }

  return (
    <div className="mx-auto max-w-3xl space-y-4">
      <div className="flex items-end justify-between">
        <div>
          <h1 className="text-2xl font-bold text-navy-900">AI Assistant</h1>
          <p className="text-sm text-navy-400">Answers come from your real inventory data. Rule-based by default.</p>
        </div>
        <Button size="sm" variant="outline" onClick={clear} disabled={!data?.items.length}><Trash2 className="h-3.5 w-3.5" />Clear history</Button>
      </div>
      <Card className="space-y-2 p-4">
        <label className={cn("flex items-center gap-2 text-sm", aiOk ? "text-navy-700" : "text-navy-300")}>
          <input type="checkbox" className="h-4 w-4" disabled={!aiOk} checked={useAi && aiOk} onChange={(e) => setUseAi(e.target.checked)} />
          Use Gemini for answers {!aiOk && "(off: set GEMINI_API_KEY in backend\\.env and restart)"}
        </label>
        {useAi && aiOk && <p className="text-xs text-purple-700">Privacy: a summary of your inventory (item names, counts, spending) is sent to Google Gemini with each question.</p>}
      </Card>
      {error && <ErrorState message={error} onRetry={reload} />}
      {loading && !data && <Skeleton className="h-64" />}
      {data && (
        <Card className="flex h-[460px] flex-col">
          <div className="flex-1 space-y-3 overflow-auto p-4">
            {data.items.length === 0 && !pending && <p className="text-sm text-navy-400">No messages yet. Pick a question below or type your own.</p>}
            {data.items.map((m) => (
              <div key={m.id} className={cn("flex", m.role === "user" ? "justify-end" : "justify-start")}>
                <div className={cn("max-w-[85%] whitespace-pre-wrap rounded-2xl px-3.5 py-2 text-sm", m.role === "user" ? "bg-brand-600 text-white" : "bg-navy-50 text-navy-800")}>
                  {m.text}
                  {m.role === "assistant" && m.source === "gemini" && <div className="mt-1"><Badge tone="purple">Gemini</Badge></div>}
                </div>
              </div>
            ))}
            {pending && <><div className="flex justify-end"><div className="max-w-[85%] rounded-2xl bg-brand-600 px-3.5 py-2 text-sm text-white">{pending}</div></div><p className="text-xs text-navy-400">Thinking...</p></>}
            <div ref={endRef} />
          </div>
          <div className="flex flex-wrap gap-1.5 border-t border-navy-100 p-3">
            {IDEAS.map((i) => <button key={i} disabled={busy} onClick={() => send(i)} className="rounded-full border border-navy-100 px-2.5 py-1 text-xs text-navy-600 hover:bg-navy-50 disabled:opacity-50">{i}</button>)}
          </div>
          <div className="flex gap-2 border-t border-navy-100 p-3">
            <input value={text} maxLength={500} onChange={(e) => setText(e.target.value)} onKeyDown={(e) => e.key === "Enter" && send(text)} placeholder="Ask about your groceries..." className="min-w-0 flex-1 rounded-xl border border-navy-100 px-3 py-2 text-sm outline-none focus:border-brand-400" />
            <Button onClick={() => send(text)} disabled={busy || !text.trim()}><Send className="h-4 w-4" />Send</Button>
          </div>
        </Card>
      )}
    </div>
  );
}