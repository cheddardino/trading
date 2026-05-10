import { supabase } from "@/lib/supabase";
import type { Trade, OptimizerRun } from "@/lib/supabase";
import { StatCard } from "@/components/StatCard";
import { EquityCurve } from "@/components/EquityCurve";
import { TradesTable } from "@/components/TradesTable";
import { format } from "date-fns";

// Revalidate every 60 seconds (ISR)
export const revalidate = 60;

async function getTrades(): Promise<Trade[]> {
  const { data, error } = await supabase
    .from("trades")
    .select("*")
    .order("entry_at", { ascending: false })
    .limit(200);
  if (error) throw error;
  return data ?? [];
}

async function getActiveRun(): Promise<OptimizerRun | null> {
  const { data, error } = await supabase
    .from("optimizer_runs")
    .select("*")
    .eq("is_active", true)
    .order("run_at", { ascending: false })
    .limit(1)
    .single();
  if (error) return null;
  return data;
}

export default async function DashboardPage() {
  const [trades, activeRun] = await Promise.all([getTrades(), getActiveRun()]);

  const closedTrades = trades.filter((t) => t.status === "closed");
  const totalPnl     = closedTrades.reduce((s, t) => s + (t.pnl ?? 0), 0);
  const winningTrades = closedTrades.filter((t) => (t.pnl ?? 0) > 0).length;
  const winRate      = closedTrades.length ? (winningTrades / closedTrades.length) * 100 : 0;
  const openTrades   = trades.filter((t) => t.status === "open");

  return (
    <div className="space-y-6 max-w-7xl mx-auto">

      {/* Active strategy banner */}
      {activeRun && (
        <div className="bg-brand/10 border border-brand/30 rounded-xl px-5 py-3 flex items-center gap-4">
          <span className="text-brand text-xs uppercase font-semibold tracking-wider">Active Strategy</span>
          <span className="text-white font-semibold">{activeRun.strategy_name}</span>
          <span className="text-gray-400 text-sm">
            OOS Score: {activeRun.walk_forward_score?.toFixed(4) ?? "—"}
          </span>
          <span className="text-gray-400 text-sm ml-auto">
            Run #{activeRun.id} — {format(new Date(activeRun.run_at), "MMM d, yyyy")}
          </span>
        </div>
      )}

      {/* Stats row */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <StatCard
          label="Total PnL"
          value={`${totalPnl >= 0 ? "+" : ""}$${totalPnl.toFixed(2)}`}
          positive={totalPnl > 0 ? true : totalPnl < 0 ? false : null}
        />
        <StatCard
          label="Win Rate"
          value={`${winRate.toFixed(1)}%`}
          sub={`${winningTrades} / ${closedTrades.length} trades`}
          positive={winRate >= 50 ? true : winRate > 0 ? false : null}
        />
        <StatCard
          label="Open Positions"
          value={openTrades.length}
          sub={openTrades.map((t) => t.symbol).join(", ") || "none"}
        />
        <StatCard
          label="Total Trades"
          value={closedTrades.length}
          sub={`${trades.filter((t) => t.news_reduced).length} news-reduced`}
        />
      </div>

      {/* Equity curve */}
      <EquityCurve trades={trades} />

      {/* Optimizer params */}
      {activeRun && (
        <div className="bg-gray-900 border border-gray-800 rounded-xl p-4">
          <p className="text-gray-400 text-xs uppercase tracking-wider mb-3">Optimizer Parameters</p>
          <div className="flex flex-wrap gap-3">
            {Object.entries(activeRun.parameters).map(([k, v]) => (
              <div key={k} className="bg-gray-800 rounded-lg px-3 py-1.5 text-sm">
                <span className="text-gray-400">{k}: </span>
                <span className="text-white font-medium">{typeof v === "number" ? v.toFixed(4) : String(v)}</span>
              </div>
            ))}
          </div>
          <div className="mt-3 flex gap-6 text-sm text-gray-400">
            <span>Profit Factor: <span className="text-white">{activeRun.profit_factor?.toFixed(2) ?? "—"}</span></span>
            <span>Max DD: <span className="text-white">{activeRun.max_drawdown != null ? `${(activeRun.max_drawdown * 100).toFixed(1)}%` : "—"}</span></span>
            <span>Sharpe: <span className="text-white">{activeRun.sharpe_ratio?.toFixed(2) ?? "—"}</span></span>
            <span>Backtest Trades: <span className="text-white">{activeRun.n_trades ?? "—"}</span></span>
          </div>
        </div>
      )}

      {/* Trades table */}
      <div>
        <p className="text-gray-400 text-xs uppercase tracking-wider mb-3">Recent Trades</p>
        <TradesTable trades={trades} />
      </div>

      <p className="text-center text-gray-600 text-xs">
        Auto-refreshes every 60s — data from Supabase
      </p>
    </div>
  );
}
