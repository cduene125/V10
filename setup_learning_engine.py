from dataclasses import dataclass, asdict
from pathlib import Path
import json
import pandas as pd

from outcome_journal import load_outcomes

SETUP_MEMORY_PATH = Path("setup_memory.json")

@dataclass
class SetupStats:
    setup_key: str
    trades: int
    wins: int
    losses: int
    win_rate: float
    avg_pnl_pct: float
    score_adjustment: int
    recommendation: str

def _safe_str(value):
    if value is None:
        return "UNKNOWN"
    text = str(value).strip()
    return text if text else "UNKNOWN"

def make_setup_key(direction, news, correlation, mtf, safety, entry_label):
    return "|".join([
        f"direction={_safe_str(direction)}",
        f"news={_safe_str(news)}",
        f"corr={_safe_str(correlation)}",
        f"mtf={_safe_str(mtf)}",
        f"safety={_safe_str(safety)}",
        f"entry={_safe_str(entry_label)}",
    ])

def load_setup_memory():
    if not SETUP_MEMORY_PATH.exists():
        return {}
    try:
        return json.loads(SETUP_MEMORY_PATH.read_text(encoding="utf-8"))
    except Exception:
        return {}

def save_setup_memory(memory):
    SETUP_MEMORY_PATH.write_text(json.dumps(memory, indent=2), encoding="utf-8")
    return SETUP_MEMORY_PATH

def rebuild_setup_memory_from_outcomes(min_trades_for_strong_signal=3):
    df = load_outcomes()

    if df.empty:
        memory = {
            "summary": {
                "total_outcomes": 0,
                "setups_tracked": 0,
            },
            "setups": {},
            "notes": ["No outcome data yet. Log completed option trades first."],
        }
        save_setup_memory(memory)
        return memory

    df["pnl_pct"] = pd.to_numeric(df["pnl_pct"], errors="coerce")
    df = df.dropna(subset=["pnl_pct"])

    if df.empty:
        memory = {
            "summary": {
                "total_outcomes": 0,
                "setups_tracked": 0,
            },
            "setups": {},
            "notes": ["Outcome file exists but no usable P/L rows were found."],
        }
        save_setup_memory(memory)
        return memory

    df["setup_key"] = df.apply(
        lambda r: make_setup_key(
            r.get("direction"),
            r.get("news"),
            r.get("correlation"),
            r.get("mtf"),
            r.get("safety"),
            r.get("entry_label"),
        ),
        axis=1,
    )

    setups = {}
    notes = []

    for setup_key, group in df.groupby("setup_key"):
        trades = int(len(group))
        wins = int((group["pnl_pct"] > 0).sum())
        losses = trades - wins
        win_rate = float(wins / trades) if trades else 0.0
        avg_pnl = float(group["pnl_pct"].mean()) if trades else 0.0

        if trades < min_trades_for_strong_signal:
            adjustment = 0
            rec = "Not enough samples yet. Keep logging this setup."
        elif win_rate >= 0.65 and avg_pnl > 0:
            adjustment = 8
            rec = "Historically strong setup. Favor this setup if current safety filters agree."
        elif win_rate >= 0.55 and avg_pnl > 0:
            adjustment = 4
            rec = "Moderately positive setup. Small confidence boost."
        elif win_rate <= 0.40 or avg_pnl < 0:
            adjustment = -8
            rec = "Historically weak setup. Avoid or require stronger confirmation."
        else:
            adjustment = 0
            rec = "Mixed setup. No adjustment."

        setups[setup_key] = asdict(SetupStats(
            setup_key=setup_key,
            trades=trades,
            wins=wins,
            losses=losses,
            win_rate=round(win_rate, 4),
            avg_pnl_pct=round(avg_pnl, 4),
            score_adjustment=adjustment,
            recommendation=rec,
        ))

    strongest = sorted(setups.values(), key=lambda x: (x["score_adjustment"], x["win_rate"], x["avg_pnl_pct"]), reverse=True)
    weakest = sorted(setups.values(), key=lambda x: (x["score_adjustment"], x["win_rate"], x["avg_pnl_pct"]))

    if strongest:
        notes.append(f"Best learned setup: {strongest[0]['setup_key']} | win rate {strongest[0]['win_rate']:.1%}")
    if weakest:
        notes.append(f"Weakest learned setup: {weakest[0]['setup_key']} | win rate {weakest[0]['win_rate']:.1%}")

    memory = {
        "summary": {
            "total_outcomes": int(len(df)),
            "setups_tracked": int(len(setups)),
            "min_trades_for_strong_signal": int(min_trades_for_strong_signal),
        },
        "setups": setups,
        "notes": notes,
    }

    save_setup_memory(memory)
    return memory

def evaluate_current_setup(signal, news, corr, mtf, safety, entry):
    memory = load_setup_memory()

    direction = getattr(signal, "bias", "UNKNOWN")
    setup_key = make_setup_key(
        direction,
        getattr(news, "sentiment", "UNKNOWN"),
        getattr(corr, "confirmation_label", "UNKNOWN"),
        getattr(mtf, "label", "UNKNOWN"),
        getattr(safety, "label", "UNKNOWN"),
        getattr(entry, "label", "UNKNOWN"),
    )

    setup = memory.get("setups", {}).get(setup_key)

    if not setup:
        return {
            "setup_key": setup_key,
            "known": False,
            "score_adjustment": 0,
            "recommendation": "No exact historical match yet. Treat as unproven and use normal safety rules.",
            "stats": None,
        }

    return {
        "setup_key": setup_key,
        "known": True,
        "score_adjustment": int(setup.get("score_adjustment", 0)),
        "recommendation": setup.get("recommendation", "No recommendation."),
        "stats": setup,
    }
