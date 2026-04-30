from dataclasses import dataclass
from data_fetcher import get_many_latest_bars
from indicators import prepare_indicators
from config import settings

@dataclass
class CorrelationResult:
    score_adjustment: int
    confirmation_label: str
    details: list
    warnings: list

def _trend(df):
    d = prepare_indicators(df)
    last = d.iloc[-1]
    price = float(last["close"])
    vwap = float(last["session_vwap"])
    ema9 = float(last["ema_9"])
    ema21 = float(last["ema_21"])
    start_idx = max(0, len(d) - 20)
    change = price / float(d.iloc[start_idx]["close"]) - 1 if len(d) > 20 else 0
    trend = "BULLISH" if price > vwap and ema9 > ema21 else "BEARISH" if price < vwap and ema9 < ema21 else "MIXED"
    return trend, change

def analyze_correlations(primary_bias: str, symbols=None) -> CorrelationResult:
    if primary_bias == "NO TRADE":
        return CorrelationResult(0, "NO TRADE", [], ["Correlation skipped."])

    data = get_many_latest_bars(list(symbols or settings.correlation_symbols), 5, 2)
    details = []
    warnings = []
    confirms = 0
    conflicts = 0

    for symbol, result in data.items():
        if isinstance(result, Exception):
            warnings.append(f"{symbol}: could not load data: {result}")
            continue

        trend, change = _trend(result)
        details.append(f"{symbol}: {trend}, 20-bar move {change:.2%}")

        if symbol in {"VXX", "VIXY"}:
            if primary_bias == "CALL" and trend == "BEARISH":
                confirms += 1
            elif primary_bias == "PUT" and trend == "BULLISH":
                confirms += 1
            elif trend != "MIXED":
                conflicts += 1
        elif primary_bias == "CALL" and trend == "BULLISH":
            confirms += 1
        elif primary_bias == "PUT" and trend == "BEARISH":
            confirms += 1
        elif trend != "MIXED":
            conflicts += 1

    if confirms >= 4 and conflicts <= 1:
        return CorrelationResult(10, "STRONG CONFIRMATION", details, warnings)
    if confirms >= 2 and conflicts <= 2:
        return CorrelationResult(5, "MODERATE CONFIRMATION", details, warnings)
    if conflicts >= 3:
        warnings.append("Several correlated assets disagree.")
        return CorrelationResult(-10, "CONFLICTING MARKET", details, warnings)

    warnings.append("Correlation confirmation is weak.")
    return CorrelationResult(0, "WEAK CONFIRMATION", details, warnings)
