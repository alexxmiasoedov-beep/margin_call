import json, time, urllib.request, urllib.error, datetime, collections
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
T = now // (4 * H) * (4 * H)
B = "https://www.binance.com/bapi/margin/v1/public/margin/vip/spec/history-interest-rate"
for asset in ("BTC", "DOGE", "1000000MOG", "MOG", "SATS", "1000SATS"):
    s, j = get(f"{B}?asset={asset}&vipLevel=0&startTime={(T - 31 * 86400) * 1000}&endTime={T * 1000}")
    if isinstance(j, dict) and isinstance(j.get("data"), list):
        d = sorted((int(x["timestamp"]) // 1000, x["dailyInterestRate"]) for x in j["data"])
        print(asset, s, "success", j.get("success"), "записей", len(d), (f(d[0][0]), f(d[-1][0])) if d else "", "T", f(T),
              "| пример", j["data"][0] if j["data"] else None)
        if d:
            hod = collections.Counter((t % 86400) // 3600 for t, _ in d)
            print("   в 00:00:", hod[0], "| не на отметке часа:", sum(1 for t, _ in d if t % 3600), "| последние 3:", [(f(t), r) for t, r in d[-3:]])
    else:
        print(asset, s, str(j)[:200])
    time.sleep(0.6)
