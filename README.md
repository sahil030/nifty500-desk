# India Day Trade Dashboard

An automated, India-focused paper-trading research dashboard. It discovers candidate setups from free market/news sources and tracks hypothetical entries and outcomes. It never places real orders.

## Automated schedule
GitHub Actions targets three weekday scans (UTC cron):
- 09:20 IST
- 11:30 IST
- 14:15 IST

GitHub may delay scheduled jobs. This is not a guaranteed real-time alerting service.

## Free data sources
- Nifty 500 constituent list from Nifty Indices.
- Yahoo Finance chart data via yfinance for daily and 15-minute OHLCV.
- NSE RSS feeds for corporate announcements, corporate actions, board meetings and financial results.

Yahoo Finance access is unofficial and can be delayed, incomplete, rate-limited or changed. The dashboard reports coverage and warnings. NSE RSS announcements are used as catalysts. No paid feed or broker credentials are required.

## Run locally
\`\`\`bash
pip install -r requirements.txt
python scanner.py
streamlit run app.py
\`\`\`

## GitHub Actions
The workflow at \`.github/workflows/scan.yml\` runs on schedule and can also be started manually from the Actions tab. Repository Actions must be enabled and the workflow token must have contents write permission.

## Strategy logic
Only three long-side cash-equity setups are screened:
1. Pullback in a positive daily trend with intraday EMA recovery.
2. Momentum continuation with elevated volume and a matching fresh NSE catalyst.
3. Bounce after a weak daily RSI reading with intraday momentum recovery.

Scores 1–5 are heuristic setup-strength scores, not probabilities. Stops use daily ATR with a minimum percentage floor; targets are 1.5R and 2.5R.

## Paper-trade tracking
Signals are persisted in \`data/history.json\`. Later scans mark an entry when a subsequent 15-minute candle trades through the planned entry. Stop/target outcomes are checked on subsequent bars; if both are touched in one bar, stop is conservatively assumed first.

## Important limitations
- Free Yahoo data is unofficial; there is no SLA, guaranteed freshness or complete constituent coverage.
- This version screens cash equities, not options chains or futures contracts.
- GitHub scheduled runs are best-effort, not exact-timing infrastructure.
- No live orders, broker connection or personalized investment advice.
- Historical scores must be evaluated over a meaningful sample before any use beyond paper trading.
