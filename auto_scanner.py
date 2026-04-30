from dataclasses import asdict, dataclass
import pandas as pd

from app_logic import run_full_scan
from similar_conditions_backtester import run_similar_conditions_backtest, summary_to_dict


@dataclass
class AutoScanRow:
    ticker: str
    action: str
    bias: str
    final_score: int
    scanner_rank: float
    latest_price: float
    option_symbol: str
    option_type: str
    strike: float | None
    expiration: str
    bid: float | None
    ask: float | None
    mid: float | None
    spread_pct: float | None
    option_quality: int | None
    entry_zone: str
    stop: str
    target_1: str
    target_2: str
    exit_rule: str
    setup_recommendation: str
    hist_trades: int
    hist_win_rate: float
    hist_avg_option_pnl_pct: float
    hist_passed: bool
    hist_quality: str
    hist_recommendation: str
    warnings: str


def _get(obj, name, default=None):
    return getattr(obj, name, default) if obj is not None else default


def _rank(signal, option, plan, setup_eval, hist_summary=None):
    score = float(_get(plan, "final_score", 0))
    action = _get(plan, "action", "WAIT")

    if action == "ENTER":
        score += 35
    elif action == "WATCH":
        score += 15
    elif action == "AVOID":
        score -= 40

    if option is not None:
        score += float(_get(option, "quality_score", 0) or 0) * 0.20
        spread = _get(option, "spread_pct", None)
        if spread is not None:
            if spread <= 0.05:
                score += 8
            elif spread <= 0.10:
                score += 4
            elif spread > 0.15:
                score -= 15

    if setup_eval:
        score += float(setup_eval.get("score_adjustment", 0))

    if hist_summary:
        if hist_summary.passed:
            score += 25
        else:
            score -= 20

        if hist_summary.trades >= 5:
            score += (hist_summary.win_rate - 0.50) * 40
            score += hist_summary.avg_option_pnl_pct * 50

        if hist_summary.trades < 5:
            score -= 10

    if _get(signal, "bias", "NO TRADE") == "NO TRADE":
        score -= 50

    return round(score, 2)


def scan_one_ticker(
    ticker,
    timeframe=1,
    dte=0,
    min_conf=82,
    stop_loss_pct=0.30,
    profit_target_pct=0.50,
    account_size=10000,
    risk_pct=1.0,
    use_learned_settings=True,
    use_setup_learning=True,
    run_historical_validation=True,
    hist_lookback_days=45,
    hist_timeframe=5,
    hist_min_rvol=0.80,
    hist_max_hold_bars=15,
):
    try:
        df, signal, option, news, corr, proj, mtf, safety, entry, plan, sizing, learned, setup_eval = run_full_scan(
            symbol=ticker,
            timeframe=timeframe,
            dte=dte,
            min_conf=min_conf,
            stop_loss_pct=stop_loss_pct,
            profit_target_pct=profit_target_pct,
            account_size=account_size,
            risk_pct=risk_pct,
            use_learned_settings=use_learned_settings,
            use_setup_learning=use_setup_learning,
        )

        hist_summary = None

        if run_historical_validation and _get(signal, "bias", "NO TRADE") in {"CALL", "PUT"}:
            hist_summary, hist_trades_df = run_similar_conditions_backtest(
                ticker=ticker,
                direction=signal.bias,
                timeframe=hist_timeframe,
                lookback_days=hist_lookback_days,
                dte=dte,
                max_hold_bars=hist_max_hold_bars,
                min_relative_volume=hist_min_rvol,
            )

            # If historical setup failed, do not let system call it an ENTER.
            if hist_summary and not hist_summary.passed and _get(plan, "action", "") == "ENTER":
                plan.action = "WATCH"
                plan.action_label = plan.action_label.replace("ENTER", "WATCH")
                plan.entry_indicator = "Downgraded to WATCH because similar historical setups did not validate."
                plan.warnings.append(f"Historical validation failed: {hist_summary.recommendation}")

            if hist_summary and hist_summary.passed:
                plan.reasons.insert(0, f"Historical validation passed: {hist_summary.recommendation}")

        scanner_rank = _rank(signal, option, plan, setup_eval, hist_summary)

        row = AutoScanRow(
            ticker=ticker.upper(),
            action=_get(plan, "action_label", "UNKNOWN"),
            bias=_get(signal, "bias", "UNKNOWN"),
            final_score=int(_get(plan, "final_score", 0)),
            scanner_rank=scanner_rank,
            latest_price=float(_get(signal, "latest_price", 0)),
            option_symbol=_get(option, "symbol", ""),
            option_type=_get(option, "option_type", ""),
            strike=_get(option, "strike", None),
            expiration=_get(option, "expiration", ""),
            bid=_get(option, "bid", None),
            ask=_get(option, "ask", None),
            mid=_get(option, "mid", None),
            spread_pct=_get(option, "spread_pct", None),
            option_quality=_get(option, "quality_score", None),
            entry_zone=_get(plan, "contract_entry_zone", "N/A"),
            stop=_get(plan, "contract_stop", "N/A"),
            target_1=_get(plan, "contract_target_1", "N/A"),
            target_2=_get(plan, "contract_target_2", "N/A"),
            exit_rule=_get(plan, "exit_indicator", "N/A"),
            setup_recommendation=setup_eval.get("recommendation", "No setup recommendation.") if setup_eval else "No setup recommendation.",
            hist_trades=hist_summary.trades if hist_summary else 0,
            hist_win_rate=hist_summary.win_rate if hist_summary else 0,
            hist_avg_option_pnl_pct=hist_summary.avg_option_pnl_pct if hist_summary else 0,
            hist_passed=hist_summary.passed if hist_summary else False,
            hist_quality=hist_summary.quality_label if hist_summary else "NOT RUN",
            hist_recommendation=hist_summary.recommendation if hist_summary else "Historical validation not run.",
            warnings=" | ".join(_get(plan, "warnings", [])[:8]),
        )

        return row, None

    except Exception as e:
        return None, {"ticker": ticker.upper(), "error": str(e)}


def run_auto_scan(
    tickers,
    timeframe=1,
    dte=0,
    min_conf=82,
    stop_loss_pct=0.30,
    profit_target_pct=0.50,
    account_size=10000,
    risk_pct=1.0,
    use_learned_settings=True,
    use_setup_learning=True,
    only_tradeable=True,
    run_historical_validation=True,
    hist_lookback_days=45,
    hist_timeframe=5,
    hist_min_rvol=0.80,
    hist_max_hold_bars=15,
):
    rows = []
    errors = []
    clean = []

    for ticker in tickers:
        ticker = str(ticker).strip().upper()
        if ticker and ticker not in clean:
            clean.append(ticker)

    for ticker in clean:
        row, error = scan_one_ticker(
            ticker=ticker,
            timeframe=timeframe,
            dte=dte,
            min_conf=min_conf,
            stop_loss_pct=stop_loss_pct,
            profit_target_pct=profit_target_pct,
            account_size=account_size,
            risk_pct=risk_pct,
            use_learned_settings=use_learned_settings,
            use_setup_learning=use_setup_learning,
            run_historical_validation=run_historical_validation,
            hist_lookback_days=hist_lookback_days,
            hist_timeframe=hist_timeframe,
            hist_min_rvol=hist_min_rvol,
            hist_max_hold_bars=hist_max_hold_bars,
        )

        if row:
            if only_tradeable:
                if row.bias != "NO TRADE" and not row.action.startswith("AVOID"):
                    rows.append(asdict(row))
            else:
                rows.append(asdict(row))

        if error:
            errors.append(error)

    df = pd.DataFrame(rows)

    if not df.empty:
        df = df.sort_values(["scanner_rank", "hist_passed", "final_score"], ascending=False).reset_index(drop=True)

    return df, errors
