import json
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
import streamlit as st
import pandas as pd

st.set_page_config(page_title="India Day Trade Dashboard", page_icon="📈", layout="wide")
ROOT = Path(__file__).resolve().parent
LATEST = ROOT / "data" / "latest.json"
HISTORY = ROOT / "data" / "history.json"
IST = ZoneInfo("Asia/Kolkata")

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Mono:wght@400;500&family=DM+Sans:wght@400;500;600;700&display=swap');
html,body,[class*="css"]{font-family:'DM Sans',sans-serif}
.block-container{max-width:1180px;padding-top:1.2rem;padding-bottom:3rem}
h1{font-size:2.5rem!important;letter-spacing:-1.2px}
.kicker{font-family:'DM Mono',monospace;letter-spacing:3px;color:#64746e;font-size:13px;text-transform:uppercase}
.stat{background:#e8eeea;border-radius:13px;padding:17px 19px;min-height:105px}
.stat-label{font-size:13px;letter-spacing:1.3px;color:#63716b;text-transform:uppercase}
.stat-value{font-family:'DM Mono',monospace;font-size:25px;color:#17221e;margin-top:7px}
.stat-note{font-size:13px;color:#65716b;margin-top:3px}
.idea{border:1px solid #d9e0dc;border-radius:14px;padding:16px;margin:10px 0}
.muted{color:#6b7771;font-size:13px}
</style>
""", unsafe_allow_html=True)

def load(path, fallback):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return fallback

latest = load(LATEST, {})
history = load(HISTORY, [])
signals = latest.get("signals", [])
open_ideas = latest.get("open_ideas", [])
resolved = latest.get("resolved_today", [])

st.title("India Day Trade Dashboard")
st.markdown('<div class="kicker">NSE CASH · NIFTY 500 · AUTOMATED PAPER SCANS</div>', unsafe_allow_html=True)
st.markdown("## Today's ideas")
st.caption("Automatically discovered setups from scheduled scans. Paper trading only — no broker connection and no real orders.")

if not latest:
    st.warning("The scanner has not completed its first run yet. The first scheduled scan runs on a weekday; you can also start it manually from the GitHub Actions tab.")
else:
    scan_time = latest.get("scan_time", "")
    try:
        shown_time = datetime.fromisoformat(scan_time).astimezone(IST).strftime("%d %b %Y · %I:%M:%S %p IST")
    except Exception:
        shown_time = scan_time or "Unknown"
    status = latest.get("status", "UNKNOWN")
    if status == "OK":
        st.success(f"Latest scan: {shown_time} · {latest.get('intraday_coverage_pct',0)}% intraday data coverage")
    elif status == "PARTIAL DATA":
        st.warning(f"Partial data: {shown_time} · {latest.get('intraday_coverage_pct',0)}% intraday coverage")
    else:
        st.error(f"Scanner status: {status} · {shown_time}")
    market = latest.get("market", {})
    m1,m2 = st.columns(2)
    for col, name in [(m1,"NIFTY 50"),(m2,"BANK NIFTY")]:
        item = market.get(name,{})
        if item.get("available"):
            col.metric(name, f"{item['last']:,.2f}", f"{item['change_pct']:+.2f}% · {item['trend']}")
        else:
            col.metric(name, "Unavailable", "No index data returned")
    sectors = market.get("sector_strength_5d", [])
    if sectors:
        st.markdown("**Sector / industry strength · 5 trading sessions**")
        st.dataframe(pd.DataFrame(sectors), use_container_width=True, hide_index=True)

def card(col,label,value,note=""):
    col.markdown(f'<div class="stat"><div class="stat-label">{label}</div><div class="stat-value">{value}</div><div class="stat-note">{note}</div></div>',unsafe_allow_html=True)

total_ideas = len(history)
entered = sum(1 for x in history if x.get("status") in ("Entered","Target 1 hit","Stopped out","Target 2 hit","Closed"))
t1 = sum(1 for x in history if x.get("status") in ("Target 1 hit","Target 2 hit"))
stops = sum(1 for x in history if x.get("status") == "Stopped out")
never = sum(1 for x in history if x.get("status") == "Never entered")
a,b = st.columns(2)
card(a,"Ideas logged",total_ideas,"Automatically discovered and stored")
card(b,"Open / watching",len(open_ideas),"Entry triggers and exits monitored by later scans")
a,b = st.columns(2)
card(a,"Target 1 hit",t1,f"{t1/max(entered,1)*100:.1f}% of entered/resolved" if entered else "No resolved trades yet")
card(b,"Stop hit",stops,f"{stops/max(entered,1)*100:.1f}% of entered/resolved" if entered else "No resolved trades yet")

st.markdown("")
tab1,tab2,tab3 = st.tabs(["Latest scan ideas","Open paper trades","Track record"])
with tab1:
    if signals:
        for idea in signals:
            with st.container(border=True):
                c1,c2,c3 = st.columns([3,1,2])
                c1.markdown(f"**{idea['symbol']} · {idea.get('company','')}**")
                c1.caption(f"{idea['setup']} · {idea['direction']} · {idea.get('instrument','Equity')} · {idea.get('industry','Industry unavailable')}")
                c2.metric("Setup score",f"{idea['score']}/5")
                c3.caption(f"Entry ₹{idea['entry']:,.2f} · SL ₹{idea['stop']:,.2f}")
                c3.caption(f"Target 1 ₹{idea['target1']:,.2f} · Target 2 ₹{idea['target2']:,.2f}")
                st.write(idea.get("reason",""))
                st.caption(f"15m RSI {idea.get('rsi_15m','—')} · Volume ratio {idea.get('volume_ratio','—')}x · Bar {idea.get('bar_time','')}")
                if idea.get("catalyst"):
                    c = idea["catalyst"]
                    if c.get("link"):
                        st.markdown(f"**Catalyst:** [{c.get('title','Open announcement')}]({c['link']})")
                    else:
                        st.markdown(f"**Catalyst:** {c.get('title','')}")
                    if c.get("summary"):
                        st.caption(c["summary"][:450])
                else:
                    st.caption("No matching NSE RSS catalyst found; setup is technical-only and marked accordingly.")
                st.caption("Heuristic setup-strength score, not a probability or a recommendation.")
    else:
        st.info("No qualifying ideas in the latest scan. The scanner deliberately returns no trade rather than forcing a setup.")
with tab2:
    if open_ideas:
        for idea in open_ideas:
            with st.container(border=True):
                st.markdown(f"**{idea['symbol']} · {idea['setup']}**")
                st.caption(f"Status: {idea['status']} · Entry ₹{idea['entry']:,.2f} · Stop ₹{idea['stop']:,.2f} · Target ₹{idea['target1']:,.2f}")
    else:
        st.info("No open paper ideas currently being monitored.")
with tab3:
    if history:
        df = pd.DataFrame(history)
        cols = [c for c in ["created_at","symbol","setup","score","entry","stop","target1","status","resolved_at"] if c in df.columns]
        st.dataframe(df[cols].sort_values("created_at",ascending=False),use_container_width=True,hide_index=True)
        st.download_button("Download full paper-trade history",df.to_csv(index=False).encode(),"india-paper-trade-history.csv","text/csv")
    else:
        st.info("Track record will populate after the first automated scan.")
    st.caption("A signal is considered entered only if a later available 15-minute candle trades through its entry. If stop and target both trade in the same candle, the scanner conservatively records the stop first.")

with st.expander("How the scanner selects trades"):
    st.markdown("""
**Market first, then sector, then stock.** It checks Nifty 50 and Bank Nifty context, ranks Nifty 500 industries by average five-session return, then evaluates individual stocks. This industry proxy is not a formal NSE sector-index calculation.

**Fresh catalysts.** NSE corporate-announcement, corporate-action, board-meeting and financial-results RSS feeds are matched to company names and symbols.

**Three setups only.**
- Pullback after a strong rise.
- Momentum continuation after a fresh catalyst.
- Bounce after a sharp fall.

**Score from 1 to 5.** This is a heuristic setup-strength score based on trend, market alignment, volume and catalyst availability. It is not a probability estimate and has not been calibrated.

**Risk levels.** Stop distance is based on daily ATR with a minimum percentage floor; targets are set at 1.5R and 2.5R. These are paper-trade levels, not personalized advice.
""")

with st.expander("Data sources and limitations"):
    st.markdown("""
- **Universe:** Nifty 500 constituents CSV from Nifty Indices.
- **Price history:** Yahoo Finance chart data through yfinance. This is an unofficial free source; symbols may be missing, delayed, rate-limited or changed.
- **Catalysts:** NSE RSS corporate announcements, corporate actions, board meetings and financial results.
- **Schedule:** GitHub Actions targets 09:20, 11:30 and 14:15 IST on weekdays. GitHub may delay scheduled runs; exact timing is not guaranteed.
- **Coverage:** The latest scan shows how many constituents returned intraday data. Low coverage means the scan is incomplete.
- **Derivatives:** This free build scans cash-equity prices only. It does not produce options-chain or futures-contract recommendations.
- **Execution:** No broker connection and no real orders. This is a research prototype, not a live trading system.
""")
if latest.get("warnings"):
    with st.expander("Scanner warnings"):
        for warning in latest["warnings"]:
            st.write("• " + warning)
st.caption(latest.get("data_note","Automated paper-trading research prototype. Data quality is not guaranteed."))
