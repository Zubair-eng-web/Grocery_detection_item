"use client";

import { useEffect, useState } from "react";

const API = (process.env.NEXT_PUBLIC_API_URL || "http://localhost:8002")
  .replace(/\/api\/?$/, "")
  .replace(/\/$/, "");

type Candidate = { date: string; raw: string; score: number; kind: string; confidence: number };
type OcrResult = { text: string; candidates: Candidate[]; best: Candidate | null };
type OcrStatus = { available: boolean; path: string | null; hint: string };
type Loose = Record<string, unknown>;

function itemLabel(i: Loose): string {
  const p = i.product as { name?: string } | undefined;
  const name =
    p?.name ??
    (typeof i.name === "string" ? i.name : undefined) ??
    (typeof i.product_name === "string" ? i.product_name : undefined);
  return `${name ?? "Item"} (#${String(i.id)})`;
}

export default function OcrExpiryPage() {
  const [status, setStatus] = useState<OcrStatus | null>(null);
  const [items, setItems] = useState<Loose[]>([]);
  const [itemId, setItemId] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<OcrResult | null>(null);
  const [chosen, setChosen] = useState("");
  const [confidence, setConfidence] = useState<number | null>(null);
  const [message, setMessage] = useState("");

  useEffect(() => {
    async function load() {
      try {
        const s = await fetch(`${API}/api/ocr/status`);
        if (s.ok) setStatus((await s.json()) as OcrStatus);
        const r = await fetch(`${API}/api/inventory`);
        if (r.ok) {
          const data: unknown = await r.json();
          const list = Array.isArray(data) ? data : (data as { items?: unknown }).items;
          setItems(Array.isArray(list) ? (list as Loose[]) : []);
        }
      } catch {
        setMessage("Could not reach the backend. Is it running on port 8002?");
      }
    }
    load();
  }, []);

  async function scan() {
    if (!file) {
      setMessage("Take or choose a photo of the expiry label first.");
      return;
    }
    setBusy(true);
    setMessage("");
    setResult(null);
    try {
      const form = new FormData();
      form.append("file", file);
      const r = await fetch(`${API}/api/ocr/expiry-date`, { method: "POST", body: form });
      const data = await r.json();
      if (!r.ok) {
        setMessage(typeof data.detail === "string" ? data.detail : "OCR failed.");
      } else {
        const res = data as OcrResult;
        setResult(res);
        setChosen(res.best?.date ?? "");
        setConfidence(res.best?.confidence ?? null);
        if (!res.best) setMessage("No date found. Try a closer, brighter photo, or type the date below.");
      }
    } catch {
      setMessage("Could not reach the backend. Is it running on port 8002?");
    } finally {
      setBusy(false);
    }
  }

  async function save() {
    if (!itemId || !chosen) {
      setMessage("Choose an inventory item and a date first.");
      return;
    }
    setBusy(true);
    setMessage("");
    try {
      const r = await fetch(`${API}/api/ocr/apply`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ item_id: Number(itemId), expiry_date: chosen, confidence }),
      });
      const data = await r.json();
      setMessage(r.ok ? `Saved expiry ${chosen} for item #${itemId}.` : typeof data.detail === "string" ? data.detail : "Save failed.");
    } catch {
      setMessage("Could not reach the backend. Is it running on port 8002?");
    } finally {
      setBusy(false);
    }
  }

  const btn = "rounded-lg px-4 py-2 text-sm font-medium disabled:opacity-50";

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold">Scan expiry date (OCR)</h1>
        <p className="text-sm text-slate-500">
          Photo of the label, check the suggested date, then save it to an inventory item.
        </p>
      </div>

      {status && !status.available && (
        <p className="rounded-lg bg-amber-50 p-3 text-sm text-amber-800">OCR is not ready: {status.hint}</p>
      )}

      <section className="rounded-xl border border-slate-200 p-5 space-y-3">
        <h2 className="font-medium">1. Photo</h2>
        <input
          type="file"
          accept="image/*"
          capture="environment"
          onChange={(e) => setFile(e.target.files?.[0] ?? null)}
          className="text-sm"
        />
        <div>
          <button
            disabled={busy || (status !== null && !status.available)}
            onClick={scan}
            className={`${btn} bg-teal-600 text-white`}
          >
            {busy ? "Working..." : "Read date"}
          </button>
        </div>
      </section>

      {result && (
        <section className="rounded-xl border border-slate-200 p-5 space-y-3">
          <h2 className="font-medium">2. Check the date</h2>
          {result.candidates.length > 0 && (
            <div className="flex flex-wrap gap-2">
              {result.candidates.map((c) => (
                <button
                  key={c.date}
                  onClick={() => {
                    setChosen(c.date);
                    setConfidence(c.confidence);
                  }}
                  className={`${btn} border ${chosen === c.date ? "border-teal-600 bg-teal-50" : "border-slate-300"}`}
                >
                  {c.date} <span className="text-xs text-slate-500">({c.kind}, read: {c.raw})</span>
                </button>
              ))}
            </div>
          )}
          <label className="block text-sm">
            Date (you can edit it):{" "}
            <input
              type="date"
              value={chosen}
              onChange={(e) => setChosen(e.target.value)}
              className="rounded border border-slate-300 px-2 py-1"
            />
          </label>
          <details className="text-xs text-slate-500">
            <summary>Text the OCR read</summary>
            <pre className="whitespace-pre-wrap">{result.text || "(nothing)"}</pre>
          </details>
        </section>
      )}

      <section className="rounded-xl border border-slate-200 p-5 space-y-3">
        <h2 className="font-medium">3. Save to item</h2>
        <select
          value={itemId}
          onChange={(e) => setItemId(e.target.value)}
          className="w-full rounded border border-slate-300 px-2 py-2 text-sm"
        >
          <option value="">Choose inventory item...</option>
          {items.map((i) => (
            <option key={String(i.id)} value={String(i.id)}>
              {itemLabel(i)}
            </option>
          ))}
        </select>
        <button disabled={busy || !chosen || !itemId} onClick={save} className={`${btn} bg-slate-800 text-white`}>
          Save expiry date
        </button>
      </section>

      {message && <p className="text-sm text-amber-700">{message}</p>}
    </div>
  );
}