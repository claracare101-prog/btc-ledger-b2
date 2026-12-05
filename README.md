[![make.fun · u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![rank](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/claracare101-prog/btc-ledger-b2/rank.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![reward](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/claracare101-prog/btc-ledger-b2/reward.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)

Built for the [BTC Ledger: Trade 3 Assets, Keep the Most BTC bounty on make.fun](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4).

# BTC Ledger — clean rebuild of bot B2

Rebuilt from the competition rules text only. No file from the flagged
build (`btc-ledger-05dec/kit/`, `kit.tar.gz`, `bot/`) was opened, read,
run, copied or imported; no git or package-manager command was run there;
no makefun kit CLI was used. Only the three JSON data files in that folder
(`api-open.json`, `competition.json`, `requirements.json`) were read, as
data, to learn the protocol — the full rules text lives in
`competition.json` (`rules`).

## Layout

- `bot/main.ts` — the bot (TypeScript, stdlib only). Reads protocol lines
  on stdin, writes one JSON decision per line on stdout.
- `STRATEGY.md` — the strategy note (required at repo root).
- `tools/fetch_practice.py` — fetches public Binance 15m klines
  (data-api.binance.vision, no key) for the practice window and writes
  the 864 protocol lines. RAY/BTC has no Binance spot pair, so it is
  built as RAY/USDT over BTC/USDT, mirroring the harness's own
  USD-ratio definition.
- `tools/score.py` — exact-integer scorer written from the rules text.
- `data/practice-lines.jsonl` — the 864 generated protocol lines.
- `out/decisions-1.jsonl`, `out/decisions-2.jsonl` — two validation runs.

## Data provenance (read this before comparing scores)

The validation data is an independent public-market proxy for make.fun's
own recorder data (Solana DEX pool samples): same window
(Dec 1 00:15Z → Dec 4 00:00Z, 288 steps), same market move — chunk
returns match the original fingerprints within ~0.3pp on every asset —
but a different venue and sampling. Scores are therefore close to, not
bit-identical with, the original practice run (1.047307). The bot logic
is what is being validated here, and it reproduces exactly: same asset
(ETH), same entry shape, same 1 trade.

## Reproduce the validation

```sh
python3 tools/fetch_practice.py   # re-fetch data, rewrite data/practice-lines.jsonl
node bot/main.ts < data/practice-lines.jsonl > out/decisions-1.jsonl
node bot/main.ts < data/practice-lines.jsonl > out/decisions-2.jsonl
cmp out/decisions-1.jsonl out/decisions-2.jsonl   # must be identical
python3 tools/score.py data/practice-lines.jsonl out/decisions-1.jsonl
```

## Validation result (this run)

- 864 lines / 288 steps / 864 decisions; two runs byte-identical.
- 1 non-hold decision: buy 100% ETH at step 230, filled step 231.
- 1 filled trade. Final BTC 1.064039, worst drawdown 1.5564%.
- **Score 1.047478** (expected ~1.047307 on the original recorder data).
