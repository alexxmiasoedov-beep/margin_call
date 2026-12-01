"""Задержка публикации начисления фандинга в /fapi/v1/fundingRate после отметки T (лёгкая проба: ~20 запросов)."""
import json, time, urllib.request, urllib.error, datetime
UA = {"User-Agent": "research-script/1.0"}
WEB = "https://www.binance.com"
def get(url):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=20) as r:
            return json.loads(r.read())
    except Exception as e:
        return {"err": repr(e)}
H = 3600
now = time.time()
T = (int(now) // (4 * H) + 1) * 4 * H
info = get(WEB + "/fapi/v1/fundingInfo")
iv = {x["symbol"]: x.get("fundingIntervalHours") for x in info} if isinstance(info, list) else {}
four = sorted(s for s, h in iv.items() if h == 4 and s.endswith("USDT"))[:1]
one = sorted(s for s, h in iv.items() if h == 1 and s.endswith("USDT"))[:1]
syms = ["BTCUSDT"] + four + one
out = open("probe_fund_lag.out", "w")
def w(*a):
    print(*a, file=out, flush=True)
w("T", datetime.datetime.fromtimestamp(T, datetime.timezone.utc).isoformat(), "символы", syms, "интервалы", {s: iv.get(s, 8) for s in syms})
for off in (5, 20, 40, 61, 90, 150):
    wait = T + off - time.time()
    if wait > 0:
        time.sleep(wait)
    for s in syms:
        t0 = time.time()
        j = get(f"{WEB}/fapi/v1/fundingRate?symbol={s}&startTime={(T - 2 * 86400) * 1000}&endTime={T * 1000 + 999}&limit=1000")
        if isinstance(j, list) and j:
            last = int(j[-1]["fundingTime"])
            w(f"T+{t0 - T:6.1f} с {s}: записей {len(j)}, последняя fundingTime {last} (T{(last / 1000 - T):+.3f} с), ставка {j[-1]['fundingRate']}",
              "ЕСТЬ запись T" if last // 1000 == T else "записи T НЕТ")
        else:
            w(f"T+{t0 - T:6.1f} с {s}: {str(j)[:150]}")
        time.sleep(0.3)
# свеча, закрывшаяся в T, и OI на T - 1 ч
k = get(f"{WEB}/fapi/v1/klines?symbol=BTCUSDT&interval=15m&endTime={T * 1000 - 1}&limit=3")
w("klines:", [(int(x[0]) // 1000 - T, x[4]) for x in k] if isinstance(k, list) else k)
o = get(f"{WEB}/futures/data/openInterestHist?symbol=BTCUSDT&period=1h&endTime={(T - H) * 1000}&limit=2")
w("OI:", [(int(x['timestamp']) // 1000 - T) for x in o] if isinstance(o, list) else o)
w("готово")
