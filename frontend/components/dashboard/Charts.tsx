"use client";
import {
  Area, AreaChart, Bar, BarChart, CartesianGrid, Cell, Legend, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from "recharts";
import type { Point } from "@/types";

export const PALETTE = ["#0d9488", "#f97316", "#3b82f6", "#8b5cf6", "#22c55e", "#eab308", "#ef4444", "#64748b"];
const tick = { fontSize: 11, fill: "#64748b" };

function Empty() {
  return <div className="flex h-full items-center justify-center text-sm text-navy-400">No data in this period</div>;
}
const hasData = (d: Point[]) => d.length > 0 && d.some((p) => p.value > 0);

export function BarSimple({ data, color = "#0d9488", horizontal = false, height = 240 }: { data: Point[]; color?: string; horizontal?: boolean; height?: number }) {
  if (!hasData(data)) return <div style={{ height }}><Empty /></div>;
  return (
    <div style={{ height }}>
      <ResponsiveContainer width="100%" height="100%">
        {horizontal ? (
          <BarChart data={data} layout="vertical" margin={{ left: 8, right: 12 }}>
            <CartesianGrid strokeDasharray="3 3" horizontal={false} stroke="#e8ecf4" />
            <XAxis type="number" tick={tick} />
            <YAxis type="category" dataKey="label" tick={tick} width={120} />
            <Tooltip />
            <Bar dataKey="value" fill={color} radius={[0, 6, 6, 0]} />
          </BarChart>
        ) : (
          <BarChart data={data} margin={{ left: -8, right: 8 }}>
            <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#e8ecf4" />
            <XAxis dataKey="label" tick={tick} interval="preserveStartEnd" />
            <YAxis tick={tick} />
            <Tooltip />
            <Bar dataKey="value" fill={color} radius={[6, 6, 0, 0]} />
          </BarChart>
        )}
      </ResponsiveContainer>
    </div>
  );
}

export function AreaSimple({ data, color = "#0d9488", height = 240 }: { data: Point[]; color?: string; height?: number }) {
  if (!hasData(data)) return <div style={{ height }}><Empty /></div>;
  const id = `g${color.replace("#", "")}`;
  return (
    <div style={{ height }}>
      <ResponsiveContainer width="100%" height="100%">
        <AreaChart data={data} margin={{ left: -8, right: 8 }}>
          <defs>
            <linearGradient id={id} x1="0" y1="0" x2="0" y2="1">
              <stop offset="5%" stopColor={color} stopOpacity={0.35} />
              <stop offset="95%" stopColor={color} stopOpacity={0} />
            </linearGradient>
          </defs>
          <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#e8ecf4" />
          <XAxis dataKey="label" tick={tick} interval="preserveStartEnd" />
          <YAxis tick={tick} />
          <Tooltip />
          <Area type="monotone" dataKey="value" stroke={color} strokeWidth={2} fill={`url(#${id})`} />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}

export function Donut({ data, height = 260, colors = PALETTE, maxSlices = 7 }: { data: Point[]; height?: number; colors?: string[]; maxSlices?: number }) {
  if (!hasData(data)) return <div style={{ height }}><Empty /></div>;
  let rows = data.filter((d) => d.value > 0);
  if (rows.length > maxSlices) {
    const rest = rows.slice(maxSlices).reduce((a, b) => a + b.value, 0);
    rows = [...rows.slice(0, maxSlices), { label: "Others", value: rest }];
  }
  return (
    <div style={{ height }}>
      <ResponsiveContainer width="100%" height="100%">
        <PieChart>
          <Pie data={rows} dataKey="value" nameKey="label" innerRadius={52} outerRadius={82} paddingAngle={2}>
            {rows.map((_, i) => <Cell key={i} fill={colors[i % colors.length]} />)}
          </Pie>
          <Tooltip />
          <Legend iconType="circle" wrapperStyle={{ fontSize: 11 }} />
        </PieChart>
      </ResponsiveContainer>
    </div>
  );
}