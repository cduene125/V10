import streamlit as st
from scanner_universe import DEFAULT_UNIVERSE
from auto_scanner import run_auto_scan
from config import settings

def money(x):
    return "N/A" if x is None else f"${x:.2f}"

st.set_page_config(page_title="Options Intel V9 Auto Scanner", layout="wide")
st.title("Options Intel System V9 Auto Scanner")
st.caption("Automatically scans tickers and ranks the best option setup available now. No auto-trading.")

col1, col2, col3, col4 = st.columns(4)
timeframe = col1.selectbox("Scanner Timeframe", [1, 5, 15], index=0)
dte = col2.selectbox("DTE", [0, 1, 2, 3], index=0)
min_conf = col3.slider("Minimum Entry Score", 50, 100, int(settings.min_entry_confidence))
max_names = col4.slider("Max Tickers to Scan", 3, 25, 10)

col5, col6, col7 = st.columns(3)
use_learned_settings = col5.toggle("Use backtest learned settings", value=True)
use_setup_learning = col6.toggle("Use setup learning", value=True)
only_tradeable = col7.toggle("Hide NO TRADE / AVOID", value=True)

account_size = st.number_input("Account Size", min_value=100.0, value=settings.default_account_size, step=100.0)
risk_pct = st.slider("Max Account Risk %", 0.25, 5.0, settings.max_account_risk_pct, 0.25)

default_text = ", ".join(DEFAULT_UNIVERSE[:max_names])
tickers_text = st.text_area("Ticker Watchlist", value=default_text, height=100)
tickers = [x.strip().upper() for x in tickers_text.replace("\\n", ",").split(",") if x.strip()][:max_names]

if st.button("Auto Scan Watchlist", type="primary"):
    with st.spinner(f"Scanning {len(tickers)} tickers..."):
        scan_df, errors = run_auto_scan(
            tickers=tickers,
            timeframe=timeframe,
            dte=dte,
            min_conf=min_conf,
            stop_loss_pct=settings.option_stop_loss_pct,
            profit_target_pct=settings.option_profit_target_pct,
            account_size=account_size,
            risk_pct=risk_pct,
            use_learned_settings=use_learned_settings,
            use_setup_learning=use_setup_learning,
            only_tradeable=only_tradeable,
        )
    st.session_state["auto_scan_df"] = scan_df
    st.session_state["auto_scan_errors"] = errors

scan_df = st.session_state.get("auto_scan_df")
errors = st.session_state.get("auto_scan_errors", [])

if scan_df is not None:
    if scan_df.empty:
        st.warning("No tradeable setups found under current filters.")
    else:
        top = scan_df.iloc[0]

        st.subheader("Best Current Option Setup")
        c = st.columns(7)
        c[0].metric("Ticker", top["ticker"])
        c[1].metric("Action", top["action"])
        c[2].metric("Bias", top["bias"])
        c[3].metric("Score", f"{top['final_score']}/100")
        c[4].metric("Rank", top["scanner_rank"])
        c[5].metric("Strike", money(top["strike"]))
        c[6].metric("Quality", top["option_quality"])

        st.success(
            f"Best setup: {top['ticker']} {top['option_type']} | "
            f"Contract: {top['option_symbol']} | Strike: {top['strike']} | Exp: {top['expiration']}"
        )

        st.write(f"**Entry zone:** {top['entry_zone']}")
        st.write(f"**Stop:** {top['stop']}")
        st.write(f"**Target 1:** {top['target_1']}")
        st.write(f"**Target 2:** {top['target_2']}")
        st.write(f"**Exit rule:** {top['exit_rule']}")
        st.write(f"**Setup learning:** {top['setup_recommendation']}")

        st.subheader("Ranked Setups")
        display_cols = [
            "ticker", "action", "bias", "final_score", "scanner_rank", "latest_price",
            "option_symbol", "option_type", "strike", "expiration", "bid", "ask",
            "mid", "spread_pct", "option_quality", "entry_zone", "stop",
            "target_1", "target_2", "exit_rule", "setup_recommendation", "warnings",
        ]
        st.dataframe(scan_df[display_cols], use_container_width=True)

if errors:
    with st.expander("Scanner Errors"):
        for e in errors:
            st.write(e)
