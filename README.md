# Options Intel System V8 Setup Learning

Full standalone build. You do not need old folders.

Run:

```bash
pip install -r requirements.txt
streamlit run dashboard_v8.py
```

V8 adds:
- Winning setup learning
- Losing setup learning
- Adaptive setup score adjustments
- Present-trade recommendation based on historical logged outcomes
- Setup memory file: `setup_memory.json`
- Outcome journal still supported

Important:
The system only recommends and filters. It does not place trades automatically.
