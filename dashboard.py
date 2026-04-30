import streamlit as st
import plotly.graph_objects as go
from streamlit_autorefresh import st_autorefresh

from config import settings
from app_logic import run_full_scan
from trade_journal import log_scan
from backtester import run_backtest
from learning_engine import analyze_trade_journal
from adaptive_config import (
    load_learned_settings,
    save_learned_settings,
    build_learned_settings_from_backtest,
)

def money(x):
    return "N/A" if x is None else f"${x:.2f}"

st.set_page_config(page_title="Options Intel V6 Full", layout="wide")
st.title("Options Intel System V6 Full")
st.caption("Full standalone scanner: live + options + news + correlation + MTF + safety + backtest + adaptive learning.")

tab_live, tab_backtest, tab_learning = st.tabs(["Live Scanner", "Backtest + Save Rules", "Learning / Journal"])

with tab_live:
    learned = load_learned_settings()

    with st.sidebar:
        st.header("Live Scanner")
        symbol = st.text_input("Ticker", settings.default_symbol)
        timeframe = st.selectbox("Entry Timeframe", [1, 5, 15], index=0)
        dte = st.selectbox("DTE", [0, 1, 2, 3], index=0)

        st.header("Adaptive Rules")
        use_learned_settings = st.toggle("Use learned settings", value=learned.use_learned_settings)

        st.header("Risk")
        default_score = learned.min_entry_score if use_learned_settings and learned.use_learned_settings else settings.min_entry_confidence
        min_conf = st.slider("Min Entry Score", 50, 100, int(default_score))
        account_size = st.number_input("Account Size", min_value=100.0, value=settings.default_account_size, step=100.0)
        risk_pct = st.slider("Max Account Risk %", 0.25, 5.0, settings.max_account_risk_pct, 0.25)
        stop_loss_pct = st.slider("Option Stop Loss %", 10, 70, 30) / 100
        profit_target_pct = st.slider("Option Profit Target %", 10, 200, 50) / 100

        st.header("Auto Refresh")
        auto_refresh = st.toggle("Enable auto-refresh", True)
        refresh_seconds = st.selectbox("Refresh every", [15, 30, 60, 120, 300], index=2)

        run_now = st.button("Run Scan Now", type="primary")
        log_it = st.button("Log Current Scan")

    if auto_refresh:
        st_autorefresh(interval=refresh_seconds * 1000, key="v6_full_refresh")

    if run_now or auto_refresh or log_it:
        try:
            df, signal, option, news, corr, proj, mtf, safety, entry, plan, sizing, learned = run_full_scan(
                symbol=symbol,
                timeframe=timeframe,
                dte=dte,
                min_conf=min_conf,
                stop_loss_pct=stop_loss_pct,
                profit_target_pct=profit_target_pct,
                account_size=account_size,
                risk_pct=risk_pct,
                use_learned_settings=use_learned_settings,
            )

            if log_it:
                path = log_scan(symbol, signal, option, plan, news, corr, proj, mtf, safety, entry)
                st.success(f"Logged scan to {path}")

            c1, c2, c3, c4, c5, c6 = st.columns(6)
            c1.metric("Action", plan.action_label)
            c2.metric("Bias", signal.bias)
            c3.metric("Score", f"{plan.final_score}/100")
            c4.metric("Price", money(signal.latest_price))
            c5.metric("VWAP", money(signal.vwap))
            c6.metric("Contracts", sizing.suggested_contracts)

            if plan.action == "ENTER":
                st.success(plan.entry_indicator)
            elif plan.action == "AVOID":
                st.error(plan.entry_indicator)
            elif plan.action == "WATCH":
                st.warning(plan.entry_indicator)
            else:
                st.info(plan.entry_indicator)

            st.write(f"**Exit Indicator:** {plan.exit_indicator}")

            st.subheader("Safety & Confirmation Layers")
            cols = st.columns(5)
            cols[0].metric("News", f"{news.sentiment}/{news.risk_level}", f"{news.score_adjustment:+d}")
            cols[1].metric("Correlation", corr.confirmation_label, f"{corr.score_adjustment:+d}")
            cols[2].metric("Projection", proj.projection_label, f"{proj.score_adjustment:+d}")
            cols[3].metric("MTF", mtf.label, f"{mtf.score_adjustment:+d}")
            cols[4].metric("Safety", safety.label, f"{safety.score_adjustment:+d}")

            st.subheader("Contract & Position Sizing")
            if option:
                o = st.columns(5)
                o[0].metric("Contract", option.symbol)
                o[1].metric("Strike", money(option.strike))
                o[2].metric("Bid", money(option.bid))
                o[3].metric("Ask", money(option.ask))
                o[4].metric("Quality", f"{option.quality_score}/100")
            else:
                st.warning("No contract selected.")

            st.write(f"**Position sizing:** {sizing.note}")
            st.write(f"**Max risk dollars:** ${sizing.max_risk_dollars:.2f}")

            st.subheader("Entry / Exit Plan")
            p = st.columns(4)
            p[0].write("**Entry Zone**")
            p[0].write(plan.contract_entry_zone)
            p[1].write("**Stop**")
            p[1].write(plan.contract_stop)
            p[2].write("**Target 1**")
            p[2].write(plan.contract_target_1)
            p[3].write("**Target 2**")
            p[3].write(plan.contract_target_2)

            left, right = st.columns([2, 1])
            with left:
                st.subheader("Chart")
                fig = go.Figure()
                fig.add_trace(go.Candlestick(
                    x=df["timestamp"],
                    open=df["open"],
                    high=df["high"],
                    low=df["low"],
                    close=df["close"],
                    name="Price",
                ))
                fig.add_trace(go.Scatter(x=df["timestamp"], y=df["session_vwap"], mode="lines", name="VWAP"))
                fig.add_trace(go.Scatter(x=df["timestamp"], y=df["ema_9"], mode="lines", name="EMA 9"))
                fig.add_trace(go.Scatter(x=df["timestamp"], y=df["ema_21"], mode="lines", name="EMA 21"))

                for val, label in [
                    (signal.opening_range_high, "OR High"),
                    (signal.opening_range_low, "OR Low"),
                    (signal.entry_trigger, "Entry Trigger"),
                    (signal.invalidation_level, "Invalidation"),
                    (signal.underlying_target_1, "Target 1"),
                    (signal.underlying_target_2, "Target 2"),
                ]:
                    if val is not None:
                        fig.add_hline(y=val, line_dash="dot", annotation_text=label)

                fig.update_layout(height=650, xaxis_rangeslider_visible=False)
                st.plotly_chart(fig, use_container_width=True)

            with right:
                st.subheader("Layer Details")
                for x in mtf.details + corr.details:
                    st.write(f"• {x}")

                st.subheader("Headlines")
                if news.headlines:
                    for h in news.headlines[:5]:
                        st.write(f"• {h}")
                else:
                    st.write("NewsAPI inactive or no headlines returned.")

                st.subheader("Warnings")
                if plan.warnings:
                    for w in plan.warnings:
                        st.write(f"• {w}")
                else:
                    st.write("No major warnings.")

                st.subheader("Reasons")
                for r in plan.reasons[:16]:
                    st.write(f"• {r}")

        except Exception as e:
            st.error(str(e))
    else:
        st.info("Click Run Scan Now or enable auto-refresh.")

with tab_backtest:
    st.header("Backtest and Save Learned Rules")

    b1, b2, b3, b4 = st.columns(4)
    bt_symbol = b1.text_input("Backtest Ticker", settings.default_symbol)
    bt_timeframe = b2.selectbox("Backtest Timeframe", [1, 5, 15], index=1)
    bt_days = b3.slider("Lookback Days", 5, 90, 30)
    bt_hold = b4.slider("Max Hold Bars", 3, 60, 15)

    min_rvol = st.slider("Minimum Relative Volume", 0.5, 3.0, 0.8, 0.1)
    avoid_lunch = st.toggle("Avoid lunch chop window", True)
    current_score = st.slider("Current Min Entry Score", 70, 95, settings.min_entry_confidence)

    if st.button("Run Backtest", type="primary"):
        with st.spinner("Running backtest..."):
            result = run_backtest(
                symbol=bt_symbol,
                timeframe=bt_timeframe,
                lookback_days=bt_days,
                min_relative_volume=min_rvol,
                avoid_lunch=avoid_lunch,
                max_hold_bars=bt_hold,
            )
        st.session_state["bt_result"] = result
        st.session_state["bt_settings"] = {
            "current_score": current_score,
            "min_rvol": min_rvol,
            "avoid_lunch": avoid_lunch,
            "bt_hold": bt_hold,
        }

    result = st.session_state.get("bt_result")
    if result:
        s = result.summary
        k1, k2, k3, k4, k5 = st.columns(5)
        k1.metric("Trades", s["trades"])
        k2.metric("Win Rate", f"{s['win_rate']:.1%}")
        k3.metric("Avg P/L", f"{s['avg_pnl_pct']:.2%}")
        k4.metric("Total P/L", f"{s['total_pnl_pct']:.2%}")
        k5.metric("Max DD", f"{s['max_drawdown_pct']:.2%}")

        st.subheader("Recommendations")
        for rec in result.recommendations:
            st.write(f"• {rec}")

        if st.button("Save Learned Settings"):
            saved = st.session_state["bt_settings"]
            learned_to_save = build_learned_settings_from_backtest(
                result,
                current_min_score=saved["current_score"],
                min_relative_volume=saved["min_rvol"],
                avoid_lunch=saved["avoid_lunch"],
                max_hold_bars=saved["bt_hold"],
            )
            path = save_learned_settings(learned_to_save)
            st.success(f"Saved learned settings to {path}")

        if not result.trades.empty:
            st.subheader("Equity Curve")
            fig = go.Figure()
            fig.add_trace(go.Scatter(
                x=result.trades["entry_time"],
                y=result.trades["equity_curve"],
                mode="lines+markers",
                name="Equity Curve",
            ))
            st.plotly_chart(fig, use_container_width=True)

            st.subheader("Trades")
            st.dataframe(result.trades, use_container_width=True)

with tab_learning:
    st.header("Learned Settings")
    learned = load_learned_settings()
    st.json(learned.__dict__)

    st.header("Journal Learning")
    analysis = analyze_trade_journal()

    if analysis["available"]:
        st.json(analysis["summary"])
    else:
        st.warning("No journal data yet.")

    st.subheader("Recommendations")
    for rec in analysis["recommendations"]:
        st.write(f"• {rec}")
