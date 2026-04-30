# Options Intel System V10 Auto Scanner + Similar-Condition Backtest

Run:

```bash
pip install -r requirements.txt
streamlit run dashboard_v10.py
```

V10 adds:
- Auto scanner
- Automatically runs historical similar-condition backtest on each candidate
- Validates whether similar setups worked historically
- Shows win rate, average option P/L, sample size, and pass/fail
- Ranks ticker + option setups using live score AND historical validation

This does not auto-buy. It is decision support only.
