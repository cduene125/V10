from dataclasses import dataclass
from data_fetcher import get_stock_bars
from indicators import prepare_indicators

@dataclass
class MTFResult:
    score_adjustment: int
    label: str
    details: list
    warnings: list

def _bias(symbol: str, minutes: int):
    d = prepare_indicators(get_stock_bars(symbol, minutes, 7))
    last = d.iloc[-1]
    price = float(last["close"])
    vwap = float(last["session_vwap"])
    ema9 = float(last["ema_9"])
    ema21 = float(last["ema_21"])

    if price > vwap and ema9 > ema21:
        return "BULLISH"
    if price < vwap and ema9 < ema21:
        return "BEARISH"
    return "MIXED"

def analyze_mtf(symbol: str, primary_bias: str) -> MTFResult:
    if primary_bias == "NO TRADE":
        return MTFResult(0, "NO TRADE", [], ["MTF skipped."])

    desired = "BULLISH" if primary_bias == "CALL" else "BEARISH"
    details = []
    warnings = []
    confirms = 0

    for tf in [1, 5, 15]:
        try:
            b = _bias(symbol, tf)
            details.append(f"{tf}m: {b}")
            if b == desired:
                confirms += 1
            elif b != "MIXED":
                warnings.append(f"{tf}m conflicts with {primary_bias}.")
        except Exception as e:
            warnings.append(f"{tf}m failed: {e}")

    if confirms == 3:
        return MTFResult(10, "FULL MTF CONFIRMATION", details, warnings)
    if confirms == 2:
        return MTFResult(5, "PARTIAL MTF CONFIRMATION", details, warnings)
    return MTFResult(-10, "MTF CONFLICT", details, warnings + ["Multi-timeframe confirmation weak."])
