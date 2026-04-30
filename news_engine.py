from dataclasses import dataclass
import requests
from config import settings

@dataclass
class NewsResult:
    sentiment: str
    score_adjustment: int
    risk_level: str
    headlines: list
    warnings: list
    summary: str

BULL = ["rally", "surge", "beats", "cooling inflation", "rate cut", "soft landing", "upgrade", "optimism"]
BEAR = ["selloff", "plunge", "misses", "recession", "hot inflation", "rate hike", "hawkish", "downgrade", "war", "tariff"]
HIGH = ["cpi", "inflation", "fomc", "fed", "powell", "jobs report", "pce", "gdp", "treasury yields", "rate decision"]

def score_text(text: str):
    lower = text.lower()
    score = sum(w in lower for w in BULL) - sum(w in lower for w in BEAR)
    high = any(w in lower for w in HIGH)
    return score, high

def fetch_newsapi_headlines(limit: int = 10):
    if not settings.news_api_key:
        return []
    try:
        r = requests.get(
            "https://newsapi.org/v2/top-headlines",
            params={
                "category": "business",
                "language": "en",
                "pageSize": limit,
                "apiKey": settings.news_api_key,
            },
            timeout=12,
        )
        r.raise_for_status()
        return [a.get("title", "") for a in r.json().get("articles", []) if a.get("title")]
    except Exception as e:
        return [f"NewsAPI lookup failed: {e}"]

def analyze_news(limit: int = 10) -> NewsResult:
    headlines = fetch_newsapi_headlines(limit)
    if not headlines:
        return NewsResult("NEUTRAL", 0, "UNKNOWN", [], ["No NewsAPI key found. News inactive."], "News layer inactive.")
    if headlines[0].startswith("NewsAPI lookup failed"):
        return NewsResult("NEUTRAL", 0, "ERROR", headlines, ["NewsAPI lookup failed."], "News layer error.")

    score = 0
    high_count = 0
    for h in headlines:
        s, high = score_text(h)
        score += s
        high_count += int(high)

    sentiment = "BULLISH" if score >= 2 else "BEARISH" if score <= -2 else "NEUTRAL"
    adj = 5 if sentiment == "BULLISH" else -5 if sentiment == "BEARISH" else 0
    risk = "LOW"
    warnings = []

    if high_count >= 2:
        risk = "HIGH"
        adj -= 5
        warnings.append("Multiple high-impact macro/news keywords.")
    elif high_count == 1:
        risk = "MEDIUM"
        warnings.append("One high-impact macro/news keyword.")

    return NewsResult(sentiment, adj, risk, headlines, warnings, f"News sentiment: {sentiment}; risk level: {risk}; adjustment: {adj}.")
