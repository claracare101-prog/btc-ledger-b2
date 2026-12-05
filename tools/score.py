"""Exact integer scorer for btc-ledger/v1, written from the competition
rules text only (no kit code). Replays a bot's decision log against the
protocol lines and computes final BTC, worst drawdown and score.

Rules implemented (all amounts exact integers, pBTC = 10^-12 BTC):
- Start 1,000,000,000,000 pBTC. value(q, p) = floor(q * p / 10^12).
- E (total holdings) = BTC balance + sum of positions at latest close,
  no fee, as of the line being answered.
- Buy N: spend = floor(E * N / 100); rejected if spend > BTC balance less
  the spend of other buys still waiting to fill. Fills at the open of the
  asset's next candle: qty = floor(floor(spend * 9970 / 10000) * 10^12
  / open); qty 0 -> rejected at fill, takes no BTC. Balance falls by the
  spend at the fill, not before.
- Sell N: amount = floor(floor(E * N / 100) * 10^12 / latest close), or
  the whole position when that is as much or more; rejected if amount
  floors to 0 or nothing is left to sell. Fills at the open of the
  asset's next candle: proceeds = floor(value(qty, open) * 9970 / 10000).
- Orders of a step fill at the next step's opens, in decision order,
  before that step's first line. An order decided on the last step does
  not fill; neither does one whose asset has no candle at the next step.
- End: every position still held is sold at its latest close with the
  same 0.3% fee, floored position by position; that BTC balance is F.
  The closing sale is NOT a trade.
- Equity curve: e_0 = 1 BTC, then total holdings at each step's closes,
  then F. Worst drawdown D is the largest (peak_t - e_t) / peak_t.
  Score = floor(F * e_w / peak_w) pBTC, w = step where e_t / peak_t is
  smallest (i.e. F * (1 - D), floored once at the end).
- A trade is a filled order of the bot's own.

Usage: python3 tools/score.py data/practice-lines.jsonl out/decisions.jsonl
"""
import json
import sys

PBTC = 10 ** 12


def value(q, p):
    return (q * p) // PBTC


def main(lines_path, decisions_path):
    with open(lines_path) as f:
        lines = [json.loads(l) for l in f if l.strip()]
    with open(decisions_path) as f:
        decs = [json.loads(l) for l in f if l.strip()]
    assert len(lines) == len(decs), f"{len(lines)} lines vs {len(decs)} decisions"

    # group lines into steps by t, preserving file order
    steps = []
    cur_t = None
    for i, ln in enumerate(lines):
        if ln["t"] != cur_t:
            steps.append([])
            cur_t = ln["t"]
        steps[-1].append((i, ln))

    btc = PBTC
    pos = {}  # asset -> qty in 10^-12 units
    latest_close = {}
    pending = []  # {"asset","side","spend"|"qty"} in decision order
    trades = 0
    fills = []  # audit trail
    equity = [PBTC]  # e_0

    for s, step in enumerate(steps):
        # fills for orders decided at the previous step, in decision order,
        # at this step's opens, before the step's first line
        opens = {ln["asset"]: int(ln["open"]) for _, ln in step}
        for o in pending:
            a = o["asset"]
            if a not in opens:
                continue  # asset has no candle at the next step: never fills
            op = opens[a]
            if o["side"] == "buy":
                qty = ((o["spend"] * 9970 // 10000) * PBTC) // op
                if qty == 0:
                    continue  # rejected at fill, takes no BTC
                btc -= o["spend"]
                pos[a] = pos.get(a, 0) + qty
                trades += 1
                fills.append((s, a, "buy", qty, op, o["spend"]))
            else:
                proceeds = (value(o["qty"], op) * 9970) // 10000
                btc += proceeds
                pos[a] -= o["qty"]
                if pos[a] == 0:
                    del pos[a]
                trades += 1
                fills.append((s, a, "sell", o["qty"], op, proceeds))
        pending = []

        for i, ln in step:
            a = ln["asset"]
            latest_close[a] = int(ln["close"])
            E = btc + sum(value(q, latest_close[aa]) for aa, q in pos.items())
            pend_spend = sum(o["spend"] for o in pending if o["side"] == "buy")
            d = decs[i]
            act = d.get("action")
            pct = d.get("pct")
            if act in ("buy", "sell") and isinstance(pct, (int, float)) \
                    and 20 <= pct <= 100 and float(pct).is_integer():
                n = int(pct)
                if act == "buy":
                    spend = (E * n) // 100
                    if spend <= btc - pend_spend:
                        pending.append({"asset": a, "side": "buy", "spend": spend})
                else:
                    if pos.get(a, 0) > 0:
                        amt = ((E * n) // 100 * PBTC) // latest_close[a]
                        if amt >= pos[a]:
                            amt = pos[a]
                        if amt > 0:
                            pending.append({"asset": a, "side": "sell", "qty": amt})
            # anything else counts as hold

        E = btc + sum(value(q, latest_close[aa]) for aa, q in pos.items())
        equity.append(E)

    # closing sale at the end (not a trade)
    F = btc
    for a, q in pos.items():
        F += (value(q, latest_close[a]) * 9970) // 10000

    equity.append(F)
    # worst drawdown: track min e_t / peak_t exactly
    peak = 0
    w_e = w_peak = None
    w_step = 0
    for idx, e in enumerate(equity):
        if e > peak:
            peak = e
        if w_e is None or e * w_peak < w_e * peak:
            w_e, w_peak, w_step = e, peak, idx
    D = (w_peak - w_e) / w_peak
    score = (F * w_e) // w_peak

    print(f"steps: {len(steps)}  lines: {len(lines)}  decisions: {len(decs)}")
    print(f"trades (filled orders): {trades}")
    for (s, a, side, qty, price, cash) in fills:
        print(f"  fill step {s}: {side} {a} qty={qty} fill_open={price} pBTC "
              f"cash={cash} pBTC")
    print(f"positions at end: {pos}")
    print(f"final BTC F: {F} pBTC = {F / PBTC:.6f} BTC")
    print(f"worst drawdown: {D:.6f} = {D * 1_000_000:.0f} ppm "
          f"(min e/peak at equity idx {w_step})")
    print(f"SCORE: {score} pBTC = {score / PBTC:.6f}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
