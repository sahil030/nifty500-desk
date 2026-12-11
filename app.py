import streamlit as st
import pandas as pd
from datetime import date

st.set_page_config(page_title="India Day Trade Dashboard", page_icon="📈", layout="wide")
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
div.stButton>button[kind="primary"]{background:#078d62;border-color:#078d62}
</style>
""",unsafe_allow_html=True)

if "ideas" not in st.session_state:
    st.session_state.ideas = []

st.title("India Day Trade Dashboard")
st.markdown('<div class="kicker">NSE CASH & F&O · INDIA MARKET SCANS</div>', unsafe_allow_html=True)
st.markdown("## Today's ideas")
st.caption("Track Indian market setups, whether you entered, and what happened. Paper trading only.")

with st.popover("＋ Add an idea", use_container_width=True):
    with st.form("new_idea", clear_on_submit=True):
        symbol = st.text_input("NSE symbol (e.g. RELIANCE, HDFCBANK)")
        instrument = st.selectbox("Instrument", ["Equity", "Futures", "Options", "Index"])
        direction = st.selectbox("Direction", ["Long", "Short"])
        setup = st.selectbox("Setup", [
            "Pullback after a strong rise",
            "Momentum continuation after strong results or guidance",
            "Bounce after a sharp fall"
        ])
        catalyst = st.text_area("Fresh catalyst / reason")
        score = st.select_slider("Target 1 likelihood score", options=[1,2,3,4,5], value=3)
        entry = st.number_input("Entry price", min_value=0.0, step=0.05, format="%.2f")
        stop = st.number_input("Stop-loss price", min_value=0.0, step=0.05, format="%.2f")
        target1 = st.number_input("Target 1", min_value=0.0, step=0.05, format="%.2f")
        target2 = st.number_input("Target 2 (optional)", min_value=0.0, step=0.05, format="%.2f")
        status = st.selectbox("Status", ["In play", "Entered", "Never entered", "Target 1 hit", "Target 2 hit", "Stopped out", "Closed"])
        notes = st.text_area("Notes")
        submitted = st.form_submit_button("Save idea", type="primary", use_container_width=True)
        if submitted:
            if not symbol.strip() or entry <= 0 or stop <= 0 or target1 <= 0:
                st.error("Enter a symbol, entry, stop-loss and Target 1.")
            else:
                st.session_state.ideas.append({
                    "date": date.today().isoformat(),
                    "symbol": symbol.upper().strip(),
                    "instrument": instrument,
                    "direction": direction,
                    "setup": setup,
                    "catalyst": catalyst,
                    "score": score,
                    "entry": entry,
                    "stop": stop,
                    "target1": target1,
                    "target2": target2,
                    "status": status,
                    "notes": notes
                })
                st.success("Paper-trade idea saved for this session.")

rows = st.session_state.ideas
st.markdown("### INDIA RECORD")

def count_status(statuses):
    return sum(1 for idea in rows if idea.get("status") in statuses)

total = len(rows)
never = count_status(["Never entered"])
t1 = count_status(["Target 1 hit", "Target 2 hit"])
t2 = count_status(["Target 2 hit"])
stop = count_status(["Stopped out"])
open_trades = count_status(["In play", "Entered"])
resolved = count_status(["Target 1 hit", "Target 2 hit", "Stopped out", "Closed"])
executed_resolved = count_status(["Target 1 hit", "Target 2 hit", "Stopped out", "Closed"])
executed_total = executed_resolved + count_status(["Entered"])
denom = max(executed_resolved, 1)

def card(col, label, value, note=""):
    col.markdown(
        f'<div class="stat"><div class="stat-label">{label}</div><div class="stat-value">{value}</div><div class="stat-note">{note}</div></div>',
        unsafe_allow_html=True
    )

a,b = st.columns(2)
card(a, "Ideas", total)
card(b, "Entered & resolved", executed_resolved, f"{open_trades} entered / in play")
a,b = st.columns(2)
card(a, "Never entered", never, f"{never/max(total,1)*100:.1f}% of all ideas" if total else "No ideas logged yet")
card(b, "Target 1 hit", f"{t1} of {executed_resolved}", f"{t1/denom*100:.1f}%" if executed_resolved else "—")
a,b = st.columns(2)
card(a, "Target 2 hit", f"{t2} of {executed_resolved}", f"{t2/denom*100:.1f}%" if executed_resolved else "—")
card(b, "Stop hit", f"{stop} of {executed_resolved}", f"{stop/denom*100:.1f}%" if executed_resolved else "—")

st.markdown("")
chosen = st.radio("Filter ideas", ["All", "Entered", "Target 1 hit", "Stopped out", "Never entered", "In play"], horizontal=True, label_visibility="collapsed")
mapping = {
    "Entered": ["Entered"],
    "Target 1 hit": ["Target 1 hit", "Target 2 hit"],
    "Stopped out": ["Stopped out"],
    "Never entered": ["Never entered"],
    "In play": ["In play"]
}
shown = rows if chosen == "All" else [idea for idea in rows if idea.get("status") in mapping[chosen]]
st.markdown(f"### Today · {date.today().strftime('%A %-d %B')} · {len(shown)} ideas")
if shown:
    for idea in shown:
        with st.container(border=True):
            c1,c2,c3 = st.columns([3,2,2])
            c1.markdown(f"**{idea['symbol']}** · {idea['direction']} · {idea['instrument']}")
            c1.caption(idea["setup"])
            c2.markdown(f"**{idea['status']}**")
            c2.caption(f"Score {idea['score']}/5")
            c3.caption(f"Entry ₹{idea['entry']:,.2f} · SL ₹{idea['stop']:,.2f} · T1 ₹{idea['target1']:,.2f}")
            if idea.get("catalyst"):
                st.write(idea["catalyst"])
            if idea.get("notes"):
                st.caption(idea["notes"])
    st.download_button("Export paper-trade journal", pd.DataFrame(rows).to_csv(index=False).encode(), "india-paper-trade-log.csv", "text/csv")
else:
    st.info("No Indian market ideas logged yet. Use “Add an idea” to record your first setup. Performance figures will populate automatically as you update trade outcomes.")

st.divider()
st.markdown("## How trades are selected")
st.markdown("""
**Start with live movers and a fresh catalyst.** Focus on NSE stocks with a clear new reason behind the move: results, guidance, order wins, buybacks, corporate actions, commodity moves or a sector reversal. Avoid treating an unexplained price spike as a trade idea.

**Market first, then sector, then the stock.** Check Nifty and Bank Nifty conditions first, then sector strength, then the individual stock. Prefer liquid large- and mid-cap names; avoid illiquid penny stocks.

**Three patterns only.** A pullback entry after a strong rise, momentum continuation after strong results or guidance, or a bounce after a sharp fall. If a move fits none of the three, it is not an idea.

**Every idea gets a score from 1 to 5** for the estimated likelihood of reaching Target 1. These are judgement estimates, not backtested probabilities. Compare them with the actual journal over time before relying on them.

**Record net outcomes.** Account for brokerage, STT, exchange charges, GST, stamp duty and slippage when evaluating Indian trades. Costs differ by instrument and broker; do not treat gross target movement as net profit.
""")
st.caption("India-only paper-trading journal. No live NSE feed, automatic scans, broker connection or real orders are enabled. Entries are session-based; export the journal to keep a copy.")
