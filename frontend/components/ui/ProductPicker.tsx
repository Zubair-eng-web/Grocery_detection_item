"use client";
import { useEffect, useState } from "react";
import { Search } from "lucide-react";
import { api } from "@/lib/api";
import { useApi } from "@/hooks/useApi";
import type { Paged, Product } from "@/types";
import { cn } from "@/lib/utils";

export default function ProductPicker({ value, onChange }: { value: Product | null; onChange: (p: Product) => void }) {
  const [q, setQ] = useState("");
  const [d, setD] = useState("");
  useEffect(() => {
    const t = setTimeout(() => setD(q), 300);
    return () => clearTimeout(t);
  }, [q]);
  const { data, error } = useApi(() => api<Paged<Product>>("/api/products", { params: { search: d, page_size: 8 } }), [d]);
  return (
    <div className="space-y-2">
      <div className="relative">
        <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-navy-400" />
        <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search product name, brand or barcode"
          className="w-full rounded-xl border border-navy-100 bg-white py-2 pl-9 pr-3 text-sm outline-none focus:border-brand-400" />
      </div>
      {error && <p className="text-xs text-red-600">{error}</p>}
      <div className="max-h-44 overflow-auto rounded-xl border border-navy-100">
        {data?.items.map((p) => (
          <button type="button" key={p.id} onClick={() => onChange(p)}
            className={cn("flex w-full items-center justify-between px-3 py-2 text-left text-sm hover:bg-navy-50", value?.id === p.id && "bg-brand-50")}>
            <span className="truncate text-navy-800">{p.name}</span>
            <span className="ml-2 shrink-0 text-xs text-navy-400">{p.category} - {p.unit}</span>
          </button>
        ))}
        {data && data.items.length === 0 && <p className="px-3 py-4 text-center text-sm text-navy-400">No products found</p>}
      </div>
      {value && <p className="text-xs text-navy-500">Selected: <b>{value.name}</b> (unit: {value.unit})</p>}
    </div>
  );
}