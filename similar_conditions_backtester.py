from dataclasses import dataclass, asdict
import pandas as pd

from data_fetcher import get_stock_bars
from indicators import prepare_indicators
from options_pricing import estimate_option_premium, simulate_option_exit_price


@dataclass
class SimilarBacktestSummary:
    ticker: str
    direction: str
    trades: int
    win_rate: float
    avg_option_pnl_pct: float
    total_option_pnl_pct: float
    max_drawdown_pct: float
    passed: bool
    quality_label: str
    recommendation: str


def _nearest_strike(price: float) -> float:
    return float(round(price))


def _simulate_option_trade(df, entry_idx, direction, entry_price, strike, atr, dte=0, max_hold_bars=15):
    estimate = estimate_option_premium(direction, entry_price, strike, atr, dte)
    entry_premium = estimate.premium

    stop_premium = entry_premium * 0.70
    target_premium = entry_premium * 1.50

    end_idx = min(len(df) - 1, entry_idx + max_hold_bars)

    exit_premium = entry_premium
    exit_reason = "TIME EXIT"
    bars_held = max_hold_bars

    for j in range(entry_idx + 1, end_idx + 1):
        current_underlying = float(df.iloc[j]["close"])
        held = j - entry_idx

        current_premium = simulate_option_exit_price(
            entry_premium=entry_premium,
            entry_underlying=entry_price,
            exit_underlying=current_underlying,
            option_type=direction,
            delta=estimate.delta,
            bars_held=held,
            theta_per_bar=estimate.theta_per_bar,
        )

        if current_premium <= stop_premium:
            return current_premium, "STOP", held, estimate

        if current_premium >= target_premium:
            return current_premium, "TARGET", held, estimate

        exit_premium = current_premium
        bars_held = held

    return exit_premium, exit_reason, bars_held, estimate


def run_similar_conditions_backtest(
    ticker: str,
    direction: str,
    timeframe: int = 5,
    lookback_days: int = 45,
    dte: int = 0,
    max_hold_bars: int = 15,
    min_relative_volume: float = 0.80,
    require_vwap_alignment: bool = True,
    require_ema_alignment: bool = True,
    require_orb_break: bool = True,
    avoid_lunch: bool = True,
):
    """
    Backtests historical candles that match the same basic condition type as the current live setup.

    Direction:
    - CALL requires historical bullish conditions
    - PUT requires historical bearish conditions

    Returns SimilarBacktestSummary + trades DataFrame.
    """
    if direction not in {"CALL", "PUT"}:
        summary = SimilarBacktestSummary(
            ticker=ticker,
            direction=direction,
            trades=0,
            win_rate=0,
            avg_option_pnl_pct=0,
            total_option_pnl_pct=0,
            max_drawdown_pct=0,
            passed=False,
            quality_label="NO TEST",
            recommendation="No historical test because current setup is not CALL or PUT.",
        )
        return summary, pd.DataFrame()

    bars = get_stock_bars(ticker, timeframe, lookback_days)
    df = prepare_indicators(bars, opening_range_minutes=15)

    trades = []
    cooldown_until_idx = -1

    for i in range(35, len(df) - max_hold_bars - 1):
        row = df.iloc[i]
        ts = row["timestamp"]

        if ts.hour < 9 or (ts.hour == 9 and ts.minute < 45):
            continue

        if avoid_lunch and 11 <= ts.hour < 13:
            continue

        if i <= cooldown_until_idx:
            continue

        price = float(row["close"])
        vwap = float(row["session_vwap"])
        ema9 = float(row["ema_9"])
        ema21 = float(row["ema_21"])
        rvol = row.get("relative_volume")
        atr = row.get("atr")
        orh = row.get("opening_range_high")
        orl = row.get("opening_range_low")

        if pd.isna(rvol) or pd.isna(atr) or pd.isna(orh) or pd.isna(orl):
            continue

        if float(rvol) < min_relative_volume:
            continue

        matched = True

        if direction == "CALL":
            if require_vwap_alignment and not (price > vwap):
                matched = False
            if require_ema_alignment and not (ema9 > ema21):
                matched = False
            if require_orb_break and not (price > float(orh)):
                matched = False

        if direction == "PUT":
            if require_vwap_alignment and not (price < vwap):
                matched = False
            if require_ema_alignment and not (ema9 < ema21):
                matched = False
            if require_orb_break and not (price < float(orl)):
                matched = False

        if not matched:
            continue

        strike = _nearest_strike(price)
        exit_premium, exit_reason, bars_held, estimate = _simulate_option_trade(
            df=df,
            entry_idx=i,
            direction=direction,
            entry_price=price,
            strike=strike,
            atr=float(atr),
            dte=dte,
            max_hold_bars=max_hold_bars,
        )

        pnl_pct = (exit_premium - estimate.premium) / estimate.premium

        trades.append({
            "entry_time": ts,
            "ticker": ticker,
            "direction": direction,
            "entry_underlying": price,
            "strike": strike,
            "entry_premium_est": estimate.premium,
            "exit_premium_est": exit_premium,
            "pnl_pct_option_est": pnl_pct,
            "win": pnl_pct > 0,
            "exit_reason": exit_reason,
            "bars_held": bars_held,
            "relative_volume": float(rvol),
            "vwap_distance_pct": abs(price - vwap) / price,
        })

        cooldown_until_idx = i + max_hold_bars

    trades_df = pd.DataFrame(trades)

    if trades_df.empty:
        summary = SimilarBacktestSummary(
            ticker=ticker,
            direction=direction,
            trades=0,
            win_rate=0,
            avg_option_pnl_pct=0,
            total_option_pnl_pct=0,
            max_drawdown_pct=0,
            passed=False,
            quality_label="NO SAMPLE",
            recommendation="No similar historical setups found. Treat current setup as unproven.",
        )
        return summary, trades_df

    trades_df["equity_curve"] = trades_df["pnl_pct_option_est"].cumsum()
    running_max = trades_df["equity_curve"].cummax()
    drawdown = trades_df["equity_curve"] - running_max

    trades = int(len(trades_df))
    win_rate = float(trades_df["win"].mean())
    avg_pnl = float(trades_df["pnl_pct_option_est"].mean())
    total_pnl = float(trades_df["pnl_pct_option_est"].sum())
    max_dd = float(drawdown.min())

    # Pass criteria are intentionally conservative.
    passed = trades >= 5 and win_rate >= 0.52 and avg_pnl > 0 and max_dd > -1.50

    if trades < 5:
        quality = "LOW SAMPLE"
        rec = "Too few similar setups. Do not rely heavily on this signal."
    elif passed and win_rate >= 0.60:
        quality = "STRONG HISTORICAL EDGE"
        rec = "Similar historical setups performed well. Current setup passes validation."
    elif passed:
        quality = "ACCEPTABLE HISTORICAL EDGE"
        rec = "Similar historical setups are acceptable but not elite. Use normal risk."
    elif avg_pnl <= 0:
        quality = "FAILED VALIDATION"
        rec = "Similar historical setups had negative average option P/L. Avoid or require stronger confirmation."
    else:
        quality = "MIXED VALIDATION"
        rec = "Historical results are mixed. Watch only or reduce size."

    summary = SimilarBacktestSummary(
        ticker=ticker,
        direction=direction,
        trades=trades,
        win_rate=round(win_rate, 4),
        avg_option_pnl_pct=round(avg_pnl, 4),
        total_option_pnl_pct=round(total_pnl, 4),
        max_drawdown_pct=round(max_dd, 4),
        passed=passed,
        quality_label=quality,
        recommendation=rec,
    )

    return summary, trades_df


def summary_to_dict(summary: SimilarBacktestSummary):
    return asdict(summary)
