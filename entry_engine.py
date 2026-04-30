from dataclasses import dataclass

@dataclass
class EntryResult:
    confirmed: bool
    label: str
    score_adjustment: int
    notes: list
    warnings: list

def analyze_entry(signal, df) -> EntryResult:
    if signal.bias == "NO TRADE":
        return EntryResult(False, "NO TRADE", 0, [], ["No entry because signal is NO TRADE."])

    if len(df) < 5:
        return EntryResult(False, "INSUFFICIENT DATA", 0, [], ["Not enough candles."])

    last = df.iloc[-1]
    prev = df.iloc[-2]
    price = float(last["close"])
    prev_close = float(prev["close"])
    high = float(last["high"])
    low = float(last["low"])
    trigger = signal.entry_trigger
    invalidation = signal.invalidation_level

    if trigger is None or invalidation is None:
        return EntryResult(False, "NO TRIGGER", -5, [], ["No trigger level available."])

    if signal.bias == "CALL":
        broke = prev_close <= trigger and price > trigger
        holding = price > trigger and low >= invalidation
        strong = price > (low + (high - low) * 0.65) if high > low else False
        if broke or (holding and strong):
            return EntryResult(True, "BREAKOUT/RETEST CONFIRMED", 10, ["CALL trigger confirmed."], [])

    if signal.bias == "PUT":
        broke = prev_close >= trigger and price < trigger
        holding = price < trigger and high <= invalidation
        strong = price < (low + (high - low) * 0.35) if high > low else False
        if broke or (holding and strong):
            return EntryResult(True, "BREAKDOWN/RETEST CONFIRMED", 10, ["PUT trigger confirmed."], [])

    return EntryResult(False, "WAIT FOR RETEST", -5, [], ["Breakout/retest not confirmed yet."])
