"""Fetch public 15m klines for ETH/BTC, SOL/BTC, RAY/BTC from Binance's
public market-data host (data-api.binance.vision — no key, no account)
for the practice window 2026-12-01T00:00Z .. 2026-12-04T00:00Z (288 steps),
and write the 864 protocol lines (ETH, SOL, RAY per step) as JSONL.

Prices are converted to integer pBTC strings (price * 10^12, truncated),
exactly the unit the btc-ledger/v1 harness uses. t is the nominal candle
close (open + 15 min). volume is always "0".

This data is an independent public-market proxy for make.fun's own
recorder data: same market move, same window, but a different venue and
sampling, so scores will be close to — not bit-identical with — the
original practice run.
"""
import json
import math
import os
import urllib.request
from datetime import datetime, timezone
from decimal import Decimal

OUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data")
os.makedirs(OUT_DIR, exist_ok=True)

START = datetime(2026, 12, 1, 0, 0, tzinfo=timezone.utc)
END = datetime(2026, 12, 4, 0, 0, tzinfo=timezone.utc)
START_MS = int(START.timestamp() * 1000)
END_MS = int(END.timestamp() * 1000)

SYMBOLS = {"ETH": "ETHBTC", "SOL": "SOLBTC", "RAY": "RAYBTC"}


def fetch(symbol):
    url = (
        "https://data-api.binance.vision/api/v3/klines"
        f"?symbol={symbol}&interval=15m&startTime={START_MS}&endTime={END_MS}&limit=1000"
    )
    req = urllib.request.Request(url, headers={"User-Agent": "btc-ledger-clean/1.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def fetch_ratio(base_usdt, quote_usdt):
    """RAY has no BTC pair on Binance spot: build RAY/BTC as the ratio of
    RAY/USDT over BTC/USDT closes, mirroring the harness's own definition
    (asset USD over BTC USD; high = asset high / BTC low, low = asset low /
    BTC high, the widest the ratio could have been)."""
    a = fetch(base_usdt)
    b = fetch(quote_usdt)
    a = [k for k in a if k[0] < END_MS]
    b = [k for k in b if k[0] < END_MS]
    assert len(a) == 288 and len(b) == 288, f"ratio legs: {len(a)}, {len(b)}"
    out = []
    for ka, kb in zip(a, b):
        assert ka[0] == kb[0]
        o = float(ka[1]) / float(kb[1])
        h = float(ka[2]) / float(kb[3])
        l = float(ka[3]) / float(kb[2])
        c = float(ka[4]) / float(kb[4])
        out.append([ka[0], f"{o:.10f}", f"{h:.10f}", f"{l:.10f}", f"{c:.10f}",
                    "0", ka[6], "0", 0, "0", "0", "0"])
    return out


def fetch_klines(asset):
    if asset == "RAY":
        return fetch_ratio("RAYUSDT", "BTCUSDT")
    return [k for k in fetch(SYMBOLS[asset]) if k[0] < END_MS]


def to_pbtc(price_str):
    # integer pBTC per whole unit, truncated
    return str(int(Decimal(price_str) * (10 ** 12)))


def chunk_returns(closes):
    # closes: list of float closes, 288 entries; 4 chunks of 72 steps
    out = []
    for k in range(4):
        lo = 72 * k
        hi = 72 * (k + 1) - 1
        base = closes[lo - 1] if lo > 0 else closes[0]
        out.append(closes[hi] / base - 1.0)
    return out


def lag1_autocorr(closes):
    import math as m
    lr = [m.log(closes[i] / closes[i - 1]) for i in range(1, len(closes))]
    mean = sum(lr) / len(lr)
    num = sum((lr[i] - mean) * (lr[i - 1] - mean) for i in range(1, len(lr)))
    den = sum((x - mean) ** 2 for x in lr)
    return num / den


all_closes = {}
lines = []
for asset in ["ETH", "SOL", "RAY"]:
    kl = fetch_klines(asset)
    assert len(kl) == 288, f"{asset}: got {len(kl)} klines, expected 288"
    assert kl[0][0] == START_MS, f"{asset}: first open {kl[0][0]} != {START_MS}"
    assert kl[-1][0] == END_MS - 900_000, f"{asset}: last open {kl[-1][0]}"
    closes = [float(k[4]) for k in kl]
    all_closes[asset] = closes
    print(f"{asset}: 288 klines, close[0]={closes[0]:.8f} close[-1]={closes[-1]:.8f}")
    ch = chunk_returns(closes)
    print(f"  chunk returns %: {[round(100 * x, 2) for x in ch]}"
          "  (orig practice fingerprints: ETH [-0.2,+0.5,-0.5,+9.4] "
          "SOL [-0.6,-0.2,-1.2,+9.3] RAY [-0.3,+1.1,-2.3,+11.7])")
    print(f"  lag-1 autocorr of log returns: {lag1_autocorr(closes):+.3f}"
          "  (orig: ETH -0.129 SOL -0.164 RAY +0.076)")
    for i, k in enumerate(kl):
        o, h, l, c = k[1], k[2], k[3], k[4]
        t_close = int(k[0]) + 900_000
        lines.append((i, asset, {
            "asset": asset,
            "t": t_close,
            "open": to_pbtc(o),
            "high": to_pbtc(h),
            "low": to_pbtc(l),
            "close": to_pbtc(c),
            "volume": "0",
        }))

# order: step-major, ETH, SOL, RAY within each step
lines.sort(key=lambda x: (x[0], ["ETH", "SOL", "RAY"].index(x[1])))
out_path = os.path.join(OUT_DIR, "practice-lines.jsonl")
with open(out_path, "w") as f:
    for _, _, obj in lines:
        f.write(json.dumps(obj, separators=(",", ":")) + "\n")
print(f"wrote {len(lines)} protocol lines -> {out_path}")
print("first line:", json.dumps(lines[0][2]))
print("last line: ", json.dumps(lines[-1][2]))
