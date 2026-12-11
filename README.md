# Nifty 500 Paper Desk

A free Streamlit starter dashboard for analysing uploaded OHLC CSV data and recording hypothetical paper trades. It never places orders.

## Run locally
\`\`\`bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\\Scripts\\activate
pip install -r requirements.txt
streamlit run app.py
\`\`\`

## Deploy free on Streamlit Community Cloud
1. Sign in at https://share.streamlit.io/ with GitHub.
2. Select this repository and branch \`main\`.
3. Set the main file path to \`app.py\`.
4. Deploy. The app URL will be assigned by Streamlit.

Free hosting may sleep and is not suitable for guaranteed scheduled background scans.

## CSV format
Required columns: \`symbol,date,open,high,low,close\`; optional \`volume\`.
One row per symbol per bar. Use consistent timezone/date conventions and clean numeric values.

## Current scope
- EMA crossover + RSI screening of uploaded data.
- Long/short hypothetical entry, stop and target calculator.
- Session-only paper journal and CSV export.
- Synthetic sample data to preview the interface.

## Not included yet
- Live NSE/BSE data feed or automated Nifty 500 constituent refresh.
- Intraday scheduler, durable database, options-chain/futures contract data.
- Broker integration. No real orders are possible from this app.

Never treat synthetic sample signals as real market recommendations.
