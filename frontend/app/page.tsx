"use client";
import { useState } from "react";
import Link from "next/link";
import { motion } from "framer-motion";
import {
  AlertTriangle, Boxes, CircleDollarSign, Clock, Info, LayoutGrid, Leaf, PackageMinus, ScanLine, Trash2, Wallet,
} from "lucide-react";
import { api } from "@/lib/api";
import { useApi } from "@/hooks/useApi";
import type { DashboardData, InventoryItem } from "@/types";
import { Badge, Button, Card, EmptyState, ErrorState, Skeleton } from "@/components/ui/primitives";
import { AreaSimple, BarSimple, Donut } from "@/components/dashboard/Charts";
import { cn, formatDate, formatNum, formatPKR } from "@/lib/utils";
import { STATUS } from "@/lib/status";

const RANGES = [["1", "Today"], ["7", "7 Days"], ["30", "30 Days"], ["90", "90 Days"], ["custom", "Custom Range"]] as const;

const TONE = {
  teal: "bg-brand-50 text-brand-600", green: "bg-emerald-50 text-emerald-600", orange: "bg-orange-50 text-orange-600",
  blue: "bg-blue-50 text-blue-600", purple: "bg-purple-50 text-purple-600", red: "bg-red-50 text-red-600",
};

function Section({ title, subtitle, children, className }: { title: string; subtitle?: string; children: React.ReactNode; className?: string }) {
  return (
    <Card className={cn("p-5", className)}>
      <div className="mb-3">
        <h3 className="text-sm font-semibold text-navy-800">{title}</h3>
        {subtitle && <p className="text-xs text-navy-400">{subtitle}</p>}
      </div>
      {children}
    </Card>
  );
}

function ItemRow({ it }: { it: InventoryItem }) {
  const st = STATUS[it.status];
  return (
    <div className="flex items-center justify-between gap-3 border-b border-navy-50 py-2.5 last:border-0">
      <div className="min-w-0">
        <p className="truncate text-sm font-medium text-navy-800">{it.name}</p>
        <p className="text-xs text-navy-400">
          {it.quantity} {it.unit} - {it.location}
          {it.expiry_date ? ` - exp ${formatDate(it.expiry_date)}` : ""}
        </p>
      </div>
      <Badge tone={st?.tone}>{st?.label ?? it.status}</Badge>
    </div>
  );
}

export default function DashboardPage() {
  const [range, setRange] = useState<string>("30");
  const [cs, setCs] = useState("");
  const [ce, setCe] = useState("");
  const [applied, setApplied] = useState<{ start: string; end: string } | null>(null);

  const params = range === "custom" && applied ? { start: applied.start, end: applied.end } : { days: range === "custom" ? 30 : Number(range) };
  const { data, error, loading, reload } = useApi(() => api<DashboardData>("/api/dashboard", { params }), [range, applied]);

  const k = data?.kpis;
  const cards = k ? [
    { label: "Total Grocery Items", value: formatNum(k.total_items), icon: Boxes, tone: TONE.teal },
    { label: "Product Categories", value: formatNum(k.total_categories), icon: LayoutGrid, tone: TONE.blue },
    { label: "Fresh Items", value: formatNum(k.fresh_items), icon: Leaf, tone: TONE.green },
    { label: "Expiring Soon", value: formatNum(k.expiring_soon), icon: Clock, tone: TONE.orange, sub: "within 7 days" },
    { label: "Expired Items", value: formatNum(k.expired_items), icon: AlertTriangle, tone: TONE.red },
    { label: "Low Stock Items", value: formatNum(k.low_stock_items), icon: PackageMinus, tone: TONE.orange, sub: `${k.out_of_stock_items} out of stock` },
    { label: "Total Scans", value: formatNum(k.total_scans), icon: ScanLine, tone: TONE.purple, sub: "selected period" },
    { label: "Est. Grocery Value", value: formatPKR(k.estimated_value), icon: Wallet, tone: TONE.teal, sub: "estimate" },
    { label: "Grocery Spending", value: formatPKR(k.spending), icon: CircleDollarSign, tone: TONE.blue, sub: "selected period" },
    { label: "Food Waste", value: `${k.waste_percentage}%`, icon: Trash2, tone: TONE.red, sub: `${formatPKR(k.waste_cost)} wasted` },
  ] : [];

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 md:flex-row md:items-end md:justify-between">
        <div>
          <h1 className="text-2xl font-bold text-navy-900">Dashboard</h1>
          <p className="text-sm text-navy-400">
            {data ? `${formatDate(data.range.start)} - ${formatDate(data.range.end)}` : "Your grocery intelligence at a glance"}
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-1.5">
          {RANGES.map(([v, l]) => (
            <button key={v} onClick={() => setRange(v)} className={cn("rounded-xl px-3 py-1.5 text-xs font-semibold transition-colors", range === v ? "bg-brand-600 text-white" : "border border-navy-100 bg-white text-navy-500 hover:bg-navy-50")}>{l}</button>
          ))}
        </div>
      </div>

      {range === "custom" && (
        <Card className="flex flex-wrap items-end gap-3 p-4">
          <label className="text-xs font-medium text-navy-500">From<input type="date" value={cs} onChange={(e) => setCs(e.target.value)} className="mt-1 block rounded-lg border border-navy-100 px-3 py-1.5 text-sm" /></label>
          <label className="text-xs font-medium text-navy-500">To<input type="date" value={ce} onChange={(e) => setCe(e.target.value)} className="mt-1 block rounded-lg border border-navy-100 px-3 py-1.5 text-sm" /></label>
          <Button size="sm" disabled={!cs || !ce || cs > ce} onClick={() => setApplied({ start: cs, end: ce })}>Apply</Button>
          {cs && ce && cs > ce && <span className="text-xs text-red-600">Start date must be before end date</span>}
        </Card>
      )}

      {error && <ErrorState message={error} onRetry={reload} />}

      {loading && !data && (
        <div className="grid grid-cols-2 gap-4 md:grid-cols-3 xl:grid-cols-5">
          {Array.from({ length: 10 }).map((_, i) => <Skeleton key={i} className="h-28" />)}
        </div>
      )}

      {data && (
        <>
          {data.meta.has_demo_data && (
            <div className="flex items-start gap-2 rounded-xl border border-purple-200 bg-purple-50 px-4 py-3 text-sm text-purple-800">
              <Info className="mt-0.5 h-4 w-4 shrink-0" />
              <span><b>DEMO DATA:</b> these numbers come from seeded demo records in the database, not from your real groceries. Reset or replace them in Settings.</span>
            </div>
          )}

          <div className="grid grid-cols-2 gap-4 md:grid-cols-3 xl:grid-cols-5">
            {cards.map((c, i) => (
              <motion.div key={c.label} initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: i * 0.04 }}>
                <Card className="p-4">
                  <div className={cn("mb-3 flex h-9 w-9 items-center justify-center rounded-xl", c.tone)}><c.icon className="h-[18px] w-[18px]" /></div>
                  <p className="text-xl font-bold text-navy-900">{c.value}</p>
                  <p className="text-xs font-medium text-navy-500">{c.label}</p>
                  {c.sub && <p className="text-[11px] text-navy-300">{c.sub}</p>}
                </Card>
              </motion.div>
            ))}
          </div>

          <div className="grid gap-4 lg:grid-cols-3">
            <Section title="Weekly Grocery Consumption" subtitle="Units consumed in the selected period" className="lg:col-span-2"><AreaSimple data={data.charts.weekly_consumption} /></Section>
            <Section title="Freshness Distribution" subtitle="Based on expiry dates"><Donut data={data.charts.freshness_distribution} colors={["#22c55e", "#f97316", "#ef4444", "#94a3b8"]} /></Section>
            <Section title="Grocery Spending Trend" subtitle="PKR per period" className="lg:col-span-2"><AreaSimple data={data.charts.spending_trend} color="#3b82f6" /></Section>
            <Section title="Category Distribution" subtitle="Items per category"><Donut data={data.charts.category_distribution} /></Section>
            <Section title="Monthly Grocery Spending" subtitle="Last 90 days, PKR"><BarSimple data={data.charts.monthly_spending} color="#8b5cf6" /></Section>
            <Section title="Expiry Trends" subtitle="Items by days until expiry"><BarSimple data={data.charts.expiry_trends} color="#f97316" /></Section>
            <Section title="Inventory Overview" subtitle="Items by storage location"><BarSimple data={data.charts.inventory_overview} /></Section>
            <Section title="Most Used Products" subtitle="Consumed units in period"><BarSimple data={data.charts.top_products} horizontal color="#14b8a6" /></Section>
            <Section title="Food Waste Analysis" subtitle="Estimated waste cost by category (PKR)"><BarSimple data={data.charts.waste_analysis} horizontal color="#ef4444" /></Section>
          </div>

          <div className="grid gap-4 lg:grid-cols-3">
            <Section title="AI Recommendations" subtitle="Rule-based, from your inventory">
              {data.lists.recommendations.length === 0 ? <EmptyState title="All good" description="No recommendations right now." /> : data.lists.recommendations.map((r, i) => (
                <div key={i} className="mb-2 rounded-xl border border-navy-100 p-3 last:mb-0">
                  <div className="flex items-center gap-2"><Badge tone={r.level === "critical" ? "red" : r.level === "warning" ? "orange" : "blue"}>{r.level}</Badge><p className="text-sm font-semibold text-navy-800">{r.title}</p></div>
                  <p className="mt-1 text-xs text-navy-500">{r.detail}</p>
                </div>
              ))}
            </Section>
            <Section title="Expiring Soon Products">{data.lists.expiring_soon.length ? data.lists.expiring_soon.map((i) => <ItemRow key={i.id} it={i} />) : <EmptyState title="Nothing expiring soon" />}</Section>
            <Section title="Low Stock Alerts">{data.lists.low_stock.length ? data.lists.low_stock.map((i) => <ItemRow key={i.id} it={i} />) : <EmptyState title="Stock levels look fine" />}</Section>
            <Section title="Recently Added Items">{data.lists.recent_items.length ? data.lists.recent_items.map((i) => <ItemRow key={i.id} it={i} />) : <EmptyState title="No items yet" />}</Section>
            <Section title="Recent AI Scans" subtitle="From the AI scanner">
              {data.lists.recent_scans.length ? data.lists.recent_scans.map((s) => (
                <div key={s.id} className="flex items-center justify-between border-b border-navy-50 py-2.5 text-sm last:border-0">
                  <div><p className="font-medium text-navy-800">{s.detected_count} items - {s.source}</p><p className="text-xs text-navy-400">{formatDate(s.created_at)} - {Math.round(s.avg_confidence * 100)}% avg</p></div>
                  {s.is_demo && <Badge tone="purple">DEMO</Badge>}
                </div>
              )) : <EmptyState title="No scans yet" />}
            </Section>
            <Section title="Quick Actions">
              <div className="grid grid-cols-2 gap-2">
                {[["New scan", "/scanner"], ["Inventory", "/inventory"], ["Barcode", "/barcode"], ["Shopping list", "/shopping-list"]].map(([l, h]) => (
                  <Link key={h} href={h} className="rounded-xl border border-navy-100 px-3 py-3 text-center text-sm font-medium text-navy-600 hover:border-brand-300 hover:bg-brand-50">{l}</Link>
                ))}
              </div>
            </Section>
            <Section title="Grocery Purchase History" className="lg:col-span-2">
              {data.lists.purchase_history.map((p) => (
                <div key={p.id} className="flex items-center justify-between border-b border-navy-50 py-2 text-sm last:border-0">
                  <div><p className="font-medium text-navy-800">{p.product}</p><p className="text-xs text-navy-400">{p.store} - {formatDate(p.purchased_at)}</p></div>
                  <span className="font-semibold text-navy-700">{formatPKR(p.total)}</span>
                </div>
              ))}
            </Section>
            <Section title="Recent Activity">
              {data.lists.recent_activity.map((a) => (
                <div key={a.id} className="border-b border-navy-50 py-2 text-sm last:border-0">
                  <p className="text-navy-700"><span className="font-semibold capitalize">{a.type}</span> - {a.product}</p>
                  <p className="text-xs text-navy-400">{a.quantity} - {formatDate(a.created_at)}</p>
                </div>
              ))}
            </Section>
          </div>
        </>
      )}
    </div>
  );
}