"use client";

import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  CartesianGrid,
} from "recharts";
import { format } from "date-fns";
import type { Trade } from "@/lib/supabase";

type Props = { trades: Trade[] };

export function EquityCurve({ trades }: Props) {
  // Build cumulative PnL series from closed trades sorted by exit_at
  const sorted = [...trades]
    .filter((t) => t.status === "closed" && t.exit_at && t.pnl != null)
    .sort((a, b) => new Date(a.exit_at!).getTime() - new Date(b.exit_at!).getTime());

  let cumulative = 0;
  const data = sorted.map((t) => {
    cumulative += t.pnl!;
    return {
      date: format(new Date(t.exit_at!), "MM/dd HH:mm"),
      equity: parseFloat(cumulative.toFixed(2)),
    };
  });

  if (data.length === 0) {
    return (
      <div className="bg-gray-900 border border-gray-800 rounded-xl p-6 flex items-center justify-center text-gray-500">
        No closed trades yet
      </div>
    );
  }

  return (
    <div className="bg-gray-900 border border-gray-800 rounded-xl p-4">
      <p className="text-gray-400 text-xs uppercase tracking-wider mb-3">Cumulative PnL</p>
      <ResponsiveContainer width="100%" height={240}>
        <LineChart data={data} margin={{ top: 4, right: 8, left: 0, bottom: 0 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="#1f2937" />
          <XAxis
            dataKey="date"
            tick={{ fill: "#6b7280", fontSize: 11 }}
            tickLine={false}
            axisLine={false}
          />
          <YAxis
            tick={{ fill: "#6b7280", fontSize: 11 }}
            tickLine={false}
            axisLine={false}
            tickFormatter={(v) => `$${v}`}
          />
          <Tooltip
            contentStyle={{ background: "#111827", border: "1px solid #374151", borderRadius: 8 }}
            labelStyle={{ color: "#9ca3af" }}
            formatter={(v: number) => [`$${v.toFixed(2)}`, "Cum. PnL"]}
          />
          <Line
            type="monotone"
            dataKey="equity"
            stroke="#0ea5e9"
            strokeWidth={2}
            dot={false}
            activeDot={{ r: 4, fill: "#0ea5e9" }}
          />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
