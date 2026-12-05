# BTC Ledger — B2: confirmed-trend rider

## What it does

A deliberately boring bot. It starts with 1 BTC of paper money, watches the
15-minute candles of ETH, SOL and RAY quoted in BTC, and makes at most a
handful of trades in 72 hours. It only buys when a move is already
confirmed by more than one asset, and it only sells on a trailing stop.
Most of the time it holds.

- **Enter:** an asset is *trending* when its 32-step close return exceeds
  +1.5%. When the asset on the current line is trending **and** at least 2
  of the 3 assets are trending, buy 100% of total holdings into that asset.
- **Exit:** track the peak close of the held asset since entry. When its
  close falls 2% below that peak, sell 100%.
- **Cooldown:** no new entries for 96 steps after a stop-out.
- **Everything else:** hold. No leverage, no shorting, no second-guessing.

## Parameters (4)

| parameter | value |
|---|---|
| lookback (trend return) | 32 steps |
| enter threshold | +1.5% |
| confirmation | >= 2 assets trending |
| trailing stop | 2% below peak since entry |
| cooldown after stop-out | 96 steps |

All arithmetic is exact integer math on pBTC prices; the bot is a pure
function of its input lines — no clock, no randomness, no network — so two
runs on the same data produce byte-identical decisions.

## Why this shape

At 15-minute scale there is no usable short-term signal in these pairs:
lag-1 autocorrelations of log returns are near zero (ETH -0.13, SOL -0.16,
RAY +0.08 on the practice window) and the edge per trade (~5 bps) is about
6x smaller than the 0.3% fee. Only slow trends pay, and only if the bot
refuses to trade the flat parts. The confirmation rule is what does that
work: on the practice window it keeps the flat first half at exactly 1.0000
(zero bleed), and the cooldown keeps it out after a stop-out. The bot's one
trade on the practice window is a buy into the last-24h rally, held to the
end — the trailing stop never fires.

## Practice result

On the practice window (Dec 1 00:15Z → Dec 4 00:00Z, 288 steps), replayed
with an exact-integer scorer written from the competition rules:

- **Score 1.047478** (final BTC 1.064039, worst drawdown 1.56%, 1 trade:
  buy 100% ETH at step 231, held to the end)

The original build measured 1.047307 / 1.066615 / 1.81% on make.fun's own
recorder data. This rebuild was validated on independent public Binance
15-minute data for the same window (ETH/BTC and SOL/BTC direct pairs,
RAY/BTC as RAY/USDT over BTC/USDT), so the small differences are the venue
and sampling, not the logic: same asset, same entry shape, same 1 trade,
score within 0.02%.

## Honest expectation

This is the best *worst-case* entry, not a likely winner. The final window
(Dec 11–14) is unseen future data and the practice leaders (~1.28) will
regress. In a flat or crashing final, fitted swing bots bleed toward ~0.90
while this bot holds ~0.93–0.95, which is a live chance at a paid place. In
another rally final, the practice leaders may repeat ~1.15+ and this bot
likely misses. It is submitted because it is the most robust thing that
fits the data, not because it is expected to top the board.
