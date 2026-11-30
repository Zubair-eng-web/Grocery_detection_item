"use client";
import { useMemo, useState } from "react";
import { Info } from "lucide-react";
import { api } from "@/lib/api";
import { useApi } from "@/hooks/useApi";
import type { FreshResponse } from "@/types";
import { Badge, Card, EmptyState, ErrorState, Skeleton } from "@/components/ui/primitives";
import type { Tone } from "@/lib/status";
import { cn, formatDate } from "@/lib/utils";

const LEVEL: Record<string, { label: string; tone: Tone; bar: string }> = {
  fresh: { label: "Fresh", tone: "green", bar: "bg-emerald-500" },
  use_soon: { label: "Use soon", tone: "amber", bar: "bg-amber-500" },
  use_now: { label: "Use now", tone: "orange", bar: "bg-orange-500" },
  expired: { label: "Expired", tone: "red", bar: "bg-red-500" },
};

export default function FreshnessPage() {
  const { data, error, loading, reload } = useApi(() => api<FreshResponse>("/api/freshness"), []);
  const [cat, setCat] = useState("");
  const cats = useMemo(() => Array.from(new Set((data?.items ?? []).map((i) => i.category ?? "Other"))).sort(), [data]);
  const shown = (data?.items ?? []).filter((i) => !cat || (i.category ?? "Other") === cat);

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-bold text-navy-900">Freshness Intelligence</h1>
        <p className="text-sm text-navy-400">Estimated freshness of perishable items in your inventory, with storage tips.</p>
      </div>
      {data && <div className="flex items-start gap-2 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800"><Info className="mt-0.5 h-4 w-4 shrink-0" /><span>{data.basis}</span></div>}
      {error && <ErrorState message={error} onRetry={reload} />}
      {loading && !data && <Skeleton className="h-64" />}
      {data && (
        <>
          <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
            {Object.entries(LEVEL).map(([k, v]) => <Card key={k} className="p-4"><p className="text-2xl font-bold text-navy-900">{data.summary[k] ?? 0}</p><Badge tone={v.tone}>{v.label}</Badge></Card>)}
          </div>
          <select value={cat} onChange={(e) => setCat(e.target.value)} className="rounded-xl border border-navy-100 bg-white px-3 py-2 text-sm text-navy-700">
            <option value="">All categories</option>{cats.map((c) => <option key={c}>{c}</option>)}
          </select>
          {shown.length === 0 ? <Card><EmptyState title="No perishable items with expiry dates" description="Add expiry dates in the Expiry Tracker." /></Card> : (
            <div className="grid gap-3 md:grid-cols-2">
              {shown.slice(0, 60).map((i) => {
                const L = LEVEL[i.level];
                return (
                  <Card key={i.id} className="space-y-2 p-4">
                    <div className="flex items-start justify-between gap-2">
                      <div className="min-w-0"><p className="truncate font-medium text-navy-800">{i.name}</p><p className="text-xs text-navy-400">{i.category} - {i.location} - exp {formatDate(i.expiry_date)}</p></div>
                      <Badge tone={L.tone}>{L.label}</Badge>
                    </div>
                    <div className="h-2 overflow-hidden rounded-full bg-navy-100"><div className={cn("h-full rounded-full", L.bar)} style={{ width: `${i.score}%` }} /></div>
                    <p className="text-xs text-navy-500">{i.days_left < 0 ? `${-i.days_left} day(s) past date` : `${i.days_left} day(s) left`} - about {i.score}% of shelf life remaining</p>
                    <p className="text-xs text-navy-400">Tip: {i.tip}</p>
                  </Card>
                );
              })}
            </div>
          )}
          {shown.length > 60 && <p className="text-xs text-navy-400">Showing the 60 most urgent of {shown.length}.</p>}
        </>
      )}
    </div>
  );
}