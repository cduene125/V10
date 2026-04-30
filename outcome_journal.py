from pathlib import Path
from datetime import datetime
import csv
import pandas as pd

OUTCOME_PATH = Path("trade_outcomes.csv")
FIELDS = ["timestamp", "symbol", "direction", "contract", "entry_price", "exit_price", "pnl_pct",
          "exit_reason", "score", "news", "correlation", "mtf", "safety", "entry_label"]

def log_trade_outcome(symbol, direction, contract, entry_price, exit_price, exit_reason, score, news, correlation, mtf, safety, entry_label):
    entry_price = float(entry_price)
    exit_price = float(exit_price)
    pnl_pct = (exit_price - entry_price) / entry_price if entry_price > 0 else 0
    exists = OUTCOME_PATH.exists()
    with OUTCOME_PATH.open("a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        if not exists:
            writer.writeheader()
        writer.writerow({
            "timestamp": datetime.now().isoformat(timespec="seconds"), "symbol": symbol, "direction": direction,
            "contract": contract, "entry_price": entry_price, "exit_price": exit_price, "pnl_pct": pnl_pct,
            "exit_reason": exit_reason, "score": score, "news": news, "correlation": correlation,
            "mtf": mtf, "safety": safety, "entry_label": entry_label,
        })
    return OUTCOME_PATH

def load_outcomes():
    if not OUTCOME_PATH.exists():
        return pd.DataFrame(columns=FIELDS)
    return pd.read_csv(OUTCOME_PATH)
