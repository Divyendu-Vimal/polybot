# POLYBOT — BTC 5m Polymarket Auto-Trader

Fully automated system that replicates your Pine Script indicator logic in Python,
auto-discovers BTC 5-minute Up/Down markets on Polymarket via the Gamma API,
and executes trades through the CLOB API. Includes a React admin dashboard
to control every parameter without touching code.

---

## Architecture

```
┌─────────────────┐         ┌──────────────────────┐
│   React Admin    │◄──API──►│   Python Bot Server   │
│   Dashboard      │         │   (Flask + Threading)  │
│   (polybot-      │         │                        │
│    dashboard.jsx)│         │  ┌──────────────────┐  │
└─────────────────┘         │  │ Signal Engine     │  │
                            │  │ (RSI, MACD, EMA,  │  │
                            │  │  BB, MFI, Stoch,  │  │
                            │  │  Patterns, etc.)  │  │
                            │  └────────┬─────────┘  │
                            │           │             │
                            │  ┌────────▼─────────┐  │
                            │  │ Market Discovery  │  │
                            │  │ (Gamma API —      │  │
                            │  │  deterministic    │  │
                            │  │  slug generation) │  │
                            │  └────────┬─────────┘  │
                            │           │             │
                            │  ┌────────▼─────────┐  │
                            │  │ Order Execution   │  │
                            │  │ (py-clob-client   │  │
                            │  │  FOK market buy)  │  │
                            │  └──────────────────┘  │
                            │           │             │
                            │  ┌────────▼─────────┐  │
                            │  │ Binance OHLCV     │  │
                            │  │ (Price Data Feed) │  │
                            │  └──────────────────┘  │
                            └──────────────────────┘
```

## How It Works

### 1. No TradingView Premium Needed
The bot runs its own copy of your indicator logic in Python. It fetches live BTC
candle data directly from Binance's public API — no webhooks, no alerts, no
TradingView subscription required.

### 2. Automatic Market Discovery
Polymarket's BTC 5-minute markets follow a deterministic naming pattern:
- The slug is `btc-updown-5m-{unix_timestamp}` where the timestamp is
  floored to the nearest 5-minute boundary
- The bot calculates this from the current time and queries the Gamma API
  at `https://gamma-api.polymarket.com/events?slug=...`
- This returns the market with its UP/DOWN token IDs instantly
- **No manual token ID entry needed**

### 3. Signal → Trade Pipeline
Every 30 seconds the bot:
1. Fetches 200 candles from Binance
2. Runs the full scoring engine (RSI, MACD, EMA, BB, Stochastic, Patterns, MFI, etc.)
3. Applies all your filters (HTF, VWAP, Volume, BB, MFI, Exhaustion, RSI extreme)
4. If a NEW signal fires → discovers the current market → executes a market buy

### 4. Trade Economics
- Buy contracts at your entry cost (default 55¢)
- Win: each contract pays $1 → net profit = (bet_size / entry_cost) - bet_size
- Lose: you lose bet_size
- Break-even win rate = entry_cost × 100 (55%)

---

## Quick Start

### Prerequisites
- Python 3.9+
- A Polymarket wallet with USDC on Polygon
- Your wallet's private key (use a dedicated trading wallet!)

### 1. Install & Run the Bot Server

```bash
cd polymarket-bot

# Install dependencies
pip install -r backend/requirements.txt

# Set your admin key (optional, default: polybot2024)
export ADMIN_KEY="your-secret-key"

# Start the server
bash start.sh
```

The API server starts at `http://localhost:5000`.

### 2. Open the Dashboard

The React dashboard (`polybot-dashboard.jsx`) is provided as an artifact.
Open it in your browser to access the full admin UI.

It connects to `http://localhost:5000/api` — update `API_BASE` at the top
of the file if your server is elsewhere.

### 3. Configure Credentials

In the **Credentials** tab:
- Enter your Polygon wallet private key
- Enter your funder/proxy wallet address
- Choose signature type (1 for email/Magic wallets, 0 for MetaMask/EOA)
- API credentials are auto-derived if left empty

### 4. Configure Settings

In the **Settings** tab, every parameter from your Pine Script is available:
- Bet size, entry cost, starting capital
- EMA fast/slow lengths
- RSI length, overbought/oversold thresholds
- MFI, BB, volume, and exhaustion parameters
- HTF timeframe and EMA length

### 5. Configure Filters

In the **Filters** tab, toggle each filter on/off:
- HTF Trend Filter
- VWAP Filter
- Volume Filter
- Bollinger Band Extreme Filter
- MFI Filter
- Exhaustion Filter
- RSI Extreme Filter
- Min Confidence Filter

### 6. Start Trading

Click **START BOT** in the header. The bot begins:
- Monitoring BTC price data
- Computing signals every 30 seconds
- Auto-discovering markets and executing trades

Start with **Dry Run** enabled to see signals without risking real money.

---

## API Endpoints

| Endpoint              | Method | Description                          |
|-----------------------|--------|--------------------------------------|
| `/api/health`         | GET    | Server health check                  |
| `/api/status`         | GET    | Bot status, stats, last signal       |
| `/api/config`         | GET    | Current configuration                |
| `/api/config`         | POST   | Update config (requires admin_key)   |
| `/api/trades`         | GET    | Trade history (limit param)          |
| `/api/bot/start`      | POST   | Start the bot (requires admin_key)   |
| `/api/bot/stop`       | POST   | Stop the bot (requires admin_key)    |
| `/api/signal/now`     | GET    | Compute signal on current data       |
| `/api/market/current` | GET    | Fetch current BTC 5m market          |

---

## File Structure

```
polymarket-bot/
├── start.sh                    # Startup script
├── backend/
│   ├── bot.py                  # Main bot: indicator + API + trading
│   ├── requirements.txt        # Python dependencies
│   ├── config.json             # Auto-generated config (do not commit)
│   └── trades.json             # Trade history log
└── README.md
```

The React dashboard is provided separately as `polybot-dashboard.jsx`.

---

## Security Notes

- **Never share your private key.** Use a dedicated wallet with limited funds.
- The config.json stores credentials on disk. Secure your server.
- The admin key protects all write operations. Change it from the default.
- Consider running behind a reverse proxy with HTTPS for remote access.
- The `dry_run` mode lets you validate signals without real trades.

---

## Indicator Logic Reference

The Python bot replicates the exact scoring engine from your Pine Script:

**Scoring weights:** RSI (1.5), MACD (1.5), EMA (1.0), BB (1.0),
Volume (1.0), Patterns (2.0), Momentum (1.0), Structure (1.0)

**Signal generation:** Composite score → Bull/Bear probability →
Reversed contrarian signal (bear signal = go long, bull signal = go short)

**Filters applied in order:** HTF trend, VWAP position, Volume confirmation,
BB extremes, MFI levels, Exhaustion (consecutive candles), RSI extremes,
Minimum confidence threshold

---

## Disclaimer

This is experimental trading software. Use at your own risk. Prediction market
trading involves substantial risk of loss. Past performance does not guarantee
future results. This is not financial advice.
