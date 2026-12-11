import streamlit as st
import pandas as pd
import numpy as np
from datetime import datetime, timezone
from pathlib import Path

st.set_page_config(page_title="Nifty 500 Paper Desk", page_icon="📈", layout="wide")
st.markdown("""
<style>
.block-container{padding-top:1.5rem;max-width:1500px}
[data-testid="stMetric"]{background:#111827;padding:16px;border:1px solid #263244;border-radius:12px}
div[data-testid="stDataFrame"]{border:1px solid #263244;border-radius:10px}
.small-muted{color:#9ca3af;font-size:12px}
</style>
""",unsafe_allow_html=True)
st.title("📈 Nifty 500 Paper Desk")
st.caption("Research sandbox · paper trades only · no broker connection · no real orders")

with st.sidebar:
    st.header("Workspace")
    st.info("This starter build analyses OHLC data you upload. It does not claim to have a live NSE feed.")
    uploaded=st.file_uploader("Upload OHLC CSV",type=["csv"])
    st.markdown("**Required columns**")
    st.code("symbol, date, open, high, low, close, volume")
    st.markdown("**Signal settings**")
    fast=st.number_input("Fast EMA",5,50,9)
    slow=st.number_input("Slow EMA",10,200,21)
    rsi_low=st.slider("RSI lower threshold",10,50,35)
    rsi_high=st.slider("RSI upper threshold",50,90,65)
    risk_pct=st.slider("Stop distance (%)",0.5,8.0,2.0,0.5)
    reward=st.slider("Target / risk",1.0,5.0,2.0,0.5)
    st.caption("Scans: intended 09:20, 11:30 and 14:15 IST. This free hosted version does not run reliably in the background.")

def sample_data():
    rng=np.random.default_rng(7)
    rows=[]
    syms=["RELIANCE","HDFCBANK","ICICIBANK","INFY","TCS","BHARTIARTL","ITC","LT","SBIN","AXISBANK"]
    dates=pd.bdate_range(end=pd.Timestamp.today().normalize(),periods=120)
    for j,s in enumerate(syms):
        p=800+j*190
        vals=p*np.exp(np.cumsum(rng.normal(.0004,.012,len(dates))))
        for d,c in zip(dates,vals):
            o=c*(1+rng.normal(0,.004)); h=max(o,c)*(1+abs(rng.normal(0,.006))); l=min(o,c)*(1-abs(rng.normal(0,.006)))
            rows.append((s,d,o,h,l,c,int(rng.integers(100000,3000000))))
    return pd.DataFrame(rows,columns=["symbol","date","open","high","low","close","volume"])

def indicators(g):
    g=g.sort_values("date").copy()
    g["ema_fast"]=g.close.ewm(span=int(fast),adjust=False).mean()
    g["ema_slow"]=g.close.ewm(span=int(slow),adjust=False).mean()
    delta=g.close.diff()
    gain=delta.clip(lower=0).ewm(alpha=1/14,adjust=False).mean()
    loss=(-delta.clip(upper=0)).ewm(alpha=1/14,adjust=False).mean()
    rs=gain/loss.replace(0,np.nan)
    g["rsi"]=100-(100/(1+rs))
    tr=pd.concat([g.high-g.low,(g.high-g.close.shift()).abs(),(g.low-g.close.shift()).abs()],axis=1).max(axis=1)
    g["atr"]=tr.rolling(14).mean()
    g["signal"]="HOLD"
    g.loc[(g.ema_fast>g.ema_slow)&(g.rsi<rsi_high),"signal"]="BUY"
    g.loc[(g.ema_fast<g.ema_slow)&(g.rsi>rsi_low),"signal"]="SELL"
    return g

if uploaded:
    raw=pd.read_csv(uploaded)
    raw.columns=[c.strip().lower() for c in raw.columns]
    required={"symbol","date","open","high","low","close"}
    missing=required-set(raw.columns)
    if missing:
        st.error("Missing columns: "+", ".join(sorted(missing)))
        st.stop()
    if "volume" not in raw: raw["volume"]=0
    raw["date"]=pd.to_datetime(raw.date,errors="coerce")
    for c in ["open","high","low","close","volume"]: raw[c]=pd.to_numeric(raw[c],errors="coerce")
    raw=raw.dropna(subset=["symbol","date","open","high","low","close"])
    data=pd.concat([indicators(g) for _,g in raw.groupby("symbol")],ignore_index=True)
    data=data.sort_values(["symbol","date"])
    latest=data.groupby("symbol",as_index=False).tail(1).copy()
    source="Uploaded market data"
else:
    raw=sample_data()
    data=pd.concat([indicators(g) for _,g in raw.groupby("symbol")],ignore_index=True)
    latest=data.groupby("symbol",as_index=False).tail(1).copy()
    source="Illustrative sample data — not live market data"

buys=latest[latest.signal=="BUY"]
sells=latest[latest.signal=="SELL"]
total=len(latest)
c1,c2,c3,c4=st.columns(4)
c1.metric("Symbols scanned",f"{total:,}")
c2.metric("BUY signals",len(buys))
c3.metric("SELL signals",len(sells))
c4.metric("HOLD",len(latest)-len(buys)-len(sells))
st.caption(f"Data: {source} · Latest available bar: {latest.date.max().date() if total else '—'}")
tab1,tab2,tab3,tab4=st.tabs(["Signal scanner","Paper trade planner","Performance journal","How it works"])
with tab1:
    filt=st.multiselect("Filter symbols",sorted(latest.symbol.unique()),default=[])
    view=latest[latest.symbol.isin(filt)] if filt else latest
    st.dataframe(view[["symbol","date","close","signal","ema_fast","ema_slow","rsi","atr","volume"]].sort_values(["signal","symbol"]),use_container_width=True,hide_index=True)
    st.download_button("Download signals CSV",view.to_csv(index=False).encode(), "signals.csv","text/csv")
with tab2:
    st.subheader("Plan a hypothetical trade")
    choices=sorted(latest.symbol.unique())
    symbol=st.selectbox("Symbol",choices)
    row=latest[latest.symbol==symbol].iloc[-1]
    side=st.radio("Direction",["LONG","SHORT"],horizontal=True)
    entry=st.number_input("Entry price",min_value=0.01,value=float(row.close),format="%.2f")
    stop_pct=risk_pct/100
    stop=entry*(1-stop_pct if side=="LONG" else 1+stop_pct)
    target=entry*(1+stop_pct*reward if side=="LONG" else 1-stop_pct*reward)
    units=st.number_input("Quantity",min_value=1,value=1,step=1)
    a,b,c=st.columns(3)
    a.metric("Stop loss",f"₹{stop:,.2f}")
    b.metric("Target",f"₹{target:,.2f}")
    c.metric("Max planned loss",f"₹{abs(entry-stop)*units:,.2f}")
    if st.button("Add to paper journal",type="primary"):
        trade={"time":datetime.now().strftime("%Y-%m-%d %H:%M"),"symbol":symbol,"side":side,"entry":entry,"stop":stop,"target":target,"qty":units,"status":"OPEN"}
        if "trades" not in st.session_state: st.session_state.trades=[]
        st.session_state.trades.append(trade)
        st.success("Added to this session's paper journal. No order was sent.")
    st.caption("Paper journal currently lives in this browser session; it is not durable storage.")
with tab3:
    trades=st.session_state.get("trades",[])
    if trades:
        td=pd.DataFrame(trades)
        st.dataframe(td,use_container_width=True,hide_index=True)
        st.download_button("Export journal CSV",td.to_csv(index=False).encode(),"paper-journal.csv","text/csv")
        if st.button("Clear session journal"): st.session_state.trades=[]
    else: st.info("No paper trades yet. Add a hypothetical trade in the planner.")
    st.metric("Trades logged this session",len(trades))
with tab4:
    st.markdown("""
**Signal logic (baseline, not a prediction):**
- BUY when fast EMA is above slow EMA and RSI is below the configured upper threshold.
- SELL when fast EMA is below slow EMA and RSI is above the configured lower threshold.
- Otherwise HOLD.

**Important limitations**
- Sample data is synthetic and exists only to demonstrate the interface.
- Upload genuine OHLC data to analyse real symbols. The scanner uses the latest row per symbol in your file.
- No automatic exchange feed, options chain, futures contract mapping, or scheduled background scans are connected yet.
- A Streamlit free deployment can sleep; it is not a dependable always-on scheduler.
- This is educational paper-trading software, not investment advice. Validate signals and data independently.
""")
st.divider()
st.caption("Nifty 500 Paper Desk · v0.1 · Paper trading only")
