"use client";
import { useEffect, useState } from "react";
import { Trash2 } from "lucide-react";
import { api } from "@/lib/api";
import { useApi } from "@/hooks/useApi";
import type { InventoryItem, Paged, WasteResponse } from "@/types";
import { Badge, Button, Card, EmptyState, ErrorState, Skeleton } from "@/components/ui/primitives";
import { BarSimple, Donut } from "@/components/dashboard/Charts";
import { useToast } from "@/components/ui/toast";
import { cn, formatDate, formatPKR } from "@/lib/utils";

const REASONS = ["Expired", "Spoiled", "Leftover discarded", "Other"];
const inp = "rounded-xl border border-navy-100 bg-white px-3 py-2 text-sm text-navy-700 outline-none focus:border-brand-400";

export default function WastePage() {
  const toast = useToast();
  const [days, setDays] = useState("90");
  const { data, error, loading, reload } = useApi(() => api<WasteResponse>("/api/waste", { params: { days } }), [days]);
  const [q, setQ] = useState("");
  const [d, setD] = useState("");
  const [pick, setPick] = useState<InventoryItem | null>(null);
  const [qty, setQty] = useState("1");
  const [reason, setReason] = useState("Spoiled");
  useEffect(() => { const t = setTimeout(() => setD(q), 300); return () => clearTimeout(t); }, [q]);
  const found = useApi(() => api<Paged<InventoryItem>>("/api/inventory", { params: { search: d, page_size: 6 } }), [d]);

  async function log(itemId: number, quantity: number, why: string) {
    try {
      await api("/api/waste", { method: "POST", body: JSON.stringify({ item_id: itemId, quantity, reason: why }) });
      toast.push("success", "Waste logged and inventory updated");
      setPick(null); setQty("1");
      reload(); found.reload();
    } catch (e) { toast.push("error", (e as Error).message); }
  }
  function submitManual() {
    const n = Number(qty);
    if (!pick) { toast.push("error", "Choose an item first"); return; }
    if (!(n > 0)) { toast.push("error", "Quantity must be greater than zero"); return; }
    log(pick.id, n, reason);
  }

  const s = data?.summary;
  return (
    <div className="space-y-5">
      <div className="flex flex-col gap-3 md:flex-row md:items-end md:justify-between">
        <div>
          <h1 className="text-2xl font-bold text-navy-900">Food Waste Intelligence</h1>
          <p className="text-sm text-navy-400">Track what you throw away, what it cost (estimated catalog prices) and how to reduce it.</p>
        </div>
        <div className="flex gap-1.5">
          {[["30", "30 days"], ["90", "90 days"], ["180", "180 days"]].map(([v, l]) => (
            <button key={v} onClick={() => setDays(v)} className={cn("rounded-xl px-3 py-1.5 text-xs font-semibold", days === v ? "bg-brand-600 text-white" : "border border-navy-100 bg-white text-navy-500 hover:bg-navy-50")}>{l}</button>
          ))}
        </div>
      </div>
      {error && <ErrorState message={error} onRetry={reload} />}
      {loading && !data && <Skeleton className="h-64" />}
      {data && s && (
        <>
          <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
            <Card className="p-4"><p className="text-2xl font-bold text-red-600">{formatPKR(s.total_cost)}</p><p className="text-xs text-navy-500">Estimated waste cost</p></Card>
            <Card className="p-4"><p className="text-2xl font-bold text-navy-900">{s.total_records}</p><p className="text-xs text-navy-500">Waste records</p></Card>
            <Card className="p-4"><p className="text-2xl font-bold text-navy-900">{formatPKR(s.spending)}</p><p className="text-xs text-navy-500">Spending in period</p></Card>
            <Card className="p-4"><p className="text-2xl font-bold text-orange-600">{s.percentage}%</p><p className="text-xs text-navy-500">Waste as % of spending</p></Card>
          </div>

          <div className="grid gap-4 lg:grid-cols-3">
            <Card className="p-5"><h3 className="mb-3 text-sm font-semibold text-navy-800">Waste cost by category (PKR)</h3><BarSimple data={data.by_category} horizontal color="#ef4444" /></Card>
            <Card className="p-5"><h3 className="mb-3 text-sm font-semibold text-navy-800">By reason</h3><Donut data={data.by_reason} /></Card>
            <Card className="p-5"><h3 className="mb-3 text-sm font-semibold text-navy-800">Monthly waste cost</h3><BarSimple data={data.monthly} color="#f97316" /></Card>
          </div>

          <div className="grid gap-4 lg:grid-cols-2">
            <Card className="p-5">
              <h3 className="mb-2 text-sm font-semibold text-navy-800">Expired items still in inventory</h3>
              {data.at_risk.length === 0 ? <EmptyState title="No expired items in stock" /> : data.at_risk.map((i) => (
                <div key={i.id} className="flex items-center justify-between gap-2 border-b border-navy-50 py-2 text-sm last:border-0">
                  <div className="min-w-0"><p className="truncate font-medium text-navy-800">{i.name}</p><p className="text-xs text-navy-400">{i.quantity} {i.unit} - {-i.days_left}d overdue - about {formatPKR(i.est_cost)}</p></div>
                  <Button size="sm" variant="outline" onClick={() => log(i.id, i.quantity, "Expired")}><Trash2 className="h-3.5 w-3.5" />Log as waste</Button>
                </div>
              ))}
            </Card>
            <Card className="space-y-3 p-5">
              <h3 className="text-sm font-semibold text-navy-800">Log waste for any item</h3>
              <input className={inp + " w-full"} placeholder="Search inventory item" value={q} onChange={(e) => setQ(e.target.value)} />
              <div className="max-h-40 overflow-auto rounded-xl border border-navy-100">
                {found.data?.items.map((i) => (
                  <button key={i.id} type="button" onClick={() => setPick(i)} className={cn("flex w-full justify-between px-3 py-2 text-left text-sm hover:bg-navy-50", pick?.id === i.id && "bg-brand-50")}>
                    <span className="truncate text-navy-800">{i.name}</span><span className="ml-2 shrink-0 text-xs text-navy-400">{i.quantity} {i.unit}</span>
                  </button>
                ))}
                {found.data && found.data.items.length === 0 && <p className="px-3 py-3 text-center text-sm text-navy-400">No items found</p>}
              </div>
              <div className="flex flex-wrap gap-2">
                <input type="number" min={0} step="any" className={inp + " w-24"} value={qty} onChange={(e) => setQty(e.target.value)} />
                <select className={inp} value={reason} onChange={(e) => setReason(e.target.value)}>{REASONS.map((r) => <option key={r}>{r}</option>)}</select>
                <Button onClick={submitManual} disabled={!pick}>Log waste</Button>
              </div>
              {pick && <p className="text-xs text-navy-500">Selected: <b>{pick.name}</b> ({pick.quantity} {pick.unit} in stock)</p>}
            </Card>
          </div>

          <div className="grid gap-4 lg:grid-cols-2">
            <Card className="p-5">
              <h3 className="mb-2 text-sm font-semibold text-navy-800">Frequently wasted products</h3>
              {data.top_products.length === 0 ? <EmptyState title="No waste records in this period" /> : (
                <table className="w-full text-left text-sm"><thead className="text-xs uppercase text-navy-400"><tr><th className="py-1">Product</th><th>Times</th><th>Qty</th><th className="text-right">Cost</th></tr></thead>
                  <tbody>{data.top_products.map((p) => <tr key={p.name} className="border-t border-navy-50"><td className="py-1.5 text-navy-800">{p.name}</td><td>{p.count}</td><td>{p.quantity}</td><td className="text-right">{formatPKR(p.cost)}</td></tr>)}</tbody></table>
              )}
            </Card>
            <Card className="p-5">
              <h3 className="mb-2 text-sm font-semibold text-navy-800">Reduction tips</h3>
              <ul className="space-y-2 text-sm text-navy-600">{data.tips.map((t, i) => <li key={i} className="flex gap-2"><span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-brand-500" />{t}</li>)}</ul>
              <h3 className="mb-2 mt-5 text-sm font-semibold text-navy-800">Recent records</h3>
              {data.recent.slice(0, 6).map((r) => <p key={r.id} className="border-t border-navy-50 py-1.5 text-xs text-navy-500">{formatDate(r.created_at)} - {r.product} ({r.quantity} {r.unit}) - {r.reason} - {formatPKR(r.cost)} {r.is_demo && <Badge tone="purple">DEMO</Badge>}</p>)}
            </Card>
          </div>
        </>
      )}
    </div>
  );
}