import pandas as pd
from pathlib import Path

JOURNAL_PATH = Path("trade_journal.csv")

def analyze_trade_journal(path=JOURNAL_PATH):
    if not Path(path).exists():
        return {
            "available": False,
            "summary": {},
            "recommendations": ["No trade journal found yet. Log scans from the dashboard."],
        }

    df = pd.read_csv(path)

    if df.empty:
        return {
            "available": False,
            "summary": {},
            "recommendations": ["Trade journal is empty."],
        }

    summary = {
        "logged_scans": int(len(df)),
        "enter_count": int(df["action"].astype(str).str.contains("ENTER", na=False).sum()) if "action" in df else 0,
        "watch_count": int(df["action"].astype(str).str.contains("WATCH", na=False).sum()) if "action" in df else 0,
        "avoid_count": int(df["action"].astype(str).str.contains("AVOID", na=False).sum()) if "action" in df else 0,
        "avg_score": float(pd.to_numeric(df.get("final_score", pd.Series(dtype=float)), errors="coerce").mean()) if "final_score" in df else None,
    }

    recs = []

    if summary["enter_count"] == 0:
        recs.append("No ENTER signals logged yet. Safety filters may be strict, which is good during testing.")

    if summary["avoid_count"] > summary["enter_count"]:
        recs.append("Avoid signals exceed enter signals. Review warnings to see what blocks trades most.")

    if summary["avg_score"] is not None and summary["avg_score"] < 70:
        recs.append("Average score is below 70. Conditions may be weak or thresholds conservative.")

    return {
        "available": True,
        "summary": summary,
        "recommendations": recs,
    }
