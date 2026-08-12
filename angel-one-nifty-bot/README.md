# Angel One NIFTY CE/PE Trading Bot

A minimal Python application for authenticating with Angel One SmartAPI and
trading NIFTY index options (CE/PE). This is a scaffold for the auth ->
instrument lookup -> market data -> signal -> order pipeline, not a
ready-to-run profitable strategy.

## Architecture

```
Angel One Login (API Key + Client ID + Password/PIN + TOTP)
        |
        v
  generateSession() -> Auth Token (jwtToken) + Refresh Token + Feed Token
        |
        v
  Instrument Master -> NIFTY / CE / PE Symbol Token lookup
        |
        v
  Market Data (LTP / historical candles)
        |
        v
  Strategy -> BUY / SELL / HOLD signal
        |
        v
  Order Manager -> place / cancel orders, positions, holdings
```

## Where each token fits

| Item | Meaning | Used by |
|---|---|---|
| API Key | Identifies your SmartAPI application | `SmartConnect(api_key=...)` |
| Client ID | Your Angel One trading account | `generateSession()` |
| Password/PIN | Login credential | `generateSession()` |
| TOTP | Two-factor code from your TOTP secret | `generateSession()` |
| Auth/JWT Token | Temporary session authorization | Returned by `generateSession()`, used internally by the SDK for all authenticated calls |
| Feed Token | Market-data/WebSocket streaming auth | `smart_api.getfeedToken()` |
| NIFTY Instrument Token | Identifies the NIFTY index instrument | `instruments.find_nifty_index_token()` |
| CE/PE Instrument Token | Identifies a specific NIFTY option contract | `instruments.find_nifty_option_token()` |

## Setup

```bash
cd angel-one-nifty-bot
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # then fill in your real credentials — .env is gitignored
```

Credentials are read from environment variables (`ANGEL_API_KEY`,
`ANGEL_CLIENT_ID`, `ANGEL_PASSWORD`, `ANGEL_TOTP_SECRET`) via `.env`. They
are never hardcoded in source.

## Usage

```bash
python -m angel_one_bot.main --expiry 28AUG2025 --strike 24500 --option-type CE --quantity 75
```

By default the bot runs in **dry-run mode** — it logs the order it would
place but does not send it. Pass `--live` to actually place a real order:

```bash
python -m angel_one_bot.main --expiry 28AUG2025 --strike 24500 --option-type CE --quantity 75 --live
```

### Live tick streaming (WebSocket)

`websocket_feed.py` streams live NIFTY ticks over Angel One's WebSocket 2.0
feed, authenticated with the session's **feed token** (separate from the
REST auth/JWT token). It handles re-subscription on reconnect and
re-login if the session has gone stale.

```python
from angel_one_bot.auth import AngelOneSession
from angel_one_bot.config import Config
from angel_one_bot.instruments import find_nifty_index_token, find_nifty_option_token
from angel_one_bot.websocket_feed import NiftyTickFeed, build_token_list, MODE_LTP

config = Config.from_env()
session = AngelOneSession(config)
session.login()

nifty = find_nifty_index_token()
ce = find_nifty_option_token("28AUG2025", 24500, "CE")

feed = NiftyTickFeed(
    session=session,
    token_list=build_token_list(nifty, ce),
    mode=MODE_LTP,
    on_tick=lambda tick: print(tick),
)
feed.run_forever()  # blocking — connects and streams ticks until feed.close()
```

`mode` controls tick payload richness: `MODE_LTP` (price only), `MODE_QUOTE`
(+ OHLC/volume), or `MODE_SNAP_QUOTE` (+ market depth).

## Module layout

- `angel_one_bot/config.py` — loads credentials from the environment.
- `angel_one_bot/auth.py` — `AngelOneSession`: login/logout, holds auth/refresh/feed tokens.
- `angel_one_bot/instruments.py` — downloads and caches Angel One's instrument master; looks up NIFTY index and NIFTY CE/PE symbol tokens.
- `angel_one_bot/market_data.py` — LTP and historical candle data (REST).
- `angel_one_bot/websocket_feed.py` — `NiftyTickFeed`: live tick streaming over WebSocket, with reconnect/re-login handling.
- `angel_one_bot/orders.py` — `OrderManager`: place/cancel orders, order book, positions, holdings.
- `angel_one_bot/strategy.py` — signal generator. **Placeholder that always returns `HOLD`** — replace with real strategy logic before trading live.
- `angel_one_bot/main.py` — CLI entry point wiring the pieces together.

## Security notes

- Never commit `.env` or hardcode credentials/tokens — `.gitignore` already excludes `.env` and the instrument-master cache.
- The auth token is short-lived; anyone holding a valid token or your TOTP secret can access your account within its authorization scope. Treat all four credential values (API key, client ID, password, TOTP secret) as secrets.
- `strategy.py` intentionally ships as a no-op (always `HOLD`) so the bot cannot place unintended live orders — you must implement and test real signal logic yourself before using `--live`.
- This code is provided for educational/scaffolding purposes only and is not financial advice.
