import json, os, re, time
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import feedparser
import numpy as np
import pandas as pd
import requests
import yfinance as yf

IST = ZoneInfo("Asia/Kolkata")
ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"
DATA_DIR.mkdir(exist_ok=True)
LATEST_FILE = DATA_DIR / "latest.json"
HISTORY_FILE = DATA_DIR / "history.json"
CONSTITUENTS_URL = "https://www.niftyindices.com/IndexConstituent/ind_nifty500list.csv"
RSS_FEEDS = [
    "https://archives.nseindia.com/content/RSS/Online_announcements.xml",
    "https://nsearchives.nseindia.com/content/RSS/Corporate_action.xml",
    "https://nsearchives.nseindia.com/content/RSS/Board_Meetings.xml",
    "https://nsearchives.nseindia.com/content/RSS/Financial_Results.xml",
]
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; IndiaPaperScanner/1.0; research dashboard)"}

def now_ist():
    return datetime.now(IST)

def read_json(path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default

def write_json(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2, default=str), encoding="utf-8")

def load_universe():
    r = requests.get(CONSTITUENTS_URL, headers=HEADERS, timeout=25)
    r.raise_for_status()
    from io import StringIO
    df = pd.read_csv(StringIO(r.text))
    df.columns = [str(c).strip() for c in df.columns]
    symbol_col = next((c for c in df.columns if c.lower() in ("symbol", "index symbol")), None)
    name_col = next((c for c in df.columns if c.lower() in ("company name", "companyname", "name")), None)
    industry_col = next((c for c in df.columns if c.lower() in ("industry", "sector")), None)
    if not symbol_col:
        raise ValueError("Nifty 500 constituents CSV did not contain a Symbol column.")
    df["symbol"] = df[symbol_col].astype(str).str.strip()
    df["company"] = df[name_col].astype(str).str.strip() if name_col else df["symbol"]
    df["industry"] = df[industry_col].astype(str).str.strip() if industry_col else "Unclassified"
    df = df[df.symbol.str.fullmatch(r"[A-Z0-9&\-]+", na=False)]
    return df[["symbol", "company", "industry"]].drop_duplicates().to_dict("records")

def load_catalysts():
    items = []
    errors = []
    for url in RSS_FEEDS:
        try:
            parsed = feedparser.parse(url)
            if getattr(parsed, "bozo", False) and not parsed.entries:
                errors.append(url + ": feed parse failed")
            for e in parsed.entries[:250]:
                title = re.sub(r"\s+", " ", str(e.get("title", ""))).strip()
                summary = re.sub(r"<[^>]+>", " ", str(e.get("summary", "")))
                summary = re.sub(r"\s+", " ", summary).strip()
                items.append({
                    "title": title,
                    "summary": summary[:700],
                    "link": e.get("link", ""),
                    "published": e.get("published", e.get("updated", "")),
                    "published_epoch": time.mktime(e.published_parsed) if e.get("published_parsed") else 0,
                })
        except Exception as exc:
            errors.append(url + ": " + str(exc)[:160])
    # De-duplicate by headline and keep the latest feed order.
    seen, unique = set(), []
    for item in items:
        key = item["title"].lower()
        if key and key not in seen:
            seen.add(key)
            unique.append(item)
    return unique, errors

def download_batch(tickers, period, interval):
    frames = {}
    for start in range(0, len(tickers), 35):
        batch = tickers[start:start+35]
        try:
            raw = yf.download(
                tickers=batch, period=period, interval=interval,
                group_by="ticker", auto_adjust=True, progress=False,
                threads=False, timeout=25, prepost=False
            )
            if raw is None or raw.empty:
                continue
            if isinstance(raw.columns, pd.MultiIndex):
                top = set(raw.columns.get_level_values(0))
                for ticker in batch:
                    if ticker in top:
                        part = raw[ticker].copy()
                        part = part.dropna(how="all")
                        if not part.empty:
                            frames[ticker] = part
            elif len(batch) == 1:
                frames[batch[0]] = raw.dropna(how="all")
        except Exception as exc:
            print("Yahoo batch failed", batch[0], str(exc)[:160])
        time.sleep(0.35)
    return frames

def rsi(series, period=14):
    delta = series.diff()
    up = delta.clip(lower=0).ewm(alpha=1/period, adjust=False).mean()
    down = (-delta.clip(upper=0)).ewm(alpha=1/period, adjust=False).mean()
    rs = up / down.replace(0, np.nan)
    return 100 - 100 / (1 + rs)

def latest_catalyst(symbol, company, catalysts):
    terms = [symbol.lower()]
    clean = re.sub(r"\b(limited|ltd|india|company|corporation|industries)\b", " ", company.lower())
    clean = re.sub(r"[^a-z0-9 ]", " ", clean)
    words = [w for w in clean.split() if len(w) >= 5]
    terms.extend(words[:3])
    cutoff = time.time() - 72 * 60 * 60
    for item in catalysts:
        if item.get("published_epoch") and item["published_epoch"] < cutoff:
            continue
        hay = (item["title"] + " " + item["summary"]).lower()
        if any(re.search(r"\b" + re.escape(t) + r"\b", hay) for t in terms):
            return item
    return None

def market_snapshot():
    tickers = ["^NSEI", "^NSEBANK"]
    frames = download_batch(tickers, "3mo", "1d")
    out = {}
    for ticker, label in [("^NSEI", "NIFTY 50"), ("^NSEBANK", "BANK NIFTY")]:
        d = frames.get(ticker)
        if d is None or len(d) < 25:
            out[label] = {"available": False}
            continue
        close = d["Close"].dropna()
        e20 = close.ewm(span=20, adjust=False).mean()
        out[label] = {
            "available": True,
            "last": round(float(close.iloc[-1]), 2),
            "change_pct": round(float((close.iloc[-1] / close.iloc[-2] - 1) * 100), 2),
            "above_20ema": bool(close.iloc[-1] > e20.iloc[-1]),
            "trend": "Bullish" if close.iloc[-1] > e20.iloc[-1] else "Bearish",
            "bar_date": str(close.index[-1]),
        }
    return out

def calc_indicators(daily, intra):
    daily = daily.dropna(subset=["Close"]).copy()
    intra = intra.dropna(subset=["Close"]).copy()
    if len(daily) < 55 or len(intra) < 30:
        return None
    for frame in (daily, intra):
        for col in ("Open", "High", "Low", "Close", "Volume"):
            if col not in frame:
                return None
    dc = daily["Close"]
    daily["ema20"] = dc.ewm(span=20, adjust=False).mean()
    daily["ema50"] = dc.ewm(span=50, adjust=False).mean()
    daily["rsi"] = rsi(dc)
    daily["vol20"] = daily["Volume"].rolling(20).mean()
    prev_close = dc.shift()
    tr = pd.concat([
        daily["High"] - daily["Low"],
        (daily["High"] - prev_close).abs(),
        (daily["Low"] - prev_close).abs()
    ], axis=1).max(axis=1)
    daily["atr"] = tr.rolling(14).mean()
    ic = intra["Close"]
    intra["ema9"] = ic.ewm(span=9, adjust=False).mean()
    intra["ema21"] = ic.ewm(span=21, adjust=False).mean()
    intra["rsi"] = rsi(ic)
    intra["vol20"] = intra["Volume"].rolling(20).mean()
    return daily, intra

def make_signal(record, daily, intra, catalyst, market, sector_returns):
    d, i = calc_indicators(daily, intra)
    if d is None:
        return None
    last = i.iloc[-1]
    prev = i.iloc[-2]
    day = d.iloc[-1]
    price = float(last.Close)
    if not np.isfinite(price) or price <= 0:
        return None
    # Market gate: prefer alignment, but allow a counter-trend setup only at lower score.
    nifty = market.get("NIFTY 50", {})
    market_bull = nifty.get("above_20ema", False)
    daily_up = day.Close > day.ema20 and day.ema20 > day.ema50
    daily_down = day.Close < day.ema20 and day.ema20 < day.ema50
    rsi_now = float(last.rsi) if np.isfinite(last.rsi) else 50
    rsi_prev = float(prev.rsi) if np.isfinite(prev.rsi) else 50
    ema_up = last.ema9 > last.ema21
    ema_down = last.ema9 < last.ema21
    volume_ratio = float(last.Volume / last.vol20) if last.vol20 and np.isfinite(last.vol20) and last.vol20 > 0 else 0
    industry = record.get("industry", "Unclassified")
    sector_return = sector_returns.get(industry)
    sector_strong = sector_return is not None and sector_return > 0
    catalyst_text = (catalyst["title"] + " " + catalyst["summary"]) if catalyst else ""
    catalyst_words = ["result", "profit", "revenue", "guidance", "order", "contract", "buyback", "acquisition", "approval", "capacity", "dividend", "upgrade"]
    fresh_catalyst = bool(catalyst and any(w in catalyst_text.lower() for w in catalyst_words))
    # The three requested patterns only.
    setup, direction, reason = None, "LONG", ""
    if daily_up and float(last.Low) <= float(last.ema9) * 1.008 and price > float(last.ema9) and ema_up and rsi_now >= 48:
        setup = "Pullback after a strong rise"
        reason = "Daily trend is positive; intraday price has reclaimed/held the fast EMA after a pullback."
    elif daily_up and ema_up and price > float(i.Close.iloc[-6:-1].max()) and volume_ratio >= 1.25 and fresh_catalyst:
        setup = "Momentum continuation after fresh catalyst"
        reason = "Positive daily trend, intraday range breakout, elevated volume and a matching corporate catalyst."
    elif float(day.rsi) < 42 and price > float(last.ema9) and ema_up and rsi_now > rsi_prev and rsi_now >= 42:
        setup = "Bounce after a sharp fall"
        reason = "Daily RSI is depressed; intraday momentum has turned up and price is back above its fast EMA."
    if not setup:
        return None
    atr = float(day.atr) if np.isfinite(day.atr) and day.atr > 0 else price * 0.012
    stop_distance = max(atr * 0.9, price * 0.006)
    stop = price - stop_distance
    target1 = price + stop_distance * 1.5
    target2 = price + stop_distance * 2.5
    score = 2
    if daily_up: score += 1
    if market_bull: score += 1
    if volume_ratio >= 1.5: score += 1
    if fresh_catalyst: score += 1
    if sector_strong: score += 1
    score = min(5, score)
    if not market_bull:
        score = max(1, score - 1)
    catalyst_out = None
    if catalyst:
        catalyst_out = {k: catalyst.get(k, "") for k in ("title", "summary", "link", "published")}
    return {
        "symbol": record["symbol"],
        "company": record["company"],
        "industry": industry,
        "sector_return_5d_pct": round(sector_return, 2) if sector_return is not None else None,
        "instrument": "Equity",
        "direction": direction,
        "setup": setup,
        "reason": reason,
        "catalyst": catalyst_out,
        "score": score,
        "score_label": "Heuristic setup-strength score; not a probability",
        "entry": round(price, 2),
        "stop": round(stop, 2),
        "target1": round(target1, 2),
        "target2": round(target2, 2),
        "risk_pct": round(stop_distance / price * 100, 2),
        "volume_ratio": round(volume_ratio, 2),
        "rsi_15m": round(rsi_now, 1),
        "bar_time": str(i.index[-1]),
        "status": "Watching entry",
        "created_at": now_ist().isoformat(),
        "source": "Yahoo Finance chart data + NSE RSS",
    }

def update_trade_outcomes(history, intra_frames):
    today = now_ist().date().isoformat()
    for idea in history:
        if idea.get("status") == "Watching entry" and str(idea.get("created_at", ""))[:10] < today:
            idea["status"] = "Never entered"
            idea["resolved_at"] = now_ist().isoformat()
            continue
        if idea.get("status") not in ("Watching entry", "Entered"):
            continue
        symbol = idea["symbol"] + ".NS"
        bars = intra_frames.get(symbol)
        if bars is None or bars.empty:
            continue
        bars = bars.dropna(subset=["High", "Low", "Close"])
        after = bars[bars.index.astype(str) > str(idea.get("bar_time", ""))]
        if after.empty:
            continue
        entry, stop, target = float(idea["entry"]), float(idea["stop"]), float(idea["target1"])
        for ts, bar in after.iterrows():
            if idea["status"] == "Watching entry":
                if float(bar.Low) <= entry <= float(bar.High):
                    idea["status"] = "Entered"
                    idea["entered_at"] = str(ts)
                else:
                    continue
            # Conservative same-bar rule: if stop and target both trade, record stop first.
            hit_stop = float(bar.Low) <= stop
            hit_target = float(bar.High) >= target
            if hit_stop:
                idea["status"] = "Stopped out"
                idea["resolved_at"] = str(ts)
                break
            if hit_target:
                idea["status"] = "Target 1 hit"
                idea["resolved_at"] = str(ts)
                break

def main():
    stamp = now_ist()
    warnings = []
    try:
        universe = load_universe()
    except Exception as exc:
        latest = read_json(LATEST_FILE, {})
        latest.update({
            "scan_time": stamp.isoformat(),
            "status": "DATA ERROR",
            "warnings": [f"Could not refresh Nifty 500 universe: {str(exc)[:250]}"],
            "signals": latest.get("signals", []),
        })
        write_json(LATEST_FILE, latest)
        raise
    tickers = [x["symbol"] + ".NS" for x in universe]
    daily_frames = download_batch(tickers, "6mo", "1d")
    intra_frames = download_batch(tickers, "5d", "15m")
    catalysts, feed_errors = load_catalysts()
    if feed_errors:
        warnings.extend(feed_errors)
    market = market_snapshot()
    # Sector/industry relative strength from the same free daily price history.
    industry_moves = {}
    for rec in universe:
        frame = daily_frames.get(rec["symbol"] + ".NS")
        if frame is None or len(frame) < 6:
            continue
        close = frame["Close"].dropna()
        if len(close) >= 6 and close.iloc[-6] > 0:
            industry_moves.setdefault(rec.get("industry", "Unclassified"), []).append(float((close.iloc[-1] / close.iloc[-6] - 1) * 100))
    sector_returns = {k: float(np.mean(v)) for k, v in industry_moves.items() if v}
    sector_ranked = sorted([{"industry": k, "return_5d_pct": round(v, 2)} for k, v in sector_returns.items()], key=lambda x: x["return_5d_pct"], reverse=True)
    market["sector_strength_5d"] = sector_ranked[:12]
    history = read_json(HISTORY_FILE, [])
    if not isinstance(history, list):
        history = []
    update_trade_outcomes(history, intra_frames)
    company_by_symbol = {x["symbol"] + ".NS": x for x in universe}
    latest_bar_times = [frame.index.max() for frame in intra_frames.values() if frame is not None and not frame.empty]
    stale_intraday = True
    if latest_bar_times:
        newest = pd.Timestamp(max(latest_bar_times))
        newest = newest.tz_localize(IST) if newest.tzinfo is None else newest.tz_convert(IST)
        age_minutes = (stamp - newest.to_pydatetime()).total_seconds() / 60
        stale_intraday = age_minutes > 90
        if stale_intraday:
            warnings.append(f"Latest 15-minute Yahoo bar is {age_minutes:.0f} minutes old; signals suppressed as stale.")
    else:
        warnings.append("No intraday bars returned; signals suppressed.")
    signals = []
    for ticker in tickers:
        if stale_intraday:
            break
        daily, intra = daily_frames.get(ticker), intra_frames.get(ticker)
        if daily is None or intra is None:
            continue
        record = company_by_symbol[ticker]
        catalyst = latest_catalyst(record["symbol"], record["company"], catalysts)
        signal = make_signal(record, daily, intra, catalyst, market, sector_returns)
        if signal:
            signals.append(signal)
    # Keep the strongest candidates and prevent repeated entries for the same symbol/setup/day.
    signals.sort(key=lambda x: (x["score"], x["volume_ratio"], bool(x["catalyst"])), reverse=True)
    today = stamp.date().isoformat()
    existing = {(x.get("symbol"), x.get("setup"), x.get("created_at", "")[:10]) for x in history}
    new_signals = []
    for signal in signals:
        key = (signal["symbol"], signal["setup"], today)
        if key not in existing:
            history.append(signal)
            new_signals.append(signal)
            existing.add(key)
    history = history[-1500:]
    valid_intraday = len(intra_frames)
    coverage = round(valid_intraday / max(len(tickers), 1) * 100, 1)
    latest = {
        "scan_time": stamp.isoformat(),
        "status": "OK" if coverage >= 70 else "PARTIAL DATA",
        "market": market,
        "universe_count": len(universe),
        "daily_data_symbols": len(daily_frames),
        "intraday_data_symbols": valid_intraday,
        "intraday_coverage_pct": coverage,
        "catalyst_items": len(catalysts),
        "new_signal_count": len(new_signals),
        "signals": new_signals,
        "open_ideas": [x for x in history if x.get("status") in ("Watching entry", "Entered")],
        "resolved_today": [x for x in history if x.get("resolved_at", "").startswith(today)],
        "warnings": warnings,
        "data_note": "Yahoo Finance data is an unofficial free source; coverage, freshness and availability are not guaranteed. NSE RSS is used for corporate catalysts. Scores are heuristic, not calibrated probabilities.",
    }
    write_json(HISTORY_FILE, history)
    write_json(LATEST_FILE, latest)
    print(json.dumps({k: latest[k] for k in ("scan_time","status","universe_count","daily_data_symbols","intraday_data_symbols","intraday_coverage_pct","new_signal_count","warnings")}, indent=2))

if __name__ == "__main__":
    main()
