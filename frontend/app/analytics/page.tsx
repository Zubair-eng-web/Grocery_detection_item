"use client";
import { useState } from "react";
import { Download, Info, Printer } from "lucide-react";
import { API_BASE, api } from "@/lib/api";
import { useApi } from "@/hooks/useApi";
import type { AnalyticsResponse, Metric } from "@/types";
import { Badge, Button, Card, EmptyState, ErrorState, Skeleton } from "@/components/ui/primitives";
import { AreaSimple, BarSimple } from "@/components/dashboard/Charts";
import type { Tone } from "@/lib/status";
import { cn, formatDate, formatNum, formatPKR } from "@/lib/utils";

const RANGES = [["7", "7 Days"], ["30", "30 Days"], ["90", "90 Days"], ["365", "1 Year"], ["custom", "Custom Range"]] as const;
const CARDS: { key: keyof AnalyticsResponse["metrics"]; label: string; money: boolean; badWhenUp: boolean | null }[] = [
  { key: "spending", label: "Grocery spending", money: true, badWhenUp: true },
  { key: "purchases", label: "Purchases", money: false, badWhenUp: null },
  { key: "waste_cost", label: "Estimated waste cost", money: true, badWhenUp: true },
  { key: "waste_records", label: "Waste records", money: false, badWhenUp: true },
  { key: "consumed_units", label: "Units consumed", money: false, badWhenUp: null },
  { key: "scans", label: "AI scans", money: false, badWhenUp: null },
];
const MAX_DAYS = 366;

function Delta({ m, badWhenUp }: { m: Metric; badWhenUp: boolean | null }) {
  if (m.change_pct === null) return <Badge>{m.current > 0 ? "No earlier data" : "No data"}</Badge>;
  const up = m.change_pct > 0;
  const tone: Tone = m.change_pct === 0 || badWhenUp === null ? "blue" : up === badWhenUp ? "red" : "green";
  return <Badge tone={tone}>{up ? "+" : ""}{m.change_pct}% vs previous</Badge>;
}

export default function AnalyticsPage() {
  const [range, setRange] = useState<string>("30");
  const [cs, setCs] = useState("");
  const [ce, setCe] = useState("");
  const [applied, setApplied] = useState<{ start: string; end: string } | null>(null);
  const spanDays = cs && ce ? Math.round((new Date(ce).getTime() - new Date(cs).getTime()) / 86400000) + 1 : 0;
  const customErr = cs && ce ? (cs > ce ? "Start date must be before end date" : spanDays > MAX_DAYS ? `Maximum range is ${MAX_DAYS} days` : null) : null;

  const params = range === "custom" ? (applied ? { start: applied.start, end: applied.end } : { days: 30 }) : { days: Number(range) };
  const { data, error, loading, reload } = useApi(() => api<AnalyticsResponse>("/api/analytics", { params }), [range, applied]);

  const qs = data ? `start=${data.range.start}&end=${data.range.end}` : "";
  const exp = (kind: string) => `${API_BASE}/api/analytics/export/csv?kind=${kind}&${qs}`;

  return (
    <div className="space-y-5">
      <div className="flex flex-col gap-3 md:flex-row md:items-end md:justify-between">
        <div>
          <h1 className="text-2xl font-bold text-navy-900">Analytics and Reports</h1>
          <p className="text-sm text-navy-400">
            {data ? `${formatDate(data.range.start)} - ${formatDate(data.range.end)} (${data.range.days} days), compared with ${formatDate(data.previous.start)} - ${formatDate(data.previous.end)}` : "Compare periods, export data and print a report"}
          </p>
        </div>
        <div className="no-print flex flex-wrap items-center gap-1.5">
          {RANGES.map(([v, l]) => (
            <button key={v} onClick={() => setRange(v)} className={cn("rounded-xl px-3 py-1.5 text-xs font-semibold", range === v ? "bg-brand-600 text-white" : "border border-navy-100 bg-white text-navy-500 hover:bg-navy-50")}>{l}</button>
          ))}
          <Button size="sm" variant="outline" onClick={() => window.print()} disabled={!data}><Printer className="h-3.5 w-3.5" />Print report</Button>
        </div>
      </div>

      {range === "custom" && (
        <Card className="no-print flex flex-wrap items-end gap-3 p-4">
          <label className="text-xs font-medium text-navy-500">From<input type="date" value={cs} onChange={(e) => setCs(e.target.value)} className="mt-1 block rounded-lg border border-navy-100 px-3 py-1.5 text-sm" /></label>
          <label className="text-xs font-medium text-navy-500">To<input type="date" value={ce} onChange={(e) => setCe(e.target.value)} className="mt-1 block rounded-lg border border-navy-100 px-3 py-1.5 text-sm" /></label>
          <Button size="sm" disabled={!cs || !ce || !!customErr} onClick={() => setApplied({ start: cs, end: ce })}>Apply</Button>
          {customErr && <span className="text-xs text-red-600">{customErr}</span>}
        </Card>
      )}

      {error && <ErrorState message={error} onRetry={reload} />}
      {loading && !data && <Skeleton className="h-64" />}
      {data && (
        <>
          <div className="flex items-start gap-2 rounded-xl border border-navy-100 bg-white px-4 py-3 text-xs text-navy-500"><Info className="mt-0.5 h-4 w-4 shrink-0" /><span>{data.basis}</span></div>

          <div className="grid grid-cols-2 gap-3 md:grid-cols-3">
            {CARDS.map((c) => {
              const m = data.metrics[c.key];
              const f = (n: number) => (c.money ? formatPKR(n) : formatNum(Math.round(n * 10) / 10));
              return (
                <Card key={c.key} className="space-y-1 p-4">
                  <p className="text-xs font-medium text-navy-500">{c.label}</p>
                  <p className="text-2xl font-bold text-navy-900">{f(m.current)}</p>
                  <p className="text-xs text-navy-400">Previous: {f(m.previous)}</p>
                  <Delta m={m} badWhenUp={c.badWhenUp} />
                </Card>
              );
            })}
          </div>

          <div className="grid gap-4 lg:grid-cols-3">
            <Card className="p-5 lg:col-span-2"><h3 className="mb-3 text-sm font-semibold text-navy-800">Spending trend (PKR)</h3><AreaSimple data={data.spending_trend} color="#3b82f6" /></Card>
            <Card className="p-5"><h3 className="mb-3 text-sm font-semibold text-navy-800">Waste cost by category (PKR)</h3><BarSimple data={data.waste_by_category} horizontal color="#ef4444" /></Card>
          </div>

          <div className="grid gap-4 lg:grid-cols-2">
            <Card className="p-5">
              <h3 className="mb-2 text-sm font-semibold text-navy-800">Category spending vs previous period</h3>
              {data.category_compare.length === 0 ? <EmptyState title="No purchases in either period" /> : (
                <table className="w-full text-left text-sm">
                  <thead className="text-xs uppercase text-navy-400"><tr><th className="py-1">Category</th><th>This</th><th>Previous</th><th className="text-right">Change</th></tr></thead>
                  <tbody>{data.category_compare.map((c) => (
                    <tr key={c.label} className="border-t border-navy-50">
                      <td className="py-1.5 text-navy-800">{c.label}</td><td>{formatPKR(c.current)}</td><td>{formatPKR(c.previous)}</td>
                      <td className="text-right">{c.change_pct === null ? "-" : <Badge tone={c.change_pct > 0 ? "red" : c.change_pct < 0 ? "green" : "gray"}>{c.change_pct > 0 ? "+" : ""}{c.change_pct}%</Badge>}</td>
                    </tr>))}</tbody>
                </table>
              )}
            </Card>
            <Card className="p-5">
              <h3 className="mb-2 text-sm font-semibold text-navy-800">Top products by spend</h3>
              {data.top_products.length === 0 ? <EmptyState title="No purchases in this period" /> : (
                <table className="w-full text-left text-sm">
                  <thead className="text-xs uppercase text-navy-400"><tr><th className="py-1">Product</th><th>Qty</th><th className="text-right">Spent</th></tr></thead>
                  <tbody>{data.top_products.map((p) => <tr key={p.name} className="border-t border-navy-50"><td className="py-1.5 text-navy-800">{p.name}</td><td>{p.quantity}</td><td className="text-right">{formatPKR(p.spent)}</td></tr>)}</tbody>
                </table>
              )}
            </Card>
          </div>

          <Card className="no-print space-y-3 p-5">
            <h3 className="text-sm font-semibold text-navy-800">Export CSV</h3>
            <p className="text-xs text-navy-400">Spending, waste and consumption use the selected date range. The inventory file is a snapshot of today.</p>
            <div className="flex flex-wrap gap-2">
              {[["spending", "Spending"], ["waste", "Waste"], ["consumption", "Consumption"], ["inventory", "Inventory snapshot"]].map(([k, l]) => (
                <a key={k} href={exp(k)}><Button variant="outline"><Download className="h-4 w-4" />{l}</Button></a>
              ))}
            </div>
          </Card>
          <p className="text-[11px] text-navy-300">Report generated {formatDate(data.generated_at)} by FreshScan AI. Demo records are included and marked DEMO in exports.</p>
        </>
      )}
    </div>
  );
}