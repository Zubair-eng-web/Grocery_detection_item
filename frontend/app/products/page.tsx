"use client";
import { useEffect, useState } from "react";
import { ChevronLeft, ChevronRight, Search } from "lucide-react";
import { api } from "@/lib/api";
import { useApi } from "@/hooks/useApi";
import type { Category, Paged, Product } from "@/types";
import { Badge, Button, Card, EmptyState, ErrorState, Skeleton } from "@/components/ui/primitives";
import { formatPKR } from "@/lib/utils";

const sel = "rounded-xl border border-navy-100 bg-white px-3 py-2 text-sm text-navy-700 outline-none focus:border-brand-400";

export default function ProductsPage() {
  const [search, setSearch] = useState("");
  const [debounced, setDebounced] = useState("");
  const [category, setCategory] = useState("");
  const [page, setPage] = useState(1);
  useEffect(() => {
    const t = setTimeout(() => { setDebounced(search); setPage(1); }, 300);
    return () => clearTimeout(t);
  }, [search]);

  const cats = useApi(() => api<Category[]>("/api/categories"), []);
  const { data, error, loading, reload } = useApi(
    () => api<Paged<Product>>("/api/products", { params: { search: debounced, category_id: category, page, page_size: 20 } }),
    [debounced, category, page]
  );

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-bold text-navy-900">Product Catalog</h1>
        <p className="text-sm text-navy-400">{data ? `${data.total} products` : "Loading..."} - prices are estimates in PKR, not live market prices</p>
      </div>
      <Card className="flex flex-wrap gap-2 p-3">
        <div className="relative min-w-[200px] flex-1">
          <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-navy-400" />
          <input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Search products" className={sel + " w-full pl-9"} />
        </div>
        <select className={sel} value={category} onChange={(e) => { setCategory(e.target.value); setPage(1); }}>
          <option value="">All categories</option>
          {cats.data?.map((c) => <option key={c.id} value={c.id}>{c.name} ({c.product_count})</option>)}
        </select>
      </Card>

      {error && <ErrorState message={error} onRetry={reload} />}
      {loading && !data && <div className="space-y-2">{Array.from({ length: 8 }).map((_, i) => <Skeleton key={i} className="h-12" />)}</div>}
      {data && (
        <Card className="overflow-hidden">
          {data.items.length === 0 ? <EmptyState title="No products found" /> : (
            <div className="overflow-x-auto">
              <table className="w-full min-w-[720px] text-left text-sm">
                <thead className="border-b border-navy-100 bg-navy-50/60 text-xs uppercase text-navy-400">
                  <tr><th className="px-4 py-3">Product</th><th className="px-4 py-3">Category</th><th className="px-4 py-3">Brand</th><th className="px-4 py-3">SKU</th><th className="px-4 py-3">Barcode</th><th className="px-4 py-3">Est. price / unit</th></tr>
                </thead>
                <tbody>
                  {data.items.map((p) => (
                    <tr key={p.id} className="border-b border-navy-50 last:border-0 hover:bg-navy-50/40">
                      <td className="px-4 py-3 font-medium text-navy-800">{p.name} {p.is_demo && <Badge tone="purple">DEMO</Badge>}</td>
                      <td className="px-4 py-3 text-navy-600">{p.category}</td>
                      <td className="px-4 py-3 text-navy-600">{p.brand ?? "-"}</td>
                      <td className="px-4 py-3 text-navy-500">{p.sku}</td>
                      <td className="px-4 py-3 text-navy-500">{p.barcode ?? "-"}</td>
                      <td className="px-4 py-3 text-navy-700">{formatPKR(p.est_market_price)} / {p.unit}</td>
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
    </div>
  );
}