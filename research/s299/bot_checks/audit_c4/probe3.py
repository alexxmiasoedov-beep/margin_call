import json, time, urllib.request, urllib.error, datetime, io, zipfile
UA = {"User-Agent": "research-script/1.0"}
def get(url, raw=False):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=40) as r:
            b = r.read()
            return r.status, (b if raw else json.loads(b))
    except urllib.error.HTTPError as e:
        return e.code, e.read()[:300]
    except Exception as e:
        return None, repr(e)
UTC = datetime.timezone.utc
f = lambda t: datetime.datetime.fromtimestamp(t, UTC).strftime("%m-%d %H:%M")
now = int(time.time()); H = 3600
day = datetime.datetime.fromtimestamp(now - 2 * 86400, UTC).strftime("%Y-%m-%d")
st, b = get(f"https://data.binance.vision/data/futures/um/daily/metrics/BTCUSDT/BTCUSDT-metrics-{day}.zip", raw=True)
print("архив", day, st, len(b) if isinstance(b, bytes) else b)
arch = {}
if st == 200:
    z = zipfile.ZipFile(io.BytesIO(b))
    lines = z.read(z.namelist()[0]).decode().splitlines()
    print(lines[0]); print(lines[1]); print(lines[2])
    for ln in lines[1:]:
        p = ln.split(",")
        t = int(datetime.datetime.strptime(p[0], "%Y-%m-%d %H:%M:%S").replace(tzinfo=UTC).timestamp())
        arch[t] = p[2:8]
    json.dump({str(k): v for k, v in arch.items()}, open("arch_btc.json", "w"))
    ts = sorted(arch)
    X = ts[len(ts)//2] // H * H            # отметка часа в середине суток
    print("строка архива на отметке часа", f(X), arch.get(X))
    base = "https://www.binance.com/futures/data"
    for path, per in (("openInterestHist", "1h"), ("openInterestHist", "5m"), ("topLongShortPositionRatio", "1h"), ("topLongShortPositionRatio", "5m"),
                      ("globalLongShortAccountRatio", "1h"), ("globalLongShortAccountRatio", "5m"), ("topLongShortAccountRatio", "5m"), ("takerlongshortRatio", "5m")):
        s2, j = get(f"{base}/{path}?symbol=BTCUSDT&period={per}&startTime={(X-900)*1000}&endTime={(X+900)*1000}&limit=20")
        if isinstance(j, list):
            for x in j:
                t = int(x["timestamp"]) // 1000
                if X - 600 <= t <= X + 300:
                    v = x.get("sumOpenInterest") or x.get("longShortRatio") or x.get("buySellRatio")
                    print(f"  API {path:28s} {per} ts {f(t)} → {v}" + (f" | OI$ {x.get('sumOpenInterestValue')}" if 'sumOpenInterestValue' in x else ""))
        else:
            print(path, per, s2, j)
        time.sleep(0.5)
    for dt in (-600, -300, 0, 300):
        print("  архив", f(X + dt), arch.get(X + dt))
    # taker: startTime == endTime, limit=1 — как в боте
    s3, j3 = get(f"{base}/takerlongshortRatio?symbol=BTCUSDT&period=5m&startTime={(X-300)*1000}&endTime={(X-300)*1000}&limit=1")
    print("taker start==end:", s3, j3)
