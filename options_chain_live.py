from dataclasses import dataclass
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from broker_api import get_option_contracts, get_latest_option_quotes

EASTERN = ZoneInfo("America/New_York")

@dataclass
class OptionSelection:
    source: str
    underlying: str
    option_type: str
    dte: int
    expiration: str
    strike: float
    symbol: str
    bid: float | None
    ask: float | None
    mid: float | None
    spread: float | None
    spread_pct: float | None
    quality_score: int
    quality_label: str
    warning: str

def next_trading_expiration(dte: int = 0):
    exp = datetime.now(tz=EASTERN).date() + timedelta(days=dte)
    if exp.weekday() == 5:
        exp += timedelta(days=2)
    if exp.weekday() == 6:
        exp += timedelta(days=1)
    return exp

def nearest_atm_strike(symbol: str, price: float) -> float:
    if symbol.upper() in {"SPY", "QQQ", "IWM"}:
        return float(round(price))
    if price < 100:
        return float(round(price))
    if price < 500:
        return float(round(price / 5) * 5)
    return float(round(price / 10) * 10)

def build_occ_symbol(root: str, exp, option_type: str, strike: float) -> str:
    cp = "C" if option_type == "CALL" else "P"
    return f"{root.upper().ljust(6)}{exp.strftime('%y%m%d')}{cp}{int(round(strike * 1000)):08d}"

def _safe_float(v):
    try:
        return None if v is None else float(v)
    except Exception:
        return None

def _contracts(payload):
    if isinstance(payload, dict):
        for key in ["option_contracts", "contracts", "data"]:
            if isinstance(payload.get(key), list):
                return payload[key]
    return payload if isinstance(payload, list) else []

def _sym(contract):
    return contract.get("symbol") or contract.get("id") or contract.get("option_symbol")

def _strike(contract):
    return _safe_float(contract.get("strike_price") or contract.get("strike"))

def _quote(payload, symbol):
    if not isinstance(payload, dict):
        return {}
    q = payload.get("quotes") or payload.get("data") or payload
    if not isinstance(q, dict):
        return {}
    return q.get(symbol) or q.get(symbol.strip()) or {}

def _bidask(q):
    bid = _safe_float(q.get("bid_price") or q.get("bp") or q.get("bid") or q.get("b"))
    ask = _safe_float(q.get("ask_price") or q.get("ap") or q.get("ask") or q.get("a"))
    return bid, ask

def _quality(bid, ask, spread_pct):
    if bid is None or ask is None or bid <= 0 or ask <= 0:
        return 30, "Needs broker check", "No valid live bid/ask."
    score = 70
    warning = ""
    if spread_pct is not None:
        if spread_pct <= 0.05:
            score += 30
        elif spread_pct <= 0.10:
            score += 20
        elif spread_pct <= 0.15:
            score += 10
        else:
            score -= 15
            warning = "Wide option spread."
    score = max(0, min(100, score))
    label = "A quality" if score >= 85 else "Acceptable" if score >= 70 else "Use caution" if score >= 50 else "Avoid"
    return score, label, warning

def select_best_atm_option(underlying: str, price: float, bias: str, dte: int = 0):
    if bias not in {"CALL", "PUT"}:
        return None

    exp = next_trading_expiration(dte)
    atm = nearest_atm_strike(underlying, price)
    fallback = build_occ_symbol(underlying, exp, bias, atm)
    opt_type = "call" if bias == "CALL" else "put"

    try:
        payload = get_option_contracts({
            "underlying_symbols": underlying.upper(),
            "expiration_date": exp.isoformat(),
            "type": opt_type,
            "status": "active",
            "strike_price_gte": max(0, atm - 5),
            "strike_price_lte": atm + 5,
            "limit": 100,
        })

        contracts = [c for c in _contracts(payload) if _sym(c) and _strike(c) is not None]
        if not contracts:
            raise RuntimeError("No active option contracts returned.")

        contracts.sort(key=lambda c: abs(_strike(c) - price))
        quote_payload = get_latest_option_quotes([_sym(c) for c in contracts[:10]], feed="indicative")

        best = None
        best_rank = -999

        for c in contracts[:10]:
            sym = _sym(c)
            strike = _strike(c)
            bid, ask = _bidask(_quote(quote_payload, sym))
            mid = (bid + ask) / 2 if bid and ask and bid > 0 and ask > 0 else None
            spread = ask - bid if mid else None
            spread_pct = spread / mid if mid else None
            quality_score, quality_label, warning = _quality(bid, ask, spread_pct)
            rank = quality_score - abs(strike - price) * 3

            if rank > best_rank:
                best_rank = rank
                best = OptionSelection(
                    "Alpaca live contract + indicative quote",
                    underlying.upper(),
                    bias,
                    dte,
                    exp.isoformat(),
                    strike,
                    sym,
                    bid,
                    ask,
                    mid,
                    spread,
                    spread_pct,
                    quality_score,
                    quality_label,
                    warning,
                )
        return best

    except Exception as e:
        return OptionSelection(
            "Estimated fallback",
            underlying.upper(),
            bias,
            dte,
            exp.isoformat(),
            atm,
            fallback,
            None,
            None,
            None,
            None,
            None,
            30,
            "Manual verification required",
            f"Live option lookup failed: {e}",
        )
