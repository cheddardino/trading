# Trading Pipeline — Developer Guide

## Architecture

```
optimizer/   Module 1 — Sunday Optimizer (Optuna + vectorbt)
bridge/      Module 2 — NinjaScript Parameter Bridge (JSON + .cs generation)
trader/      Module 3 — Live Trading Engine (Alpaca execution)
monitor/     Module 4 — Monitoring, Audit, Telegram
dashboard/   Next.js frontend (Vercel)
migrations/  Supabase SQL schema
templates/   Jinja2 NinjaScript template
scripts/     Admin utilities
```

## Credentials

All secrets are loaded from `.env`. Copy `.env.example` → `.env` and fill in values.

**LIVE SWAP checkpoints** — search for `# LIVE SWAP` comments:
- `optimizer/config.py`    — ALPACA_BASE_URL
- `trader/alpaca_client.py` — `_IS_PAPER` flag + log line
- `.env.example`           — ALPACA_BASE_URL and ENV vars

## Running locally

```bash
# Install dependencies
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# Apply DB schema (follow instructions printed)
python scripts/apply_migration.py

# Run Sunday Optimizer
python -m optimizer.main

# Run the bridge (generates JSON + NinjaScript .cs)
python -m bridge.main

# Run live trader (paper mode)
python -m trader.main

# Run EOD monitor
python -m monitor.main eod

# Run Sunday report
python -m monitor.main sunday
```

## Dashboard (Next.js)

```bash
cd dashboard
cp .env.local.example .env.local   # fill in Supabase anon key
npm install
npm run dev                         # http://localhost:3000
```

Deploy to Vercel: connect the `dashboard/` subdirectory as the root.
Set `NEXT_PUBLIC_SUPABASE_URL` and `NEXT_PUBLIC_SUPABASE_ANON_KEY` in Vercel env vars.

## Railway Cron Jobs

See `railway.toml`:
- **sunday-optimizer**: `0 6 * * 0`  — Sunday 06:00 UTC
- **eod-monitor**:      `30 21 * * 1-5` — Weekdays 21:30 UTC (4:30 PM ET)
- **sunday-monitor**:   `0 8 * * 0`  — Sunday 08:00 UTC (after optimizer)
- **live-trader**:      always-on service

## Supabase Tables

| Table            | Purpose                                     |
|------------------|---------------------------------------------|
| optimizer_runs   | Weekly winning strategy + parameters        |
| trades           | Every entry/exit with PnL and slippage      |
| audit_log        | Slippage breaches and missed fill flags     |

One active optimizer run enforced by `trg_single_active_run` trigger.
