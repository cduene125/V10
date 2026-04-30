from dataclasses import dataclass
import os
from dotenv import load_dotenv

load_dotenv()

def _get_secret(name: str, default: str = "") -> str:
    value = os.getenv(name)
    if value is not None:
        return str(value).strip()
    try:
        import streamlit as st
        if name in st.secrets:
            return str(st.secrets[name]).strip()
    except Exception:
        pass
    return default

@dataclass(frozen=True)
class Settings:
    alpaca_api_key: str = _get_secret("APCA_API_KEY_ID")
    alpaca_secret_key: str = _get_secret("APCA_API_SECRET_KEY")
    alpaca_paper: bool = _get_secret("APCA_PAPER", "true").lower() == "true"
    news_api_key: str = _get_secret("NEWS_API_KEY")

    default_symbol: str = "SPY"
    lookback_days: int = 7
    opening_range_minutes: int = 15
    default_dte: int = 0

    min_entry_confidence: int = 82
    option_stop_loss_pct: float = 0.30
    option_profit_target_pct: float = 0.50
    max_spread_pct: float = 0.15

    default_account_size: float = 10000.0
    max_account_risk_pct: float = 1.0

    avoid_lunch_start_hour: int = 11
    avoid_lunch_end_hour: int = 13

    correlation_symbols: tuple = ("QQQ", "IWM", "DIA", "XLK", "XLF", "TLT", "VXX")

settings = Settings()
