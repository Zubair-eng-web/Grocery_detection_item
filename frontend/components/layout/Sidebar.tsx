"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { Leaf, X } from "lucide-react";
import { BUILT_PHASE, NAV } from "@/lib/nav";
import { cn } from "@/lib/utils";

export default function Sidebar({ collapsed, mobileOpen, onClose }: { collapsed: boolean; mobileOpen: boolean; onClose: () => void }) {
  const pathname = usePathname();
  return (
    <>
      {mobileOpen && <div className="fixed inset-0 z-30 bg-navy-900/40 lg:hidden" onClick={onClose} />}
      <aside
        className={cn(
          "fixed inset-y-0 left-0 z-40 flex w-64 flex-col border-r border-navy-100 bg-white transition-all duration-300",
          collapsed ? "lg:w-[76px]" : "lg:w-64",
          mobileOpen ? "translate-x-0" : "-translate-x-full lg:translate-x-0"
        )}
      >
        <div className="flex h-16 items-center gap-3 border-b border-navy-100 px-4">
          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-gradient-to-br from-brand-500 to-emerald-500 text-white shadow-soft">
            <Leaf className="h-5 w-5" />
          </div>
          <div className={cn("min-w-0 flex-1", collapsed && "lg:hidden")}>
            <p className="truncate text-[15px] font-bold leading-tight text-navy-900">FreshScan AI</p>
            <p className="truncate text-[11px] text-navy-400">Smart Grocery Intelligence</p>
          </div>
          <button className="rounded-lg p-1 text-navy-400 hover:bg-navy-50 lg:hidden" onClick={onClose} aria-label="Close menu">
            <X className="h-5 w-5" />
          </button>
        </div>
        <nav className="flex-1 space-y-0.5 overflow-y-auto px-3 py-4">
          {NAV.map((item) => {
            const active = item.href === "/" ? pathname === "/" : pathname.startsWith(item.href);
            const Icon = item.icon;
            return (
              <Link
                key={item.href}
                href={item.href}
                onClick={onClose}
                title={item.label}
                className={cn(
                  "group relative flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition-colors",
                  active ? "bg-brand-50 text-brand-700" : "text-navy-500 hover:bg-navy-50 hover:text-navy-800"
                )}
              >
                {active && <span className="absolute left-0 top-2 bottom-2 w-1 rounded-r-full bg-brand-600" />}
                <Icon className={cn("h-[18px] w-[18px] shrink-0", active ? "text-brand-600" : "text-navy-400 group-hover:text-navy-600")} />
                <span className={cn("flex-1 truncate", collapsed && "lg:hidden")}>{item.label}</span>
                {item.phase > BUILT_PHASE && (
                  <span className={cn("rounded-full bg-navy-50 px-1.5 py-0.5 text-[10px] font-semibold text-navy-400", collapsed && "lg:hidden")}>
                    P{item.phase}
                  </span>
                )}
              </Link>
            );
          })}
        </nav>
      </aside>
    </>
  );
}