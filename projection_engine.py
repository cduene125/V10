from dataclasses import dataclass

@dataclass
class ProjectionResult:
    projection_label: str
    score_adjustment: int
    expected_move: float | None
    projected_upside: float | None
    projected_downside: float | None
    notes: list
    warnings: list

def build_projection(signal, df) -> ProjectionResult:
    if signal.atr is None:
        return ProjectionResult("UNKNOWN", 0, None, None, None, [], ["ATR unavailable."])

    price = signal.latest_price
    atr = signal.atr
    up = price + atr
    down = price - atr
    notes = [f"ATR expected move: {atr:.2f}", f"Projected upside: {up:.2f}", f"Projected downside: {down:.2f}"]

    if signal.opening_range_high is not None and signal.opening_range_low is not None:
        width = signal.opening_range_high - signal.opening_range_low
        notes.append(f"Opening range width: {width:.2f}")
        if width > atr * 1.5:
            return ProjectionResult("WIDE RANGE / CHASE RISK", -5, atr, up, down, notes, ["Opening range is wide versus ATR."])

    if signal.bias == "CALL":
        return ProjectionResult("UPSIDE ROOM", 5, atr, up, down, notes, [])
    if signal.bias == "PUT":
        return ProjectionResult("DOWNSIDE ROOM", 5, atr, up, down, notes, [])

    return ProjectionResult("NEUTRAL", 0, atr, up, down, notes, [])
