"""
5 vectorbt-compatible signal generators.
Each function accepts a DataFrame (OHLCV) and strategy-specific params,
returns (entries: pd.Series[bool], exits: pd.Series[bool]).

Strategies:
  1. vwap_reversion
  2. ema_crossover
  3. rsi_mean_reversion
  4. bollinger_breakout
  5. momentum
"""
import numpy as np
import pandas as pd


# ─── helpers ──────────────────────────────────────────────────────────────────

def _ema(series: pd.Series, period: int) -> pd.Series:
    return series.ewm(span=period, adjust=False).mean()


def _rsi(series: pd.Series, period: int) -> pd.Series:
    delta = series.diff()
    gain  = delta.clip(lower=0)
    loss  = (-delta).clip(lower=0)
    avg_gain = gain.ewm(com=period - 1, adjust=False).mean()
    avg_loss = loss.ewm(com=period - 1, adjust=False).mean()
    rs = avg_gain / avg_loss.replace(0, np.nan)
    return 100 - (100 / (1 + rs))


def _typical_price(df: pd.DataFrame) -> pd.Series:
    return (df["high"] + df["low"] + df["close"]) / 3


def _vwap(df: pd.DataFrame) -> pd.Series:
    tp  = _typical_price(df)
    tpv = tp * df["volume"]
    return tpv.cumsum() / df["volume"].cumsum()


# ─── 1. VWAP Reversion ────────────────────────────────────────────────────────

def vwap_reversion(df: pd.DataFrame, params: dict) -> tuple[pd.Series, pd.Series]:
    """
    Buy when close drops `entry_pct` below VWAP.
    Exit when close reverts above VWAP by `exit_pct`.

    params: entry_pct (0.002–0.03), exit_pct (0.001–0.02), rsi_filter (30–50)
    """
    entry_pct  = params["entry_pct"]
    exit_pct   = params["exit_pct"]
    rsi_filter = params.get("rsi_filter", 40)

    vwap    = _vwap(df)
    rsi     = _rsi(df["close"], 14)
    entries = (df["close"] < vwap * (1 - entry_pct)) & (rsi < rsi_filter)
    exits   = df["close"] > vwap * (1 + exit_pct)
    return entries, exits


# ─── 2. EMA Crossover ─────────────────────────────────────────────────────────

def ema_crossover(df: pd.DataFrame, params: dict) -> tuple[pd.Series, pd.Series]:
    """
    Buy when fast EMA crosses above slow EMA.
    Sell when fast EMA crosses below slow EMA.

    params: fast (5–30), slow (20–100)
    """
    fast = _ema(df["close"], params["fast_period"])
    slow = _ema(df["close"], params["slow_period"])

    entries = (fast > slow) & (fast.shift(1) <= slow.shift(1))
    exits   = (fast < slow) & (fast.shift(1) >= slow.shift(1))
    return entries, exits


# ─── 3. RSI Mean Reversion ────────────────────────────────────────────────────

def rsi_mean_reversion(df: pd.DataFrame, params: dict) -> tuple[pd.Series, pd.Series]:
    """
    Buy when RSI falls below oversold; exit when RSI rises above overbought.

    params: rsi_period (7–21), oversold (20–40), overbought (60–80)
    """
    rsi      = _rsi(df["close"], params["rsi_period"])
    entries  = rsi < params["oversold"]
    exits    = rsi > params["overbought"]
    return entries, exits


# ─── 4. Bollinger Breakout ────────────────────────────────────────────────────

def bollinger_breakout(df: pd.DataFrame, params: dict) -> tuple[pd.Series, pd.Series]:
    """
    Buy breakout above upper band; exit when price falls back to mid-band.

    params: bb_period (10–30), bb_std (1.5–3.0)
    """
    period   = params["bb_period"]
    n_std    = params["bb_std"]
    mid      = df["close"].rolling(period).mean()
    std      = df["close"].rolling(period).std()
    upper    = mid + n_std * std

    entries  = df["close"] > upper
    exits    = df["close"] < mid
    return entries, exits


# ─── 5. Momentum ──────────────────────────────────────────────────────────────

def momentum(df: pd.DataFrame, params: dict) -> tuple[pd.Series, pd.Series]:
    """
    Buy when n-day return exceeds threshold; hold for hold_days then exit.

    params: lookback (5–30), threshold (0.01–0.05), hold_days (3–15)
    """
    lookback  = params["lookback"]
    threshold = params["threshold"]
    hold_days = params["hold_days"]

    ret      = df["close"].pct_change(lookback)
    entries  = ret > threshold
    # exit exactly hold_days after entry (shift forward)
    exits    = entries.shift(hold_days).fillna(False).astype(bool)
    return entries, exits


# ─── Registry ─────────────────────────────────────────────────────────────────

STRATEGIES: dict[str, callable] = {
    "vwap_reversion":    vwap_reversion,
    "ema_crossover":     ema_crossover,
    "rsi_mean_reversion": rsi_mean_reversion,
    "bollinger_breakout": bollinger_breakout,
    "momentum":          momentum,
}


def suggest_params(trial, strategy_name: str) -> dict:
    """Optuna trial → strategy-specific hyperparameter dict."""
    if strategy_name == "vwap_reversion":
        return {
            "entry_pct":  trial.suggest_float("entry_pct",  0.002, 0.03),
            "exit_pct":   trial.suggest_float("exit_pct",   0.001, 0.02),
            "rsi_filter": trial.suggest_int("rsi_filter",   25, 50),
        }
    if strategy_name == "ema_crossover":
        fast = trial.suggest_int("fast_period", 5, 30)
        slow = trial.suggest_int("slow_period", fast + 5, 100)
        return {"fast_period": fast, "slow_period": slow}
    if strategy_name == "rsi_mean_reversion":
        return {
            "rsi_period": trial.suggest_int("rsi_period", 7, 21),
            "oversold":   trial.suggest_int("oversold",   20, 40),
            "overbought": trial.suggest_int("overbought", 60, 80),
        }
    if strategy_name == "bollinger_breakout":
        return {
            "bb_period": trial.suggest_int("bb_period", 10, 30),
            "bb_std":    trial.suggest_float("bb_std",  1.5, 3.0),
        }
    if strategy_name == "momentum":
        return {
            "lookback":  trial.suggest_int("lookback",  5, 30),
            "threshold": trial.suggest_float("threshold", 0.01, 0.05),
            "hold_days": trial.suggest_int("hold_days",  3, 15),
        }
    raise ValueError(f"Unknown strategy: {strategy_name}")
