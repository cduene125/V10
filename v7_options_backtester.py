from dataclasses import dataclass
import pandas as pd
from data_fetcher import get_stock_bars
from indicators import prepare_indicators
from options_pricing import estimate_option_premium, simulate_option_exit_price

@dataclass
class V7OptionsBacktestResult:
    trades: pd.DataFrame
    summary: dict
    recommendations: list

def _nearest_spy_strike(price: float) -> float:
    return float(round(price))

def _simulate_option_trade(df, entry_idx, direction, entry_price, strike, atr, dte, max_hold_bars=15):
    est = estimate_option_premium(direction, entry_price, strike, atr, dte)
    entry_premium = est.premium
    stop_premium = entry_premium * 0.70
    target_premium = entry_premium * 1.50
    end_idx = min(len(df) - 1, entry_idx + max_hold_bars)
    exit_premium = entry_premium
    exit_underlying = entry_price
    exit_reason = "TIME EXIT"
    exit_time = df.iloc[end_idx]["timestamp"]
    bars_held = max_hold_bars
    for j in range(entry_idx + 1, end_idx + 1):
        current_underlying = float(df.iloc[j]["close"])
        held = j - entry_idx
        current_premium = simulate_option_exit_price(entry_premium, entry_price, current_underlying, direction, est.delta, held, est.theta_per_bar)
        if current_premium <= stop_premium:
            return df.iloc[j]["timestamp"], current_underlying, current_premium, "OPTION STOP", held, est
        if current_premium >= target_premium:
            return df.iloc[j]["timestamp"], current_underlying, current_premium, "OPTION TARGET", held, est
        exit_premium = current_premium
        exit_underlying = current_underlying
        bars_held = held
    return exit_time, exit_underlying, exit_premium, exit_reason, bars_held, est

def run_v7_options_backtest(symbol="SPY", timeframe=5, lookback_days=30, opening_range_minutes=15,
                            min_relative_volume=0.80, avoid_lunch=True, dte=0, max_hold_bars=15):
    bars = get_stock_bars(symbol, timeframe, lookback_days)
    df = prepare_indicators(bars, opening_range_minutes)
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
        if pd.isna(orh) or pd.isna(orl) or pd.isna(rvol) or pd.isna(atr):
            continue
        if float(rvol) < min_relative_volume:
            continue
        direction = None
        setup = None
        if price > vwap and ema9 > ema21 and price > float(orh):
            direction = "CALL"
            setup = "CALL_VWAP_EMA_ORB"
        elif price < vwap and ema9 < ema21 and price < float(orl):
            direction = "PUT"
            setup = "PUT_VWAP_EMA_ORB"
        if direction is None:
            continue
        strike = _nearest_spy_strike(price)
        exit_time, exit_underlying, exit_premium, exit_reason, bars_held, est = _simulate_option_trade(
            df, i, direction, price, strike, float(atr), dte, max_hold_bars
        )
        pnl_pct = (exit_premium - est.premium) / est.premium
        trades.append({
            "entry_time": ts, "exit_time": exit_time, "symbol": symbol, "direction": direction, "setup": setup,
            "entry_underlying": price, "exit_underlying": exit_underlying, "strike": strike,
            "entry_premium_est": est.premium, "exit_premium_est": exit_premium, "pnl_pct_option_est": pnl_pct,
            "win": pnl_pct > 0, "exit_reason": exit_reason, "bars_held": bars_held, "hour": ts.hour,
            "relative_volume": float(rvol), "vwap_distance_pct": abs(price - vwap) / price,
            "delta_est": est.delta, "theta_per_bar_est": est.theta_per_bar,
        })
        cooldown_until_idx = i + max_hold_bars
    trades_df = pd.DataFrame(trades)
    if trades_df.empty:
        return V7OptionsBacktestResult(trades_df, {"trades": 0, "win_rate": 0, "avg_option_pnl_pct": 0,
            "total_option_pnl_pct": 0, "max_drawdown_pct": 0, "best_hour": None, "worst_hour": None},
            ["No option trades triggered. Try longer lookback or lower relative-volume threshold."])
    trades_df["equity_curve"] = trades_df["pnl_pct_option_est"].cumsum()
    running_max = trades_df["equity_curve"].cummax()
    drawdown = trades_df["equity_curve"] - running_max
    by_hour = trades_df.groupby("hour")["pnl_pct_option_est"].mean().sort_values(ascending=False)
    summary = {
        "trades": int(len(trades_df)), "win_rate": float(trades_df["win"].mean()),
        "avg_option_pnl_pct": float(trades_df["pnl_pct_option_est"].mean()),
        "total_option_pnl_pct": float(trades_df["pnl_pct_option_est"].sum()),
        "max_drawdown_pct": float(drawdown.min()),
        "best_hour": int(by_hour.index[0]) if len(by_hour) else None,
        "worst_hour": int(by_hour.index[-1]) if len(by_hour) else None,
    }
    recs = []
    recs.append("Estimated options win rate is below 50%. Require stronger entry confirmation." if summary["win_rate"] < 0.50 else "Estimated options win rate is above 50%. Paper-test further before trusting live.")
    if summary["max_drawdown_pct"] < -1.00:
        recs.append("Estimated option drawdown is large. Reduce position size or tighten filters.")
    if summary["worst_hour"] is not None:
        recs.append(f"Consider blocking trades around hour {summary['worst_hour']}:00.")
    if summary["best_hour"] is not None:
        recs.append(f"Best estimated option performance appeared around hour {summary['best_hour']}:00.")
    return V7OptionsBacktestResult(trades_df, summary, recs)
