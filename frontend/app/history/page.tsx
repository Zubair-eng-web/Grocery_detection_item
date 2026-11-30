"use client";
import { Suspense, useState } from "react";
import { useSearchParams } from "next/navigation";
import { ChevronLeft, ChevronRight } from "lucide-react";
import { api } from "@/lib/api";
import { useApi } from "@/hooks/useApi";
import type { Paged, ScanListItem } from "@/types";
import { Badge, Button, Card, EmptyState, ErrorState, Skeleton } from "@/components/ui/primitives";
import ScanReview from "@/components/scanner/ScanReview";
import { formatDate } from "@/lib/utils";

function HistoryView() {
  const sp = useSearchParams();
  const q = Number(sp.get("open"));
  const [open, setOpen] = useState<number | null>(Number.isInteger(q) && q > 0 ? q : null);
  const [page, setPage] = useState(1);
  const list = useApi(() => api<Paged<ScanListItem>>("/api/detection/sessions", { params: { page, page_size: 10 } }), [page]);

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-bold text-navy-900">Scan History</h1>
        <p className="text-sm text-navy-400">{list.data ? `${list.data.total} scans` : "Loading..."} - open a scan to review, re-scan or save to inventory</p>
      </div>
      {list.error && <ErrorState message={list.error} onRetry={list.reload} />}
      {list.loading && !list.data && <Skeleton className="h-64" />}
      {list.data && (
        <Card className="overflow-hidden">
          {list.data.items.length === 0 ? <EmptyState title="No scans yet" description="Run a scan from the AI Grocery Scanner." /> : (
            <div className="overflow-x-auto">
              <table className="w-full min-w-[720px] text-left text-sm">
                <thead className="border-b border-navy-100 bg-navy-50/60 text-xs uppercase text-navy-400">
                  <tr><th className="px-4 py-3">Scan</th><th className="px-4 py-3">Date</th><th className="px-4 py-3">Source</th><th className="px-4 py-3">Images</th><th className="px-4 py-3">Detected</th><th className="px-4 py-3">Avg conf.</th><th className="px-4 py-3">Status</th><th /></tr>
                </thead>
                <tbody>
                  {list.data.items.map((s) => (
                    <tr key={s.id} className="border-b border-navy-50 last:border-0 hover:bg-navy-50/40">
                      <td className="px-4 py-3 font-medium text-navy-800">#{s.id} {s.is_demo && <Badge tone="purple">DEMO</Badge>}</td>
                      <td className="px-4 py-3 text-navy-600">{formatDate(s.created_at)}</td>
                      <td className="px-4 py-3 text-navy-600">{s.source}</td>
                      <td className="px-4 py-3 text-navy-600">{s.image_count}</td>
                      <td className="px-4 py-3 text-navy-600">{s.detected_count}</td>
                      <td className="px-4 py-3 text-navy-600">{s.avg_confidence ? `${Math.round(s.avg_confidence * 100)}%` : "-"}</td>
                      <td className="px-4 py-3"><Badge tone={s.status === "no_model" ? "amber" : "green"}>{s.status === "no_model" ? "No model" : "Completed"}</Badge></td>
                      <td className="px-4 py-3 text-right"><Button size="sm" variant="outline" disabled={!s.has_images} onClick={() => setOpen(s.id)}>{s.has_images ? "Open" : "No images"}</Button></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          <div className="flex items-center justify-between border-t border-navy-100 px-4 py-3 text-sm text-navy-500">
            <span>Page {list.data.page} of {list.data.pages}</span>
            <div className="flex gap-2">
              <Button size="sm" variant="outline" disabled={page <= 1} onClick={() => setPage((p) => p - 1)}><ChevronLeft className="h-4 w-4" />Prev</Button>
              <Button size="sm" variant="outline" disabled={page >= list.data.pages} onClick={() => setPage((p) => p + 1)}>Next<ChevronRight className="h-4 w-4" /></Button>
            </div>
          </div>
        </Card>
      )}
      {open && <ScanReview key={open} scanId={open} onDeleted={() => { setOpen(null); list.reload(); }} />}
    </div>
  );
}

export default function HistoryPage() {
  return <Suspense fallback={null}><HistoryView /></Suspense>;
}