"use client";
import { createContext, useCallback, useContext, useState } from "react";
import { CheckCircle2, Info, XCircle } from "lucide-react";
import { cn } from "@/lib/utils";

type Kind = "success" | "error" | "info";
type ToastItem = { id: number; kind: Kind; text: string };

const Ctx = createContext<{ push: (kind: Kind, text: string) => void }>({ push: () => {} });
export const useToast = () => useContext(Ctx);

export function ToastProvider({ children }: { children: React.ReactNode }) {
  const [items, setItems] = useState<ToastItem[]>([]);
  const push = useCallback((kind: Kind, text: string) => {
    const id = Date.now() + Math.random();
    setItems((s) => [...s, { id, kind, text }]);
    setTimeout(() => setItems((s) => s.filter((t) => t.id !== id)), 3800);
  }, []);

  return (
    <Ctx.Provider value={{ push }}>
      {children}
      <div className="fixed bottom-4 right-4 z-[60] flex w-[min(92vw,360px)] flex-col gap-2">
        {items.map((t) => (
          <div key={t.id} className={cn("flex items-start gap-2 rounded-xl border bg-white px-4 py-3 text-sm shadow-soft",
            t.kind === "success" && "border-emerald-200", t.kind === "error" && "border-red-200", t.kind === "info" && "border-blue-200")}>
            {t.kind === "success" && <CheckCircle2 className="mt-0.5 h-4 w-4 text-emerald-600" />}
            {t.kind === "error" && <XCircle className="mt-0.5 h-4 w-4 text-red-600" />}
            {t.kind === "info" && <Info className="mt-0.5 h-4 w-4 text-blue-600" />}
            <span className="text-navy-700">{t.text}</span>
          </div>
        ))}
      </div>
    </Ctx.Provider>
  );
}