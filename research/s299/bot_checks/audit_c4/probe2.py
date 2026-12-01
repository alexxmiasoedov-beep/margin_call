import json, time, urllib.request, urllib.error, datetime
UA = {"User-Agent": "research-script/1.0"}
def get(url):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, e.read()[:300]
    except Exception as e:
        return None, repr(e)
now = int(time.time()); H = 3600
T1 = now // H * H - H
a0 = now - 30 * 86400 + 300
f = lambda t: datetime.datetime.fromtimestamp(t, datetime.timezone.utc).strftime("%m-%d %H:%M")
base = "https://www.binance.com/futures/data"
# 1) как в боте: первая страница limit=500
st, j = get(f"{base}/openInterestHist?symbol=BTCUSDT&period=1h&startTime={a0*1000}&endTime={T1*1000}&limit=500")
print("page1", st, len(j) if isinstance(j, list) else j, f(int(j[0]["timestamp"])//1000), "→", f(int(j[-1]["timestamp"])//1000))
start = int(j[-1]["timestamp"]) // 1000 + 1
time.sleep(0.6)
# 2) вторая страница как в боте: startTime > endTime
st2, j2 = get(f"{base}/openInterestHist?symbol=BTCUSDT&period=1h&startTime={start*1000}&endTime={T1*1000}&limit=500")
print("page2 (startTime > endTime):", st2, (len(j2) if isinstance(j2, list) else j2))
time.sleep(0.6)
for path in ("topLongShortPositionRatio", "globalLongShortAccountRatio"):
    st3, j3 = get(f"{base}/{path}?symbol=BTCUSDT&period=1h&startTime={start*1000}&endTime={T1*1000}&limit=500")
    print(path, "page2:", st3, (len(j3) if isinstance(j3, list) else j3))
    time.sleep(0.6)
# 3) только startTime
st4, j4 = get(f"{base}/openInterestHist?symbol=BTCUSDT&period=1h&startTime={a0*1000}&limit=5")
print("only startTime:", st4, [f(int(x["timestamp"])//1000) for x in j4] if isinstance(j4, list) else j4)
time.sleep(0.6)
# 4) сколько всего доступно: endTime = page1[0]-1
e2 = int(j[0]["timestamp"]) - 1
st5, j5 = get(f"{base}/openInterestHist?symbol=BTCUSDT&period=1h&startTime={a0*1000}&endTime={e2}&limit=500")
print("older page:", st5, len(j5) if isinstance(j5, list) else j5, (f(int(j5[0]["timestamp"])//1000), f(int(j5[-1]["timestamp"])//1000)) if isinstance(j5, list) and j5 else "")
