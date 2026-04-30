from dataclasses import dataclass

@dataclass
class TradePlan:
    action: str
    action_label: str
    final_score: int
    entry_indicator: str
    exit_indicator: str
    contract_entry_zone: str
    contract_stop: str
    contract_target_1: str
    contract_target_2: str
    underlying_stop: float | None
    underlying_target_1: float | None
    underlying_target_2: float | None
    reasons: list
    warnings: list

def build_trade_plan(
    signal,
    option,
    news,
    corr,
    proj,
    mtf,
    safety,
    entry,
    min_entry_confidence: int = 82,
    stop_loss_pct: float = 0.30,
    profit_target_pct: float = 0.50,
) -> TradePlan:
    warnings = (
        list(signal.warnings) +
        list(news.warnings) +
        list(corr.warnings) +
        list(proj.warnings) +
        list(mtf.warnings) +
        list(safety.warnings) +
        list(entry.warnings)
    )

    final_score = (
        signal.confidence +
        news.score_adjustment +
        corr.score_adjustment +
        proj.score_adjustment +
        mtf.score_adjustment +
        safety.score_adjustment +
        entry.score_adjustment
    )
    final_score = max(0, min(100, final_score))

    if signal.bias == "NO TRADE" or option is None:
        action = "WAIT"
        label = "NO TRADE"
        msg = "Do not enter. Primary signal is not strong enough."
    elif safety.blocked:
        action = "AVOID"
        label = f"AVOID {signal.bias}"
        msg = "Hard safety block active."
    elif final_score >= min_entry_confidence and option.quality_score >= 70 and entry.confirmed:
        action = "ENTER"
        label = f"ENTER {signal.bias}"
        msg = f"Entry indicator ON: {signal.bias} confirmed."
    elif final_score >= 70:
        action = "WATCH"
        label = f"WATCH {signal.bias}"
        msg = "Watch only. Wait for cleaner confirmation."
    else:
        action = "WAIT"
        label = "WAIT"
        msg = "Wait. Score is not strong enough."

    if option and option.mid is not None:
        stop = option.mid * (1 - stop_loss_pct)
        target1 = option.mid * (1 + profit_target_pct)
        target2 = option.mid * (1 + profit_target_pct * 2)
        if option.bid and option.ask:
            entry_zone = f"${option.bid:.2f} to ${option.ask:.2f}; avoid chasing above ask."
        else:
            entry_zone = f"Around mid ${option.mid:.2f}."
        contract_stop = f"Premium stop near ${stop:.2f} or underlying invalidation."
        contract_target_1 = f"First target near ${target1:.2f}."
        contract_target_2 = f"Runner target near ${target2:.2f} or trail."
    else:
        entry_zone = "No live option quote. Verify broker bid/ask."
        contract_stop = f"Cut if premium drops about {int(stop_loss_pct * 100)}% or underlying invalidates."
        contract_target_1 = f"Take partial near {int(profit_target_pct * 100)}% premium gain."
        contract_target_2 = "Trail runner after target 1."

    if signal.bias == "CALL":
        exit_msg = "Exit CALL if SPY loses VWAP/invalidation, MTF/correlation flips, or option hits stop/target."
    elif signal.bias == "PUT":
        exit_msg = "Exit PUT if SPY reclaims VWAP/invalidation, MTF/correlation flips, or option hits stop/target."
    else:
        exit_msg = "No position."

    reasons = [
        f"Base technical confidence: {signal.confidence}/100.",
        f"News: {news.summary}",
        f"Correlation: {corr.confirmation_label} ({corr.score_adjustment:+d}).",
        f"Projection: {proj.projection_label} ({proj.score_adjustment:+d}).",
        f"MTF: {mtf.label} ({mtf.score_adjustment:+d}).",
        f"Safety: {safety.label} ({safety.score_adjustment:+d}).",
        f"Entry: {entry.label} ({entry.score_adjustment:+d}).",
    ] + signal.reasons + proj.notes + mtf.details + entry.notes

    if option and option.warning:
        warnings.append(option.warning)

    return TradePlan(
        action,
        label,
        final_score,
        msg,
        exit_msg,
        entry_zone,
        contract_stop,
        contract_target_1,
        contract_target_2,
        signal.invalidation_level,
        signal.underlying_target_1,
        signal.underlying_target_2,
        reasons,
        warnings,
    )
