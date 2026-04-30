import pandas as pd

def prepare_indicators(df: pd.DataFrame, opening_range_minutes: int = 15) -> pd.DataFrame:
    out = df.copy()

    out["ema_9"] = out["close"].ewm(span=9, adjust=False).mean()
    out["ema_21"] = out["close"].ewm(span=21, adjust=False).mean()

    out["date"] = out["timestamp"].dt.date
    typical_price = (out["high"] + out["low"] + out["close"]) / 3
    out["tp_x_volume"] = typical_price * out["volume"]
    out["cum_tp_x_volume"] = out.groupby("date")["tp_x_volume"].cumsum()
    out["cum_volume"] = out.groupby("date")["volume"].cumsum()
    out["session_vwap"] = out["cum_tp_x_volume"] / out["cum_volume"]

    out["avg_volume"] = out["volume"].rolling(20).mean()
    out["relative_volume"] = out["volume"] / out["avg_volume"]

    prev_close = out["close"].shift(1)
    tr = pd.concat([
        out["high"] - out["low"],
        (out["high"] - prev_close).abs(),
        (out["low"] - prev_close).abs(),
    ], axis=1).max(axis=1)
    out["atr"] = tr.rolling(14).mean()

    out["minute_of_day"] = out["timestamp"].dt.hour * 60 + out["timestamp"].dt.minute
    market_open = 9 * 60 + 30
    opening_end = market_open + opening_range_minutes
    out["is_opening_range"] = (
        (out["minute_of_day"] >= market_open) &
        (out["minute_of_day"] < opening_end)
    )

    opening = (
        out[out["is_opening_range"]]
        .groupby("date")
        .agg(opening_range_high=("high", "max"), opening_range_low=("low", "min"))
        .reset_index()
    )

    return out.merge(opening, on="date", how="left")
