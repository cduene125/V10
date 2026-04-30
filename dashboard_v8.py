import streamlit as st
import plotly.graph_objects as go

from config import settings
from app_logic import run_full_scan
from trade_journal import log_scan
from backtester import run_backtest
from v7_options_backtester import run_v7_options_backtest
from learning_engine import analyze_trade_journal
from adaptive_config import load_learned_settings, save_learned_settings, build_learned_settings_from_backtest
from outcome_journal import log_trade_outcome, load_outcomes
from adaptive_weight_engine import analyze_outcomes_for_weights
from setup_learning_engine import rebuild_setup_memory_from_outcomes, load_setup_memory

def money(x):
    return "N/A" if x is None else f"${x:.2f}"

st.set_page_config(page_title="Options Intel V8", layout="wide")
st.title("Options Intel System V8")
st.caption("V8: learns which option setups win, adapts score, and gives current setup recommendations.")

tab_live, tab_option_bt, tab_underlying_bt, tab_outcomes, tab_setup_learning, tab_learning = st.tabs([
    "Live Scanner",
    "V7 Options Backtest",
    "Underlying Backtest",
    "Outcome Journal",
    "Setup Learning",
    "General Learning"
])

with tab_live:
    learned = load_learned_settings()
    c0, c1, c2, c3 = st.columns(4)
    symbol = c0.text_input("Ticker", settings.default_symbol)
    timeframe = c1.selectbox("Entry Timeframe", [1, 5, 15], index=0)
    dte = c2.selectbox("DTE", [0, 1, 2, 3], index=0)
    min_conf = c3.slider("Min Entry Score", 50, 100, int(settings.min_entry_confidence))

    r1, r2, r3 = st.columns(3)
    use_learned_settings = r1.toggle("Use backtest learned settings", value=learned.use_learned_settings)
    use_setup_learning = r2.toggle("Use setup outcome learning", value=True)
    run_now = r3.button("Run Scan Now", type="primary")

    account_size = st.number_input("Account Size", min_value=100.0, value=settings.default_account_size, step=100.0)
    risk_pct = st.slider("Max Account Risk %", 0.25, 5.0, settings.max_account_risk_pct, 0.25)
    log_it = st.button("Log Current Scan")

    if run_now or log_it:
        try:
            df, signal, option, news, corr, proj, mtf, safety, entry, plan, sizing, learned, setup_eval = run_full_scan(
                symbol=symbol,
                timeframe=timeframe,
                dte=dte,
                min_conf=min_conf,
                stop_loss_pct=settings.option_stop_loss_pct,
                profit_target_pct=settings.option_profit_target_pct,
                account_size=account_size,
                risk_pct=risk_pct,
                use_learned_settings=use_learned_settings,
                use_setup_learning=use_setup_learning,
            )

            st.session_state["latest_live"] = {
                "symbol": symbol,
                "signal": signal,
                "option": option,
                "news": news,
                "corr": corr,
                "mtf": mtf,
                "safety": safety,
                "entry": entry,
                "plan": plan,
            }

            if log_it:
                path = log_scan(symbol, signal, option, plan, news, corr, proj, mtf, safety, entry)
                st.success(f"Logged scan to {path}")

            m = st.columns(6)
            m[0].metric("Action", plan.action_label)
            m[1].metric("Bias", signal.bias)
            m[2].metric("Score", f"{plan.final_score}/100")
            m[3].metric("Price", money(signal.latest_price))
            m[4].metric("VWAP", money(signal.vwap))
            m[5].metric("Contracts", sizing.suggested_contracts)

            if plan.action == "ENTER":
                st.success(plan.entry_indicator)
            elif plan.action == "AVOID":
                st.error(plan.entry_indicator)
            elif plan.action == "WATCH":
                st.warning(plan.entry_indicator)
            else:
                st.info(plan.entry_indicator)

            st.subheader("Current Setup Learning Recommendation")
            if setup_eval["known"]:
                st.success(setup_eval["recommendation"])
                st.json(setup_eval["stats"])
            else:
                st.info(setup_eval["recommendation"])
                st.code(setup_eval["setup_key"])

            st.write(f"**Exit Indicator:** {plan.exit_indicator}")

            st.subheader("Layers")
            l = st.columns(5)
            l[0].metric("News", f"{news.sentiment}/{news.risk_level}", f"{news.score_adjustment:+d}")
            l[1].metric("Correlation", corr.confirmation_label, f"{corr.score_adjustment:+d}")
            l[2].metric("Projection", proj.projection_label, f"{proj.score_adjustment:+d}")
            l[3].metric("MTF", mtf.label, f"{mtf.score_adjustment:+d}")
            l[4].metric("Safety", safety.label, f"{safety.score_adjustment:+d}")

            st.subheader("Contract")
            if option:
                o = st.columns(5)
                o[0].metric("Contract", option.symbol)
                o[1].metric("Strike", money(option.strike))
                o[2].metric("Bid", money(option.bid))
                o[3].metric("Ask", money(option.ask))
                o[4].metric("Quality", f"{option.quality_score}/100")

            st.write(f"**Position sizing:** {sizing.note}")

            left, right = st.columns([2, 1])
            with left:
                fig = go.Figure()
                fig.add_trace(go.Candlestick(x=df["timestamp"], open=df["open"], high=df["high"], low=df["low"], close=df["close"], name="Price"))
                fig.add_trace(go.Scatter(x=df["timestamp"], y=df["session_vwap"], mode="lines", name="VWAP"))
                fig.add_trace(go.Scatter(x=df["timestamp"], y=df["ema_9"], mode="lines", name="EMA 9"))
                fig.add_trace(go.Scatter(x=df["timestamp"], y=df["ema_21"], mode="lines", name="EMA 21"))
                fig.update_layout(height=650, xaxis_rangeslider_visible=False)
                st.plotly_chart(fig, use_container_width=True)

            with right:
                st.subheader("Warnings")
                for w in plan.warnings:
                    st.write(f"• {w}")
                st.subheader("Reasons")
                for r in plan.reasons[:18]:
                    st.write(f"• {r}")

        except Exception as e:
            st.error(str(e))
    else:
        st.info("Click Run Scan Now.")

with tab_option_bt:
    st.header("Estimated Options Backtest")
    a,b,c,d = st.columns(4)
    bt_symbol = a.text_input("Options BT Ticker", settings.default_symbol)
    bt_timeframe = b.selectbox("Options BT Timeframe", [1,5,15], index=1)
    bt_days = c.slider("Options BT Lookback Days", 5, 90, 30)
    bt_hold = d.slider("Options BT Max Hold Bars", 3, 60, 15)
    dte_bt = st.selectbox("Backtest DTE", [0,1,2,3], index=0)
    min_rvol = st.slider("Options BT Minimum Relative Volume", 0.5, 3.0, 0.8, 0.1)
    avoid_lunch = st.toggle("Options BT Avoid lunch chop", True)

    if st.button("Run Options Backtest", type="primary"):
        result = run_v7_options_backtest(bt_symbol, bt_timeframe, bt_days, min_relative_volume=min_rvol, avoid_lunch=avoid_lunch, dte=dte_bt, max_hold_bars=bt_hold)
        st.session_state["v8_options_bt"] = result

    result = st.session_state.get("v8_options_bt")
    if result:
        s = result.summary
        k = st.columns(5)
        k[0].metric("Trades", s["trades"])
        k[1].metric("Win Rate", f"{s['win_rate']:.1%}")
        k[2].metric("Avg Option P/L", f"{s['avg_option_pnl_pct']:.2%}")
        k[3].metric("Total Option P/L", f"{s['total_option_pnl_pct']:.2%}")
        k[4].metric("Max DD", f"{s['max_drawdown_pct']:.2%}")
        for rec in result.recommendations:
            st.write(f"• {rec}")
        if not result.trades.empty:
            fig = go.Figure()
            fig.add_trace(go.Scatter(x=result.trades["entry_time"], y=result.trades["equity_curve"], mode="lines+markers"))
            st.plotly_chart(fig, use_container_width=True)
            st.dataframe(result.trades, use_container_width=True)

with tab_underlying_bt:
    st.header("Underlying Movement Backtest")
    if st.button("Run Underlying Backtest"):
        result = run_backtest()
        st.session_state["underlying_bt"] = result
    result = st.session_state.get("underlying_bt")
    if result:
        st.json(result.summary)
        for rec in result.recommendations:
            st.write(f"• {rec}")
        if st.button("Save Learned Settings"):
            learned_to_save = build_learned_settings_from_backtest(result)
            path = save_learned_settings(learned_to_save)
            st.success(f"Saved learned settings to {path}")

with tab_outcomes:
    st.header("Trade Outcome Journal")
    st.caption("Log completed option trades here. V8 learns which setup combinations win.")

    latest = st.session_state.get("latest_live")
    default_symbol = latest["symbol"] if latest else "SPY"
    default_direction = latest["signal"].bias if latest else "CALL"
    default_contract = latest["option"].symbol if latest and latest["option"] else ""
    default_score = latest["plan"].final_score if latest else 0
    default_news = latest["news"].sentiment if latest else "UNKNOWN"
    default_corr = latest["corr"].confirmation_label if latest else "UNKNOWN"
    default_mtf = latest["mtf"].label if latest else "UNKNOWN"
    default_safety = latest["safety"].label if latest else "UNKNOWN"
    default_entry = latest["entry"].label if latest else "UNKNOWN"

    with st.form("outcome_form"):
        f1,f2,f3 = st.columns(3)
        out_symbol = f1.text_input("Symbol", default_symbol)
        out_direction = f2.selectbox("Direction", ["CALL", "PUT"], index=0 if default_direction != "PUT" else 1)
        out_contract = f3.text_input("Contract", default_contract)
        f4,f5,f6 = st.columns(3)
        entry_price = f4.number_input("Entry Option Price", min_value=0.01, value=1.00, step=0.01)
        exit_price = f5.number_input("Exit Option Price", min_value=0.01, value=1.20, step=0.01)
        exit_reason = f6.selectbox("Exit Reason", ["TARGET", "STOP", "MANUAL", "TIME EXIT", "OTHER"])
        submitted = st.form_submit_button("Log Trade Outcome")

    if submitted:
        path = log_trade_outcome(out_symbol, out_direction, out_contract, entry_price, exit_price, exit_reason, default_score, default_news, default_corr, default_mtf, default_safety, default_entry)
        rebuild_setup_memory_from_outcomes()
        st.success(f"Outcome logged and setup memory rebuilt: {path}")

    outcomes = load_outcomes()
    if not outcomes.empty:
        st.dataframe(outcomes, use_container_width=True)

with tab_setup_learning:
    st.header("Setup Learning Memory")
    st.caption("This learns which exact setup combinations are winning or losing from your logged outcomes.")

    min_samples = st.slider("Minimum trades before strong setup signal", 2, 20, 3)

    if st.button("Rebuild Setup Memory from Outcomes", type="primary"):
        memory = rebuild_setup_memory_from_outcomes(min_trades_for_strong_signal=min_samples)
        st.success("Setup memory rebuilt.")
        st.json(memory["summary"])

    memory = load_setup_memory()
    if memory:
        st.subheader("Memory Summary")
        st.json(memory.get("summary", {}))

        st.subheader("Notes")
        for note in memory.get("notes", []):
            st.write(f"• {note}")

        setups = memory.get("setups", {})
        if setups:
            rows = list(setups.values())
            st.dataframe(rows, use_container_width=True)
    else:
        st.warning("No setup memory yet. Log outcomes or rebuild memory.")

with tab_learning:
    st.header("General Adaptive Learning")
    st.subheader("Scan Journal Learning")
    analysis = analyze_trade_journal()
    if analysis["available"]:
        st.json(analysis["summary"])
    else:
        st.warning("No scan journal data yet.")
    for rec in analysis["recommendations"]:
        st.write(f"• {rec}")

    st.subheader("Outcome-Based Weight Recommendations")
    outcome_analysis = analyze_outcomes_for_weights()
    st.json(outcome_analysis["summary"])
    for rec in outcome_analysis["recommendations"]:
        st.write(f"• **{rec.factor}** → {rec.recommendation}: {rec.reason}")
