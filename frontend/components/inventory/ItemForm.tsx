"use client";
import { useState } from "react";
import { X } from "lucide-react";
import { api } from "@/lib/api";
import type { InventoryItem, Product } from "@/types";
import { Button, Card } from "@/components/ui/primitives";
import ProductPicker from "@/components/ui/ProductPicker";
import { useToast } from "@/components/ui/toast";

const LOCATIONS = ["Refrigerator", "Freezer", "Pantry", "Kitchen Cabinet", "Other"];
const inp = "w-full rounded-xl border border-navy-100 bg-white px-3 py-2 text-sm text-navy-700 outline-none focus:border-brand-400";

export default function ItemForm({ item, product, onClose, onSaved }: {
  item: InventoryItem | null; product?: Product | null; onClose: () => void; onSaved: () => void;
}) {
  const toast = useToast();
  const [prod, setProd] = useState<Product | null>(product ?? null);
  const [qty, setQty] = useState(String(item?.quantity ?? 1));
  const [minQty, setMinQty] = useState(String(item?.min_quantity ?? 1));
  const [price, setPrice] = useState(String(item?.purchase_price ?? product?.est_market_price ?? 0));
  const [pd, setPd] = useState(item?.purchase_date ?? "");
  const [ed, setEd] = useState(item?.expiry_date ?? "");
  const [loc, setLoc] = useState(item?.location ?? "Pantry");
  const [notes, setNotes] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  function pick(p: Product) {
    setProd(p);
    setPrice(String(p.est_market_price));
  }

  async function submit() {
    setErr(null);
    if (!item && !prod) return setErr("Choose a product first.");
    const q = Number(qty), m = Number(minQty), pr = Number(price);
    if (qty.trim() === "" || !(q >= 0)) return setErr("Quantity must be 0 or more.");
    if (minQty.trim() === "" || !(m >= 0)) return setErr("Minimum quantity must be 0 or more.");
    if (price.trim() === "" || !(pr >= 0)) return setErr("Price must be 0 or more.");
    if (pd && ed && ed < pd) return setErr("Expiry date cannot be before the purchase date.");
    setBusy(true);
    try {
      const base = { quantity: q, min_quantity: m, purchase_price: pr, purchase_date: pd || null, expiry_date: ed || null, location: loc };
      if (item) await api(`/api/inventory/${item.id}`, { method: "PUT", body: JSON.stringify(base) });
      else await api("/api/inventory", { method: "POST", body: JSON.stringify({ ...base, product_id: prod!.id, notes: notes.trim() || null }) });
      toast.push("success", item ? "Item updated" : "Item added to inventory");
      onSaved();
    } catch (e) { setErr((e as Error).message); }
    finally { setBusy(false); }
  }

  const field = "mb-1 block text-xs font-medium text-navy-500";
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-navy-900/40 p-4">
      <Card className="max-h-[92vh] w-full max-w-lg overflow-auto p-5">
        <div className="mb-4 flex items-center justify-between">
          <h3 className="text-lg font-semibold text-navy-800">{item ? `Edit ${item.name}` : "Add inventory item"}</h3>
          <button onClick={onClose} className="rounded-lg p-1 text-navy-400 hover:bg-navy-50" aria-label="Close"><X className="h-5 w-5" /></button>
        </div>
        <div className="space-y-3">
          {!item && !product && <div><label className={field}>Product</label><ProductPicker value={prod} onChange={pick} /></div>}
          {!item && product && <p className="text-sm text-navy-600">Product: <b>{product.name}</b> ({product.unit})</p>}
          <div className="grid grid-cols-3 gap-3">
            <div><label className={field}>Quantity</label><input type="number" step="any" min={0} className={inp} value={qty} onChange={(e) => setQty(e.target.value)} /></div>
            <div><label className={field}>Min. quantity</label><input type="number" step="any" min={0} className={inp} value={minQty} onChange={(e) => setMinQty(e.target.value)} /></div>
            <div><label className={field}>Price / unit (PKR)</label><input type="number" step="any" min={0} className={inp} value={price} onChange={(e) => setPrice(e.target.value)} /></div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div><label className={field}>Purchase date</label><input type="date" className={inp} value={pd} onChange={(e) => setPd(e.target.value)} /></div>
            <div><label className={field}>Expiry date (optional)</label><input type="date" className={inp} value={ed} onChange={(e) => setEd(e.target.value)} /></div>
          </div>
          <div><label className={field}>Location</label><select className={inp} value={loc} onChange={(e) => setLoc(e.target.value)}>{LOCATIONS.map((l) => <option key={l}>{l}</option>)}</select></div>
          {!item && <div><label className={field}>Notes (optional)</label><input className={inp} maxLength={500} value={notes} onChange={(e) => setNotes(e.target.value)} /></div>}
          {err && <p className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">{err}</p>}
        </div>
        <div className="mt-5 flex justify-end gap-2">
          <Button variant="outline" onClick={onClose}>Cancel</Button>
          <Button onClick={submit} disabled={busy}>{busy ? "Saving..." : item ? "Save changes" : "Add item"}</Button>
        </div>
      </Card>
    </div>
  );
}