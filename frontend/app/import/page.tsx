"use client";

import { useCallback, useEffect, useState } from "react";

const API = (process.env.NEXT_PUBLIC_API_URL || "http://localhost:8002")
  .replace(/\/api\/?$/, "")
  .replace(/\/$/, "");

type Summary = {
  demo_records: Record<string, number>;
  demo_total: number;
  real_items: number;
  real_products: number;
};

type ImportResult = {
  dry_run: boolean;
  rows_total: number;
  rows_ok: number;
  rows_failed: number;
  items_created: number;
  products_created: number;
  categories_created: number;
  errors: { row: number; error: string }[];
};

export default function ImportPage() {
  const [summary, setSummary] = useState<Summary | null>(null);
  const [file, setFile] = useState<File | null>(null);
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<ImportResult | null>(null);
  const [message, setMessage] = useState("");

  const loadSummary = useCallback(async () => {
    try {
      const r = await fetch(`${API}/api/data/summary`);
      if (r.ok) setSummary((await r.json()) as Summary);
    } catch {
      setMessage("Could not reach the backend. Is it running on port 8002?");
    }
  }, []);

  useEffect(() => {
    loadSummary();
  }, [loadSummary]);

  async function runImport(dryRun: boolean) {
    if (!file) {
      setMessage("Choose a CSV file first.");
      return;
    }
    setBusy(true);
    setMessage("");
    setResult(null);
    try {
      const form = new FormData();
      form.append("file", file);
      const r = await fetch(`${API}/api/data/import-csv?dry_run=${dryRun}`, { method: "POST", body: form });
      const data = await r.json();
      if (!r.ok) {
        setMessage(typeof data.detail === "string" ? data.detail : "Import failed.");
      } else {
        setResult(data as ImportResult);
        if (!dryRun) await loadSummary();
      }
    } catch {
      setMessage("Could not reach the backend. Is it running on port 8002?");
    } finally {
      setBusy(false);
    }
  }

  async function clearDemo() {
    const ok = window.confirm(
      "This removes all DEMO records. Your own data is kept. Make sure you have a backup. Continue?"
    );
    if (!ok) return;
    setBusy(true);
    setMessage("");
    try {
      const r = await fetch(`${API}/api/data/clear-demo?confirm=true`, { method: "POST" });
      const data = await r.json();
      if (r.ok) {
        setMessage("Demo data removed. Refresh other pages to see the change.");
        await loadSummary();
      } else {
        setMessage(typeof data.detail === "string" ? data.detail : "Could not clear demo data.");
      }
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
        <h1 className="text-2xl font-semibold">Import your data</h1>
        <p className="text-sm text-slate-500">
          Add your own groceries from a CSV file, then remove the DEMO data.
        </p>
      </div>

      <section className="rounded-xl border border-slate-200 p-5 space-y-2">
        <h2 className="font-medium">Current data</h2>
        {summary ? (
          <p className="text-sm">
            Your items: <b>{summary.real_items}</b> | Your products: <b>{summary.real_products}</b> | DEMO
            records: <b>{summary.demo_total}</b>
          </p>
        ) : (
          <p className="text-sm text-slate-500">Loading...</p>
        )}
      </section>

      <section className="rounded-xl border border-slate-200 p-5 space-y-3">
        <h2 className="font-medium">1. Import CSV</h2>
        <p className="text-sm text-slate-500">
          Required columns: name, quantity. Optional: category, unit, brand, barcode, price, purchase_date,
          expiry_date, location, min_quantity, notes. Dates: 2026-12-31 or 31/12/2026.
        </p>
        <a href={`${API}/api/data/csv-template`} className="inline-block text-sm text-teal-700 underline">
          Download template
        </a>
        <div>
          <input
            type="file"
            accept=".csv,text/csv"
            onChange={(e) => setFile(e.target.files?.[0] ?? null)}
            className="text-sm"
          />
        </div>
        <div className="flex gap-3">
          <button disabled={busy} onClick={() => runImport(true)} className={`${btn} border border-slate-300`}>
            Check only
          </button>
          <button disabled={busy} onClick={() => runImport(false)} className={`${btn} bg-teal-600 text-white`}>
            Import
          </button>
        </div>

        {result && (
          <div className="rounded-lg bg-slate-50 p-4 text-sm space-y-2">
            <p>
              {result.dry_run ? "Check only (nothing saved). " : "Imported. "}
              Rows: {result.rows_total} | OK: {result.rows_ok} | Failed: {result.rows_failed}
            </p>
            {!result.dry_run && (
              <p>
                Items created: {result.items_created} | New products: {result.products_created} | New
                categories: {result.categories_created}
              </p>
            )}
            {result.errors.length > 0 && (
              <ul className="list-disc pl-5 text-red-600">
                {result.errors.map((e) => (
                  <li key={`${e.row}-${e.error}`}>
                    Row {e.row}: {e.error}
                  </li>
                ))}
              </ul>
            )}
          </div>
        )}
      </section>

      <section className="rounded-xl border border-slate-200 p-5 space-y-3">
        <h2 className="font-medium">2. Remove DEMO data</h2>
        <p className="text-sm text-slate-500">
          Removes only records marked DEMO. Do not use Reset demo data in Settings afterwards, because it adds
          demo data back.
        </p>
        <button disabled={busy} onClick={clearDemo} className={`${btn} bg-red-600 text-white`}>
          Clear demo data
        </button>
      </section>

      {message && <p className="text-sm text-amber-700">{message}</p>}
    </div>
  );
}