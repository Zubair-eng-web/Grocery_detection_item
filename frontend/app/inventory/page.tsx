"use client";
import { Suspense, useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import { ChevronLeft, ChevronRight, Download, Minus, Pencil, Plus, Search, Trash2 } from "lucide-react";
import { API_BASE, api } from "@/lib/api";
import { useApi } from "@/hooks/useApi";
import type { Category, InventoryItem, Paged } from "@/types";
import { Badge, Button, Card, EmptyState, ErrorState, Skeleton } from "@/components/ui/primitives";
import ConfirmDialog from "@/components/ui/confirm-dialog";
import ItemForm from "@/components/inventory/ItemForm";
import { useToast } from "@/components/ui/toast";
import { SOURCE, STATUS } from "@/lib/status";
import { formatDate } from "@/lib/utils";

const LOCATIONS = ["Refrigerator", "Freezer", "Pantry", "Kitchen Cabinet", "Other"];
const sel = "rounded-xl border border-navy-100 bg-white px-3 py-2 text-sm text-navy-700 outline-none focus:border-brand-400";

function InventoryView() {
  const toast = useToast();
  const sp = useSearchParams();
  const q = sp.get("q") ?? "";
  const [search, setSearch] = useState(q);
  const [debounced, setDebounced] = useState(q);
  const [category, setCategory] = useState("");
  const [location, setLocation] = useState("");
  const [status, setStatus] = useState("");
  const [sort, setSort] = useState("expiry");
  const [order, setOrder] = useState("asc");
  const [page, setPage] = useState(1);
  const [toDelete, setToDelete] = useState<InventoryItem | null>(null);
  const [editing, setEditing] = useState<InventoryItem | "new" | null>(null);

  useEffect(() => { setSearch(q); }, [q]);
  useEffect(() => {
    const t = setTimeout(() => { setDebounced(search); setPage(1); }, 300);
    return () => clearTimeout(t);
  }, [search]);

  const cats = useApi(() => api<Category[]>("/api/categories"), []);
  const params = { search: debounced, category_id: category, location, status, sort, order, page, page_size: 15 };
  const { data, error, loading, reload } = useApi(() => api<Paged<InventoryItem>>("/api/inventory", { params }), [debounced, category, location, status, sort, order, page]);

  async function adjust(it: InventoryItem, sign: 1 | -1) {
    const step = it.unit === "kg" || it.unit === "L" ? 0.5 : 1;
    if (sign < 0 && it.quantity - step < 0) { toast.push("error", "Quantity cannot go below zero"); return; }
    try {
      await api(`/api/inventory/${it.id}/adjust`, { method: "POST", body: JSON.stringify({ delta: sign * step }) });
      reload();
    } catch (e) { toast.push("error", (e as Error).message); }
  }

  async function remove() {
    if (!toDelete) return;
    try {
      await api(`/api/inventory/${toDelete.id}`, { method: "DELETE" });
      toast.push("success", `${toDelete.name} removed`);
      setToDelete(null);
      reload();
    } catch (e) { toast.push("error", (e as Error).message); }
  }

  const exportUrl = `${API_BASE}/api/inventory/export/csv?` + new URLSearchParams(
    Object.entries({ search: debounced, category_id: category, location, status, sort, order }).filter(([, v]) => v) as [string, string][]
  ).toString();

  return (
    <div className="space-y-5">
      <div className="flex flex-col gap-3 md:flex-row md:items-end md:justify-between">
        <div>
          <h1 className="text-2xl font-bold text-navy-900">Grocery Inventory</h1>
          <p className="text-sm text-navy-400">{data ? `${data.total} items` : "Loading..."}</p>
        </div>
        <div className="flex gap-2"><Button onClick={() => setEditing("new")}><Plus className="h-4 w-4" />Add item</Button><a href={exportUrl}><Button variant="outline"><Download className="h-4 w-4" />Export CSV</Button></a></div>
      </div>

      <Card className="flex flex-wrap gap-2 p-3">
        <div className="relative min-w-[200px] flex-1">
          <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-navy-400" />
          <input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Search name, brand, SKU, barcode" className={sel + " w-full pl-9"} />
        </div>
        <select className={sel} value={category} onChange={(e) => { setCategory(e.target.value); setPage(1); }}>
          <option value="">All categories</option>
          {cats.data?.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
        </select>
        <select className={sel} value={location} onChange={(e) => { setLocation(e.target.value); setPage(1); }}>
          <option value="">All locations</option>
          {LOCATIONS.map((l) => <option key={l}>{l}</option>)}
        </select>
        <select className={sel} value={status} onChange={(e) => { setStatus(e.target.value); setPage(1); }}>
          <option value="">All statuses</option>
          {Object.entries(STATUS).map(([k, v]) => <option key={k} value={k}>{v.label}</option>)}
        </select>
        <select className={sel} value={sort} onChange={(e) => setSort(e.target.value)}>
          <option value="expiry">Sort: Expiry</option><option value="name">Sort: Name</option>
          <option value="quantity">Sort: Quantity</option><option value="created">Sort: Date added</option>
        </select>
        <select className={sel} value={order} onChange={(e) => setOrder(e.target.value)}>
          <option value="asc">Ascending</option><option value="desc">Descending</option>
        </select>
      </Card>

      {error && <ErrorState message={error} onRetry={reload} />}
      {loading && !data && <div className="space-y-2">{Array.from({ length: 8 }).map((_, i) => <Skeleton key={i} className="h-14" />)}</div>}

      {data && (
        <Card className="overflow-hidden">
          {data.items.length === 0 ? <EmptyState title="No items match your filters" description="Try clearing the search or filters." /> : (
            <div className="overflow-x-auto">
              <table className="w-full min-w-[820px] text-left text-sm">
                <thead className="border-b border-navy-100 bg-navy-50/60 text-xs uppercase text-navy-400">
                  <tr><th className="px-4 py-3">Product</th><th className="px-4 py-3">Category</th><th className="px-4 py-3">Quantity</th><th className="px-4 py-3">Expiry</th><th className="px-4 py-3">Location</th><th className="px-4 py-3">Status</th><th className="px-4 py-3">Source</th><th className="px-4 py-3" /></tr>
                </thead>
                <tbody>
                  {data.items.map((it) => (
                    <tr key={it.id} className="border-b border-navy-50 last:border-0 hover:bg-navy-50/40">
                      <td className="px-4 py-3"><p className="font-medium text-navy-800">{it.name}</p><p className="text-xs text-navy-400">{it.sku}{it.barcode ? ` - ${it.barcode}` : ""}</p></td>
                      <td className="px-4 py-3 text-navy-600">{it.category}</td>
                      <td className="px-4 py-3">
                        <div className="flex items-center gap-1.5">
                          <button onClick={() => adjust(it, -1)} className="rounded-md border border-navy-100 p-1 hover:bg-navy-50" aria-label="Decrease"><Minus className="h-3 w-3" /></button>
                          <span className="min-w-[56px] text-center font-medium">{it.quantity} {it.unit}</span>
                          <button onClick={() => adjust(it, 1)} className="rounded-md border border-navy-100 p-1 hover:bg-navy-50" aria-label="Increase"><Plus className="h-3 w-3" /></button>
                        </div>
                      </td>
                      <td className="px-4 py-3 text-navy-600">{formatDate(it.expiry_date)}{it.days_left !== null && <span className="block text-xs text-navy-400">{it.days_left < 0 ? `${-it.days_left}d ago` : `in ${it.days_left}d`}</span>}</td>
                      <td className="px-4 py-3 text-navy-600">{it.location}</td>
                      <td className="px-4 py-3"><Badge tone={STATUS[it.status]?.tone}>{STATUS[it.status]?.label}</Badge></td>
                      <td className="px-4 py-3"><Badge tone={SOURCE[it.data_source]?.tone}>{SOURCE[it.data_source]?.label ?? it.data_source}</Badge></td>
                      <td className="px-4 py-3 text-right"><button onClick={() => setEditing(it)} className="rounded-lg p-1.5 text-navy-400 hover:bg-navy-50 hover:text-navy-700" aria-label="Edit"><Pencil className="h-4 w-4" /></button><button onClick={() => setToDelete(it)} className="rounded-lg p-1.5 text-navy-400 hover:bg-red-50 hover:text-red-600" aria-label="Delete"><Trash2 className="h-4 w-4" /></button></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          <div className="flex items-center justify-between border-t border-navy-100 px-4 py-3 text-sm text-navy-500">
            <span>Page {data.page} of {data.pages}</span>
            <div className="flex gap-2">
              <Button size="sm" variant="outline" disabled={page <= 1} onClick={() => setPage((p) => p - 1)}><ChevronLeft className="h-4 w-4" />Prev</Button>
              <Button size="sm" variant="outline" disabled={page >= data.pages} onClick={() => setPage((p) => p + 1)}>Next<ChevronRight className="h-4 w-4" /></Button>
            </div>
          </div>
        </Card>
      )}

      {editing && <ItemForm item={editing === "new" ? null : editing} onClose={() => setEditing(null)} onSaved={() => { setEditing(null); reload(); }} />}
      <ConfirmDialog open={!!toDelete} title="Delete inventory item?" message={`"${toDelete?.name}" will be permanently removed from your inventory.`} confirmLabel="Delete" onConfirm={remove} onCancel={() => setToDelete(null)} />
    </div>
  );
}

export default function InventoryPage() {
  return <Suspense fallback={null}><InventoryView /></Suspense>;
}