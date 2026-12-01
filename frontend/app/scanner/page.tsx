"use client";
import { useEffect, useMemo, useRef, useState } from "react";
import { AlertTriangle, Camera, Cloud, ImagePlus, ScanLine, X } from "lucide-react";
import { api } from "@/lib/api";
import { useApi } from "@/hooks/useApi";
import type { DetStatus, ScanDetail } from "@/types";
import { Button, Card } from "@/components/ui/primitives";
import ScanReview from "@/components/scanner/ScanReview";
import { useToast } from "@/components/ui/toast";
import { cn } from "@/lib/utils";

const OK_TYPES = ["image/jpeg", "image/png", "image/webp"];
const MODES = [
  ["world", "Local AI (recommended)", "Private, runs on this PC, no internet. Detects about 80 fruits, vegetables and packaged items."],
  ["yolo", "Basic YOLO", "Fastest. Knows only about 10 items such as apple, banana, orange, broccoli, carrot."],
  ["combined", "Local AI + Gemini", "Best for mixed photos. The image is sent to Google Gemini."],
  ["gemini", "Gemini only", "Recognises many grocery items. The image is sent to Google Gemini."],
] as const;

export default function ScannerPage() {
  const toast = useToast();
  const status = useApi(() => api<DetStatus>("/api/detection/status"), []);
  const [files, setFiles] = useState<File[]>([]);
  const [fromCamera, setFromCamera] = useState(false);
  const [threshold, setThreshold] = useState<number | null>(null);
  const [mode, setMode] = useState<string>("world");
  const [busy, setBusy] = useState(false);
  const [drag, setDrag] = useState(false);
  const [scanId, setScanId] = useState<number | null>(null);
  const fileRef = useRef<HTMLInputElement>(null);
  const camRef = useRef<HTMLInputElement>(null);
  const previews = useMemo(() => files.map((f) => URL.createObjectURL(f)), [files]);
  useEffect(() => () => previews.forEach((u) => URL.revokeObjectURL(u)), [previews]);

  const st = status.data;
  const maxMb = st?.max_upload_mb ?? 10;
  const maxFiles = st?.max_files ?? 10;
  const thr = threshold ?? st?.threshold ?? 0.5;
  const gemOk = !!st?.gemini?.configured;
  useEffect(() => { if (gemOk) setMode("combined"); }, [gemOk]);

  function add(list: FileList | File[] | null, camera: boolean) {
    if (!list) return;
    const ok: File[] = [];
    for (const f of Array.from(list)) {
      if (!OK_TYPES.includes(f.type)) { toast.push("error", `${f.name}: only JPG, PNG or WEBP images are allowed`); continue; }
      if (f.size > maxMb * 1024 * 1024) { toast.push("error", `${f.name} is larger than ${maxMb} MB`); continue; }
      ok.push(f);
    }
    if (!ok.length) return;
    setFromCamera(camera);
    setFiles((prev) => [...prev, ...ok].slice(0, maxFiles));
  }

  async function submit() {
    if (!files.length) return;
    setBusy(true);
    try {
      const fd = new FormData();
      files.forEach((f) => fd.append("files", f));
      fd.append("source", fromCamera ? "mobile_camera" : "upload");
      fd.append("mode", mode);
      fd.append("threshold", String(thr));
      const res = await api<ScanDetail>("/api/detection/scan", { method: "POST", body: fd, timeoutMs: 300000 });
      setScanId(res.id);
      setFiles([]);
      toast.push("success", res.status === "no_model" ? "Images saved, but detection failed. Add items manually." : `Scan complete: ${res.detected_count} item(s) found`);
      if (res.message) toast.push("info", res.message);
    } catch (e) { toast.push("error", (e as Error).message); }
    finally { setBusy(false); }
  }

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-bold text-navy-900">AI Grocery Scanner</h1>
        <p className="text-sm text-navy-400">Upload photos with one or many items, review the detections, correct mistakes and save to inventory.</p>
      </div>

      {st && !st.available && (
        <div className="flex items-start gap-2 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800">
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
          <span><b>YOLO model not ready:</b> {st.reason} You can use Gemini mode or add items manually.</span>
        </div>
      )}
      {st?.available && mode === "yolo" && (
        <div className="rounded-xl border border-navy-100 bg-white px-4 py-3 text-xs text-navy-500">
          Local model <b>{st.model_name}</b> (CPU) recognises only: {st.supported_classes.map((c) => c.label).join(", ")}. For other groceries use a Gemini mode or add items manually.
        </div>
      )}

      <Card className="space-y-3 p-5">
        <h3 className="text-sm font-semibold text-navy-800">Detection engine</h3>
        <div className="grid gap-2 md:grid-cols-2 lg:grid-cols-4">
          {MODES.map(([v, label, desc]) => {
            const locked = (v === "gemini" || v === "combined") && !gemOk;
            return (
              <button key={v} disabled={locked} onClick={() => setMode(v)} className={cn("rounded-xl border p-3 text-left transition-colors disabled:cursor-not-allowed disabled:opacity-50", mode === v ? "border-brand-500 bg-brand-50" : "border-navy-100 hover:bg-navy-50")}>
                <p className="flex items-center gap-1.5 text-sm font-semibold text-navy-800">{(v === "gemini" || v === "combined") && <Cloud className="h-3.5 w-3.5" />}{label}</p>
                <p className="mt-0.5 text-xs text-navy-500">{desc}</p>
              </button>
            );
          })}
        </div>
        {!gemOk && st && <p className="text-xs text-navy-400">Gemini modes are off. Set GEMINI_API_KEY in backend\.env and restart the backend to enable them.</p>}
        {(mode === "gemini" || mode === "combined") && <p className="text-xs text-purple-700">Privacy: images are sent to Google&apos;s Gemini API for this scan. Gemini items are marked &quot;AI est.&quot; because they are estimates and can be wrong.</p>}
      </Card>

      <Card className="p-5">
        <div
          onDragOver={(e) => { e.preventDefault(); setDrag(true); }}
          onDragLeave={() => setDrag(false)}
          onDrop={(e) => { e.preventDefault(); setDrag(false); add(e.dataTransfer.files, false); }}
          className={cn("flex flex-col items-center justify-center rounded-2xl border-2 border-dashed px-4 py-10 text-center transition-colors", drag ? "border-brand-500 bg-brand-50" : "border-navy-200")}
        >
          <ImagePlus className="mb-2 h-8 w-8 text-navy-300" />
          <p className="text-sm font-medium text-navy-700">Drag and drop images here</p>
          <p className="text-xs text-navy-400">JPG, PNG or WEBP, up to {maxMb} MB each, max {maxFiles} images</p>
          <div className="mt-4 flex gap-2">
            <Button variant="outline" onClick={() => fileRef.current?.click()}><ImagePlus className="h-4 w-4" />Choose images</Button>
            <Button variant="outline" onClick={() => camRef.current?.click()}><Camera className="h-4 w-4" />Take photo</Button>
          </div>
          <input ref={fileRef} type="file" hidden multiple accept="image/jpeg,image/png,image/webp" onChange={(e) => { add(e.target.files, false); e.target.value = ""; }} />
          <input ref={camRef} type="file" hidden accept="image/*" capture="environment" onChange={(e) => { add(e.target.files, true); e.target.value = ""; }} />
        </div>

        {files.length > 0 && (
          <div className="mt-4 space-y-3">
            <div className="flex flex-wrap gap-3">
              {files.map((f, i) => (
                <div key={`${f.name}-${i}`} className="relative">
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  <img src={previews[i]} alt={f.name} className="h-24 w-24 rounded-xl border border-navy-100 object-cover" />
                  <button className="absolute -right-2 -top-2 rounded-full bg-navy-800 p-1 text-white" aria-label="Remove" onClick={() => setFiles((p) => p.filter((_, j) => j !== i))}><X className="h-3 w-3" /></button>
                </div>
              ))}
            </div>
            <div className="flex flex-wrap items-center gap-3">
              <label className="flex items-center gap-2 text-sm text-navy-600">Confidence threshold (YOLO)
                <input type="number" min={0.1} max={0.95} step={0.05} value={thr} onChange={(e) => setThreshold(Math.min(0.95, Math.max(0.1, Number(e.target.value) || 0.5)))} className="w-20 rounded-lg border border-navy-100 px-2 py-1.5 text-sm" />
              </label>
              <Button onClick={submit} disabled={busy}><ScanLine className="h-4 w-4" />{busy ? "Analysing, this can take a while..." : `Scan ${files.length} image(s)`}</Button>
            </div>
          </div>
        )}
      </Card>

      {scanId && <ScanReview key={scanId} scanId={scanId} onDeleted={() => setScanId(null)} />}
    </div>
  );
}