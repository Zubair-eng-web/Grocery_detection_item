"use client";
/* eslint-disable @next/next/no-img-element */
import { useMemo, useState } from "react";
import { Download, Eye, EyeOff, Plus, RefreshCw, Save, Trash2 } from "lucide-react";
import { API_BASE, api } from "@/lib/api";
import { useApi } from "@/hooks/useApi";
import type { Category, DetResult, ScanDetail } from "@/types";
import { Badge, Button, Card, EmptyState, ErrorState, Skeleton } from "@/components/ui/primitives";
import ConfirmDialog from "@/components/ui/confirm-dialog";
import { useToast } from "@/components/ui/toast";
import { cn, formatDate } from "@/lib/utils";

const sel = "rounded-lg border border-navy-100 bg-white px-2 py-1.5 text-sm text-navy-700 outline-none focus:border-brand-400 disabled:bg-navy-50";
const LOCATIONS = ["Refrigerator", "Freezer", "Pantry", "Kitchen Cabinet", "Other"];

function ResultRow({ r, cats, onPatch }: { r: DetResult; cats: Category[]; onPatch: (id: number, body: Record<string, string>) => void }) {
  const [label, setLabel] = useState(r.label);
  const locked = r.status === "confirmed";
  const rejected = r.status === "rejected";
  return (
    <tr className={cn("border-b border-navy-50 last:border-0", rejected && "opacity-50")}>
      <td className="px-3 py-2">
        <input className={sel + " w-36"} value={label} disabled={locked} onChange={(e) => setLabel(e.target.value)}
          onBlur={() => { const v = label.trim(); if (v !== r.label && v.length >= 2) onPatch(r.id, { label: v }); else setLabel(r.label); }} />
      </td>
      <td className="px-3 py-2">
        <select className={sel} value={r.category ?? ""} disabled={locked} onChange={(e) => onPatch(r.id, { category: e.target.value })}>
          <option value="" disabled>Select category</option>
          {cats.map((c) => <option key={c.id} value={c.name}>{c.name}</option>)}
        </select>
      </td>
      <td className="px-3 py-2 text-sm text-navy-600">{r.is_manual ? <Badge>Manual</Badge> : r.confidence === null ? <Badge tone="purple">AI est.</Badge> : `${Math.round((r.confidence ?? 0) * 100)}%`}</td>
      <td className="px-3 py-2"><Badge tone={locked ? "blue" : rejected ? "red" : "green"}>{locked ? "Saved" : rejected ? "Removed" : r.is_manual ? "Manual" : "Detected"}</Badge></td>
      <td className="px-3 py-2 text-right">
        {!locked && (
          <button className="rounded-lg p-1.5 text-navy-400 hover:bg-navy-50" title={rejected ? "Restore" : "Remove false detection"}
            onClick={() => onPatch(r.id, { status: rejected ? "detected" : "rejected" })}>
            {rejected ? <Eye className="h-4 w-4" /> : <EyeOff className="h-4 w-4" />}
          </button>
        )}
      </td>
    </tr>
  );
}

export default function ScanReview({ scanId, onDeleted }: { scanId: number; onDeleted: () => void }) {
  const toast = useToast();
  const { data, error, loading, reload } = useApi(() => api<ScanDetail>(`/api/detection/sessions/${scanId}`), [scanId]);
  const cats = useApi(() => api<Category[]>("/api/categories"), []);
  const [ver, setVer] = useState(0);
  const [showOrig, setShowOrig] = useState(false);
  const [qty, setQty] = useState<Record<string, string>>({});
  const [location, setLocation] = useState("Refrigerator");
  const [saving, setSaving] = useState(false);
  const [thr, setThr] = useState(0.5);
  const [mode, setMode] = useState("yolo");
  const [rescanning, setRescanning] = useState(false);
  const [confirmDel, setConfirmDel] = useState(false);
  const [mLabel, setMLabel] = useState("");
  const [mCat, setMCat] = useState("");
  const [mCount, setMCount] = useState(1);

  const catList = cats.data ?? [];
  const refresh = () => { setVer((v) => v + 1); reload(); };

  const groups = useMemo(() => {
    const m = new Map<string, { key: string; label: string; category: string | null; ids: number[] }>();
    for (const r of data?.results ?? []) {
      if (r.status !== "detected") continue;
      const key = `${r.label.toLowerCase()}|${r.category ?? ""}`;
      const g = m.get(key) ?? { key, label: r.label, category: r.category, ids: [] };
      g.ids.push(r.id);
      m.set(key, g);
    }
    return Array.from(m.values());
  }, [data]);

  const qtyOf = (g: { key: string; ids: number[] }) => Number(qty[g.key] ?? g.ids.length);
  const missingCat = groups.some((g) => !g.category);
  const badQty = groups.some((g) => !(qtyOf(g) > 0));

  async function patch(id: number, body: Record<string, string>) {
    try { await api(`/api/detection/results/${id}`, { method: "PATCH", body: JSON.stringify(body) }); }
    catch (e) { toast.push("error", (e as Error).message); }
    refresh();
  }
  async function addManual() {
    if (mLabel.trim().length < 2) { toast.push("error", "Enter a product name (at least 2 characters)"); return; }
    try {
      await api(`/api/detection/sessions/${scanId}/results`, { method: "POST", body: JSON.stringify({ label: mLabel.trim(), category: mCat || null, count: mCount }) });
      setMLabel(""); setMCount(1); refresh();
    } catch (e) { toast.push("error", (e as Error).message); }
  }
  async function save() {
    setSaving(true);
    try {
      const res = await api<{ saved: unknown[] }>(`/api/detection/sessions/${scanId}/save-to-inventory`, {
        method: "POST",
        body: JSON.stringify({ location, items: groups.map((g) => ({ label: g.label, category: g.category, quantity: qtyOf(g), result_ids: g.ids })) }),
      });
      toast.push("success", `${res.saved.length} item(s) added to inventory`);
      setQty({}); refresh();
    } catch (e) { toast.push("error", (e as Error).message); }
    finally { setSaving(false); }
  }
  async function rescan() {
    setRescanning(true);
    try { await api(`/api/detection/sessions/${scanId}/rescan`, { method: "POST", params: { threshold: thr, mode }, timeoutMs: 180000 }); toast.push("success", "Re-scan complete"); refresh(); }
    catch (e) { toast.push("error", (e as Error).message); }
    finally { setRescanning(false); }
  }
  async function remove() {
    setConfirmDel(false);
    try { await api(`/api/detection/sessions/${scanId}`, { method: "DELETE" }); toast.push("success", "Scan deleted"); onDeleted(); }
    catch (e) { toast.push("error", (e as Error).message); }
  }

  if (error) return <ErrorState message={error} onRetry={reload} />;
  if (loading && !data) return <Skeleton className="h-80" />;
  if (!data) return null;
  const hasImages = data.images.length > 0;

  return (
    <div className="space-y-4">
      <Card className="flex flex-wrap items-center justify-between gap-3 p-4">
        <div>
          <h2 className="text-lg font-bold text-navy-900">Scan #{data.id} {data.is_demo && <Badge tone="purple">DEMO</Badge>}</h2>
          <p className="text-xs text-navy-400">{formatDate(data.created_at)} - {data.source} - model: {data.model_name} - {data.detected_count} active detections</p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <label className="flex items-center gap-1 text-xs text-navy-500">Threshold
            <input type="number" min={0.1} max={0.95} step={0.05} value={thr} onChange={(e) => setThr(Number(e.target.value))} className={sel + " w-20"} />
          </label>
          <select className={sel} value={mode} onChange={(e) => setMode(e.target.value)} title="Detection engine"><option value="yolo">Local YOLO</option><option value="combined">YOLO + Gemini</option><option value="gemini">Gemini only</option></select>
          <Button size="sm" variant="outline" onClick={rescan} disabled={rescanning || !hasImages}><RefreshCw className={cn("h-3.5 w-3.5", rescanning && "animate-spin")} />Re-scan</Button>
          <a href={`${API_BASE}/api/detection/sessions/${data.id}/export.csv`}><Button size="sm" variant="outline"><Download className="h-3.5 w-3.5" />Export CSV</Button></a>
          <Button size="sm" variant="danger" onClick={() => setConfirmDel(true)}><Trash2 className="h-3.5 w-3.5" />Delete</Button>
        </div>
      </Card>

      {data.status === "no_model" && (
        <div className="rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800">
          The selected AI engine was unavailable or returned an error for this scan, so nothing was detected automatically. You can add items manually below. Set up the model with scripts\install_ai.ps1 and scripts\download_model.ps1, then press Re-scan.
        </div>
      )}

      <div className="grid gap-4 lg:grid-cols-5">
        <Card className="space-y-3 p-4 lg:col-span-3">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold text-navy-800">{showOrig ? "Original image" : "Annotated image"}</h3>
            <Button size="sm" variant="ghost" onClick={() => setShowOrig((s) => !s)}>{showOrig ? "Show boxes" : "Show original"}</Button>
          </div>
          {!hasImages ? <EmptyState title="No images stored" description="Demo scans have no images." /> : data.images.map((im) => (
            <img key={im.id} src={`${API_BASE}${showOrig ? im.original_url : im.annotated_url}?v=${ver}`} alt={`Scan image ${im.id}`} className="w-full rounded-xl border border-navy-100" loading="lazy" />
          ))}
          <p className="text-xs text-navy-400">Boxes come from an AI model and can be wrong. Remove false detections and correct names before saving.</p>
        </Card>

        <div className="space-y-4 lg:col-span-2">
          <Card className="overflow-hidden">
            <div className="border-b border-navy-100 px-4 py-3 text-sm font-semibold text-navy-800">Detections ({data.results.length})</div>
            {data.results.length === 0 ? <EmptyState title="Nothing detected" description="Lower the threshold and re-scan, or add items manually." /> : (
              <div className="max-h-96 overflow-auto">
                <table className="w-full text-left text-sm">
                  <thead className="sticky top-0 bg-navy-50 text-xs uppercase text-navy-400"><tr><th className="px-3 py-2">Product</th><th className="px-3 py-2">Category</th><th className="px-3 py-2">Conf.</th><th className="px-3 py-2">Status</th><th /></tr></thead>
                  <tbody>{data.results.map((r) => <ResultRow key={`${r.id}-${ver}`} r={r} cats={catList} onPatch={patch} />)}</tbody>
                </table>
              </div>
            )}
          </Card>

          <Card className="space-y-2 p-4">
            <h3 className="text-sm font-semibold text-navy-800">Add item manually</h3>
            <div className="flex flex-wrap gap-2">
              <input className={sel + " min-w-[120px] flex-1"} placeholder="Product name" value={mLabel} onChange={(e) => setMLabel(e.target.value)} />
              <select className={sel} value={mCat} onChange={(e) => setMCat(e.target.value)}><option value="">Category (auto)</option>{catList.map((c) => <option key={c.id} value={c.name}>{c.name}</option>)}</select>
              <input type="number" min={1} max={50} className={sel + " w-16"} value={mCount} onChange={(e) => setMCount(Math.min(50, Math.max(1, Number(e.target.value) || 1)))} />
              <Button size="sm" onClick={addManual}><Plus className="h-3.5 w-3.5" />Add</Button>
            </div>
          </Card>

          <Card className="space-y-3 p-4">
            <h3 className="text-sm font-semibold text-navy-800">Save to inventory</h3>
            {groups.length === 0 ? <p className="text-sm text-navy-400">No active detections to save.</p> : (
              <>
                {groups.map((g) => (
                  <div key={g.key} className="flex items-center justify-between gap-2 text-sm">
                    <span className="min-w-0 truncate text-navy-700">{g.label} <span className="text-xs text-navy-400">({g.category ?? "no category"})</span></span>
                    <input type="number" min={0} step="any" className={sel + " w-20"} value={qty[g.key] ?? String(g.ids.length)} onChange={(e) => setQty((q) => ({ ...q, [g.key]: e.target.value }))} />
                  </div>
                ))}
                <select className={sel + " w-full"} value={location} onChange={(e) => setLocation(e.target.value)}>{LOCATIONS.map((l) => <option key={l}>{l}</option>)}</select>
                {missingCat && <p className="text-xs text-red-600">Choose a category for every item before saving.</p>}
                {badQty && <p className="text-xs text-red-600">Quantities must be greater than zero.</p>}
                <Button className="w-full" onClick={save} disabled={saving || missingCat || badQty}><Save className="h-4 w-4" />{saving ? "Saving..." : "Save to inventory"}</Button>
                <p className="text-[11px] text-navy-400">Quantity is the number of detected objects. Adjust it if your product is sold by weight.</p>
              </>
            )}
          </Card>
        </div>
      </div>
      <ConfirmDialog open={confirmDel} title="Delete this scan?" message="The scan, its images and detections will be permanently removed. Inventory items already saved are kept." confirmLabel="Delete" onConfirm={remove} onCancel={() => setConfirmDel(false)} />
    </div>
  );
}