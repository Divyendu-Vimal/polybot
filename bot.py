#!/usr/bin/env python3
"""
Polymarket BTC 5m Auto-Trader Bot
==================================
- Replicates the Pine Script indicator logic in Python
- Auto-discovers BTC 5m Up/Down markets via Gamma API (deterministic slug)
- Executes market buy orders via py-clob-client
- Exposes a Flask API for the admin UI to control settings
"""

import os
import sys
import json
import time
import math
import logging
import threading
from datetime import datetime, timezone
from pathlib import Path

import requests
import numpy as np
from flask import Flask, jsonify, request as flask_request, send_from_directory
from flask_cors import CORS

# ─── CONFIGURATION ─────────────────────────────────────────────
CONFIG_FILE = Path(__file__).parent / "config.json"
TRADE_LOG_FILE = Path(__file__).parent / "trades.json"

DEFAULT_CONFIG = {
    # Polymarket Credentials
    "poly_private_key": "",
    "poly_funder_address": "",
    "poly_signature_type": 1,
    "poly_api_key": "",
    "poly_api_secret": "",
    "poly_api_passphrase": "",

    # Bot Control
    "bot_enabled": False,
    "dry_run": True,
    "trade_direction": "Both",       # Both, Long Only, Short Only
    "bet_size_usd": 5.0,
    "entry_cost": 0.55,
    "starting_capital": 100.0,
    "market_interval": 5,            # 5 or 15 minutes

    # Filters
    "use_htf_filter": True,
    "use_vwap_filter": True,
    "use_volume_filter": True,
    "use_bb_filter": False,
    "use_mfi_filter": True,
    "use_exhaustion_filter": True,
    "use_rsi_extreme_filter": False,
    "use_conf_min_filter": False,

    # HTF Settings
    "htf_timeframe": 60,             # minutes
    "htf_ema_length": 50,

    # Signal Settings
    "rsi_length": 14,
    "rsi_overbought": 70.0,
    "rsi_oversold": 30.0,
    "mfi_length": 7,
    "bb_length": 20,
    "bb_multiplier": 2.0,
    "vol_mult_req": 1.0,
    "consec_req": 3,
    "conf_min_req": 60.0,

    # EMA Settings
    "ema_fast_length": 9,
    "ema_slow_length": 21,
}

# ─── LOGGING ────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[logging.FileHandler("bot.log"), logging.StreamHandler(sys.stdout)]
)
log = logging.getLogger("polybot")

# ─── STATE ──────────────────────────────────────────────────────
config = {}
trade_history = []
bot_thread = None
bot_running = False
last_signal = None
last_market_info = None
current_stats = {
    "total_signals": 0, "total_wins": 0, "total_losses": 0,
    "long_wins": 0, "long_losses": 0, "short_wins": 0, "short_losses": 0,
    "gross_profit": 0.0, "current_capital": 0.0
}


def load_config():
    global config
    if CONFIG_FILE.exists():
        with open(CONFIG_FILE) as f:
            saved = json.load(f)
        config = {**DEFAULT_CONFIG, **saved}
    else:
        config = dict(DEFAULT_CONFIG)
    current_stats["current_capital"] = config["starting_capital"]
    save_config()


def save_config():
    with open(CONFIG_FILE, "w") as f:
        json.dump(config, f, indent=2)


def load_trades():
    global trade_history
    if TRADE_LOG_FILE.exists():
        with open(TRADE_LOG_FILE) as f:
            trade_history = json.load(f)
    else:
        trade_history = []


def save_trades():
    with open(TRADE_LOG_FILE, "w") as f:
        json.dump(trade_history[-500:], f, indent=2)  # keep last 500


# ─── BINANCE PRICE DATA ────────────────────────────────────────
BINANCE_API = "https://api.binance.com/api/v3"


def fetch_klines(symbol="BTCUSDT", interval="5m", limit=200):
    """Fetch OHLCV candles from Binance."""
    try:
        resp = requests.get(f"{BINANCE_API}/klines", params={
            "symbol": symbol, "interval": interval, "limit": limit
        }, timeout=10)
        resp.raise_for_status()
        data = resp.json()
        candles = []
        for k in data:
            candles.append({
                "time": k[0],
                "open": float(k[1]),
                "high": float(k[2]),
                "low": float(k[3]),
                "close": float(k[4]),
                "volume": float(k[5]),
            })
        return candles
    except Exception as e:
        log.error(f"Binance klines error: {e}")
        return []


def fetch_htf_klines(symbol="BTCUSDT", interval="1h", limit=100):
    return fetch_klines(symbol, interval, limit)


# ─── TECHNICAL INDICATORS ──────────────────────────────────────
def ema(values, period):
    """Exponential moving average."""
    if len(values) < period:
        return [np.nan] * len(values)
    result = [np.nan] * (period - 1)
    k = 2.0 / (period + 1)
    sma = np.mean(values[:period])
    result.append(sma)
    for i in range(period, len(values)):
        sma = values[i] * k + result[-1] * (1 - k)
        result.append(sma)
    return result


def sma(values, period):
    if len(values) < period:
        return [np.nan] * len(values)
    result = [np.nan] * (period - 1)
    for i in range(period - 1, len(values)):
        result.append(np.mean(values[i - period + 1:i + 1]))
    return result


def stdev(values, period):
    if len(values) < period:
        return [np.nan] * len(values)
    result = [np.nan] * (period - 1)
    for i in range(period - 1, len(values)):
        result.append(np.std(values[i - period + 1:i + 1], ddof=0))
    return result


def rsi(closes, period=14):
    if len(closes) < period + 1:
        return [np.nan] * len(closes)
    deltas = [closes[i] - closes[i - 1] for i in range(1, len(closes))]
    gains = [max(d, 0) for d in deltas]
    losses = [-min(d, 0) for d in deltas]

    result = [np.nan] * period
    avg_gain = np.mean(gains[:period])
    avg_loss = np.mean(losses[:period])

    if avg_loss == 0:
        result.append(100.0)
    else:
        rs = avg_gain / avg_loss
        result.append(100 - 100 / (1 + rs))

    for i in range(period, len(deltas)):
        avg_gain = (avg_gain * (period - 1) + gains[i]) / period
        avg_loss = (avg_loss * (period - 1) + losses[i]) / period
        if avg_loss == 0:
            result.append(100.0)
        else:
            rs = avg_gain / avg_loss
            result.append(100 - 100 / (1 + rs))

    return result


def macd(closes, fast=12, slow=26, signal=9):
    ema_fast = ema(closes, fast)
    ema_slow = ema(closes, slow)
    macd_line = [f - s if not (np.isnan(f) or np.isnan(s)) else np.nan
                 for f, s in zip(ema_fast, ema_slow)]
    valid = [v for v in macd_line if not np.isnan(v)]
    signal_line_vals = ema(valid, signal)
    # Pad signal line
    pad = len(macd_line) - len(signal_line_vals)
    signal_line = [np.nan] * pad + signal_line_vals
    hist = [m - s if not (np.isnan(m) or np.isnan(s)) else np.nan
            for m, s in zip(macd_line, signal_line)]
    return macd_line, signal_line, hist


def atr(highs, lows, closes, period=14):
    if len(closes) < 2:
        return [np.nan] * len(closes)
    tr = [highs[0] - lows[0]]
    for i in range(1, len(closes)):
        tr.append(max(highs[i] - lows[i],
                       abs(highs[i] - closes[i - 1]),
                       abs(lows[i] - closes[i - 1])))
    return ema(tr, period)


def mfi(highs, lows, closes, volumes, period=7):
    """Money Flow Index."""
    if len(closes) < period + 1:
        return [np.nan] * len(closes)
    typical = [(h + l + c) / 3 for h, l, c in zip(highs, lows, closes)]
    mf = [t * v for t, v in zip(typical, volumes)]

    result = [np.nan] * period
    for i in range(period, len(closes)):
        pos_mf = 0
        neg_mf = 0
        for j in range(i - period + 1, i + 1):
            if j > 0 and typical[j] > typical[j - 1]:
                pos_mf += mf[j]
            elif j > 0:
                neg_mf += mf[j]
        if neg_mf == 0:
            result.append(100.0)
        else:
            ratio = pos_mf / neg_mf
            result.append(100 - 100 / (1 + ratio))
    return result


def stochastic(highs, lows, closes, k_period=14, d_period=3):
    if len(closes) < k_period:
        return [np.nan] * len(closes), [np.nan] * len(closes)
    raw_k = [np.nan] * (k_period - 1)
    for i in range(k_period - 1, len(closes)):
        hh = max(highs[i - k_period + 1:i + 1])
        ll = min(lows[i - k_period + 1:i + 1])
        if hh == ll:
            raw_k.append(50.0)
        else:
            raw_k.append((closes[i] - ll) / (hh - ll) * 100)
    stoch_k = sma([v if not np.isnan(v) else 0 for v in raw_k], d_period)
    stoch_d = sma([v if not np.isnan(v) else 0 for v in stoch_k], d_period)
    return stoch_k, stoch_d


def vwap(highs, lows, closes, volumes):
    """Simple cumulative VWAP."""
    hlc3 = [(h + l + c) / 3 for h, l, c in zip(highs, lows, closes)]
    cum_vol = 0
    cum_vwap = 0
    result = []
    for i in range(len(closes)):
        cum_vol += volumes[i]
        cum_vwap += hlc3[i] * volumes[i]
        result.append(cum_vwap / cum_vol if cum_vol > 0 else closes[i])
    return result


# ─── SCORING ENGINE (mirrors Pine Script) ──────────────────────
def compute_signal(candles, htf_candles):
    """
    Run the full indicator logic on candle data.
    Returns dict with signal info or None.
    """
    cfg = config
    n = len(candles)
    if n < 50:
        return None

    closes = [c["close"] for c in candles]
    opens = [c["open"] for c in candles]
    highs = [c["high"] for c in candles]
    lows = [c["low"] for c in candles]
    volumes = [c["volume"] for c in candles]

    # Core indicators
    rsi_vals = rsi(closes, cfg["rsi_length"])
    macd_line, signal_line, hist_line = macd(closes, 12, 26, 9)
    ema_fast = ema(closes, cfg["ema_fast_length"])
    ema_slow = ema(closes, cfg["ema_slow_length"])
    atr_vals = atr(highs, lows, closes, 14)
    stoch_k, stoch_d = stochastic(highs, lows, closes, 14, 3)
    vol_sma = sma(volumes, 20)
    mfi_vals = mfi(highs, lows, closes, volumes, cfg["mfi_length"])
    vwap_vals = vwap(highs, lows, closes, volumes)

    # Bollinger Bands
    bb_basis = sma(closes, cfg["bb_length"])
    bb_std = stdev(closes, cfg["bb_length"])

    i = n - 1  # Current bar
    prev = n - 2  # Previous bar

    if any(np.isnan(v) for v in [rsi_vals[i], ema_fast[i], ema_slow[i]]):
        return None

    # EMA trend
    is_uptrend = ema_fast[i] > ema_slow[i]
    is_downtrend = ema_fast[i] < ema_slow[i]

    # BB %B
    bb_upper = bb_basis[i] + cfg["bb_multiplier"] * bb_std[i] if not np.isnan(bb_basis[i]) else closes[i]
    bb_lower = bb_basis[i] - cfg["bb_multiplier"] * bb_std[i] if not np.isnan(bb_basis[i]) else closes[i]
    bb_pctb = (closes[i] - bb_lower) / (bb_upper - bb_lower) if bb_upper != bb_lower else 0.5

    # Volume ratio
    vol_ratio = volumes[i] / vol_sma[i] if not np.isnan(vol_sma[i]) and vol_sma[i] > 0 else 0.0

    # Candle properties
    is_bull = closes[i] > opens[i]
    is_bear = closes[i] < opens[i]
    body_size = abs(closes[i] - opens[i])

    is_bull_prev = closes[prev] > opens[prev]
    is_bear_prev = closes[prev] < opens[prev]
    body_prev = abs(closes[prev] - opens[prev])

    # ── SCORING ──
    rsi_val = rsi_vals[i]
    rsi_ob = cfg["rsi_overbought"]
    rsi_os = cfg["rsi_oversold"]

    if rsi_val < rsi_os:
        rsi_score = 0.8
    elif rsi_val < 40:
        rsi_score = 0.3
    elif rsi_val > rsi_ob:
        rsi_score = -0.8
    elif rsi_val > 60:
        rsi_score = -0.3
    else:
        rsi_score = (50 - rsi_val) / 50 * -0.2

    # MACD score
    macd_cross_up = (not np.isnan(macd_line[i]) and not np.isnan(signal_line[i]) and
                     not np.isnan(macd_line[prev]) and not np.isnan(signal_line[prev]) and
                     macd_line[prev] <= signal_line[prev] and macd_line[i] > signal_line[i])
    macd_cross_down = (not np.isnan(macd_line[i]) and not np.isnan(signal_line[i]) and
                       not np.isnan(macd_line[prev]) and not np.isnan(signal_line[prev]) and
                       macd_line[prev] >= signal_line[prev] and macd_line[i] < signal_line[i])

    atr_val = atr_vals[i] if not np.isnan(atr_vals[i]) else 1.0

    if macd_cross_up:
        macd_score = 1.0
    elif macd_cross_down:
        macd_score = -1.0
    elif not np.isnan(macd_line[i]) and not np.isnan(signal_line[i]):
        if macd_line[i] > signal_line[i]:
            h = hist_line[i] if not np.isnan(hist_line[i]) else 0
            macd_score = min(h / max(atr_val, 0.01), 0.7)
        else:
            h = hist_line[i] if not np.isnan(hist_line[i]) else 0
            macd_score = max(h / max(atr_val, 0.01), -0.7)
    else:
        macd_score = 0.0

    # EMA score
    if is_uptrend:
        ema_score = 0.8
    elif is_downtrend:
        ema_score = -0.8
    else:
        ema_score = (0.2 if closes[i] > ema_fast[i] else -0.2) + (0.15 if closes[i] > ema_slow[i] else -0.15)

    # BB score
    if bb_pctb < 0.0:
        bb_score = 0.9
    elif bb_pctb < 0.2:
        bb_score = 0.5
    elif bb_pctb > 1.0:
        bb_score = -0.9
    elif bb_pctb > 0.8:
        bb_score = -0.5
    else:
        bb_score = (0.5 - bb_pctb) * -0.5

    # Volume score
    if is_bull and vol_ratio > 1.5:
        vol_score = 0.7
    elif is_bear and vol_ratio > 1.5:
        vol_score = -0.7
    elif is_bull and vol_ratio > 1.0:
        vol_score = 0.3
    elif is_bear and vol_ratio > 1.0:
        vol_score = -0.3
    else:
        vol_score = 0.0

    # Pattern score
    total_range = highs[i] - lows[i]
    lower_wick = min(closes[i], opens[i]) - lows[i]
    upper_wick = highs[i] - max(closes[i], opens[i])

    is_bull_engulf = (is_bull and is_bear_prev and closes[i] > opens[prev] and
                      opens[i] < closes[prev] and body_size > body_prev)
    is_bear_engulf = (is_bear and is_bull_prev and closes[i] < opens[prev] and
                      opens[i] > closes[prev] and body_size > body_prev)
    is_hammer = total_range > 0 and lower_wick > body_size * 2 and upper_wick < body_size * 0.5
    is_shooting_star = total_range > 0 and upper_wick > body_size * 2 and lower_wick < body_size * 0.5 and is_bear
    is_doji = total_range > 0 and body_size <= total_range * 0.1

    if is_bull_engulf:
        pattern_score = 1.0
    elif is_bear_engulf:
        pattern_score = -1.0
    elif is_hammer:
        pattern_score = 0.6
    elif is_shooting_star:
        pattern_score = -0.6
    elif is_doji:
        pattern_score = -0.3 if is_uptrend else 0.3 if is_downtrend else 0.0
    else:
        pattern_score = 0.0

    # Consecutive candles
    consec_bull = 0
    consec_bear = 0
    for j in range(i, max(i - 10, -1), -1):
        if closes[j] > opens[j]:
            if consec_bear > 0:
                break
            consec_bull += 1
        elif closes[j] < opens[j]:
            if consec_bull > 0:
                break
            consec_bear += 1
        else:
            break

    # Stochastic momentum
    sk = stoch_k[i] if not np.isnan(stoch_k[i]) else 50
    sd = stoch_d[i] if not np.isnan(stoch_d[i]) else 50
    stoch_bull = sk > sd and sk < 20
    stoch_bear = sk < sd and sk > 80

    mom_score = 0.6 if stoch_bull else -0.6 if stoch_bear else 0.0
    if consec_bull >= 4:
        mom_score -= 0.4
    if consec_bear >= 4:
        mom_score += 0.4

    # Historical structure
    h_bull = sum(1 for j in range(max(0, i - 20), i) if closes[j] > opens[j])
    h_bear = sum(1 for j in range(max(0, i - 20), i) if closes[j] < opens[j])
    h_total = h_bull + h_bear
    h_bull_pct = (h_bull / h_total * 100) if h_total > 0 else 50.0

    struct_score = 0.5 if is_uptrend else -0.5 if is_downtrend else 0.0
    struct_score += (h_bull_pct - 50) / 100

    # Weights
    w = [1.5, 1.5, 1.0, 1.0, 1.0, 2.0, 1.0, 1.0]
    scores = [rsi_score, macd_score, ema_score, bb_score, vol_score, pattern_score, mom_score, struct_score]
    w_total = sum(w)
    composite = sum(s * wt for s, wt in zip(scores, w)) / w_total

    bull_prob = round(50 + composite * 45, 1)
    bull_prob = max(5.0, min(95.0, bull_prob))
    bear_prob = round(100 - bull_prob, 1)
    confidence = abs(bull_prob - 50) * 2

    is_bull_signal = bull_prob >= 60
    is_bear_signal = bear_prob >= 60

    # Check for new signal (transition)
    # We track this externally, but for now return raw state
    # The REVERSED logic from Pine: rawLong = bearArrow, rawShort = bullArrow
    raw_long = is_bear_signal   # contrarian: bear signal → go long
    raw_short = is_bull_signal  # contrarian: bull signal → go short

    # ── FILTERS ──
    long_ok = True
    short_ok = True

    # HTF filter
    if cfg["use_htf_filter"] and htf_candles and len(htf_candles) > cfg["htf_ema_length"]:
        htf_closes = [c["close"] for c in htf_candles]
        htf_ema_vals = ema(htf_closes, cfg["htf_ema_length"])
        htf_rsi_vals = rsi(htf_closes, 14)
        htf_c = htf_closes[-1]
        htf_e = htf_ema_vals[-1] if not np.isnan(htf_ema_vals[-1]) else htf_c
        htf_r = htf_rsi_vals[-1] if not np.isnan(htf_rsi_vals[-1]) else 50
        htf_bullish = htf_c > htf_e and htf_r > 45
        htf_bearish = htf_c < htf_e and htf_r < 55
        if not htf_bullish:
            long_ok = False
        if not htf_bearish:
            short_ok = False

    # VWAP filter
    if cfg["use_vwap_filter"]:
        vwap_val = vwap_vals[-1]
        if not (closes[i] > vwap_val):
            long_ok = False
        if not (closes[i] < vwap_val):
            short_ok = False

    # Volume filter
    if cfg["use_volume_filter"]:
        if not (vol_ratio >= cfg["vol_mult_req"]):
            long_ok = False
            short_ok = False

    # BB filter
    if cfg["use_bb_filter"]:
        if not (bb_pctb < 0.25):
            long_ok = False
        if not (bb_pctb > 0.75):
            short_ok = False

    # MFI filter
    if cfg["use_mfi_filter"]:
        mfi_val = mfi_vals[-1] if not np.isnan(mfi_vals[-1]) else 50
        if not (mfi_val < 45):
            long_ok = False
        if not (mfi_val > 55):
            short_ok = False

    # Exhaustion filter
    if cfg["use_exhaustion_filter"]:
        if not (consec_bear >= cfg["consec_req"]):
            long_ok = False
        if not (consec_bull >= cfg["consec_req"]):
            short_ok = False

    # RSI extreme filter
    if cfg["use_rsi_extreme_filter"]:
        if not (rsi_val < rsi_os + 10):
            long_ok = False
        if not (rsi_val > rsi_ob - 10):
            short_ok = False

    # Confidence filter
    if cfg["use_conf_min_filter"]:
        conf_pass = confidence >= (cfg["conf_min_req"] - 50) * 2
        if not conf_pass:
            long_ok = False
            short_ok = False

    # Direction filter
    can_long = cfg["trade_direction"] in ["Both", "Long Only"]
    can_short = cfg["trade_direction"] in ["Both", "Short Only"]

    signal_long = raw_long and long_ok and can_long
    signal_short = raw_short and short_ok and can_short

    signal_type = None
    if signal_long:
        signal_type = "LONG"
    elif signal_short:
        signal_type = "SHORT"

    return {
        "signal": signal_type,
        "bull_prob": bull_prob,
        "bear_prob": bear_prob,
        "confidence": confidence,
        "rsi": round(rsi_val, 1),
        "macd_score": round(macd_score, 2),
        "ema_trend": "up" if is_uptrend else "down" if is_downtrend else "flat",
        "vol_ratio": round(vol_ratio, 2),
        "bb_pctb": round(bb_pctb, 2),
        "mfi": round(mfi_vals[-1], 1) if not np.isnan(mfi_vals[-1]) else 0,
        "consec_bull": consec_bull,
        "consec_bear": consec_bear,
        "composite": round(composite, 3),
        "vwap": round(vwap_vals[-1], 2),
        "price": closes[i],
        "filters": {
            "long_ok": long_ok, "short_ok": short_ok,
            "raw_long": raw_long, "raw_short": raw_short,
        },
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


# ─── POLYMARKET MARKET DISCOVERY ───────────────────────────────
GAMMA_API = "https://gamma-api.polymarket.com"
CLOB_API = "https://clob.polymarket.com"


def get_current_btc_market(interval_minutes=5):
    """
    Deterministically find the current BTC up/down market.
    Slug format: btc-updown-5m-{unix_timestamp}
    The timestamp is rounded down to the nearest interval.
    """
    now = int(time.time())
    interval_sec = interval_minutes * 60
    window_ts = now - (now % interval_sec)

    slug = f"btc-updown-{interval_minutes}m-{window_ts}"
    url = f"{GAMMA_API}/events?slug={slug}"

    try:
        resp = requests.get(url, timeout=10)
        if resp.status_code != 200:
            log.warning(f"Gamma API returned {resp.status_code} for slug {slug}")
            return None

        events = resp.json()
        if not events:
            log.info(f"No market found for slug: {slug}")
            return None

        event = events[0]
        markets = event.get("markets", [])
        if not markets:
            log.warning("Event has no markets")
            return None

        market = markets[0]
        # Parse token IDs
        clob_token_ids = market.get("clobTokenIds")
        if isinstance(clob_token_ids, str):
            clob_token_ids = json.loads(clob_token_ids)

        outcomes = market.get("outcomes")
        if isinstance(outcomes, str):
            outcomes = json.loads(outcomes)

        # outcomes[0] = "Up", outcomes[1] = "Down"
        # clobTokenIds[0] = Up token, clobTokenIds[1] = Down token
        up_token = clob_token_ids[0] if clob_token_ids else None
        down_token = clob_token_ids[1] if clob_token_ids and len(clob_token_ids) > 1 else None

        # Get prices from CLOB
        up_price = get_token_price(up_token) if up_token else None
        down_price = get_token_price(down_token) if down_token else None

        result = {
            "event_slug": slug,
            "market_id": market.get("id"),
            "condition_id": market.get("conditionId"),
            "question": market.get("question", ""),
            "outcomes": outcomes,
            "up_token": up_token,
            "down_token": down_token,
            "up_price": up_price,
            "down_price": down_price,
            "end_date": market.get("endDate"),
            "window_ts": window_ts,
            "close_ts": window_ts + interval_sec,
            "active": market.get("active", False),
        }
        return result

    except Exception as e:
        log.error(f"Market discovery error: {e}")
        return None


def get_token_price(token_id):
    """Get best buy price from CLOB order book."""
    if not token_id:
        return None
    try:
        resp = requests.get(f"{CLOB_API}/price", params={
            "token_id": token_id, "side": "BUY"
        }, timeout=5)
        if resp.status_code == 200:
            data = resp.json()
            return float(data.get("price", 0))
    except:
        pass
    return None


# ─── ORDER EXECUTION ───────────────────────────────────────────
def execute_trade(signal_type, market_info):
    """
    Execute a market buy on Polymarket.
    LONG signal → buy UP token
    SHORT signal → buy DOWN token
    """
    cfg = config
    if cfg["dry_run"]:
        log.info(f"[DRY RUN] Would execute {signal_type} trade")
        return {"status": "dry_run", "signal": signal_type}

    if not cfg["poly_private_key"]:
        log.error("No private key configured")
        return {"status": "error", "message": "No private key"}

    try:
        from py_clob_client.client import ClobClient
        from py_clob_client.clob_types import MarketOrderArgs, OrderType
        from py_clob_client.order_builder.constants import BUY

        client = ClobClient(
            CLOB_API,
            key=cfg["poly_private_key"],
            chain_id=137,
            signature_type=cfg["poly_signature_type"],
            funder=cfg["poly_funder_address"]
        )

        # Set API creds if provided
        if cfg["poly_api_key"] and cfg["poly_api_secret"] and cfg["poly_api_passphrase"]:
            from py_clob_client.clob_types import ApiCreds
            creds = ApiCreds(
                api_key=cfg["poly_api_key"],
                api_secret=cfg["poly_api_secret"],
                api_passphrase=cfg["poly_api_passphrase"]
            )
            client.set_api_creds(creds)
        else:
            client.set_api_creds(client.create_or_derive_api_creds())

        # Pick token based on signal
        if signal_type == "LONG":
            token_id = market_info["up_token"]
        else:
            token_id = market_info["down_token"]

        bet_size = cfg["bet_size_usd"]

        order = MarketOrderArgs(
            token_id=token_id,
            amount=bet_size,
            side=BUY,
            order_type=OrderType.FOK
        )
        signed = client.create_market_order(order)
        resp = client.post_order(signed, OrderType.FOK)

        log.info(f"Order response: {resp}")
        return {"status": "executed", "response": resp, "signal": signal_type}

    except ImportError:
        log.error("py-clob-client not installed. Run: pip install py-clob-client")
        return {"status": "error", "message": "py-clob-client not installed"}
    except Exception as e:
        log.error(f"Trade execution error: {e}")
        return {"status": "error", "message": str(e)}


# ─── EVALUATE OUTCOME ──────────────────────────────────────────
def evaluate_trade(trade_record, current_price):
    """Check if a trade won or lost based on price movement."""
    entry_price = trade_record.get("entry_price", 0)
    signal = trade_record.get("signal")

    if signal == "LONG":
        won = current_price > entry_price
    else:
        won = current_price < entry_price

    bet = config["bet_size_usd"]
    entry_cost = config["entry_cost"]
    num_contracts = bet / entry_cost
    profit_if_win = num_contracts * 1.0 - bet

    if won:
        pnl = profit_if_win
    else:
        pnl = -bet

    return won, pnl


# ─── MAIN BOT LOOP ─────────────────────────────────────────────
prev_signal_state = {"bull": False, "bear": False}


def bot_loop():
    global bot_running, last_signal, last_market_info, current_stats, prev_signal_state

    log.info("Bot loop started")
    current_stats["current_capital"] = config["starting_capital"]

    while bot_running:
        try:
            if not config["bot_enabled"]:
                time.sleep(5)
                continue

            interval = config["market_interval"]

            # Fetch candle data
            candles_5m = fetch_klines("BTCUSDT", f"{interval}m", 200)
            htf_interval = f"{config['htf_timeframe']}m" if config['htf_timeframe'] < 60 else f"{config['htf_timeframe'] // 60}h"
            htf_candles = fetch_htf_klines("BTCUSDT", htf_interval, 100)

            if not candles_5m:
                log.warning("No candle data received")
                time.sleep(30)
                continue

            # Compute signal
            signal = compute_signal(candles_5m, htf_candles)
            last_signal = signal

            if signal and signal["signal"]:
                # Check if this is a NEW signal (transition)
                is_new = False
                if signal["signal"] == "LONG" and not prev_signal_state.get("long", False):
                    is_new = True
                elif signal["signal"] == "SHORT" and not prev_signal_state.get("short", False):
                    is_new = True

                prev_signal_state["long"] = signal["signal"] == "LONG"
                prev_signal_state["short"] = signal["signal"] == "SHORT"

                if is_new:
                    log.info(f"NEW SIGNAL: {signal['signal']} | Conf: {signal['confidence']}% | Price: {signal['price']}")

                    # Discover current market
                    market_info = get_current_btc_market(interval)
                    last_market_info = market_info

                    if market_info and market_info.get("up_token"):
                        # Execute trade
                        result = execute_trade(signal["signal"], market_info)

                        trade_record = {
                            "id": len(trade_history) + 1,
                            "signal": signal["signal"],
                            "entry_price": signal["price"],
                            "confidence": signal["confidence"],
                            "bull_prob": signal["bull_prob"],
                            "market_slug": market_info.get("event_slug", ""),
                            "market_id": market_info.get("market_id", ""),
                            "up_price": market_info.get("up_price"),
                            "down_price": market_info.get("down_price"),
                            "execution": result.get("status"),
                            "timestamp": datetime.now(timezone.utc).isoformat(),
                            "outcome": "pending",
                            "pnl": 0,
                        }
                        trade_history.append(trade_record)
                        current_stats["total_signals"] += 1
                        save_trades()
                    else:
                        log.warning("Could not find active market — signal skipped")
            else:
                prev_signal_state["long"] = False
                prev_signal_state["short"] = False

            # Evaluate pending trades (simplified: check after 5 min)
            now = datetime.now(timezone.utc)
            for trade in trade_history:
                if trade["outcome"] == "pending":
                    trade_time = datetime.fromisoformat(trade["timestamp"])
                    elapsed = (now - trade_time).total_seconds()
                    if elapsed > interval * 60:
                        # Get current price to evaluate
                        current_price = candles_5m[-1]["close"] if candles_5m else 0
                        won, pnl = evaluate_trade(trade, current_price)
                        trade["outcome"] = "WIN" if won else "LOSS"
                        trade["pnl"] = round(pnl, 2)
                        trade["exit_price"] = current_price

                        if won:
                            current_stats["total_wins"] += 1
                            if trade["signal"] == "LONG":
                                current_stats["long_wins"] += 1
                            else:
                                current_stats["short_wins"] += 1
                        else:
                            current_stats["total_losses"] += 1
                            if trade["signal"] == "LONG":
                                current_stats["long_losses"] += 1
                            else:
                                current_stats["short_losses"] += 1

                        current_stats["gross_profit"] += pnl
                        current_stats["current_capital"] = config["starting_capital"] + current_stats["gross_profit"]
                        save_trades()

            # Sleep — check every 30 seconds
            time.sleep(30)
        except Exception as e:
            log.error(f"Bot loop error: {e}", exc_info=True)
            time.sleep(30)

    log.info("Bot loop stopped")


# ─── FLASK API ──────────────────────────────────────────────────
def to_native(o):
    """Recursively convert NumPy and other non-standard types to native Python types."""
    # 1. Handle NaN/Inf first
    if isinstance(o, float):
        if math.isnan(o) or math.isinf(o):
            return 0.0
        return o
        
    # 2. Native types (fast path)
    if o is None or isinstance(o, (int, bool, str)):
        return o
        
    # 3. Check for numpy types
    module = getattr(type(o), "__module__", "")
    if "numpy" in module:
        if hasattr(o, "tolist") and callable(o.tolist):
            # tolist() on arrays returns nested lists, so recurse
            return to_native(o.tolist())
        if hasattr(o, "item") and callable(o.item):
            # item() on scalars returns native Python type
            return to_native(o.item())
            
    # 4. Containers
    if isinstance(o, dict):
        return {str(k): to_native(v) for k, v in o.items()}
    if isinstance(o, (list, tuple, set)):
        return [to_native(i) for i in o]
        
    # 5. Specialized types
    if isinstance(o, datetime):
        return o.isoformat()
        
    # 6. Fallback
    return str(o)

app = Flask(__name__)
CORS(app)

import traceback
from flask import Response

@app.errorhandler(Exception)
def handle_exception(e):
    """Log unhandled exceptions and return a JSON error response."""
    err_msg = f"CRITICAL API ERROR: {e}\n{traceback.format_exc()}"
    log.error(err_msg)
    with open("critical_error.log", "a") as f:
        f.write(f"\n{'='*40}\n{datetime.now()}\n{err_msg}\n")
    try:
        return Response(json.dumps({"error": str(e), "status": 500}), status=500, mimetype='application/json')
    except:
        return Response('{"error": "JSON Critical Failure"}', status=500, mimetype='application/json')

@app.route("/api/status", methods=["GET"])
def get_status():
    return jsonify({"status": "debug_ok"})


@app.route("/api/config", methods=["GET"])
def get_config():
    # Don't expose private key fully
    safe_config = dict(config)
    if safe_config.get("poly_private_key"):
        pk = safe_config["poly_private_key"]
        safe_config["poly_private_key"] = pk[:6] + "..." + pk[-4:] if len(pk) > 10 else "***"
    return jsonify(to_native(safe_config))


@app.route("/api/config", methods=["POST"])
def update_config():
    data = flask_request.json
    admin_key = data.pop("admin_key", "")

    # Simple admin key check
    expected_key = os.environ.get("ADMIN_KEY", "polybot2024")
    if admin_key != expected_key:
        return jsonify({"error": "Invalid admin key"}), 403

    for key, value in data.items():
        if key in config:
            # Type coercion
            expected_type = type(DEFAULT_CONFIG.get(key, value))
            try:
                if expected_type == bool:
                    config[key] = bool(value)
                elif expected_type == int:
                    config[key] = int(value)
                elif expected_type == float:
                    config[key] = float(value)
                else:
                    config[key] = value
            except (ValueError, TypeError):
                config[key] = value

    save_config()
    
    # Return safe config
    safe_config = dict(config)
    if safe_config.get("poly_private_key"):
        pk = safe_config["poly_private_key"]
        safe_config["poly_private_key"] = pk[:6] + "..." + pk[-4:] if len(pk) > 10 else "***"
        
    return jsonify(to_native({"status": "ok", "config": safe_config}))


@app.route("/api/trades", methods=["GET"])
def get_trades():
    limit = flask_request.args.get("limit", 50, type=int)
    return jsonify(to_native(trade_history[-limit:][::-1]))


@app.route("/api/bot/start", methods=["POST"])
def start_bot():
    global bot_thread, bot_running
    data = flask_request.json or {}
    admin_key = data.get("admin_key", "")
    expected_key = os.environ.get("ADMIN_KEY", "polybot2024")
    if admin_key != expected_key:
        return jsonify({"error": "Invalid admin key"}), 403

    if bot_running:
        return jsonify({"status": "already_running"})

    config["bot_enabled"] = True
    save_config()
    bot_running = True
    bot_thread = threading.Thread(target=bot_loop, daemon=True)
    bot_thread.start()
    return jsonify({"status": "started"})


@app.route("/api/bot/stop", methods=["POST"])
def stop_bot():
    global bot_running
    data = flask_request.json or {}
    admin_key = data.get("admin_key", "")
    expected_key = os.environ.get("ADMIN_KEY", "polybot2024")
    if admin_key != expected_key:
        return jsonify({"error": "Invalid admin key"}), 403

    bot_running = False
    config["bot_enabled"] = False
    save_config()
    return jsonify({"status": "stopped"})


@app.route("/api/signal/now", methods=["GET"])
def get_signal_now():
    """Manually compute signal right now."""
    interval = config["market_interval"]
    candles = fetch_klines("BTCUSDT", f"{interval}m", 200)
    htf_interval = f"{config['htf_timeframe']}m" if config['htf_timeframe'] < 60 else f"{config['htf_timeframe'] // 60}h"
    htf = fetch_htf_klines("BTCUSDT", htf_interval, 100)
    if not candles:
        return jsonify({"error": "Could not fetch candle data"}), 500
    sig = compute_signal(candles, htf)
    return jsonify(to_native(sig))


@app.route("/api/market/current", methods=["GET"])
def get_current_market():
    """Fetch current BTC 5m market from Gamma API."""
    interval = config["market_interval"]
    market = get_current_btc_market(interval)
    return jsonify(to_native(market or {"error": "No market found"}))


@app.route("/api/health", methods=["GET"])
def health():
    return jsonify({"status": "ok", "time": datetime.now(timezone.utc).isoformat()})


if __name__ == "__main__":
    load_config()
    load_trades()

    # Auto-start bot if enabled
    if config.get("bot_enabled"):
        bot_running = True
        bot_thread = threading.Thread(target=bot_loop, daemon=True)
        bot_thread.start()

    port = int(os.environ.get("PORT", 5000))
    
    # ── Static File Routes (placed last to avoid intercepting API) ──
    @app.route("/")
    def index():
        return send_from_directory(".", "index.html")

    @app.route("/<path:path>")
    def static_files(path):
        import os
        if os.path.exists(os.path.join(".", path)):
            return send_from_directory(".", path)
        return jsonify({"error": "Not found"}), 404

    app.run(host="0.0.0.0", port=port, debug=False)
