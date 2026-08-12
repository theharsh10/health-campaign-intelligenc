# SmartAPI Trading Bot (NIFTY CE/PE)

Angel One SmartAPI automation for NIFTY option (CE/PE) signals, paper trading,
and (optionally) live order execution. No Telegram integration — monitoring
is via log files (`logs/trading_bot.log`) and a SQLite database
(`database/trading.db`).

## Setup

1. **Static IP required.** From April 1, 2026, Angel One requires API order
   execution to originate from your registered static IP. Configure this in
   the SmartAPI dashboard before attempting live orders — this is unrelated
   to any code here and cannot be worked around in Python.

2. Create a virtual environment and install dependencies:

   ```bash
   conda create -n smartapi python=3.10
   conda activate smartapi
   pip install -r requirements.txt
   ```

3. Copy `.env.example` to `.env` and fill in your real credentials:

   ```bash
   cp .env.example .env
   ```

   `.env` is gitignored — never commit it, and never paste real API keys,
   PINs, or TOTP secrets into commits, issues, or chat.

   > If you have ever pasted these credentials anywhere outside your local
   > `.env` (chat, issue tracker, ticket, etc.), rotate the API key/secret,
   > change your account PIN, and regenerate the TOTP secret in the
   > SmartAPI dashboard before going live.

   `ANGEL_TOTP_SECRET` is the base32 secret shown once when you enable TOTP
   on your SmartAPI app — not a 6-digit code. `auth/login.py` feeds it to
   `pyotp.TOTP(...).now()` on every login call to generate a fresh 6-digit
   OTP, since Angel One's TOTP expires within seconds. Never hardcode a
   captured 6-digit code — it stops working almost immediately.

4. Test authentication only, before anything else:

   ```bash
   python -m auth.login
   ```

   You should see "Login successful" and a verified profile. If you get
   "Invalid totp", check: the secret is correct, your system clock is
   synced (TOTP is time-based), you're using the secret and not a stale
   6-digit code, and `smartapi-python` is up to date.

## Project layout

```
config.py            environment-driven settings
auth/login.py         SmartAPI login + TOTP + session verification
data/instruments.py   instrument master download/cache + CE/PE token lookup
data/instruments.json local cache of the instrument master (gitignored, auto-created)
data/historical.py    historical OHLCV candles
data/websocket.py     SmartWebSocketV2 live tick feed
strategy/indicators.py  EMA, RSI, VWAP, 3x Supertrend
strategy/signal.py      weighted CE/PE signal scoring (0-100)
strategy/option_selector.py  ATM/OTM strike + contract selection
risk/risk_manager.py   daily loss limit, max trades, position sizing
execution/orders.py    place/exit orders (paper or live via PAPER_TRADING)
execution/order_status.py  confirms fills — never assume placeOrder() = executed
database/db.py         SQLite logging: signals, orders, trades, daily P&L, errors
monitoring/logger.py   rotating file logger
main.py                ties it all together into a polling loop with EOD square-off
```

## Running

```bash
python main.py
```

Defaults to `PAPER_TRADING=true` in `.env`. The bot logs signals, simulated
orders, and trades to SQLite so you can review win rate, average P&L, and
CE vs PE performance before ever risking real capital. Only set
`PAPER_TRADING=false` after you've validated the strategy over multiple
paper sessions and are comfortable with the risk settings
(`MAX_DAILY_LOSS`, `MAX_TRADES_PER_DAY`, `RISK_PER_TRADE`).

## Notes / known simplifications

- The instrument master (`OpenAPIScripMaster.json`) is large, so
  `data/instruments.py` caches it to `data/instruments.json` and only
  re-downloads when the cache is missing or older than
  `INSTRUMENT_CACHE_MAX_AGE_HOURS` (default 24h) — it is not re-fetched
  every cycle.
- Angel One publishes the `strike` field scaled by 100 (e.g. `1750000`
  means a strike of 17500). `data/instruments.py` corrects this once, at
  load time, so every other module works in plain rupees.
- `main.py` uses the underlying's own candles to score signals and, as a
  placeholder, treats the underlying's close as the option entry price.
  For real trading, fetch live option LTP via `data/websocket.py` (see
  `data/instruments.py` for looking up the option's token) and price/size
  the trade off that instead.
- Supertrend, EMA, RSI, and VWAP are implemented from scratch (no exotic
  indicator library) — no combination of these guarantees accurate
  signals; the goal is a scored, backtestable filter, not certainty.
- This module intentionally has no Telegram (or other push) integration.
  All monitoring is via `logs/trading_bot.log` and `database/trading.db`.
