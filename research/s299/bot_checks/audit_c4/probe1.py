import json, time, urllib.request, datetime
UA = {"User-Agent": "research-script/1.0"}
def get(url):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
            return json.loads(r.read())
    except Exception as e:
        return {"err": repr(e)}
now = int(time.time()); H = 3600
T1 = now // H * H - H
a0 = now - 30 * 86400 + 300
f = lambda t: datetime.datetime.fromtimestamp(t, datetime.timezone.utc).strftime("%m-%d %H:%M")
print("now", f(now), "T1", f(T1), "a0", f(a0))
base = "https://www.binance.com/futures/data"
for path in ("openInterestHist", "topLongShortPositionRatio", "globalLongShortAccountRatio"):
    j = get(f"{base}/{path}?symbol=BTCUSDT&period=1h&startTime={a0*1000}&endTime={T1*1000}&limit=5")
    if isinstance(j, list):
        print(path, "rows", len(j), [f(int(x["timestamp"])//1000) for x in j])
        print("  sample", j[0])
    else:
        print(path, j)
    time.sleep(0.5)
