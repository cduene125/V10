from pathlib import Path
from datetime import datetime
import csv

JOURNAL_PATH = Path("trade_journal.csv")

def log_scan(symbol, signal, option, plan, news, corr, projection, mtf, safety, entry):
    exists = JOURNAL_PATH.exists()

    with JOURNAL_PATH.open("a", newline="", encoding="utf-8") as f:
        fields = [
            "timestamp", "symbol", "bias", "action", "final_score", "price",
            "contract", "strike", "quality", "news", "correlation",
            "projection", "mtf", "safety", "entry"
        ]

        writer = csv.DictWriter(f, fieldnames=fields)

        if not exists:
            writer.writeheader()

        writer.writerow({
            "timestamp": datetime.now().isoformat(timespec="seconds"),
            "symbol": symbol,
            "bias": signal.bias,
            "action": plan.action_label,
            "final_score": plan.final_score,
            "price": signal.latest_price,
            "contract": option.symbol if option else "",
            "strike": option.strike if option else "",
            "quality": option.quality_score if option else "",
            "news": news.sentiment,
            "correlation": corr.confirmation_label,
            "projection": projection.projection_label,
            "mtf": mtf.label,
            "safety": safety.label,
            "entry": entry.label,
        })

    return JOURNAL_PATH
