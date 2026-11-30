"use client";
import { useCallback, useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { Camera, CameraOff, Save, ScanLine } from "lucide-react";
import { api } from "@/lib/api";
import { useApi } from "@/hooks/useApi";
import type { DetStatus, FrameResult, ScanDetail } from "@/types";
import { Button, Card } from "@/components/ui/primitives";
import { useToast } from "@/components/ui/toast";

export default function LiveCameraPage() {
  const toast = useToast();
  const router = useRouter();
  const status = useApi(() => api<DetStatus>("/api/detection/status"), []);
  const videoRef = useRef<HTMLVideoElement>(null);
  const overlayRef = useRef<HTMLCanvasElement>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const busyRef = useRef(false);
  const [on, setOn] = useState(false);
  const [auto, setAuto] = useState(false);
  const [result, setResult] = useState<FrameResult | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const draw = useCallback((r: FrameResult | null) => {
    const cv = overlayRef.current, v = videoRef.current;
    if (!cv || !v) return;
    cv.width = v.clientWidth; cv.height = v.clientHeight;
    const ctx = cv.getContext("2d");
    if (!ctx) return;
    ctx.clearRect(0, 0, cv.width, cv.height);
    if (!r) return;
    ctx.lineWidth = 2; ctx.font = "600 13px Segoe UI, sans-serif";
    for (const d of r.detections) {
      const [x1, y1, x2, y2] = d.box;
      const x = x1 * cv.width, y = y1 * cv.height, w = (x2 - x1) * cv.width, h = (y2 - y1) * cv.height;
      const t = `${d.label} ${Math.round(d.confidence * 100)}%`;
      const tw = ctx.measureText(t).width + 8;
      ctx.strokeStyle = "#0d9488"; ctx.strokeRect(x, y, w, h);
      ctx.fillStyle = "#0d9488"; ctx.fillRect(x, Math.max(0, y - 20), tw, 20);
      ctx.fillStyle = "#ffffff"; ctx.fillText(t, x + 4, Math.max(14, y - 6));
    }
  }, []);

  const stop = useCallback(() => {
    streamRef.current?.getTracks().forEach((t) => t.stop());
    streamRef.current = null;
    if (videoRef.current) videoRef.current.srcObject = null;
    setOn(false); setAuto(false); setResult(null);
    draw(null);
  }, [draw]);
  useEffect(() => () => { streamRef.current?.getTracks().forEach((t) => t.stop()); }, []);

  async function start() {
    setErr(null);
    if (!navigator.mediaDevices?.getUserMedia) { setErr("Camera API is not available. Open the app on http://localhost or over HTTPS."); return; }
    try {
      const s = await navigator.mediaDevices.getUserMedia({ video: { facingMode: "environment", width: { ideal: 1280 } }, audio: false });
      streamRef.current = s;
      if (videoRef.current) { videoRef.current.srcObject = s; await videoRef.current.play(); }
      setOn(true);
    } catch (e) {
      const n = (e as DOMException).name;
      setErr(n === "NotAllowedError" ? "Camera permission was denied. Allow camera access in the browser address bar and try again."
        : n === "NotFoundError" ? "No camera was found on this device." : `Could not start the camera: ${(e as Error).message}`);
    }
  }

  const grab = useCallback((maxW: number) => new Promise<Blob | null>((resolve) => {
    const v = videoRef.current;
    if (!v || !v.videoWidth) return resolve(null);
    const s = Math.min(1, maxW / v.videoWidth);
    const c = document.createElement("canvas");
    c.width = Math.round(v.videoWidth * s); c.height = Math.round(v.videoHeight * s);
    c.getContext("2d")?.drawImage(v, 0, 0, c.width, c.height);
    c.toBlob((b) => resolve(b), "image/jpeg", 0.85);
  }), []);

  const detect = useCallback(async () => {
    if (busyRef.current) return;
    busyRef.current = true;
    try {
      const b = await grab(640);
      if (!b) return;
      const fd = new FormData();
      fd.append("file", b, "frame.jpg");
      const r = await api<FrameResult>("/api/detection/frame", { method: "POST", body: fd, timeoutMs: 60000 });
      setResult(r); draw(r); setErr(r.available ? null : r.message);
    } catch (e) { setErr((e as Error).message); setAuto(false); }
    finally { busyRef.current = false; }
  }, [grab, draw]);

  useEffect(() => {
    if (!on || !auto) return;
    const id = setInterval(detect, 2000);
    return () => clearInterval(id);
  }, [on, auto, detect]);

  async function saveFrame() {
    setSaving(true);
    try {
      const b = await grab(1280);
      if (!b) { toast.push("error", "No camera frame available"); return; }
      const fd = new FormData();
      fd.append("files", b, "frame.jpg");
      fd.append("source", "webcam");
      const res = await api<ScanDetail>("/api/detection/scan", { method: "POST", body: fd, timeoutMs: 180000 });
      router.push(`/history?open=${res.id}`);
    } catch (e) { toast.push("error", (e as Error).message); }
    finally { setSaving(false); }
  }

  const counts = (result?.detections ?? []).reduce<Record<string, number>>((a, d) => ({ ...a, [d.label]: (a[d.label] ?? 0) + 1 }), {});
  const st = status.data;

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-bold text-navy-900">Live Camera Detection</h1>
        <p className="text-sm text-navy-400">Detects on a snapshot every 2 seconds (CPU). Frames are not stored unless you save one as a scan.</p>
      </div>
      {st && !st.available && <div className="rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800"><b>YOLO model not ready:</b> {st.reason}</div>}
      {err && <div className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">{err}</div>}
      <div className="grid gap-4 lg:grid-cols-3">
        <Card className="space-y-3 p-4 lg:col-span-2">
          <div className="relative overflow-hidden rounded-xl bg-navy-900">
            <video ref={videoRef} playsInline muted className="block w-full" />
            <canvas ref={overlayRef} className="pointer-events-none absolute inset-0 h-full w-full" />
            {!on && <div className="flex h-64 items-center justify-center text-sm text-navy-300">Camera is off</div>}
          </div>
          <div className="flex flex-wrap gap-2">
            {!on ? <Button onClick={start}><Camera className="h-4 w-4" />Start camera</Button> : <Button variant="outline" onClick={stop}><CameraOff className="h-4 w-4" />Stop camera</Button>}
            <Button variant="outline" disabled={!on} onClick={detect}><ScanLine className="h-4 w-4" />Detect once</Button>
            <Button variant={auto ? "primary" : "outline"} disabled={!on} onClick={() => setAuto((a) => !a)}>{auto ? "Auto: ON" : "Auto: OFF"}</Button>
            <Button variant="outline" disabled={!on || saving} onClick={saveFrame}><Save className="h-4 w-4" />{saving ? "Saving..." : "Save frame as scan"}</Button>
          </div>
        </Card>
        <Card className="p-4">
          <h3 className="mb-2 text-sm font-semibold text-navy-800">Detected now</h3>
          {!result ? <p className="text-sm text-navy-400">No detection yet.</p> : Object.keys(counts).length === 0 ? <p className="text-sm text-navy-400">Nothing recognised in this frame{result.ignored_objects ? ` (${result.ignored_objects} non-grocery object(s) ignored)` : ""}.</p> : (
            <ul className="space-y-1.5 text-sm">{Object.entries(counts).map(([k, v]) => <li key={k} className="flex justify-between"><span className="text-navy-700">{k}</span><span className="font-semibold text-navy-900">{v}</span></li>)}</ul>
          )}
          <p className="mt-4 text-[11px] text-navy-400">Save a frame as a scan to review, correct and add the items to your inventory.</p>
        </Card>
      </div>
    </div>
  );
}