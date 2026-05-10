import { createClient } from "@supabase/supabase-js";

const supabaseUrl = process.env.NEXT_PUBLIC_SUPABASE_URL!;
const supabaseKey = process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY!;

export const supabase = createClient(supabaseUrl, supabaseKey);

export type Trade = {
  id: number;
  symbol: string;
  strategy_name: string;
  side: string;
  qty: number;
  entry_price: number | null;
  exit_price: number | null;
  entry_at: string | null;
  exit_at: string | null;
  pnl: number | null;
  pnl_pct: number | null;
  slippage_pct: number | null;
  status: string;
  news_reduced: boolean;
  drawdown_reduced: boolean;
};

export type OptimizerRun = {
  id: number;
  run_at: string;
  strategy_name: string;
  parameters: Record<string, number>;
  score: number;
  profit_factor: number | null;
  max_drawdown: number | null;
  sharpe_ratio: number | null;
  n_trades: number | null;
  walk_forward_score: number | null;
  is_active: boolean;
};
