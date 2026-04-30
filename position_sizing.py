from dataclasses import dataclass

@dataclass
class PositionSize:
    account_size: float
    risk_pct: float
    max_risk_dollars: float
    contract_risk: float | None
    suggested_contracts: int
    note: str

def calculate_position_size(option, account_size: float = 10000.0, risk_pct: float = 1.0, stop_loss_pct: float = 0.30):
    max_risk = account_size * (risk_pct / 100)

    if option is None or option.mid is None:
        return PositionSize(account_size, risk_pct, max_risk, None, 0, "No live mid price. Size manually.")

    contract_risk = option.mid * 100 * stop_loss_pct
    contracts = int(max_risk // contract_risk) if contract_risk > 0 else 0

    return PositionSize(
        account_size,
        risk_pct,
        max_risk,
        contract_risk,
        max(0, contracts),
        f"Risking about ${contract_risk:.2f} per contract at {int(stop_loss_pct * 100)}% stop.",
    )
