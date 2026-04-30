from dataclasses import dataclass
from datetime import datetime
from zoneinfo import ZoneInfo
from config import settings

EASTERN = ZoneInfo("America/New_York")

@dataclass
class SafetyResult:
    blocked: bool
    score_adjustment: int
    label: str
    warnings: list

def run_safety_checks(signal, option, news, corr) -> SafetyResult:
    warnings = []
    blocked = False
    adjustment = 0
    now = datetime.now(tz=EASTERN)

    if settings.avoid_lunch_start_hour <= now.hour < settings.avoid_lunch_end_hour:
        warnings.append("Lunch-hour chop window.")
        adjustment -= 5

    if any("chop" in w.lower() for w in signal.warnings):
        warnings.append("Chop warning detected.")
        adjustment -= 10

    if news.risk_level == "HIGH":
        warnings.append("High news risk. Hard block.")
        blocked = True

    if corr.confirmation_label == "CONFLICTING MARKET":
        warnings.append("Correlation conflict. Hard block.")
        blocked = True

    if option and option.spread_pct is not None and option.spread_pct > settings.max_spread_pct:
        warnings.append(f"Option spread too wide: {option.spread_pct:.1%}. Hard block.")
        blocked = True

    if option and option.quality_score < 50:
        warnings.append("Option quality below minimum. Hard block.")
        blocked = True

    label = "BLOCKED" if blocked else "SAFE ENOUGH" if adjustment >= 0 else "CAUTION"
    return SafetyResult(blocked, adjustment, label, warnings)
