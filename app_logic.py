from config import settings
from data_fetcher import get_stock_bars
from indicators import prepare_indicators
from signal_engine import generate_signal
from options_chain_live import select_best_atm_option
from news_engine import analyze_news
from correlation_engine import analyze_correlations
from projection_engine import build_projection
from mtf_engine import analyze_mtf
from safety_engine import run_safety_checks
from entry_engine import analyze_entry
from trade_plan import build_trade_plan
from position_sizing import calculate_position_size
from adaptive_config import load_learned_settings
from setup_learning_engine import evaluate_current_setup

def run_full_scan(
    symbol="SPY",
    timeframe=1,
    dte=0,
    min_conf=82,
    stop_loss_pct=0.30,
    profit_target_pct=0.50,
    account_size=10000,
    risk_pct=1.0,
    use_learned_settings=False,
    use_setup_learning=True,
):
    learned = load_learned_settings()

    if use_learned_settings and learned.use_learned_settings:
        min_conf = learned.min_entry_score

    bars = get_stock_bars(symbol.upper(), timeframe, settings.lookback_days)
    df = prepare_indicators(bars, settings.opening_range_minutes)
    signal = generate_signal(df, symbol.upper())
    option = select_best_atm_option(symbol.upper(), signal.latest_price, signal.bias, dte=dte)
    news = analyze_news(10)
    corr = analyze_correlations(signal.bias)
    proj = build_projection(signal, df)
    mtf = analyze_mtf(symbol.upper(), signal.bias)
    safety = run_safety_checks(signal, option, news, corr)
    entry = analyze_entry(signal, df)

    plan = build_trade_plan(
        signal,
        option,
        news,
        corr,
        proj,
        mtf,
        safety,
        entry,
        min_conf,
        stop_loss_pct,
        profit_target_pct,
    )

    setup_eval = evaluate_current_setup(signal, news, corr, mtf, safety, entry)

    if use_setup_learning:
        adj = int(setup_eval.get("score_adjustment", 0))
        plan.final_score = max(0, min(100, plan.final_score + adj))

        if adj > 0:
            plan.reasons.insert(0, f"Setup learning boost: +{adj}. {setup_eval['recommendation']}")
        elif adj < 0:
            plan.warnings.append(f"Setup learning penalty: {adj}. {setup_eval['recommendation']}")
            if plan.action == "ENTER":
                plan.action = "WATCH"
                plan.action_label = plan.action_label.replace("ENTER", "WATCH")
                plan.entry_indicator = "Downgraded to WATCH because this setup has weak learned outcomes."

    if use_learned_settings and learned.use_learned_settings:
        current_hour = df.iloc[-1]["timestamp"].hour

        if learned.avoid_worst_hour is not None and current_hour == learned.avoid_worst_hour:
            plan.warnings.append(f"Adaptive rule: current hour {current_hour}:00 was worst backtested hour.")
            if plan.action == "ENTER":
                plan.action = "WATCH"
                plan.action_label = plan.action_label.replace("ENTER", "WATCH")
                plan.final_score = max(0, plan.final_score - 8)

        if plan.final_score < learned.min_entry_score and plan.action == "ENTER":
            plan.warnings.append(f"Adaptive rule: final score below learned threshold {learned.min_entry_score}/100.")
            plan.action = "WATCH"
            plan.action_label = plan.action_label.replace("ENTER", "WATCH")

    sizing = calculate_position_size(option, account_size, risk_pct, stop_loss_pct)

    return df, signal, option, news, corr, proj, mtf, safety, entry, plan, sizing, learned, setup_eval
