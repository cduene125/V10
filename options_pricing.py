from dataclasses import dataclass
import math

@dataclass
class OptionPremiumEstimate:
    premium: float
    intrinsic: float
    extrinsic: float
    delta: float
    theta_per_bar: float
    note: str

def estimate_delta(option_type: str, underlying_price: float, strike: float) -> float:
    if underlying_price <= 0 or strike <= 0:
        return 0.50
    moneyness = (underlying_price - strike) / underlying_price
    if option_type == "CALL":
        return max(0.20, min(0.85, 0.50 + moneyness * 8))
    return max(0.20, min(0.85, 0.50 - moneyness * 8))

def estimate_option_premium(option_type: str, underlying_price: float, strike: float, atr: float | None, dte: int = 0):
    atr = atr if atr and atr > 0 else underlying_price * 0.004
    intrinsic = max(0.0, underlying_price - strike) if option_type == "CALL" else max(0.0, strike - underlying_price)
    extrinsic = max(0.15, atr * 0.45 * math.sqrt(max(1.0, dte + 1)))
    premium = intrinsic + extrinsic
    delta = estimate_delta(option_type, underlying_price, strike)
    theta_per_bar = extrinsic * (0.015 if dte == 0 else 0.0075)
    return OptionPremiumEstimate(round(premium, 2), round(intrinsic, 2), round(extrinsic, 2), round(delta, 2), round(theta_per_bar, 4),
                                 "Estimated premium using intrinsic + ATR-based extrinsic. Not exact historical option tape.")

def simulate_option_exit_price(entry_premium: float, entry_underlying: float, exit_underlying: float,
                               option_type: str, delta: float, bars_held: int, theta_per_bar: float) -> float:
    underlying_move = exit_underlying - entry_underlying if option_type == "CALL" else entry_underlying - exit_underlying
    exit_premium = entry_premium + underlying_move * delta - theta_per_bar * max(0, bars_held)
    return max(0.01, round(exit_premium, 2))
