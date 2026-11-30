"use client";
import { useState } from "react";
import { Clock, Sparkles, Users } from "lucide-react";
import { api } from "@/lib/api";
import { useApi } from "@/hooks/useApi";
import type { RecipesResponse } from "@/types";
import { Badge, Button, Card, EmptyState, ErrorState, Skeleton } from "@/components/ui/primitives";
import { useToast } from "@/components/ui/toast";
import { cn } from "@/lib/utils";

export default function RecipesPage() {
  const toast = useToast();
  const [cuisine, setCuisine] = useState("");
  const { data, error, loading, reload } = useApi(() => api<RecipesResponse>("/api/recipes", { params: { cuisine } }), [cuisine]);
  const [notes, setNotes] = useState("");
  const [aiText, setAiText] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function askAi() {
    setBusy(true);
    try {
      const r = await api<{ text: string }>("/api/recipes/ai", { method: "POST", body: JSON.stringify({ notes: notes.trim() || null }), timeoutMs: 120000 });
      setAiText(r.text);
    } catch (e) { toast.push("error", (e as Error).message); }
    finally { setBusy(false); }
  }

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-bold text-navy-900">AI Recipe Studio</h1>
        <p className="text-sm text-navy-400">Recipes you can make from groceries you already have, with the missing ingredients listed.</p>
      </div>
      {data && <p className="rounded-xl border border-navy-100 bg-white px-4 py-3 text-xs text-navy-500">{data.basis} Using {data.pantry_count} in-date items.</p>}
      <div className="flex gap-1.5">
        {[["", "All"], ["Pakistani", "Pakistani"], ["International", "International"]].map(([v, l]) => (
          <button key={v} onClick={() => setCuisine(v)} className={cn("rounded-xl px-3 py-1.5 text-xs font-semibold", cuisine === v ? "bg-brand-600 text-white" : "border border-navy-100 bg-white text-navy-500 hover:bg-navy-50")}>{l}</button>
        ))}
      </div>
      {error && <ErrorState message={error} onRetry={reload} />}
      {loading && !data && <Skeleton className="h-64" />}
      {data && (data.items.length === 0 ? <Card><EmptyState title="No recipe matches your items" description="Add more groceries to your inventory." /></Card> : (
        <div className="grid gap-3 md:grid-cols-2">
          {data.items.map((r) => (
            <Card key={r.id} className="space-y-2 p-4">
              <div className="flex items-start justify-between gap-2">
                <div><p className="font-semibold text-navy-800">{r.name}</p><p className="flex items-center gap-3 text-xs text-navy-400"><span className="flex items-center gap-1"><Clock className="h-3 w-3" />{r.time_min} min</span><span className="flex items-center gap-1"><Users className="h-3 w-3" />{r.servings}</span><span>{r.cuisine}</span></p></div>
                <Badge tone={r.match === 100 ? "green" : r.match >= 60 ? "amber" : "gray"}>{r.match}% match</Badge>
              </div>
              <div className="flex flex-wrap gap-1">
                {r.have.map((h) => <Badge key={h} tone="green">{h}</Badge>)}
                {r.missing.map((m) => <Badge key={m} tone="red">Need: {m}</Badge>)}
              </div>
              {r.uses_expiring.length > 0 && <p className="text-xs font-medium text-orange-600">Uses items expiring soon: {r.uses_expiring.join(", ")}</p>}
              <details className="text-sm text-navy-600"><summary className="cursor-pointer text-xs font-semibold text-brand-600">Show steps</summary><ol className="mt-2 list-decimal space-y-1 pl-5">{r.steps.map((s, i) => <li key={i}>{s}</li>)}</ol></details>
            </Card>
          ))}
        </div>
      ))}

      <Card className="space-y-3 p-5">
        <h3 className="flex items-center gap-2 text-sm font-semibold text-navy-800"><Sparkles className="h-4 w-4" />Ask Gemini for ideas (optional)</h3>
        {data && !data.gemini_configured && <p className="text-xs text-navy-400">Gemini is off. Set GEMINI_API_KEY in backend\.env and restart the backend to enable it. The offline recipes above work without it.</p>}
        <p className="text-xs text-purple-700">Privacy: the names of your in-stock items are sent to Google Gemini. AI recipes are suggestions and may need adjusting.</p>
        <div className="flex flex-wrap gap-2">
          <input value={notes} onChange={(e) => setNotes(e.target.value)} maxLength={200} placeholder="Optional wishes, e.g. quick dinner, no spice" className="min-w-[220px] flex-1 rounded-xl border border-navy-100 px-3 py-2 text-sm outline-none focus:border-brand-400" />
          <Button onClick={askAi} disabled={busy || !data?.gemini_configured}>{busy ? "Thinking..." : "Suggest recipes"}</Button>
        </div>
        {aiText && <div className="whitespace-pre-wrap rounded-xl bg-navy-50 p-4 text-sm text-navy-700">{aiText}</div>}
      </Card>
    </div>
  );
}