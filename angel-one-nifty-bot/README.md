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

Single check — evaluates the SMA crossover once and exits:

```bash
python -m angel_one_bot.main --expiry 28AUG2025 --strike 24500 --option-type CE --quantity 75
```

Continuous polling — checks for a crossover every `--poll-seconds` and
tracks position state (BUY to enter, SELL to exit) across iterations:

```bash
python -m angel_one_bot.main --expiry 28AUG2025 --strike 24500 --option-type CE \
    --quantity 75 --loop --poll-seconds 300 --fast-period 9 --slow-period 21 --interval FIVE_MINUTE
```

By default the bot runs in **dry-run mode** — it logs the order it would
place but does not send it. Pass `--live` to actually place real orders:

```bash
python -m angel_one_bot.main --expiry 28AUG2025 --strike 24500 --option-type CE --quantity 75 --loop --live
```

At startup the bot checks your actual broker positions
(`OrderManager.has_open_position()`) to seed its `in_position` state, so
restarting a `--loop` run mid-session doesn't lose track of an open
position. Position state during a single run is otherwise in-memory only.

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

### Backtesting

`backtest.py` replays the exact same crossover rule the live strategy uses
(`strategy.detect_crossover_signal`) over historical candles, so a backtest
result reflects what `main.py` would actually have signaled — not a
separate reimplementation.

```bash
python -m angel_one_bot.backtest \
    --expiry 28AUG2025 --strike 24500 --option-type CE \
    --from-date 2025-07-01 --to-date 2025-08-01 \
    --interval FIVE_MINUTE --fast-period 9 --slow-period 21 --quantity 75
```

It logs in read-only (fetches candles only — never places orders), walks
the candles bar by bar simulating BUY-to-enter / SELL-to-exit at each
crossover's close price, and reports:

- number of trades, win rate, total P&L, average P&L/trade, max drawdown
- each individual trade (entry/exit time and price, P&L)

Any still-open position at the end of the range is closed at the last
candle so the report doesn't silently drop it. No slippage, fees, or
margin are modeled — treat results as a sanity check on the *signal
logic*, not a return estimate. Angel One's historical-candle API also
limits how much date range you can request per call for intraday
intervals (e.g. `ONE_MINUTE`), so long backtests may need to be run in
date-range chunks.

`run_backtest(candles, fast_period, slow_period, quantity)` is a pure
function with no SmartAPI/network dependency — it only needs a list of
`[timestamp, open, high, low, close, volume]` candles — so it can be
called directly (e.g. from a notebook or test) without live credentials.

## Module layout

- `angel_one_bot/config.py` — loads credentials from the environment.
- `angel_one_bot/auth.py` — `AngelOneSession`: login/logout, holds auth/refresh/feed tokens.
- `angel_one_bot/instruments.py` — downloads and caches Angel One's instrument master; looks up NIFTY index and NIFTY CE/PE symbol tokens.
- `angel_one_bot/market_data.py` — LTP and historical candle data (REST).
- `angel_one_bot/websocket_feed.py` — `NiftyTickFeed`: live tick streaming over WebSocket, with reconnect/re-login handling.
- `angel_one_bot/orders.py` — `OrderManager`: place/cancel orders, order book, positions, holdings, and `has_open_position()` for restart-safe state.
- `angel_one_bot/strategy.py` — `SmaCrossoverStrategy` + `detect_crossover_signal()`: fast/slow SMA crossover rule shared by live trading and backtesting.
- `angel_one_bot/backtest.py` — `run_backtest()`: replays the crossover rule over historical candles and reports trades/P&L/drawdown.
- `angel_one_bot/main.py` — CLI entry point: single-check or `--loop` polling mode, wiring signal -> order.

## Strategy: SMA crossover

`SmaCrossoverStrategy` (in `strategy.py`) computes a fast and a slow simple
moving average from the option contract's own historical candles
(`--interval`, default `FIVE_MINUTE`):

- Fast SMA crosses **above** the slow SMA while flat -> **BUY** (enter).
- Fast SMA crosses **below** the slow SMA while in a position -> **SELL** (exit).
- No crossover on the latest candle -> **HOLD**.

`fast_period`/`slow_period` (CLI: `--fast-period`/`--slow-period`, default
9/21) and `interval` are configurable. `simple_moving_average()` is a plain
Python function with no extra dependency, so it's easy to unit test or swap
for a different indicator.

This is a real, working crossover — not a placeholder — but it is a simple
example strategy, not a validated or profitable one. Backtest (see below)
and paper trade before running `--live`.

## Security notes

- Never commit `.env` or hardcode credentials/tokens — `.gitignore` already excludes `.env` and the instrument-master cache.
- The auth token is short-lived; anyone holding a valid token or your TOTP secret can access your account within its authorization scope. Treat all four credential values (API key, client ID, password, TOTP secret) as secrets.
- `--live` sends real orders. Always test with `--loop` in dry-run (no `--live`) first and confirm the logged BUY/SELL sequence looks correct before adding `--live`.
- This code is provided for educational/scaffolding purposes only and is not financial advice.
