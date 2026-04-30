from dataclasses import dataclass, asdict
from pathlib import Path
import json

LEARNED_SETTINGS_PATH = Path("learned_settings.json")

@dataclass
class LearnedSettings:
    use_learned_settings: bool = False
    min_entry_score: int = 82
    min_relative_volume: float = 0.80
    avoid_lunch: bool = True
    avoid_worst_hour: int | None = None
    prefer_best_hour: int | None = None
    max_hold_bars: int = 15
    notes: list[str] | None = None

    def __post_init__(self):
        if self.notes is None:
            self.notes = []

def load_learned_settings() -> LearnedSettings:
    if not LEARNED_SETTINGS_PATH.exists():
        return LearnedSettings()
    try:
        return LearnedSettings(**json.loads(LEARNED_SETTINGS_PATH.read_text(encoding="utf-8")))
    except Exception:
        return LearnedSettings()

def save_learned_settings(settings: LearnedSettings):
    LEARNED_SETTINGS_PATH.write_text(json.dumps(asdict(settings), indent=2), encoding="utf-8")
    return LEARNED_SETTINGS_PATH

def build_learned_settings_from_backtest(
    result,
    current_min_score=82,
    min_relative_volume=0.80,
    avoid_lunch=True,
    max_hold_bars=15,
) -> LearnedSettings:
    summary = result.summary
    win_rate = summary.get("win_rate", 0)
    max_drawdown = summary.get("max_drawdown_pct", 0)
    best_hour = summary.get("best_hour")
    worst_hour = summary.get("worst_hour")

    min_score = int(current_min_score)
    notes = list(result.recommendations)

    if win_rate < 0.50:
        min_score += 5
        notes.append("Adaptive rule: win rate below 50%, raised min entry score by 5.")

    if max_drawdown < -0.02:
        min_score += 3
        notes.append("Adaptive rule: drawdown below -2%, raised min entry score by 3.")

    if win_rate >= 0.60 and max_drawdown > -0.015:
        min_score -= 2
        notes.append("Adaptive rule: strong sample, lowered min entry score by 2.")

    min_score = max(70, min(95, min_score))

    return LearnedSettings(
        use_learned_settings=True,
        min_entry_score=min_score,
        min_relative_volume=float(min_relative_volume),
        avoid_lunch=bool(avoid_lunch),
        avoid_worst_hour=worst_hour,
        prefer_best_hour=best_hour,
        max_hold_bars=int(max_hold_bars),
        notes=notes,
    )
