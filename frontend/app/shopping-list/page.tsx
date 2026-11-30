"use client";
import { useState } from "react";
import { Plus, Sparkles, Trash2 } from "lucide-react";
import { api } from "@/lib/api";
import { useApi } from "@/hooks/useApi";
import type { Product, ShopItem, ShopList } from "@/types";
import { Badge, Button, Card, EmptyState, ErrorState, Skeleton } from "@/components/ui/primitives";
import ConfirmDialog from "@/components/ui/confirm-dialog";
import ProductPicker from "@/components/ui/ProductPicker";
import { useToast } from "@/components/ui/toast";
import { cn, formatPKR } from "@/lib/utils";

const inp = "rounded-xl border border-navy-100 bg-white px-3 py-2 text-sm text-navy-700 outline-none focus:border-brand-400";

export default function ShoppingPage() {
  const toast = useToast();
  const { data, error, loading, reload } = useApi(() => api<ShopList[]>("/api/shopping-lists"), []);
  const [sel, setSel] = useState<number | null>(null);
  const [name, setName] = useState("");
  const [prod, setProd] = useState<Product | null>(null);
  const [qty, setQty] = useState("1");
  const [confirmDel, setConfirmDel] = useState(false);
  const active = data?.find((l) => l.id === sel) ?? data?.[0] ?? null;

  async function run(fn: () => Promise<unknown>, ok?: string) {
    try { await fn(); if (ok) toast.push("success", ok); reload(); } catch (e) { toast.push("error", (e as Error).message); }
  }
  function createList() {
    if (name.trim().length < 2) { toast.push("error", "List name must be at least 2 characters"); return; }
    run(async () => {
      const l = await api<ShopList>("/api/shopping-lists", { method: "POST", body: JSON.stringify({ name: name.trim() }) });
      setSel(l.id); setName("");
    }, "List created");
  }
  function addItem() {
    if (!active || !prod) { toast.push("error", "Choose a product first"); return; }
    const q = Number(qty);
    if (!(q > 0)) { toast.push("error", "Quantity must be greater than zero"); return; }
    const lid = active.id, pid = prod.id;
    run(async () => {
      await api(`/api/shopping-lists/${lid}/items`, { method: "POST", body: JSON.stringify({ product_id: pid, quantity: q }) });
      setProd(null); setQty("1");
    }, "Item added");
  }
  function suggest() {
    if (!active) return;
    const lid = active.id;
    run(async () => {
      const r = await api<{ added: number }>(`/api/shopping-lists/${lid}/suggest`, { method: "POST" });
      toast.push("info", r.added ? `${r.added} low-stock item(s) added` : "No low-stock items to add");
    });
  }
  const patch = (it: ShopItem, body: Record<string, unknown>) =>
    run(() => api(`/api/shopping-lists/items/${it.id}`, { method: "PATCH", body: JSON.stringify(body) }));
  const removeItem = (it: ShopItem) => run(() => api(`/api/shopping-lists/items/${it.id}`, { method: "DELETE" }));
  function removeList() {
    setConfirmDel(false);
    if (!active) return;
    const lid = active.id;
    run(async () => { await api(`/api/shopping-lists/${lid}`, { method: "DELETE" }); setSel(null); }, "List deleted");
  }

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-bold text-navy-900">Shopping List</h1>
        <p className="text-sm text-navy-400">Plan purchases and add low-stock items from your inventory. Prices are estimates in PKR.</p>
      </div>
      {error && <ErrorState message={error} onRetry={reload} />}
      {loading && !data && <Skeleton className="h-64" />}
      {data && (
        <div className="grid gap-4 lg:grid-cols-3">
          <Card className="space-y-3 p-4">
            <h3 className="text-sm font-semibold text-navy-800">Your lists</h3>
            <div className="flex gap-2">
              <input className={inp + " min-w-0 flex-1"} placeholder="New list name" value={name} onChange={(e) => setName(e.target.value)} onKeyDown={(e) => e.key === "Enter" && createList()} />
              <Button size="sm" onClick={createList}><Plus className="h-4 w-4" />Create</Button>
            </div>
            {data.length === 0 ? <p className="text-sm text-navy-400">No lists yet.</p> : (
              <div className="space-y-1.5">
                {data.map((l) => (
                  <button key={l.id} onClick={() => setSel(l.id)} className={cn("w-full rounded-xl border px-3 py-2 text-left", active?.id === l.id ? "border-brand-500 bg-brand-50" : "border-navy-100 hover:bg-navy-50")}>
                    <p className="flex items-center gap-2 text-sm font-medium text-navy-800">{l.name}{l.is_demo && <Badge tone="purple">DEMO</Badge>}</p>
                    <p className="text-xs text-navy-400">{l.done_count}/{l.item_count} bought - {formatPKR(l.remaining_est)} left</p>
                  </button>
                ))}
              </div>
            )}
          </Card>

          <div className="space-y-4 lg:col-span-2">
            {!active ? <Card><EmptyState title="Create a list to get started" /></Card> : (
              <>
                <Card className="flex flex-wrap items-center justify-between gap-3 p-4">
                  <div>
                    <h2 className="text-lg font-bold text-navy-900">{active.name}</h2>
                    <p className="text-xs text-navy-400">Estimated total {formatPKR(active.total_est)} - remaining {formatPKR(active.remaining_est)}</p>
                  </div>
                  <div className="flex gap-2">
                    <Button size="sm" variant="outline" onClick={suggest}><Sparkles className="h-3.5 w-3.5" />Add low-stock items</Button>
                    <Button size="sm" variant="danger" onClick={() => setConfirmDel(true)}><Trash2 className="h-3.5 w-3.5" />Delete list</Button>
                  </div>
                </Card>
                <Card className="space-y-3 p-4">
                  <h3 className="text-sm font-semibold text-navy-800">Add a product</h3>
                  <ProductPicker value={prod} onChange={setProd} />
                  <div className="flex gap-2">
                    <input type="number" min={0} step="any" className={inp + " w-24"} value={qty} onChange={(e) => setQty(e.target.value)} />
                    <Button onClick={addItem} disabled={!prod}><Plus className="h-4 w-4" />Add to list</Button>
                  </div>
                </Card>
                <Card className="overflow-hidden">
                  {active.items.length === 0 ? <EmptyState title="This list is empty" description="Add products above or use Add low-stock items." /> : (
                    <table className="w-full text-left text-sm">
                      <thead className="border-b border-navy-100 bg-navy-50/60 text-xs uppercase text-navy-400"><tr><th className="px-4 py-3">Bought</th><th className="px-4 py-3">Product</th><th className="px-4 py-3">Qty</th><th className="px-4 py-3">Est. price</th><th /></tr></thead>
                      <tbody>
                        {active.items.map((it) => (
                          <tr key={it.id} className="border-b border-navy-50 last:border-0">
                            <td className="px-4 py-2"><input type="checkbox" className="h-4 w-4" checked={it.purchased} onChange={() => patch(it, { purchased: !it.purchased })} /></td>
                            <td className={cn("px-4 py-2", it.purchased && "text-navy-300 line-through")}><p className="font-medium">{it.name}</p><p className="text-xs text-navy-400">{it.category}</p></td>
                            <td className="px-4 py-2">
                              <input key={`${it.id}-${it.quantity}`} type="number" min={0} step="any" defaultValue={it.quantity} className={inp + " w-20 py-1"}
                                onBlur={(e) => { const v = Number(e.target.value); if (v > 0 && v !== it.quantity) patch(it, { quantity: v }); else e.target.value = String(it.quantity); }} />
                              <span className="ml-1 text-xs text-navy-400">{it.unit}</span>
                            </td>
                            <td className="px-4 py-2 text-navy-700">{formatPKR(it.est_price)}</td>
                            <td className="px-4 py-2 text-right"><button onClick={() => removeItem(it)} className="rounded-lg p-1.5 text-navy-400 hover:bg-red-50 hover:text-red-600" aria-label="Remove"><Trash2 className="h-4 w-4" /></button></td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  )}
                </Card>
              </>
            )}
          </div>
        </div>
      )}
      <ConfirmDialog open={confirmDel} title="Delete this list?" message={`"${active?.name}" and all its items will be removed.`} confirmLabel="Delete" onConfirm={removeList} onCancel={() => setConfirmDel(false)} />
    </div>
  );
}