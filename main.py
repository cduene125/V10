from config import settings
from app_logic import run_full_scan

def fmt(x):
    return "N/A" if x is None else f"{x:.2f}"

def main():
    df, signal, option, news, corr, proj, mtf, safety, entry, plan, sizing, learned = run_full_scan(
        settings.default_symbol,
        1,
        settings.default_dte,
        settings.min_entry_confidence,
        settings.option_stop_loss_pct,
        settings.option_profit_target_pct,
        settings.default_account_size,
        settings.max_account_risk_pct,
        False,
    )

    print("\n==============================")
    print(f"Ticker: {signal.symbol} | Price: {signal.latest_price:.2f} | VWAP: {signal.vwap:.2f}")
    print(f"Bias: {signal.bias} | Final Score: {plan.final_score}/100 | Action: {plan.action_label}")
    print(f"Entry: {plan.entry_indicator}")
    print(f"Exit: {plan.exit_indicator}")
    print("------------------------------")
    print(f"News: {news.sentiment}/{news.risk_level} | Corr: {corr.confirmation_label} | MTF: {mtf.label} | Safety: {safety.label} | Entry: {entry.label}")

    if option:
        print(f"Contract: {option.symbol} | Strike {option.strike} | Bid {fmt(option.bid)} Ask {fmt(option.ask)} Mid {fmt(option.mid)} | Quality {option.quality_score}/100")

    print(f"Suggested contracts: {sizing.suggested_contracts} | {sizing.note}")
    print("Warnings:")
    for w in plan.warnings:
        print(f"- {w}")
    print("==============================\n")

if __name__ == "__main__":
    main()
