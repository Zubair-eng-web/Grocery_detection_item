"use client";
import { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { Bell, Boxes, ChevronRight, Menu, PanelLeft, Plus, ScanLine, Search, Settings, User } from "lucide-react";
import { api } from "@/lib/api";
import { NAV } from "@/lib/nav";
import { formatDate } from "@/lib/utils";
import { useClickAway } from "@/hooks/useClickAway";
import type { NotificationsResponse } from "@/types";

export default function Topbar({ onToggleCollapse, onOpenMobile }: { onToggleCollapse: () => void; onOpenMobile: () => void }) {
  const router = useRouter();
  const pathname = usePathname();
  const current = NAV.find((n) => (n.href === "/" ? pathname === "/" : pathname.startsWith(n.href)));
  const [q, setQ] = useState("");

  const [notifOpen, setNotifOpen] = useState(false);
  const [quickOpen, setQuickOpen] = useState(false);
  const [profileOpen, setProfileOpen] = useState(false);
  const [notifs, setNotifs] = useState<NotificationsResponse | null>(null);
  const nRef = useRef<HTMLDivElement>(null);
  const qRef = useRef<HTMLDivElement>(null);
  const pRef = useRef<HTMLDivElement>(null);
  useClickAway(nRef, useCallback(() => setNotifOpen(false), []));
  useClickAway(qRef, useCallback(() => setQuickOpen(false), []));
  useClickAway(pRef, useCallback(() => setProfileOpen(false), []));

  const loadNotifs = useCallback(() => {
    api<NotificationsResponse>("/api/notifications", { params: { page_size: 6 } }).then(setNotifs).catch(() => setNotifs(null));
  }, []);
  useEffect(() => { loadNotifs(); }, [loadNotifs, pathname]);

  async function markAll() {
    await api("/api/notifications/read-all", { method: "POST" }).catch(() => {});
    loadNotifs();
  }

  return (
    <header className="sticky top-0 z-20 flex h-16 items-center gap-3 border-b border-navy-100 bg-white/90 px-4 backdrop-blur md:px-6">
      <button className="rounded-lg p-2 text-navy-500 hover:bg-navy-50 lg:hidden" onClick={onOpenMobile} aria-label="Open menu"><Menu className="h-5 w-5" /></button>
      <button className="hidden rounded-lg p-2 text-navy-500 hover:bg-navy-50 lg:block" onClick={onToggleCollapse} aria-label="Collapse sidebar"><PanelLeft className="h-5 w-5" /></button>

      <nav className="hidden items-center gap-1 text-sm text-navy-400 md:flex">
        <Link href="/" className="hover:text-navy-700">FreshScan AI</Link>
        <ChevronRight className="h-3.5 w-3.5" />
        <span className="font-semibold text-navy-700">{current?.label ?? "Page"}</span>
      </nav>

      <form className="relative ml-auto max-w-md flex-1" onSubmit={(e) => { e.preventDefault(); router.push(`/inventory?q=${encodeURIComponent(q)}`); }}>
        <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-navy-400" />
        <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search inventory..." className="w-full rounded-xl border border-navy-100 bg-navy-50/60 py-2 pl-9 pr-3 text-sm outline-none focus:border-brand-400 focus:bg-white" />
      </form>

      <div ref={qRef} className="relative">
        <button onClick={() => setQuickOpen((o) => !o)} className="flex items-center gap-1.5 rounded-xl bg-brand-600 px-3 py-2 text-sm font-medium text-white hover:bg-brand-700">
          <Plus className="h-4 w-4" /><span className="hidden sm:inline">Quick actions</span>
        </button>
        {quickOpen && (
          <div className="absolute right-0 mt-2 w-52 rounded-xl border border-navy-100 bg-white p-1.5 shadow-soft">
            {[{ l: "New AI scan", h: "/scanner", i: ScanLine }, { l: "View inventory", h: "/inventory", i: Boxes }, { l: "Settings", h: "/settings", i: Settings }].map((a) => (
              <Link key={a.h} href={a.h} onClick={() => setQuickOpen(false)} className="flex items-center gap-2 rounded-lg px-3 py-2 text-sm text-navy-600 hover:bg-navy-50"><a.i className="h-4 w-4" />{a.l}</Link>
            ))}
          </div>
        )}
      </div>

      <div ref={nRef} className="relative">
        <button onClick={() => { setNotifOpen((o) => !o); loadNotifs(); }} className="relative rounded-xl p-2 text-navy-500 hover:bg-navy-50" aria-label="Notifications">
          <Bell className="h-5 w-5" />
          {!!notifs?.unread && <span className="absolute -right-0.5 -top-0.5 flex h-4 min-w-4 items-center justify-center rounded-full bg-red-500 px-1 text-[10px] font-bold text-white">{notifs.unread}</span>}
        </button>
        {notifOpen && (
          <div className="absolute right-0 mt-2 w-80 rounded-xl border border-navy-100 bg-white shadow-soft">
            <div className="flex items-center justify-between border-b border-navy-100 px-4 py-3">
              <p className="text-sm font-semibold text-navy-800">Notifications</p>
              <button onClick={markAll} className="text-xs font-medium text-brand-600 hover:underline">Mark all read</button>
            </div>
            <div className="max-h-72 overflow-y-auto">
              {!notifs?.items.length && <p className="px-4 py-6 text-center text-sm text-navy-400">No notifications</p>}
              {notifs?.items.map((n) => (
                <div key={n.id} className="border-b border-navy-50 px-4 py-2.5 last:border-0">
                  <p className={`text-sm ${n.is_read ? "text-navy-500" : "font-semibold text-navy-800"}`}>{n.title}</p>
                  <p className="text-xs text-navy-400">{n.message}</p>
                  <p className="mt-0.5 text-[10px] text-navy-300">{formatDate(n.created_at)}</p>
                </div>
              ))}
            </div>
            <Link href="/notifications" onClick={() => setNotifOpen(false)} className="block border-t border-navy-100 px-4 py-2.5 text-center text-sm font-medium text-brand-600 hover:bg-navy-50">View all</Link>
          </div>
        )}
      </div>

      <div ref={pRef} className="relative">
        <button onClick={() => setProfileOpen((o) => !o)} className="flex h-9 w-9 items-center justify-center rounded-full bg-gradient-to-br from-brand-500 to-emerald-500 text-white" aria-label="Profile"><User className="h-4 w-4" /></button>
        {profileOpen && (
          <div className="absolute right-0 mt-2 w-56 rounded-xl border border-navy-100 bg-white p-1.5 shadow-soft">
            <div className="px-3 py-2"><p className="text-sm font-semibold text-navy-800">Demo User</p><p className="text-xs text-navy-400">demo@freshscan.local</p></div>
            <Link href="/settings" onClick={() => setProfileOpen(false)} className="flex items-center gap-2 rounded-lg px-3 py-2 text-sm text-navy-600 hover:bg-navy-50"><Settings className="h-4 w-4" />Settings</Link>
          </div>
        )}
      </div>
    </header>
  );
}