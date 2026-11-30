"use client";
import { useState } from "react";
import { Bell, CheckCheck } from "lucide-react";
import { api } from "@/lib/api";
import { useApi } from "@/hooks/useApi";
import type { NotificationsResponse } from "@/types";
import { Badge, Button, Card, EmptyState, ErrorState, Skeleton } from "@/components/ui/primitives";
import { useToast } from "@/components/ui/toast";
import { cn, formatDate } from "@/lib/utils";

export default function NotificationsPage() {
  const toast = useToast();
  const [unreadOnly, setUnreadOnly] = useState(false);
  const { data, error, loading, reload } = useApi(
    () => api<NotificationsResponse>("/api/notifications", { params: { unread_only: unreadOnly ? "true" : "", page_size: 50 } }),
    [unreadOnly]
  );

  async function readOne(id: number) {
    try { await api(`/api/notifications/${id}/read`, { method: "POST" }); reload(); } catch (e) { toast.push("error", (e as Error).message); }
  }
  async function readAll() {
    try { await api("/api/notifications/read-all", { method: "POST" }); toast.push("success", "All notifications marked as read"); reload(); } catch (e) { toast.push("error", (e as Error).message); }
  }

  return (
    <div className="mx-auto max-w-3xl space-y-5">
      <div className="flex items-end justify-between">
        <div>
          <h1 className="text-2xl font-bold text-navy-900">Notifications</h1>
          <p className="text-sm text-navy-400">{data ? `${data.unread} unread` : "Loading..."}</p>
        </div>
        <div className="flex gap-2">
          <Button variant="outline" onClick={() => setUnreadOnly((u) => !u)}>{unreadOnly ? "Show all" : "Unread only"}</Button>
          <Button onClick={readAll} disabled={!data?.unread}><CheckCheck className="h-4 w-4" />Mark all read</Button>
        </div>
      </div>
      {error && <ErrorState message={error} onRetry={reload} />}
      {loading && !data && <div className="space-y-2">{Array.from({ length: 5 }).map((_, i) => <Skeleton key={i} className="h-16" />)}</div>}
      {data && (data.items.length === 0 ? <Card><EmptyState title="No notifications" /></Card> : (
        <div className="space-y-2">
          {data.items.map((n) => (
            <Card key={n.id} className={cn("flex items-start gap-3 p-4", !n.is_read && "border-brand-200 bg-brand-50/40")}>
              <div className="mt-0.5 rounded-lg bg-navy-50 p-2 text-navy-500"><Bell className="h-4 w-4" /></div>
              <div className="min-w-0 flex-1">
                <div className="flex flex-wrap items-center gap-2"><p className={cn("text-sm", n.is_read ? "text-navy-600" : "font-semibold text-navy-900")}>{n.title}</p><Badge>{n.type}</Badge>{n.is_demo && <Badge tone="purple">DEMO</Badge>}</div>
                <p className="text-sm text-navy-500">{n.message}</p>
                <p className="mt-1 text-xs text-navy-300">{formatDate(n.created_at)}</p>
              </div>
              {!n.is_read && <Button size="sm" variant="ghost" onClick={() => readOne(n.id)}>Mark read</Button>}
            </Card>
          ))}
        </div>
      ))}
    </div>
  );
}