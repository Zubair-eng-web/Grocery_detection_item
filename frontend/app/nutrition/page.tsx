"use client";
import { useMemo, useState } from "react";
import { Info } from "lucide-react";
import { api } from "@/lib/api";
import { useApi } from "@/hooks/useApi";
import type { NutriFood, NutriFoods, NutriInventory } from "@/types";
import { Card, EmptyState, ErrorState, Skeleton } from "@/components/ui/primitives";
import { cn } from "@/lib/utils";

const BARS: [keyof NutriFood, string, string, number][] = [["kcal", "Calories (kcal)", "bg-orange-500", 900], ["protein", "Protein (g)", "bg-blue-500", 40], ["carbs", "Carbs (g)", "bg-amber-500", 100], ["fat", "Fat (g)", "bg-red-500", 100]];

export default function NutritionPage() {
  const foods = useApi(() => api<NutriFoods>("/api/nutrition/foods"), []);
  const inv = useApi(() => api<NutriInventory>("/api/nutrition/inventory"), []);
  const [q, setQ] = useState("");
  const [sel, setSel] = useState<string[]>([]);
  const list = useMemo(() => (foods.data?.items ?? []).filter((f) => f.name.toLowerCase().includes(q.toLowerCase())), [foods.data, q]);
  const chosen = (foods.data?.items ?? []).filter((f) => sel.includes(f.key));
  const toggle = (k: string) => setSel((s) => (s.includes(k) ? s.filter((x) => x !== k) : s.length >= 3 ? s : [...s, k]));
  const s = inv.data?.summary;

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-bold text-navy-900">Nutrition Intelligence</h1>
        <p className="text-sm text-navy-400">Approximate calories and macros for common foods, compare up to 3, and a rough overview of your inventory.</p>
      </div>
      {foods.data && <div className="flex items-start gap-2 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800"><Info className="mt-0.5 h-4 w-4 shrink-0" /><span>{foods.data.basis}</span></div>}
      {foods.error && <ErrorState message={foods.error} onRetry={foods.reload} />}
      {foods.loading && !foods.data && <Skeleton className="h-64" />}

      {s && (
        <Card className="space-y-3 p-5">
          <h3 className="text-sm font-semibold text-navy-800">Inventory energy overview (rough estimate)</h3>
          <div className="grid grid-cols-2 gap-3 md:grid-cols-5">
            {[["Energy", `${s.kcal.toLocaleString()} kcal`], ["About", `${s.days_of_energy} days (1 adult, 2000 kcal/day)`], ["Protein", `${s.protein_g} g`], ["Carbs", `${s.carbs_g} g`], ["Fat", `${s.fat_g} g`]].map(([l, v]) => (
              <div key={l}><p className="text-lg font-bold text-navy-900">{v}</p><p className="text-xs text-navy-500">{l}</p></div>
            ))}
          </div>
          <p className="text-xs text-navy-400">Based on {s.estimated_items} of {s.total_items} in-stock items. {inv.data && inv.data.unknown.length > 0 && `Not counted (weight or nutrition unknown): ${inv.data.unknown.slice(0, 6).join(", ")}${inv.data.unknown.length > 6 ? "..." : ""}.`}</p>
          {inv.data && inv.data.items.length > 0 && (
            <table className="w-full text-left text-sm"><thead className="text-xs uppercase text-navy-400"><tr><th className="py-1">Top energy items</th><th>Weight</th><th className="text-right">kcal</th></tr></thead>
              <tbody>{inv.data.items.slice(0, 6).map((i) => <tr key={i.id} className="border-t border-navy-50"><td className="py-1.5 text-navy-800">{i.name}</td><td>{i.grams} g</td><td className="text-right">{i.kcal.toLocaleString()}</td></tr>)}</tbody></table>
          )}
        </Card>
      )}

      {chosen.length > 0 && (
        <div className="grid gap-3 md:grid-cols-3">
          {chosen.map((f) => (
            <Card key={f.key} className="space-y-2 p-4">
              <p className="font-semibold text-navy-800">{f.name}</p><p className="text-[11px] text-navy-400">per 100 g</p>
              {BARS.map(([k, label, color, max]) => (
                <div key={k}>
                  <div className="flex justify-between text-xs text-navy-500"><span>{label}</span><b className="text-navy-800">{f[k]}</b></div>
                  <div className="h-1.5 overflow-hidden rounded-full bg-navy-100"><div className={cn("h-full rounded-full", color)} style={{ width: `${Math.min(100, (Number(f[k]) / max) * 100)}%` }} /></div>
                </div>
              ))}
            </Card>
          ))}
        </div>
      )}

      {foods.data && (
        <Card className="overflow-hidden">
          <div className="flex items-center justify-between gap-2 border-b border-navy-100 p-3">
            <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search foods" className="w-full max-w-xs rounded-xl border border-navy-100 px-3 py-2 text-sm outline-none focus:border-brand-400" />
            <span className="text-xs text-navy-400">Tick up to 3 foods to compare ({sel.length}/3)</span>
          </div>
          {list.length === 0 ? <EmptyState title="No foods match" /> : (
            <div className="max-h-[480px] overflow-auto">
              <table className="w-full text-left text-sm">
                <thead className="sticky top-0 bg-navy-50 text-xs uppercase text-navy-400"><tr><th className="px-4 py-2">Compare</th><th className="px-4 py-2">Food (per 100 g)</th><th className="px-4 py-2">kcal</th><th className="px-4 py-2">Protein</th><th className="px-4 py-2">Carbs</th><th className="px-4 py-2">Fat</th></tr></thead>
                <tbody>{list.map((f) => (
                  <tr key={f.key} className="border-t border-navy-50 hover:bg-navy-50/40">
                    <td className="px-4 py-1.5"><input type="checkbox" className="h-4 w-4" checked={sel.includes(f.key)} onChange={() => toggle(f.key)} /></td>
                    <td className="px-4 py-1.5 font-medium text-navy-800">{f.name}</td><td className="px-4 py-1.5">{f.kcal}</td><td className="px-4 py-1.5">{f.protein} g</td><td className="px-4 py-1.5">{f.carbs} g</td><td className="px-4 py-1.5">{f.fat} g</td>
                  </tr>))}</tbody>
              </table>
            </div>
          )}
        </Card>
      )}
    </div>
  );
}