import Link from "next/link";
import { Construction } from "lucide-react";
import { Card } from "@/components/ui/primitives";

export default function ComingSoon({ title, phase, description, features }: {
  title: string; phase: number; description: string; features: string[];
}) {
  return (
    <div className="mx-auto max-w-2xl">
      <Card className="p-8 text-center">
        <div className="mx-auto mb-4 flex h-14 w-14 items-center justify-center rounded-2xl bg-brand-50 text-brand-600">
          <Construction className="h-7 w-7" />
        </div>
        <h1 className="text-2xl font-bold text-navy-800">{title}</h1>
        <p className="mt-1 text-sm font-semibold text-brand-600">Planned for Phase {phase}</p>
        <p className="mx-auto mt-3 max-w-md text-sm text-navy-500">{description}</p>
        <ul className="mx-auto mt-6 max-w-sm space-y-2 text-left text-sm text-navy-600">
          {features.map((f) => (
            <li key={f} className="flex gap-2"><span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-brand-500" />{f}</li>
          ))}
        </ul>
        <p className="mt-6 text-xs text-navy-400">This module is not built yet. Nothing on this page is simulated.</p>
        <Link href="/" className="mt-4 inline-block text-sm font-medium text-brand-600 hover:underline">Back to dashboard</Link>
      </Card>
    </div>
  );
}