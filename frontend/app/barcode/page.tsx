"use client";
import { useCallback, useEffect, useRef, useState } from "react";
import { Camera, CameraOff, ImagePlus, Search } from "lucide-react";
import { api } from "@/lib/api";
import { useApi } from "@/hooks/useApi";
import type { BarcodeResult, Category } from "@/types";
import { Badge, Button, Card } from "@/components/ui/primitives";
import ItemForm from "@/components/inventory/ItemForm";
import { useToast } from "@/components/ui/toast";
import { formatDate, formatPKR } from "@/lib/utils";

type BD = { detect: (src: ImageBitmapSource) => Promise<{ rawValue: string }[]> };
type BDCtor = new (o: { formats: string[] }) => BD;
const FORMATS = ["ean_13", "ean_8", "upc_a"];
const getCtor = () => (window as unknown as { BarcodeDetector?: BDCtor }).BarcodeDetector;
const inp = "w-full rounded-xl border border-navy-100 bg-white px-3 py-2 text-sm text-navy-700 outline-none focus:border-brand-400";

export default function BarcodePage() {
  const toast = useToast();
  const cats = useApi(() => api<Category[]>("/api/categories"), []);
  const [code, setCode] = useState("");
  const [res, setRes] = useState<BarcodeResult | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [history, setHistory] = useState<{ code: string; name: string | null; at: string }[]>([]);
  const [supported, setSupported] = useState(false);
  const [on, setOn] = useState(false);
  const [adding, setAdding] = useState(false);
  const [np, setNp] = useState({ name: "", category: "", brand: "", unit: "pack", price: "" });
  const videoRef = useRef<HTMLVideoElement>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const timerRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const fileRef = useRef<HTMLInputElement>(null);

  useEffect(() => { setSupported(!!getCtor()); }, []);
  const stopCam = useCallback(() => {
    if (timerRef.current) clearInterval(timerRef.current);
    timerRef.current = null;
    streamRef.current?.getTracks().forEach((t) => t.stop());
    streamRef.current = null;
    if (videoRef.current) videoRef.current.srcObject = null;
    setOn(false);
  }, []);
  useEffect(() => stopCam, [stopCam]);

  const lookup = useCallback(async (raw: string) => {
    const c = raw.trim();
    setBusy(true); setErr(null);
    try {
      const r = await api<BarcodeResult>(`/api/barcode/${encodeURIComponent(c)}`);
      setRes(r); setCode(c);
      setHistory((h) => [{ code: c, name: r.product?.name ?? null, at: new Date().toLocaleTimeString() }, ...h.filter((x) => x.code !== c)].slice(0, 10));
    } catch (e) { setRes(null); setErr((e as Error).message); }
    finally { setBusy(false); }
  }, []);

  async function startCam() {
    setErr(null);
    const Ctor = getCtor();
    if (!Ctor || !navigator.mediaDevices?.getUserMedia) { setErr("Camera barcode scanning is not supported in this browser. Type the barcode instead."); return; }
    try {
      const s = await navigator.mediaDevices.getUserMedia({ video: { facingMode: "environment" }, audio: false });
      const v = videoRef.current;
      if (!v) { s.getTracks().forEach((t) => t.stop()); return; }
      streamRef.current = s; v.srcObject = s; await v.play(); setOn(true);
      const det = new Ctor({ formats: FORMATS });
      timerRef.current = setInterval(async () => {
        try { const f = await det.detect(v); if (f.length) { stopCam(); lookup(f[0].rawValue); } } catch { /* keep scanning */ }
      }, 600);
    } catch (e) { setErr(`Could not start the camera: ${(e as Error).message}`); }
  }

  async function fromImage(f: File | undefined) {
    if (!f) return;
    const Ctor = getCtor();
    if (!Ctor) { setErr("Reading barcodes from images is not supported in this browser. Type the barcode instead."); return; }
    try {
      const found = await new Ctor({ formats: FORMATS }).detect(await createImageBitmap(f));
      if (!found.length) { setErr("No barcode found in this image. Try a sharper, closer photo or type the number."); return; }
      lookup(found[0].rawValue);
    } catch (e) { setErr(`Could not read the image: ${(e as Error).message}`); }
  }

  async function createProduct() {
    if (!res) return;
    if (np.name.trim().length < 2 || !np.category) { toast.push("error", "Enter a product name and choose a category"); return; }
    try {
      await api("/api/products", { method: "POST", body: JSON.stringify({ name: np.name.trim(), category_id: Number(np.category), brand: np.brand.trim() || null, unit: np.unit.trim() || "pack", barcode: res.code, est_market_price: Number(np.price) || 0 }) });
      toast.push("success", "Product added to catalog");
      setNp({ name: "", category: "", brand: "", unit: "pack", price: "" });
      lookup(res.code);
    } catch (e) { toast.push("error", (e as Error).message); }
  }

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-bold text-navy-900">Barcode Scanner</h1>
        <p className="text-sm text-navy-400">Look up EAN-13, UPC-A and EAN-8 barcodes in your local product catalog. No online database is used.</p>
      </div>
      {err && <div className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">{err}</div>}
      <div className="grid gap-4 lg:grid-cols-3">
        <Card className="space-y-3 p-4 lg:col-span-2">
          <div className="flex gap-2">
            <input className={inp} inputMode="numeric" placeholder="Type or paste a barcode number" value={code} onChange={(e) => setCode(e.target.value)} onKeyDown={(e) => e.key === "Enter" && lookup(code)} />
            <Button onClick={() => lookup(code)} disabled={busy || !code.trim()}><Search className="h-4 w-4" />Look up</Button>
          </div>
          <div className="flex flex-wrap gap-2">
            {!on ? <Button variant="outline" onClick={startCam} disabled={!supported}><Camera className="h-4 w-4" />Scan with camera</Button> : <Button variant="outline" onClick={stopCam}><CameraOff className="h-4 w-4" />Stop camera</Button>}
            <Button variant="outline" onClick={() => fileRef.current?.click()} disabled={!supported}><ImagePlus className="h-4 w-4" />Read from image</Button>
            <input ref={fileRef} type="file" hidden accept="image/*" onChange={(e) => { fromImage(e.target.files?.[0]); e.target.value = ""; }} />
          </div>
          {!supported && <p className="text-xs text-navy-400">Camera and image scanning needs a browser with the BarcodeDetector feature (for example Chrome on Android). Manual entry works everywhere.</p>}
          <video ref={videoRef} playsInline muted className={on ? "block w-full rounded-xl bg-navy-900" : "hidden"} />

          {res && (
            <div className="space-y-3 border-t border-navy-100 pt-3">
              <p className="text-sm text-navy-600">Barcode <b>{res.code}</b> {res.valid_checksum ? <Badge tone="green">Valid check digit</Badge> : <Badge tone="amber">Check digit does not match</Badge>}</p>
              {res.found && res.product ? (
                <>
                  <div className="rounded-xl border border-navy-100 p-3">
                    <p className="font-semibold text-navy-800">{res.product.name}</p>
                    <p className="text-xs text-navy-500">{res.product.category} - {res.product.brand ?? "no brand"} - SKU {res.product.sku} - est. {formatPKR(res.product.est_market_price)} / {res.product.unit}</p>
                  </div>
                  <div>
                    <p className="mb-1 text-xs font-semibold uppercase text-navy-400">In your inventory</p>
                    {res.inventory.length === 0 ? <p className="text-sm text-navy-400">Not in your inventory yet.</p> : res.inventory.map((i) => <p key={i.id} className="text-sm text-navy-600">{i.quantity} {i.unit} - {i.location}{i.expiry_date ? ` - exp ${formatDate(i.expiry_date)}` : ""}</p>)}
                  </div>
                  <Button onClick={() => setAdding(true)}>Add to inventory</Button>
                </>
              ) : (
                <div className="space-y-2 rounded-xl border border-amber-200 bg-amber-50 p-3">
                  <p className="text-sm font-medium text-amber-800">Unknown product. Add it to your catalog:</p>
                  <div className="grid gap-2 md:grid-cols-2">
                    <input className={inp} placeholder="Product name" value={np.name} onChange={(e) => setNp({ ...np, name: e.target.value })} />
                    <select className={inp} value={np.category} onChange={(e) => setNp({ ...np, category: e.target.value })}><option value="">Category</option>{cats.data?.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}</select>
                    <input className={inp} placeholder="Brand (optional)" value={np.brand} onChange={(e) => setNp({ ...np, brand: e.target.value })} />
                    <input className={inp} placeholder="Unit (pack, kg, L...)" value={np.unit} onChange={(e) => setNp({ ...np, unit: e.target.value })} />
                    <input className={inp} type="number" min={0} placeholder="Est. price per unit (PKR)" value={np.price} onChange={(e) => setNp({ ...np, price: e.target.value })} />
                  </div>
                  <Button onClick={createProduct}>Save product</Button>
                </div>
              )}
            </div>
          )}
        </Card>
        <Card className="p-4">
          <h3 className="mb-2 text-sm font-semibold text-navy-800">Recent lookups (this session)</h3>
          {history.length === 0 ? <p className="text-sm text-navy-400">Nothing scanned yet.</p> : (
            <ul className="space-y-1.5">{history.map((h) => <li key={h.code}><button onClick={() => lookup(h.code)} className="w-full rounded-lg px-2 py-1.5 text-left text-sm hover:bg-navy-50"><span className="font-medium text-navy-800">{h.name ?? "Unknown product"}</span><span className="block text-xs text-navy-400">{h.code} - {h.at}</span></button></li>)}</ul>
          )}
        </Card>
      </div>
      {adding && res?.product && <ItemForm item={null} product={res.product} onClose={() => setAdding(false)} onSaved={() => { setAdding(false); lookup(res.code); }} />}
    </div>
  );
}