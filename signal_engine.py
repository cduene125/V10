from dataclasses import dataclass
import pandas as pd

@dataclass
class SignalResult:
    symbol: str
    bias: str
    confidence: int
    reasons: list
    warnings: list
    latest_price: float
    vwap: float
    atr: float | None
    opening_range_high: float | None
    opening_range_low: float | None
    entry_trigger: float | None
    invalidation_level: float | None
    underlying_target_1: float | None
    underlying_target_2: float | None

def generate_signal(df: pd.DataFrame, symbol: str = "SPY") -> SignalResult:
    latest = df.iloc[-1]

    price = float(latest["close"])
    vwap = float(latest["session_vwap"])
    ema9 = float(latest["ema_9"])
    ema21 = float(latest["ema_21"])
    atr_raw = latest.get("atr")
    atr = None if pd.isna(atr_raw) else float(atr_raw)
    rvol = latest.get("relative_volume")
    orh = latest.get("opening_range_high")
    orl = latest.get("opening_range_low")

    bullish = 0
    bearish = 0
    reasons = []
    warnings = []

    if price > vwap:
        bullish += 20
        reasons.append("Price is above VWAP")
    elif price < vwap:
        bearish += 20
        reasons.append("Price is below VWAP")

    if ema9 > ema21:
        bullish += 20
        reasons.append("9 EMA is above 21 EMA")
    elif ema9 < ema21:
        bearish += 20
        reasons.append("9 EMA is below 21 EMA")

    if pd.notna(orh) and price > float(orh):
        bullish += 25
        reasons.append("Price broke opening range high")
    elif pd.notna(orl) and price < float(orl):
        bearish += 25
        reasons.append("Price broke opening range low")
    else:
        warnings.append("No clear opening range break")

    if pd.notna(rvol):
        rvol = float(rvol)
        if rvol >= 1.5:
            bullish += 10
            bearish += 10
            reasons.append(f"Strong relative volume: {rvol:.2f}x")
        elif rvol < 0.8:
            warnings.append(f"Weak relative volume: {rvol:.2f}x")

    candle_range = float(latest["high"] - latest["low"])
    if candle_range > 0:
        close_position = (price - float(latest["low"])) / candle_range
        if close_position >= 0.70:
            bullish += 10
            reasons.append("Latest candle closed near high")
        elif close_position <= 0.30:
            bearish += 10
            reasons.append("Latest candle closed near low")

    if abs(price - vwap) / price < 0.001:
        warnings.append("Price is close to VWAP chop zone")

    if bullish >= bearish + 15 and bullish >= 50:
        bias = "CALL"
        confidence = min(100, bullish)
        trigger = float(orh) if pd.notna(orh) else price
        invalidation = max(vwap, float(orl)) if pd.notna(orl) else vwap
        target1 = price + (atr * 0.5 if atr else price * 0.002)
        target2 = price + (atr if atr else price * 0.004)
    elif bearish >= bullish + 15 and bearish >= 50:
        bias = "PUT"
        confidence = min(100, bearish)
        trigger = float(orl) if pd.notna(orl) else price
        invalidation = min(vwap, float(orh)) if pd.notna(orh) else vwap
        target1 = price - (atr * 0.5 if atr else price * 0.002)
        target2 = price - (atr if atr else price * 0.004)
    else:
        bias = "NO TRADE"
        confidence = max(bullish, bearish)
        trigger = None
        invalidation = None
        target1 = None
        target2 = None

    return SignalResult(
        symbol=symbol.upper(),
        bias=bias,
        confidence=int(confidence),
        reasons=reasons,
        warnings=warnings,
        latest_price=price,
        vwap=vwap,
        atr=atr,
        opening_range_high=None if pd.isna(orh) else float(orh),
        opening_range_low=None if pd.isna(orl) else float(orl),
        entry_trigger=trigger,
        invalidation_level=invalidation,
        underlying_target_1=target1,
        underlying_target_2=target2,
    )
