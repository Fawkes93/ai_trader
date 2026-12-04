# AI Gold v3

Python orchestrator for XAUUSD. It runs on this Mac, asks Grok for a decision, applies risk rules in code, and sends anything that passes to [Factor](https://factor.igrik.xyz). Factor is the only process that talks to cTrader.

Trades are labeled `AI-GOLD-v3`. Reaktor orders stay on the Factor label and are ignored here. A position left over from `AI-GOLD-v1` is a different label, so this process does not manage it.

`FACTOR_MODE` defaults to `http` and `TRADING_ENABLED` defaults to `true`. A cycle will send a real order request as soon as the account gate is on. Connect that cTrader account as **demo** before you enable the pref.

## What a cycle does

1. Read the account kill switch and the `ai_gold` pref. If either blocks, the cycle logs the reason and does not call the model.
2. Load up to a year of 15-minute `XAU/USD` candles, aggregate them, and calculate support and resistance.
3. Refresh weekly COT gold futures when the stored report is older than 10 days.
4. Search X through Grok, limited to `X_HANDLES`, and store the summary in `ai_x_sentiment`. This does not read Reaktor's `x_posts` mailbox.
5. Load the next week of gold-relevant rows from Reaktor `econ_events` (high-impact USD, EUR, GBP, JPY, CNY, CAD, AUD, CHF, plus medium-impact USD). When a high-impact forecast is blank, or the release is already due, one web search fills that gap. A news day does not block a trade.
6. Load open positions for this label, plus that account's cTrader balance and equity.
7. Ask Grok for one JSON decision.
8. Reject the trade in code when risk rules fail. A bad new trade does not cancel a valid close.
9. Send the order or the management request to Factor.
10. Log the whole cycle and send a Telegram note.

New entries are allowed whenever gold is open, including the 03:00 UTC Asia run. The daily loss cap is the budget. When the market is closed, market orders are rejected. From Friday 21:00 UTC until Sunday 22:00 UTC, pending orders are rejected too. The weekday 21:00–22:00 break still allows a pending order.

`/order` must be built to reach its target within 1–2 hours. Code rejects a target further than `max(6, 2 × recent H1 range)` dollars from entry. It still has to pass reward-to-risk, the position cap, and the daily loss cap.

Management in this version is leave, close, and move stop to breakeven. Trail and partial close are parsed and then rejected.

## How a decision is chosen

The path is the shared direction of the monthly and weekly trends. Daily, 4-hour, and 1-hour do not vote. A trend is up when the latest close is above both the average of the last 10 closes and an older close: three weeks back on the weekly chart, two months back on the monthly chart. Both checks have to agree, or the label is flat. The average is the plain mean of those closes. The current week and the current month are included, and their close is the latest 15-minute candle in that bucket.

A sell is allowed when the daily trend is down and price is in the top third between the nearest support and resistance, on a down path or a mixed path. A buy is allowed when the daily trend is up and price is in the bottom third, on an up path or a mixed path. A flat daily trend is not a setup. On a down path, a daily uptrend is not a sell. On an up path, a daily downtrend is not a buy. The 4-hour and 1-hour trends do not change it. Otherwise the setup is none.

When the path is mixed, the target is the other side of that nearest support-to-resistance span, not a distant trend level.

The model may stand aside on a valid setup, for instance when price is already extended past the level. It should not stand aside only because recent cycles were flat, or because of the calendar or sentiment.

The calendar, COT, and X sentiment are context for the write-up, the stop, and the confidence score. They do not change the path or the setup. The calendar shows whether an event supports that path. A news day does not block a trade. X sentiment is the lean of recent posts from `X_HANDLES`. COT is the latest commercial net, managed-money net, and open interest. Confidence below 60 still rejects the order. `/order` skips that floor. The daily loss cap includes losses already booked today, stop risk on open trades, and the stop on the order being placed. A stop that would lose more than the room left under the cap is rejected.

Each cycle is stored in `ai_analysis_runs`, including a pass and a rejected order. The support and resistance snapshot on that row includes the path, the location, the setup, and the monthly, weekly, daily, 4-hour, and 1-hour trends. The next cycle reads the last 10. That list does not change the path or the setup. The daily summary and the Saturday review read the same table.

A price alert does not call the model when the book is flat and the path, location, and setup are unchanged since the last stored cycle. An open position still gets a call, so the stop can be managed.

## Setup

```bash
cd /Users/irusu/ai_trader
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Fill `.env`. Then, in the Factor Supabase SQL editor:

1. Run `sql/001_ai_tables.sql`.
2. Edit the user id and the cTrader account id in `sql/002_ai_gold_pref.sql` and run it. That row is the account gate. Leave it disabled until the account is a demo account, then set `enabled` to true.

`FACTOR_USER_ID` is the `factor_users.id` uuid. `FACTOR_ACCOUNT_ID` is the cTrader account id on `factor_ctrader_connections`.

Factor still needs these routes. This repo only calls them:

- `POST /api/ai/orders`
- `POST /api/positions/manage`
- `GET /api/positions?label=AI-GOLD-v3&account_id=`

The order body matches the preparation notes, plus `account_id`. Factor should refuse the order unless that account has `ai_gold` enabled for `XAU/USD`, and it should refuse to modify a position whose label is not `AI-GOLD-v3`.

## One year of candles

Reaktor's live 15-minute history starts around 13 July 2026. Backfill once:

```bash
python -m ai_trader.backfill
```

That pulls `BACKFILL_DAYS` (default 370) of 15-minute `XAU/USD` from Twelve Data in 21-day windows and inserts them into Reaktor's `public.candles` with `source=twelvedata_backfill`. A bar Reaktor already stored is left as it is. The script is not on the scheduler. It needs `TWELVEDATA_API_KEY` and `REAKTOR_SUPABASE_URL` / `REAKTOR_SUPABASE_KEY`. Analysis reads those same candles. Logs and the account gate stay on Factor's Supabase.

The model never sees the raw bars. It sees the trend of each timeframe, the higher-timeframe path, where price sits between the nearest support and resistance, and up to 12 zones.

## Run

```bash
python -m ai_trader --once
python -m ai_trader
```

`--once` runs a single cycle and exits. The long-running process is the scheduler and the Telegram bot.

Set `FACTOR_MODE=stub` to accept orders only in the log. Set `TRADING_ENABLED=false` to keep the analysis and skip every order and modification.

## Schedule (UTC)

Weekdays: 03:00 (Asia), 07:00, 08:30, 10:00, 12:00, 13:00, 13:45, 14:30, 15:15, 16:00.

Saturday prep: 10:00, 16:00, 21:00. Weekly review at 09:00, separate from those three.

Sunday prep: 10:00, 16:00, 22:15 (just after the gold open).

Daily summary: 21:10 Monday–Friday.

Price alerts are checked every 60 seconds while gold is open. A cross starts one cycle, then waits 10 minutes before another alert cycle. A repeat of the same flat setup does not call the model.

## Telegram

Pushes go to `TELEGRAM_CHAT_ID` and to every chat that sends `/subscribe`. The list is `ai_telegram_subscribers` in the same database as the other `ai_` tables. Run `sql/004_telegram_subscribers.sql` once. A subscription is not a Factor account and does not place an order.

An order sent to Factor includes the side, entry, stop, target, and confidence. The same note goes to the message list. With no Factor account, the cycle still sends the decision and does not send an order.

Commands:

- `/subscribe` — this chat starts receiving cycle notes, the daily summary, and the weekly review.
- `/unsubscribe` — this chat stops receiving them.
- `/status` — trading flag, Factor mode, pref, kill switch, oldest candle, last run, open positions, next slot. A subscribed chat, or `TELEGRAM_CHAT_ID`, can ask. Places nothing.
- `/order` — owner chat only. Runs a cycle that must open a trade from the current analysis, sized for 1–2 hours, on the Factor accounts. Risk rules still apply. A second command while a cycle is running gets `busy`.
- `/ai your question` — owner chat only. Answers from the current book and the last 10 questions and answers in this chat. Places nothing.
- `/stop` and `/resume` — owner chat only. `/stop` flattens the AI book.

## Environment

| Variable | Role |
|---|---|
| `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY` | Factor project. Logs, prefs, kill switch. Required. |
| `REAKTOR_SUPABASE_URL`, `REAKTOR_SUPABASE_KEY` | Reaktor project. `public.candles` only. Copy Reaktor's `SUPABASE_URL` and `SUPABASE_KEY`. |
| `XAI_API_KEY`, `XAI_MODEL` | Decision and X search. Model defaults to `grok-4.6`. |
| `X_HANDLES` | Up to 20 handles. Empty skips the search. |
| `TWELVEDATA_API_KEY` | Backfill only. |
| `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` | Pushes and commands. |
| `FACTOR_BASE_URL`, `FACTOR_API_TOKEN` | Execution API. |
| `FACTOR_USER_ID`, `FACTOR_ACCOUNT_ID`, `TELEGRAM_CHAT_ID` | Unused. Turn on the AI trader alert in Factor instead. |
| `FACTOR_MODE` | `http` (default) or `stub`. |
| `TRADING_ENABLED` | Default `true`. |
| `MAX_VOLUME_LOTS`, `MAX_OPEN_POSITIONS`, `MIN_RR`, `MAX_DAILY_LOSS_USD` | Unused. Set min/max lots, max concurrent, min/max RR, and the daily loss cap on the AI trader alert in Factor. |
| `MIN_CONFIDENCE` | Default `60`, still in code. Not applied to `/order`. |
| `AI_LABEL` | Default `AI-GOLD-v3`. |

## Tests

```bash
pytest -q
```

Tests do not call Supabase, Factor, Grok, or Twelve Data.
