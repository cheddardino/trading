"use client";

import { format } from "date-fns";
import type { Trade } from "@/lib/supabase";

type Props = { trades: Trade[] };

function badge(status: string) {
  const styles: Record<string, string> = {
    open:      "bg-yellow-900 text-yellow-300",
    closed:    "bg-gray-800 text-gray-300",
    cancelled: "bg-red-900 text-red-300",
    partial:   "bg-orange-900 text-orange-300",
  };
  return styles[status] ?? "bg-gray-700 text-gray-400";
}

export function TradesTable({ trades }: Props) {
  if (trades.length === 0) {
    return (
      <div className="bg-gray-900 border border-gray-800 rounded-xl p-6 text-gray-500 text-center">
        No trades found
      </div>
    );
  }

  return (
    <div className="bg-gray-900 border border-gray-800 rounded-xl overflow-hidden">
      <table className="w-full text-sm">
        <thead>
          <tr className="border-b border-gray-800 text-gray-400 text-xs uppercase">
            <th className="px-4 py-3 text-left">Symbol</th>
            <th className="px-4 py-3 text-left">Strategy</th>
            <th className="px-4 py-3 text-left">Side</th>
            <th className="px-4 py-3 text-right">Qty</th>
            <th className="px-4 py-3 text-right">Entry</th>
            <th className="px-4 py-3 text-right">Exit</th>
            <th className="px-4 py-3 text-right">PnL</th>
            <th className="px-4 py-3 text-right">Slip%</th>
            <th className="px-4 py-3 text-left">Status</th>
            <th className="px-4 py-3 text-left">Exit At</th>
          </tr>
        </thead>
        <tbody>
          {trades.map((t) => {
            const pnlPositive = t.pnl != null ? t.pnl > 0 : null;
            return (
              <tr key={t.id} className="border-b border-gray-800/50 hover:bg-gray-800/30 transition-colors">
                <td className="px-4 py-2 font-semibold text-white">{t.symbol}</td>
                <td className="px-4 py-2 text-gray-300">{t.strategy_name}</td>
                <td className={`px-4 py-2 ${t.side === "buy" ? "text-emerald-400" : "text-red-400"}`}>
                  {t.side.toUpperCase()}
                </td>
                <td className="px-4 py-2 text-right text-gray-300">{t.qty?.toFixed(4)}</td>
                <td className="px-4 py-2 text-right text-gray-300">
                  {t.entry_price != null ? `$${t.entry_price.toFixed(2)}` : "—"}
                </td>
                <td className="px-4 py-2 text-right text-gray-300">
                  {t.exit_price != null ? `$${t.exit_price.toFixed(2)}` : "—"}
                </td>
                <td className={`px-4 py-2 text-right font-medium ${
                  pnlPositive === true ? "text-emerald-400" : pnlPositive === false ? "text-red-400" : "text-gray-400"
                }`}>
                  {t.pnl != null ? `${t.pnl >= 0 ? "+" : ""}$${t.pnl.toFixed(2)}` : "—"}
                </td>
                <td className="px-4 py-2 text-right text-gray-400">
                  {t.slippage_pct != null ? `${(t.slippage_pct * 100).toFixed(3)}%` : "—"}
                </td>
                <td className="px-4 py-2">
                  <span className={`px-2 py-0.5 rounded text-xs ${badge(t.status)}`}>{t.status}</span>
                  {t.news_reduced && <span className="ml-1 text-yellow-500 text-xs" title="News reduced">N</span>}
                  {t.drawdown_reduced && <span className="ml-1 text-orange-500 text-xs" title="Drawdown reduced">D</span>}
                </td>
                <td className="px-4 py-2 text-gray-500 text-xs">
                  {t.exit_at ? format(new Date(t.exit_at), "MM/dd HH:mm") : "—"}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
