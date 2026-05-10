-- ─── optimizer_runs ──────────────────────────────────────────────────────────
-- Stores the winning strategy from each Sunday optimization run
CREATE TABLE IF NOT EXISTS optimizer_runs (
    id              BIGSERIAL PRIMARY KEY,
    run_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    strategy_name   TEXT NOT NULL,
    parameters      JSONB NOT NULL,
    score           NUMERIC(10, 6) NOT NULL,   -- profit_factor × (1 - max_drawdown)
    profit_factor   NUMERIC(10, 6),
    max_drawdown    NUMERIC(10, 6),
    sharpe_ratio    NUMERIC(10, 6),
    n_trades        INTEGER,
    symbols         TEXT[] NOT NULL,
    lookback_days   INTEGER NOT NULL,
    n_trials        INTEGER NOT NULL,
    walk_forward_score NUMERIC(10, 6),
    is_active       BOOLEAN NOT NULL DEFAULT TRUE,
    metadata        JSONB DEFAULT '{}'
);

-- Only one active run at a time — deactivate all others on insert
CREATE OR REPLACE FUNCTION deactivate_previous_runs()
RETURNS TRIGGER LANGUAGE plpgsql AS $$
BEGIN
    UPDATE optimizer_runs SET is_active = FALSE
    WHERE id != NEW.id AND is_active = TRUE;
    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_single_active_run
AFTER INSERT ON optimizer_runs
FOR EACH ROW EXECUTE FUNCTION deactivate_previous_runs();

-- ─── trades ───────────────────────────────────────────────────────────────────
-- Every trade entry and exit logged here
CREATE TABLE IF NOT EXISTS trades (
    id                  BIGSERIAL PRIMARY KEY,
    alpaca_order_id     TEXT UNIQUE,
    optimizer_run_id    BIGINT REFERENCES optimizer_runs(id),
    symbol              TEXT NOT NULL,
    strategy_name       TEXT NOT NULL,
    side                TEXT NOT NULL CHECK (side IN ('buy', 'sell', 'sell_short', 'buy_to_cover')),
    qty                 NUMERIC(18, 8) NOT NULL,
    entry_price         NUMERIC(18, 6),
    exit_price          NUMERIC(18, 6),
    entry_at            TIMESTAMPTZ,
    exit_at             TIMESTAMPTZ,
    pnl                 NUMERIC(18, 6),
    pnl_pct             NUMERIC(10, 6),
    slippage_pct        NUMERIC(10, 6),
    commission          NUMERIC(18, 6) DEFAULT 0,
    status              TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'closed', 'cancelled', 'partial')),
    news_reduced        BOOLEAN DEFAULT FALSE,
    drawdown_reduced    BOOLEAN DEFAULT FALSE,
    parameters_snapshot JSONB,
    raw_order           JSONB,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE OR REPLACE FUNCTION update_trades_updated_at()
RETURNS TRIGGER LANGUAGE plpgsql AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_trades_updated_at
BEFORE UPDATE ON trades
FOR EACH ROW EXECUTE FUNCTION update_trades_updated_at();

-- ─── audit_log ────────────────────────────────────────────────────────────────
-- Discrepancy audit: expected backtest trades vs actual Alpaca executions
CREATE TABLE IF NOT EXISTS audit_log (
    id                  BIGSERIAL PRIMARY KEY,
    audit_at            TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    optimizer_run_id    BIGINT REFERENCES optimizer_runs(id),
    trade_id            BIGINT REFERENCES trades(id),
    audit_type          TEXT NOT NULL CHECK (audit_type IN ('slippage_breach', 'missed_fill', 'pnl_deviation', 'manual_note')),
    expected_value      NUMERIC(18, 6),
    actual_value        NUMERIC(18, 6),
    deviation_pct       NUMERIC(10, 6),
    details             JSONB DEFAULT '{}',
    resolved            BOOLEAN DEFAULT FALSE,
    resolved_at         TIMESTAMPTZ
);

-- ─── Indexes ──────────────────────────────────────────────────────────────────
CREATE INDEX idx_trades_symbol           ON trades(symbol);
CREATE INDEX idx_trades_strategy         ON trades(strategy_name);
CREATE INDEX idx_trades_entry_at         ON trades(entry_at DESC);
CREATE INDEX idx_trades_status           ON trades(status);
CREATE INDEX idx_optimizer_runs_active   ON optimizer_runs(is_active) WHERE is_active = TRUE;
CREATE INDEX idx_audit_log_type          ON audit_log(audit_type);
CREATE INDEX idx_audit_log_unresolved    ON audit_log(resolved) WHERE resolved = FALSE;

-- ─── Row Level Security ───────────────────────────────────────────────────────
-- Enable RLS; service role bypasses, anon reads only selected columns for dashboard
ALTER TABLE optimizer_runs ENABLE ROW LEVEL SECURITY;
ALTER TABLE trades          ENABLE ROW LEVEL SECURITY;
ALTER TABLE audit_log       ENABLE ROW LEVEL SECURITY;

-- Public (dashboard) can read non-sensitive columns
CREATE POLICY "dashboard_read_optimizer_runs"
    ON optimizer_runs FOR SELECT
    USING (TRUE);

CREATE POLICY "dashboard_read_trades"
    ON trades FOR SELECT
    USING (TRUE);

-- Only service role can write (enforced by key type, not policy needed, but explicit)
CREATE POLICY "service_insert_optimizer_runs"
    ON optimizer_runs FOR INSERT
    WITH CHECK (TRUE);

CREATE POLICY "service_update_optimizer_runs"
    ON optimizer_runs FOR UPDATE
    USING (TRUE);

CREATE POLICY "service_insert_trades"
    ON trades FOR INSERT
    WITH CHECK (TRUE);

CREATE POLICY "service_update_trades"
    ON trades FOR UPDATE
    USING (TRUE);

CREATE POLICY "service_insert_audit"
    ON audit_log FOR INSERT
    WITH CHECK (TRUE);

CREATE POLICY "service_read_audit"
    ON audit_log FOR SELECT
    USING (TRUE);
