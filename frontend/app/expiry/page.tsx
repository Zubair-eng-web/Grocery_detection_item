"use client";
import { useMemo, useState } from "react";
import { ChevronLeft, ChevronRight, Info } from "lucide-react";
import { api } from "@/lib/api";
import { useApi } from "@/hooks/useApi";
import type { ExpiryResponse, InventoryItem } from "@/types";
import { Badge, Button, Card, EmptyState, ErrorState, Skeleton } from "@/components/ui/primitives";
import { useToast } from "@/components/ui/toast";
import { STATUS } from "@/lib/status";
import { cn, formatDate } from "@/lib/utils";

const TABS = [["all", "All"], ["expired", "Expired"], ["week", "Next 7 days"], ["month", "Next 30 days"], ["missing", "No date"]] as const;
const pad = (n: number) => String(n).padStart(2, "0");
const countdown = (d: number | null) => (d === null ? "-" : d < 0 ? `${-d}d overdue` : d === 0 ? "Today" : `in ${d}d`);

export default function ExpiryPage() {
  const toast = useToast();
  const { data, error, loading, reload } = useApi(() => api<ExpiryResponse>("/api/expiry"), []);
  const [tab, setTab] = useState<string>("all");
  const [view, setView] = useState<"list" | "calendar">("list");
  const [draft, setDraft] = useState<Record<number, string>>({});
  const [month, setMonth] = useState(() => { const n = new Date(); return new Date(n.getFullYear(), n.getMonth(), 1); });
  const items = useMemo(() => data?.items ?? [], [data]);

  const shown = useMemo(() => items.filter((i) => {
    const d = i.days_left;
    if (tab === "expired") return d !== null && d < 0;
    if (tab === "week") return d !== null && d >= 0 && d <= 7;
    if (tab === "month") return d !== null && d >= 0 && d <= 30;
    if (tab === "missing") return d === null;
    return true;
  }), [items, tab]);

  const byDate = useMemo(() => {
    const m = new Map<string, InventoryItem[]>();
    for (const i of items) if (i.expiry_date) m.set(i.expiry_date, [...(m.get(i.expiry_date) ?? []), i]);
    return m;
  }, [items]);

  async function save(it: InventoryItem) {
    const v = draft[it.id];
    if (!v) return;
    try {
      await api(`/api/expiry/${it.id}`, { method: "POST", body: JSON.stringify({ expiry_date: v }) });
      toast.push("success", `Expiry date saved for ${it.name}`);
      setDraft((d) => { const n = { ...d }; delete n[it.id]; return n; });
      reload();
    } catch (e) { toast.push("error", (e as Error).message); }
  }

  const y = month.getFullYear(), mo = month.getMonth();
  const lead = (new Date(y, mo, 1).getDay() + 6) % 7;
  const dim = new Date(y, mo + 1, 0).getDate();
  const cells: (number | null)[] = [...Array(lead).fill(null), ...Array.from({ length: dim }, (_, i) => i + 1)];
  const now = new Date();
  const todayKey = `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}`;
  const s = data?.summary;
  const cards = s ? [["Expired", s.expired, "text-red-600"], ["Expire today", s.today, "text-orange-600"], ["Next 7 days", s.week, "text-amber-600"], ["Next 30 days", s.month, "text-navy-800"], ["No date set", s.missing, "text-navy-500"]] : [];

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-bold text-navy-900">Expiry Tracker</h1>
        <p className="text-sm text-navy-400">Track expiry dates, see countdowns and set dates for items that have none.</p>
      </div>
      <div className="flex items-start gap-2 rounded-xl border border-navy-100 bg-white px-4 py-3 text-xs text-navy-500">
        <Info className="mt-0.5 h-4 w-4 shrink-0" />
        <span>OCR (reading dates from a label photo) is not installed, so dates are entered manually. Always check the printed date on the package.</span>
      </div>
      {error && <ErrorState message={error} onRetry={reload} />}
      {loading && !data && <Skeleton className="h-64" />}
      {data && (
        <>
          <div className="grid grid-cols-2 gap-3 md:grid-cols-5">
            {cards.map(([l, v, c]) => <Card key={String(l)} className="p-4"><p className={cn("text-2xl font-bold", String(c))}>{v}</p><p className="text-xs text-navy-500">{l}</p></Card>)}
          </div>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex flex-wrap gap-1.5">
              {TABS.map(([v, l]) => <button key={v} onClick={() => setTab(v)} className={cn("rounded-xl px-3 py-1.5 text-xs font-semibold", tab === v ? "bg-brand-600 text-white" : "border border-navy-100 bg-white text-navy-500 hover:bg-navy-50")}>{l}</button>)}
            </div>
            <div className="flex gap-1.5">
              <Button size="sm" variant={view === "list" ? "primary" : "outline"} onClick={() => setView("list")}>List</Button>
              <Button size="sm" variant={view === "calendar" ? "primary" : "outline"} onClick={() => setView("calendar")}>Calendar</Button>
            </div>
          </div>

          {view === "list" ? (
            <Card className="overflow-hidden">
              {shown.length === 0 ? <EmptyState title="Nothing here" /> : (
                <div className="overflow-x-auto">
                  <table className="w-full min-w-[760px] text-left text-sm">
                    <thead className="border-b border-navy-100 bg-navy-50/60 text-xs uppercase text-navy-400"><tr><th className="px-4 py-3">Product</th><th className="px-4 py-3">Location</th><th className="px-4 py-3">Expiry</th><th className="px-4 py-3">Countdown</th><th className="px-4 py-3">Status</th><th className="px-4 py-3">Set / change date</th></tr></thead>
                    <tbody>
                      {shown.slice(0, 100).map((it) => (
                        <tr key={it.id} className="border-b border-navy-50 last:border-0 hover:bg-navy-50/40">
                          <td className="px-4 py-2"><p className="font-medium text-navy-800">{it.name}</p><p className="text-xs text-navy-400">{it.quantity} {it.unit}</p></td>
                          <td className="px-4 py-2 text-navy-600">{it.location}</td>
                          <td className="px-4 py-2 text-navy-600">{formatDate(it.expiry_date)}</td>
                          <td className="px-4 py-2 text-navy-600">{countdown(it.days_left)}</td>
                          <td className="px-4 py-2"><Badge tone={STATUS[it.status]?.tone}>{STATUS[it.status]?.label}</Badge></td>
                          <td className="px-4 py-2">
                            <div className="flex gap-1.5">
                              <input type="date" value={draft[it.id] ?? ""} min={it.purchase_date ?? undefined} onChange={(e) => setDraft((d) => ({ ...d, [it.id]: e.target.value }))} className="rounded-lg border border-navy-100 px-2 py-1 text-xs" />
                              <Button size="sm" variant="outline" disabled={!draft[it.id]} onClick={() => save(it)}>Save</Button>
                            </div>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
              {shown.length > 100 && <p className="border-t border-navy-100 px-4 py-2 text-xs text-navy-400">Showing the first 100 of {shown.length}. Use the tabs to narrow down.</p>}
            </Card>
          ) : (
            <Card className="p-4">
              <div className="mb-3 flex items-center justify-between">
                <Button size="sm" variant="outline" onClick={() => setMonth(new Date(y, mo - 1, 1))}><ChevronLeft className="h-4 w-4" /></Button>
                <h3 className="text-sm font-semibold text-navy-800">{month.toLocaleDateString("en-GB", { month: "long", year: "numeric" })}</h3>
                <Button size="sm" variant="outline" onClick={() => setMonth(new Date(y, mo + 1, 1))}><ChevronRight className="h-4 w-4" /></Button>
              </div>
              <div className="grid grid-cols-7 gap-1 text-center text-[11px] font-semibold uppercase text-navy-400">{["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"].map((d) => <div key={d}>{d}</div>)}</div>
              <div className="mt-1 grid grid-cols-7 gap-1">
                {cells.map((d, idx) => {
                  if (d === null) return <div key={`e${idx}`} />;
                  const key = `${y}-${pad(mo + 1)}-${pad(d)}`;
                  const list = byDate.get(key) ?? [];
                  return (
                    <div key={key} className={cn("min-h-[72px] rounded-lg border p-1 text-left", key === todayKey ? "border-brand-500" : "border-navy-100", list.length && key < todayKey && "bg-red-50", list.length && key >= todayKey && "bg-amber-50")}>
                      <p className="text-[11px] font-semibold text-navy-500">{d}</p>
                      {list.slice(0, 2).map((i) => <p key={i.id} className="truncate text-[10px] text-navy-700" title={i.name}>{i.name}</p>)}
                      {list.length > 2 && <p className="text-[10px] font-semibold text-navy-500">+{list.length - 2} more</p>}
                    </div>
                  );
                })}
              </div>
              <p className="mt-3 text-xs text-navy-400">Red = already expired, amber = upcoming. Hover a name to see it in full.</p>
            </Card>
          )}
        </>
      )}
    </div>
  );
}