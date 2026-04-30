from dataclasses import dataclass
import pandas as pd
from data_fetcher import get_stock_bars
from indicators import prepare_indicators

@dataclass
class BacktestResult:
    trades: pd.DataFrame
    summary: dict
    recommendations: list

def _simulate_trade(df, entry_idx, direction, entry_price, atr, max_hold_bars=15):
    stop_distance = atr * 0.50 if atr and atr > 0 else entry_price * 0.002
    target_distance = atr * 0.75 if atr and atr > 0 else entry_price * 0.003

    if direction == "CALL":
        stop = entry_price - stop_distance
        target = entry_price + target_distance
    else:
        stop = entry_price + stop_distance
        target = entry_price - target_distance

    end_idx = min(len(df) - 1, entry_idx + max_hold_bars)
    exit_price = float(df.iloc[end_idx]["close"])
    exit_reason = "TIME EXIT"
    exit_time = df.iloc[end_idx]["timestamp"]

    for j in range(entry_idx + 1, end_idx + 1):
        high = float(df.iloc[j]["high"])
        low = float(df.iloc[j]["low"])

        if direction == "CALL":
            if low <= stop:
                return df.iloc[j]["timestamp"], stop, "STOP", (stop - entry_price) / entry_price
            if high >= target:
                return df.iloc[j]["timestamp"], target, "TARGET", (target - entry_price) / entry_price

        if direction == "PUT":
            if high >= stop:
                return df.iloc[j]["timestamp"], stop, "STOP", (entry_price - stop) / entry_price
            if low <= target:
                return df.iloc[j]["timestamp"], target, "TARGET", (entry_price - target) / entry_price

    pnl = (exit_price - entry_price) / entry_price if direction == "CALL" else (entry_price - exit_price) / entry_price
    return exit_time, exit_price, exit_reason, pnl

def run_backtest(
    symbol="SPY",
    timeframe=5,
    lookback_days=30,
    opening_range_minutes=15,
    min_relative_volume=0.80,
    avoid_lunch=True,
    max_hold_bars=15,
) -> BacktestResult:
    bars = get_stock_bars(symbol, timeframe, lookback_days)
    df = prepare_indicators(bars, opening_range_minutes)

    trades = []
    cooldown_until_idx = -1

    for i in range(30, len(df) - max_hold_bars - 1):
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

        if pd.isna(orh) or pd.isna(orl) or pd.isna(rvol):
            continue

        if float(rvol) < min_relative_volume:
            continue

        direction = None
        setup = None

        if price > vwap and ema9 > ema21 and price > float(orh):
            direction = "CALL"
            setup = "VWAP+EMA+ORH_BREAK"
        elif price < vwap and ema9 < ema21 and price < float(orl):
            direction = "PUT"
            setup = "VWAP+EMA+ORL_BREAK"

        if direction is None:
            continue

        exit_time, exit_price, exit_reason, pnl = _simulate_trade(
            df,
            i,
            direction,
            price,
            None if pd.isna(atr) else float(atr),
            max_hold_bars,
        )

        trades.append({
            "entry_time": ts,
            "exit_time": exit_time,
            "symbol": symbol,
            "direction": direction,
            "setup": setup,
            "entry_price": price,
            "exit_price": exit_price,
            "exit_reason": exit_reason,
            "pnl_pct_underlying": pnl,
            "win": pnl > 0,
            "hour": ts.hour,
            "relative_volume": float(rvol),
            "vwap_distance_pct": abs(price - vwap) / price,
        })

        cooldown_until_idx = i + max_hold_bars

    trades_df = pd.DataFrame(trades)

    if trades_df.empty:
        return BacktestResult(
            trades_df,
            {
                "trades": 0,
                "win_rate": 0,
                "avg_pnl_pct": 0,
                "total_pnl_pct": 0,
                "max_drawdown_pct": 0,
                "best_hour": None,
                "worst_hour": None,
            },
            ["No trades triggered. Try a longer lookback or lower relative-volume threshold."],
        )

    trades_df["equity_curve"] = trades_df["pnl_pct_underlying"].cumsum()
    running_max = trades_df["equity_curve"].cummax()
    drawdown = trades_df["equity_curve"] - running_max
    by_hour = trades_df.groupby("hour")["pnl_pct_underlying"].mean().sort_values(ascending=False)

    summary = {
        "trades": int(len(trades_df)),
        "win_rate": float(trades_df["win"].mean()),
        "avg_pnl_pct": float(trades_df["pnl_pct_underlying"].mean()),
        "total_pnl_pct": float(trades_df["pnl_pct_underlying"].sum()),
        "max_drawdown_pct": float(drawdown.min()),
        "best_hour": int(by_hour.index[0]) if len(by_hour) else None,
        "worst_hour": int(by_hour.index[-1]) if len(by_hour) else None,
    }

    recs = []
    if summary["win_rate"] < 0.50:
        recs.append("Win rate is below 50%. Increase entry threshold or require stronger confirmation.")
    else:
        recs.append("Win rate is above 50%. Paper-test these rules further.")

    if summary["max_drawdown_pct"] < -0.02:
        recs.append("Drawdown is meaningful. Reduce risk per trade or tighten no-trade filters.")

    if summary["worst_hour"] is not None:
        recs.append(f"Consider avoiding trades around hour {summary['worst_hour']}:00.")

    if summary["best_hour"] is not None:
        recs.append(f"Best average performance appeared around hour {summary['best_hour']}:00.")

    if trades_df["vwap_distance_pct"].median() < 0.0015:
        recs.append("Many trades are close to VWAP. Increase VWAP distance filter to reduce chop.")

    return BacktestResult(trades_df, summary, recs)
