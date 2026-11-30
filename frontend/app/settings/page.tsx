"use client";
import { useEffect, useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { CheckCircle2, XCircle } from "lucide-react";
import { API_BASE, api } from "@/lib/api";
import { useApi } from "@/hooks/useApi";
import type { Health, SettingsData } from "@/types";
import { Badge, Button, Card, ErrorState, Skeleton } from "@/components/ui/primitives";
import ConfirmDialog from "@/components/ui/confirm-dialog";
import { useToast } from "@/components/ui/toast";

const schema = z.object({
  units: z.enum(["metric", "imperial"]),
  detection_threshold: z.number().min(0.1, "Minimum is 0.10").max(0.95, "Maximum is 0.95"),
});
type FormValues = z.infer<typeof schema>;
const input = "w-full rounded-xl border border-navy-100 px-3 py-2 text-sm outline-none focus:border-brand-400";

export default function SettingsPage() {
  const toast = useToast();
  const health = useApi(() => api<Health>("/api/health"), []);
  const settings = useApi(() => api<SettingsData>("/api/settings"), []);
  const [confirmReset, setConfirmReset] = useState(false);
  const { register, handleSubmit, reset, formState: { errors, isSubmitting, isDirty } } = useForm<FormValues>({ resolver: zodResolver(schema) });

  useEffect(() => {
    if (settings.data) reset({ units: settings.data.units, detection_threshold: settings.data.detection_threshold });
  }, [settings.data, reset]);

  async function onSubmit(v: FormValues) {
    try {
      const saved = await api<SettingsData>("/api/settings", { method: "PUT", body: JSON.stringify(v) });
      reset({ units: saved.units, detection_threshold: saved.detection_threshold });
      toast.push("success", "Settings saved");
    } catch (e) { toast.push("error", (e as Error).message); }
  }

  async function resetDemo() {
    setConfirmReset(false);
    try {
      await api("/api/demo/reset", { method: "POST" });
      toast.push("success", "Demo data reset");
      health.reload();
    } catch (e) { toast.push("error", (e as Error).message); }
  }

  const h = health.data;
  return (
    <div className="mx-auto max-w-3xl space-y-5">
      <h1 className="text-2xl font-bold text-navy-900">Settings</h1>

      <Card className="p-5">
        <h3 className="mb-3 text-sm font-semibold text-navy-800">System status</h3>
        {health.loading && !h && <Skeleton className="h-24" />}
        {health.error && <ErrorState message={health.error} onRetry={health.reload} />}
        {h && (
          <div className="space-y-2 text-sm">
            <Row ok label={`Backend API connected (${API_BASE})`} />
            <Row ok={h.database === "ok"} label={`Database: ${h.database_url_type} - ${h.counts.products} products, ${h.counts.inventory_items} inventory items (${h.demo_items} demo)`} />
            <Row ok={h.ai.yolo_detection.startsWith("ready")} label={`YOLO detection: ${h.ai.yolo_detection}`} />
            <Row ok={false} label={`OCR: ${h.ai.ocr}`} />
            <Row ok={h.ai.gemini_key_configured} label={h.ai.gemini_key_configured ? "Gemini API key configured (optional)" : "Gemini API key not set (optional, rule-based fallback will be used)"} />
          </div>
        )}
      </Card>

      <Card className="p-5">
        <h3 className="mb-3 text-sm font-semibold text-navy-800">Preferences</h3>
        {settings.loading && !settings.data ? <Skeleton className="h-32" /> : (
          <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
            <div>
              <label className="mb-1 block text-xs font-medium text-navy-500">Currency</label>
              <input className={input + " bg-navy-50"} value="PKR (Pakistani Rupee)" readOnly />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-navy-500">Measurement units</label>
              <select className={input} {...register("units")}><option value="metric">Metric (kg, L)</option><option value="imperial">Imperial (lb, oz)</option></select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-navy-500">Detection confidence threshold (used from Phase 2)</label>
              <input type="number" step="0.05" className={input} {...register("detection_threshold", { valueAsNumber: true })} />
              {errors.detection_threshold && <p className="mt-1 text-xs text-red-600">{errors.detection_threshold.message}</p>}
            </div>
            <Button type="submit" disabled={!isDirty || isSubmitting}>Save settings</Button>
          </form>
        )}
      </Card>

      <Card className="p-5">
        <div className="flex items-center justify-between gap-4">
          <div><h3 className="text-sm font-semibold text-navy-800">Demo data <Badge tone="purple">DEMO</Badge></h3><p className="text-xs text-navy-400">Deletes demo inventory/history and regenerates it. Your own entries are kept.</p></div>
          <Button variant="danger" onClick={() => setConfirmReset(true)}>Reset demo data</Button>
        </div>
      </Card>

      <ConfirmDialog open={confirmReset} title="Reset demo data?" message="All DEMO inventory, purchases, scans and notifications will be deleted and regenerated." confirmLabel="Reset" onConfirm={resetDemo} onCancel={() => setConfirmReset(false)} />
    </div>
  );
}

function Row({ ok, label }: { ok: boolean; label: string }) {
  return (
    <div className="flex items-start gap-2 text-navy-600">
      {ok ? <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600" /> : <XCircle className="mt-0.5 h-4 w-4 shrink-0 text-navy-300" />}
      <span>{label}</span>
    </div>
  );
}