from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
import pandas as pd

from alpaca.data.historical import StockHistoricalDataClient
from alpaca.data.requests import StockBarsRequest
from alpaca.data.timeframe import TimeFrame, TimeFrameUnit

from config import settings

EASTERN = ZoneInfo("America/New_York")

def get_stock_bars(symbol: str = "SPY", timeframe_minutes: int = 1, lookback_days: int = 7) -> pd.DataFrame:
    if not settings.alpaca_api_key or not settings.alpaca_secret_key:
        raise ValueError("Missing Alpaca API keys. Add them to .env locally or Streamlit Secrets in cloud.")

    client = StockHistoricalDataClient(
        api_key=settings.alpaca_api_key,
        secret_key=settings.alpaca_secret_key,
    )

    end = datetime.now(tz=EASTERN)
    start = end - timedelta(days=lookback_days)

    req = StockBarsRequest(
        symbol_or_symbols=symbol.upper(),
        timeframe=TimeFrame(timeframe_minutes, TimeFrameUnit.Minute),
        start=start,
        end=end,
        adjustment="raw",
        feed="iex",
    )

    bars = client.get_stock_bars(req).df

    if bars.empty:
        raise RuntimeError(f"No bars returned for {symbol}.")

    if isinstance(bars.index, pd.MultiIndex):
        bars = bars.reset_index()
    else:
        bars = bars.reset_index()
        bars["symbol"] = symbol.upper()

    bars["timestamp"] = pd.to_datetime(bars["timestamp"], utc=True).dt.tz_convert(EASTERN)
    bars = bars[bars["symbol"] == symbol.upper()].copy()
    return bars.sort_values("timestamp").reset_index(drop=True)

def get_many_latest_bars(symbols, timeframe_minutes: int = 5, lookback_days: int = 2):
    out = {}
    for symbol in symbols:
        try:
            out[symbol] = get_stock_bars(symbol, timeframe_minutes, lookback_days)
        except Exception as e:
            out[symbol] = e
    return out
