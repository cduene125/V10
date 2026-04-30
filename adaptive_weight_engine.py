from dataclasses import dataclass
import pandas as pd
from outcome_journal import load_outcomes

@dataclass
class WeightRecommendation:
    factor: str
    recommendation: str
    reason: str

def analyze_outcomes_for_weights():
    df = load_outcomes()
    if df.empty:
        return {"summary": {"trades": 0, "win_rate": 0, "avg_pnl_pct": 0},
                "recommendations": [WeightRecommendation("outcome_data", "collect_more_data", "No outcome journal exists yet. Log paper trades before changing weights.")]}
    df["pnl_pct"] = pd.to_numeric(df["pnl_pct"], errors="coerce")
    df = df.dropna(subset=["pnl_pct"])
    summary = {"trades": int(len(df)), "win_rate": float((df["pnl_pct"] > 0).mean()) if len(df) else 0,
               "avg_pnl_pct": float(df["pnl_pct"].mean()) if len(df) else 0}
    recs = []
    if len(df) < 20:
        recs.append(WeightRecommendation("sample_size", "keep_current_rules", "Fewer than 20 outcomes. Keep collecting data."))
    if summary["win_rate"] < 0.45:
        recs.append(WeightRecommendation("min_entry_score", "increase_by_5", "Outcome win rate below 45%. Make entries stricter."))
    elif summary["win_rate"] > 0.60 and summary["avg_pnl_pct"] > 0:
        recs.append(WeightRecommendation("min_entry_score", "decrease_by_2", "Win rate above 60% with positive average P/L. Slightly loosen if desired."))
    for col in ["news", "correlation", "mtf", "safety", "entry_label"]:
        if col in df.columns:
            grouped = df.groupby(col)["pnl_pct"].agg(["count", "mean"]).reset_index()
            weak = grouped[(grouped["count"] >= 3) & (grouped["mean"] < 0)]
            for _, row in weak.iterrows():
                recs.append(WeightRecommendation(col, "penalize_or_block", f"{col}={row[col]} has negative average P/L across {int(row['count'])} trades."))
    if not recs:
        recs.append(WeightRecommendation("system", "no_change", "No strong reason to adjust weights yet."))
    return {"summary": summary, "recommendations": recs}
