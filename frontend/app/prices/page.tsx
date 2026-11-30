"use client";
import { useEffect, useState } from "react";
import { Info } from "lucide-react";
import { api } from "@/lib/api";
import { useApi } from "@/hooks/useApi";
import type { PriceHistory, PricesResponse, Product } from "@/types";
import { Badge, Button, Card, EmptyState, ErrorState, Skeleton } from "@/components/ui/primitives";
import { AreaSimple, BarSimple, Donut } from "@/components/dashboard/Charts";
import ProductPicker from "@/components/ui/ProductPicker";
import { useToast } from "@/components/ui/toast";
import { cn, formatDate, formatPKR } from "@/lib/utils";

const inp = "rounded-xl border border-navy-100 bg-white px-3 py-2 text-sm text-navy-700 outline-none focus:border-brand-400";

export default function PricesPage() {
  const toast = useToast();
  const [days, setDays] = useState("90");
  const { data, error, loading, reload } = useApi(() => api<PricesResponse>("/api/prices", { params: { days } }), [days]);
  const [budget, setBudget] = useState("");
  const [prod, setProd] = useState<Product | null>(null);
  const [hist, setHist] = useState<PriceHistory | null>(null);
  useEffect(() => { if (data) setBudget(data.budget.monthly_budget ? String(data.budget.monthly_budget) : ""); }, [data]);

  async function saveBudget() {
    const v = budget.trim() === "" ? 0 : Number(budget);
    if (!(v >= 0)) { toast.push("error", "Budget must be 0 or more"); return; }
    try { await api("/api/prices/budget", { method: "PUT", body: JSON.stringify({ monthly_budget: v }) }); toast.push("success", "Budget saved"); reload(); }
    catch (e) { toast.push("error", (e as Error).message); }
  }
  async function choose(p: Product) {
    setProd(p);
    try { setHist(await api<PriceHistory>(`/api/prices/product/${p.id}`)); } catch (e) { setHist(null); toast.push("error", (e as Error).message); }
  }

  const b = data?.budget;
  const tone = b?.status === "over" ? "red" : b?.status === "warning" ? "amber" : "green";
  return (
    <div className="space-y-5">
      <div className="flex flex-col gap-3 md:flex-row md:items-end md:justify-between">
        <div>
          <h1 className="text-2xl font-bold text-navy-900">Price Intelligence</h1>
          <p className="text-sm text-navy-400">Your purchase prices, spending by category and store, price changes and monthly budget.</p>
        </div>
        <div className="flex gap-1.5">
          {[["30", "30 days"], ["90", "90 days"], ["180", "180 days"]].map(([v, l]) => (
            <button key={v} onClick={() => setDays(v)} className={cn("rounded-xl px-3 py-1.5 text-xs font-semibold", days === v ? "bg-brand-600 text-white" : "border border-navy-100 bg-white text-navy-500 hover:bg-navy-50")}>{l}</button>
          ))}
        </div>
      </div>
      {data && <div className="flex items-start gap-2 rounded-xl border border-navy-100 bg-white px-4 py-3 text-xs text-navy-500"><Info className="mt-0.5 h-4 w-4 shrink-0" /><span>{data.note}</span></div>}
      {error && <ErrorState message={error} onRetry={reload} />}
      {loading && !data && <Skeleton className="h-64" />}
      {data && b && (
        <>
          <div className="grid gap-4 lg:grid-cols-3">
            <Card className="p-5"><p className="text-2xl font-bold text-navy-900">{formatPKR(data.total_spent)}</p><p className="text-xs text-navy-500">Spent in the last {data.period_days} days</p></Card>
            <Card className="space-y-2 p-5 lg:col-span-2">
              <div className="flex items-center justify-between"><h3 className="text-sm font-semibold text-navy-800">Monthly budget</h3>{b.status !== "not_set" && <Badge tone={tone}>{b.status === "over" ? "Over budget" : b.status === "warning" ? "Near limit" : "On track"}</Badge>}</div>
              <div className="flex flex-wrap gap-2">
                <input type="number" min={0} className={inp + " w-40"} placeholder="Budget in PKR" value={budget} onChange={(e) => setBudget(e.target.value)} />
                <Button onClick={saveBudget}>Save budget</Button>
              </div>
              {b.status === "not_set" ? <p className="text-xs text-navy-400">Set a budget to track this month. Spent so far: {formatPKR(b.spent_this_month)}.</p> : (
                <>
                  <div className="h-2.5 overflow-hidden rounded-full bg-navy-100"><div className={cn("h-full rounded-full", b.status === "over" ? "bg-red-500" : b.status === "warning" ? "bg-amber-500" : "bg-emerald-500")} style={{ width: `${Math.min(100, b.percent)}%` }} /></div>
                  <p className="text-xs text-navy-500">{formatPKR(b.spent_this_month)} of {formatPKR(b.monthly_budget)} used ({b.percent}%) - {b.remaining >= 0 ? `${formatPKR(b.remaining)} left` : `${formatPKR(-b.remaining)} over`}</p>
                </>
              )}
            </Card>
          </div>
          <div className="grid gap-4 lg:grid-cols-3">
            <Card className="p-5"><h3 className="mb-3 text-sm font-semibold text-navy-800">Spending by category</h3><Donut data={data.by_category} /></Card>
            <Card className="p-5"><h3 className="mb-3 text-sm font-semibold text-navy-800">Spending by store</h3><BarSimple data={data.by_store} horizontal color="#3b82f6" /></Card>
            <Card className="p-5"><h3 className="mb-3 text-sm font-semibold text-navy-800">Monthly spending</h3><BarSimple data={data.monthly} color="#8b5cf6" /></Card>
          </div>
          <div className="grid gap-4 lg:grid-cols-2">
            <Card className="p-5">
              <h3 className="mb-2 text-sm font-semibold text-navy-800">Top products by spend</h3>
              {data.top_products.length === 0 ? <EmptyState title="No purchases in this period" /> : (
                <table className="w-full text-left text-sm"><thead className="text-xs uppercase text-navy-400"><tr><th className="py-1">Product</th><th>Buys</th><th className="text-right">Spent</th></tr></thead>
                  <tbody>{data.top_products.map((p) => <tr key={p.name} className="border-t border-navy-50"><td className="py-1.5 text-navy-800">{p.name}</td><td>{p.purchases}</td><td className="text-right">{formatPKR(p.spent)}</td></tr>)}</tbody></table>
              )}
            </Card>
            <Card className="p-5">
              <h3 className="mb-2 text-sm font-semibold text-navy-800">Biggest price changes (last 180 days)</h3>
              {data.price_changes.length === 0 ? <EmptyState title="Not enough repeat purchases yet" /> : data.price_changes.map((c) => (
                <div key={c.product_id} className="flex items-center justify-between border-t border-navy-50 py-1.5 text-sm">
                  <span className="min-w-0 truncate text-navy-800">{c.name}</span>
                  <span className="shrink-0 text-xs text-navy-500">{formatPKR(c.first)} to {formatPKR(c.last)} <Badge tone={c.change_pct > 0 ? "red" : "green"}>{c.change_pct > 0 ? "+" : ""}{c.change_pct}%</Badge></span>
                </div>
              ))}
            </Card>
          </div>
          <Card className="space-y-3 p-5">
            <h3 className="text-sm font-semibold text-navy-800">Price history of a product</h3>
            <ProductPicker value={prod} onChange={choose} />
            {hist && (hist.history.length === 0 ? <p className="text-sm text-navy-400">No purchase records for {hist.product.name}. Catalog estimate: {formatPKR(hist.product.est_market_price)} / {hist.product.unit}.</p> : (
              <>
                <AreaSimple data={hist.history.map((h) => ({ label: formatDate(h.date), value: h.unit_price }))} color="#3b82f6" />
                <p className="text-xs text-navy-400">Unit price in PKR per {hist.product.unit}. Latest: {formatPKR(hist.history[hist.history.length - 1].unit_price)}.</p>
              </>
            ))}
          </Card>
        </>
      )}
    </div>
  );
}