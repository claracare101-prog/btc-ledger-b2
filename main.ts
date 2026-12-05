// B2 — confirmed-trend rider.
// Clean rebuild from the btc-ledger/v1 spec (competition rules text only).
// No kit code, no copied files, no network, no clock, no randomness.
//
// Protocol: stdin carries one JSON object per asset-candle,
//   {"asset":"ETH"|"SOL"|"RAY","t":<close ms>,"open":"…","high":"…",
//    "low":"…","close":"…","volume":"0"}
// with prices as decimal integer strings in pBTC per whole unit, one line
// per asset in ETH, SOL, RAY order per 15-minute step. The bot answers
// each line with exactly one JSON decision object:
//   {"action":"hold"} | {"action":"buy","pct":N} | {"action":"sell","pct":N}
//
// Strategy (4 parameters, all integer math, deterministic):
//   - An asset is TRENDING when its 32-step close return exceeds +1.5%:
//     close_now * 10000 > close_32_steps_ago * 10150.
//   - ENTER (flat only): on a line whose asset is trending while at least
//     2 of the 3 assets are trending, buy 100% of total holdings.
//   - EXIT (long only): track the peak close of the held asset since
//     entry; when its close falls 2% below the peak
//     (close * 100 < peak * 98), sell 100%.
//   - COOLDOWN: no entries for 96 steps after a stop-out.
// Fills happen at the next candle's open (engine-side); this bot only
// decides, it never simulates fills or fees.

import * as readline from "readline";

const ASSETS = ["ETH", "SOL", "RAY"] as const;
type Asset = (typeof ASSETS)[number];

const LOOKBACK = 32; // steps for the trend return
const ENTER_NUM = 10150n; // +1.5%: close * 10000 > ref * 10150
const ENTER_DEN = 10000n;
const STOP_NUM = 98n; // -2% trailing: close * 100 < peak * 98
const STOP_DEN = 100n;
const CONFIRM = 2; // need >= 2 assets trending to enter
const COOLDOWN_STEPS = 96; // steps with no entries after a stop-out

const closes: Record<Asset, bigint[]> = { ETH: [], SOL: [], RAY: [] };

function trending(a: Asset): boolean {
  const h = closes[a];
  if (h.length <= LOOKBACK) return false;
  const now = h[h.length - 1];
  const ref = h[h.length - 1 - LOOKBACK];
  return now * ENTER_DEN > ref * ENTER_NUM;
}

let step = -1;
let lastT: number | null = null;
let state: "FLAT" | "LONG" = "FLAT";
let held: Asset | "" = "";
let peak = 0n;
let coolUntil = -1; // no entries while step <= coolUntil

const rl = readline.createInterface({ input: process.stdin, terminal: false });
rl.on("line", (raw: string) => {
  if (!raw.trim()) return;
  const line = JSON.parse(raw) as {
    asset: Asset;
    t: number;
    open: string;
    high: string;
    low: string;
    close: string;
    volume: string;
  };
  const asset = line.asset;
  const close = BigInt(line.close);
  if (lastT === null || line.t !== lastT) {
    step += 1;
    lastT = line.t;
  }
  closes[asset].push(close);

  let out = '{"action":"hold"}';

  if (state === "LONG" && asset === held) {
    if (close > peak) peak = close;
    if (close * STOP_DEN < peak * STOP_NUM) {
      out = '{"action":"sell","pct":100}';
      state = "FLAT";
      held = "";
      coolUntil = step + COOLDOWN_STEPS;
    }
  } else if (state === "FLAT" && step > coolUntil) {
    if (trending(asset)) {
      let n = 0;
      for (const a of ASSETS) if (trending(a)) n += 1;
      if (n >= CONFIRM) {
        out = '{"action":"buy","pct":100}';
        state = "LONG";
        held = asset;
        peak = close;
      }
    }
  }
  process.stdout.write(out + "\n");
});
