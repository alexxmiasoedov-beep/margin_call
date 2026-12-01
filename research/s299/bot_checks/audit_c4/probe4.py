import json, time, urllib.request, urllib.error, datetime
UA = {"User-Agent": "research-script/1.0"}
def get(url):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=40) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, e.read()[:300]
    except Exception as e:
        return None, repr(e)
UTC = datetime.timezone.utc
f = lambda t: datetime.datetime.fromtimestamp(t, UTC).strftime("%m-%d %H:%M:%S")
now = int(time.time()); H = 3600
base = "https://www.binance.com/futures/data"
T = now // (4 * H) * (4 * H)          # последняя отметка сетки 4 ч
for sym in ("BTCUSDT", "DOGEUSDT"):
    for T1 in (T - H, T - 5 * H):
        s, j = get(f"{base}/takerlongshortRatio?symbol={sym}&period=5m&startTime={(T1-300)*1000}&endTime={(T1-300)*1000}&limit=1")
        got = [(f(int(x['timestamp'])//1000), x['buySellRatio']) for x in j] if isinstance(j, list) else j
        print(sym, "T1", f(T1), "хотим строку", f(T1 - 300), "| start=end=T1-300 →", s, got,
              "СОВПАЛО" if isinstance(j, list) and j and int(j[0]['timestamp'])//1000 == T1 - 300 else "НЕ СОВПАЛО")
        time.sleep(0.5)
T1 = T - H
for a, b, lim, name in (((T1-300)*1000, T1*1000, 1, "start=T1-300,end=T1,limit=1"),
                        ((T1-300)*1000, T1*1000 - 1, 5, "start=T1-300,end=T1-1ms,limit=5"),
                        ((T1-300)*1000, (T1-300)*1000 + 1, 5, "start=T1-300,end=T1-300+1ms,limit=5"),
                        ((T1-600)*1000, T1*1000, 5, "start=T1-600,end=T1,limit=5")):
    s, j = get(f"{base}/takerlongshortRatio?symbol=BTCUSDT&period=5m&startTime={a}&endTime={b}&limit={lim}")
    print(name, "→", s, [(f(int(x['timestamp'])//1000), x['buySellRatio']) for x in j] if isinstance(j, list) else j)
    time.sleep(0.5)
# для сравнения: OI с start=end
s, j = get(f"{base}/openInterestHist?symbol=BTCUSDT&period=1h&startTime={T1*1000}&endTime={T1*1000}&limit=1")
print("OI start=end=T1 →", s, [(f(int(x['timestamp'])//1000)) for x in j] if isinstance(j, list) else j)
