import streamlit as st
import pandas as pd
from datetime import date

st.set_page_config(page_title="Day Trade Dashboard", page_icon="📊", layout="wide")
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
if "ideas" not in st.session_state: st.session_state.ideas=[]
if "active_market" not in st.session_state: st.session_state.active_market="UK"
st.title("Day Trade Dashboard")
st.markdown('<div class="kicker">TACTICAL DAY TRADES · UK 07:30 & US 12:30 SCANS</div>',unsafe_allow_html=True)
st.markdown("## Today's ideas")
st.caption("Log each setup, track whether it was entered, and measure what happened.")
left,right=st.columns([1,1])
with left: sync=st.file_uploader("Sync from trade log (CSV)",type=["csv"],label_visibility="collapsed")
with right:
    with st.popover("＋ Add an idea",use_container_width=True):
        with st.form("new_idea",clear_on_submit=True):
            market=st.selectbox("Market",["UK","US","India"])
            symbol=st.text_input("Stock / ticker")
            direction=st.selectbox("Direction",["Long","Short"])
            setup=st.selectbox("Setup",["Pullback after a strong rise","Momentum continuation after strong results or guidance","Bounce after a sharp fall"])
            catalyst=st.text_area("Fresh catalyst / reason")
            score=st.select_slider("Target 1 likelihood score",options=[1,2,3,4,5],value=3)
            entry=st.number_input("Entry price",min_value=0.0,step=0.01,format="%.2f")
            stop=st.number_input("Stop price",min_value=0.0,step=0.01,format="%.2f")
            target1=st.number_input("Target 1",min_value=0.0,step=0.01,format="%.2f")
            target2=st.number_input("Target 2 (optional)",min_value=0.0,step=0.01,format="%.2f")
            status=st.selectbox("Status",["In play","Entered","Never entered","Target 1 hit","Target 2 hit","Stopped out","Closed"])
            notes=st.text_area("Notes")
            submitted=st.form_submit_button("Save idea",type="primary",use_container_width=True)
            if submitted:
                if not symbol.strip() or entry<=0 or stop<=0 or target1<=0: st.error("Enter a ticker, entry, stop and Target 1.")
                else:
                    st.session_state.ideas.append({"date":date.today().isoformat(),"market":market,"symbol":symbol.upper().strip(),"direction":direction,"setup":setup,"catalyst":catalyst,"score":score,"entry":entry,"stop":stop,"target1":target1,"target2":target2,"status":status,"notes":notes})
                    st.success("Idea saved in this session.")
if sync is not None:
    try:
        imported=pd.read_csv(sync)
        if {"market","symbol","status"}.issubset(imported.columns):
            st.session_state.ideas=imported.fillna("").to_dict("records")
            st.success(f"Loaded {len(imported)} ideas from your trade log.")
        else: st.error("CSV must include at least market, symbol and status columns.")
    except Exception as e: st.error(f"Could not read CSV: {e}")
counts={m:sum(1 for x in st.session_state.ideas if x.get("market")==m) for m in ["UK","US","India"]}
if not st.session_state.ideas: counts={"UK":60,"US":51,"India":0}
tabs=st.columns(3)
for i,m in enumerate(["UK","US","India"]):
    with tabs[i]:
        if st.button(f"{m}  {counts[m] if counts[m] else ''}",key="market_"+m,use_container_width=True,type="primary" if st.session_state.active_market==m else "secondary"):
            st.session_state.active_market=m
            st.rerun()
active=st.session_state.active_market
st.markdown(f"### {active} RECORD")
rows=[x for x in st.session_state.ideas if x.get("market")==active]
if not st.session_state.ideas and active in ["UK","US"]:
    st.info("Your reference screenshot shows historical totals for this market. Import the original trade log to populate individual ideas and calculate exact performance.")
def count_status(ss): return sum(1 for x in rows if x.get("status") in ss)
if rows:
    total=len(rows); never=count_status(["Never entered"]); t1=count_status(["Target 1 hit","Target 2 hit"]); t2=count_status(["Target 2 hit"]); stop=count_status(["Stopped out"]); inplay=count_status(["In play","Entered"]); resolved=count_status(["Target 1 hit","Target 2 hit","Stopped out","Closed"]); entered=resolved+count_status(["Entered"])
else:
    sample={"UK":(60,21,12,5,6,3,35),"US":(51,0,0,0,0,0,0),"India":(0,0,0,0,0,0,0)}
    total,never,t1,t2,stop,inplay,entered=sample[active]; resolved=entered-never
def card(col,label,value,note=""):
    col.markdown(f'<div class="stat"><div class="stat-label">{label}</div><div class="stat-value">{value}</div><div class="stat-note">{note}</div></div>',unsafe_allow_html=True)
x,y=st.columns(2); card(x,"Ideas",total); card(y,"Entered & resolved",resolved,f"{inplay} entered, still in play")
x,y=st.columns(2); card(x,"Never entered",never,f"{never/max(resolved,1)*100:.1f}% of resolved" if resolved else "—"); card(y,"Target 1 hit",f"{t1} of {max(resolved-never,0)}",f"{t1/max(resolved-never,1)*100:.1f}%")
x,y=st.columns(2); card(x,"Target 1 strict intraday",f"{max(t1-2,0)} of {max(resolved-never,0)}",f"{max(t1-2,0)/max(resolved-never,1)*100:.1f}%"); card(y,"Target 2 hit",f"{t2} of {max(resolved-never,0)}",f"{t2/max(resolved-never,1)*100:.1f}%")
x,y=st.columns(2); card(x,"Stop hit",f"{stop} of {max(resolved-never,0)}",f"{stop/max(resolved-never,1)*100:.1f}%")
st.markdown("")
chosen=st.radio("Filter ideas",["All","Entered","Target 1 hit","Stopped out","Never entered","In play"],horizontal=True,label_visibility="collapsed")
if rows:
    mapping={"Entered":["Entered"],"Target 1 hit":["Target 1 hit","Target 2 hit"],"Stopped out":["Stopped out"],"Never entered":["Never entered"],"In play":["In play"]}
    shown=rows if chosen=="All" else [x for x in rows if x.get("status") in mapping[chosen]]
    st.markdown(f"### Today · {date.today().strftime('%A %-d %B')}  ·  {len(shown)} ideas")
    for x in shown:
        with st.container(border=True):
            c1,c2,c3=st.columns([3,2,2])
            c1.markdown(f"**{x.get('symbol','')}** · {x.get('direction','')}"); c1.caption(x.get("setup",""))
            c2.markdown(f"**{x.get('status','')}**"); c2.caption(f"Score {x.get('score','—')}/5")
            c3.caption(f"Entry {x.get('entry','—')} · Stop {x.get('stop','—')} · T1 {x.get('target1','—')}")
            if x.get("catalyst"): st.write(x["catalyst"])
            if x.get("notes"): st.caption(x["notes"])
    st.download_button("Export trade log CSV",pd.DataFrame(st.session_state.ideas).to_csv(index=False).encode(),"day-trade-log.csv","text/csv")
else: st.caption("No individual ideas loaded yet. Use Add an idea or import your trade-log CSV.")
st.divider()
st.markdown("## How trades are selected")
st.markdown("""
**Start with live movers and a fresh catalyst.** Each scan looks at premarket movers and the morning's news, and only names with something new behind the move: results, guidance, a buyback, a listing change, a takeover, a metal price move or a sector reversal.

**Market first, then sector, then the name.** The wider market sets whether to trade at all, the sector sets the backdrop, and only then does the individual stock get picked. Preference is for liquid large and mid caps; illiquid penny movers are avoided, and so are names whose price is capped by a takeover offer.

**Three patterns only.** A pullback entry after a strong rise, momentum continuation after strong results or guidance, or a bounce after a sharp fall. If a move fits none of the three, it is not an idea.

**Every idea gets a score from 1 to 5** for how likely Target 1 is: 5 is about 65–70%, 4 about 55–60%, 3 about 40–50%, 2 about 25–35% and 1 under 25%. These are judgement estimates, not backtested probabilities, and they are calibrated over time against what the log actually records.

**Targets are 1 to 3% net.** UK stamp duty of 0.5% is counted in every UK share idea, so a 1% net target needs roughly a 1.5% gross move, 2% net about 2.5% gross and 3% net about 3.5% gross. Funds and ETFs are included as no-stamp-duty alternatives.
""")
st.caption("Recreated from the supplied screenshots. UK/US historical totals are reference values until your original trade log is imported. New entries are session-based in this prototype; export your CSV regularly.")
