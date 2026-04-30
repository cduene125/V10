import streamlit as st

from scanner_universe import DEFAULT_UNIVERSE
from auto_scanner import run_auto_scan
from config import settings

def money(x):
    return "N/A" if x is None else f"${x:.2f}"

st.set_page_config(page_title="Options Intel V10 Auto Scanner + Backtest", layout="wide")
st.title("Options Intel System V10")
st.caption("Auto-scans tickers and validates the current setup with similar historical option backtests.")

st.header("Auto Scanner with Historical Validation")

col1, col2, col3, col4 = st.columns(4)
timeframe = col1.selectbox("Live Scanner Timeframe", [1, 5, 15], index=0)
dte = col2.selectbox("DTE", [0, 1, 2, 3], index=0)
min_conf = col3.slider("Minimum Entry Score", 50, 100, int(settings.min_entry_confidence))
max_names = col4.slider("Max Tickers to Scan", 3, 25, 8)

col5, col6, col7 = st.columns(3)
use_learned_settings = col5.toggle("Use backtest learned settings", value=True)
use_setup_learning = col6.toggle("Use setup learning", value=True)
only_tradeable = col7.toggle("Hide NO TRADE / AVOID", value=True)

st.subheader("Historical Validation Settings")
h1, h2, h3, h4 = st.columns(4)
run_hist = h1.toggle("Run historical validation", value=True)
hist_lookback = h2.slider("Historical Lookback Days", 10, 120, 45)
hist_tf = h3.selectbox("Historical Backtest Timeframe", [1, 5, 15], index=1)
hist_hold = h4.slider("Historical Max Hold Bars", 3, 60, 15)

hist_min_rvol = st.slider("Historical Minimum Relative Volume", 0.5, 3.0, 0.8, 0.1)

account_size = st.number_input("Account Size", min_value=100.0, value=settings.default_account_size, step=100.0)
risk_pct = st.slider("Max Account Risk %", 0.25, 5.0, settings.max_account_risk_pct, 0.25)

default_text = ", ".join(DEFAULT_UNIVERSE[:max_names])
tickers_text = st.text_area("Ticker Watchlist", value=default_text, height=100)
tickers = [x.strip().upper() for x in tickers_text.replace("\\n", ",").split(",") if x.strip()][:max_names]

if st.button("Auto Scan + Validate Historically", type="primary"):
    with st.spinner(f"Scanning and backtesting {len(tickers)} tickers... This may take a little while."):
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
            run_historical_validation=run_hist,
            hist_lookback_days=hist_lookback,
            hist_timeframe=hist_tf,
            hist_min_rvol=hist_min_rvol,
            hist_max_hold_bars=hist_hold,
        )

    st.session_state["v10_scan_df"] = scan_df
    st.session_state["v10_errors"] = errors

scan_df = st.session_state.get("v10_scan_df")
errors = st.session_state.get("v10_errors", [])

if scan_df is not None:
    if scan_df.empty:
        st.warning("No validated tradeable setups found under current filters.")
    else:
        top = scan_df.iloc[0]

        st.subheader("Best Validated Option Setup")
        c = st.columns(8)
        c[0].metric("Ticker", top["ticker"])
        c[1].metric("Action", top["action"])
        c[2].metric("Bias", top["bias"])
        c[3].metric("Live Score", f"{top['final_score']}/100")
        c[4].metric("Rank", top["scanner_rank"])
        c[5].metric("Hist Win Rate", f"{top['hist_win_rate']:.1%}")
        c[6].metric("Hist Trades", int(top["hist_trades"]))
        c[7].metric("Hist Pass", "YES" if top["hist_passed"] else "NO")

        if top["hist_passed"]:
            st.success(
                f"Best validated setup: {top['ticker']} {top['option_type']} | "
                f"Contract: {top['option_symbol']} | Strike: {top['strike']} | Exp: {top['expiration']}"
            )
        else:
            st.warning(
                f"Best ranked setup did NOT fully pass historical validation. Treat as WATCH only: "
                f"{top['ticker']} {top['option_type']} | Contract: {top['option_symbol']}"
            )

        st.write(f"**Entry zone:** {top['entry_zone']}")
        st.write(f"**Stop:** {top['stop']}")
        st.write(f"**Target 1:** {top['target_1']}")
        st.write(f"**Target 2:** {top['target_2']}")
        st.write(f"**Exit rule:** {top['exit_rule']}")
        st.write(f"**Historical validation:** {top['hist_quality']} — {top['hist_recommendation']}")
        st.write(f"**Setup learning:** {top['setup_recommendation']}")

        st.subheader("Ranked Validated Setups")
        display_cols = [
            "ticker", "action", "bias", "final_score", "scanner_rank",
            "hist_passed", "hist_quality", "hist_trades", "hist_win_rate",
            "hist_avg_option_pnl_pct", "latest_price", "option_symbol",
            "option_type", "strike", "expiration", "bid", "ask", "mid",
            "spread_pct", "option_quality", "entry_zone", "stop", "target_1",
            "target_2", "exit_rule", "hist_recommendation", "setup_recommendation", "warnings",
        ]

        st.dataframe(scan_df[display_cols], use_container_width=True)

if errors:
    with st.expander("Scanner Errors"):
        for e in errors:
            st.write(e)
