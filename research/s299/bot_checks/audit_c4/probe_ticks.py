import json, time, urllib.request, urllib.error, urllib.parse, datetime
UA = {"User-Agent": "research-script/1.0", "Accept": "application/json"}
UTC = datetime.timezone.utc
def get(url):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=20) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, e.read()[:200]
    except Exception as e:
        return None, repr(e)[:200]
f = lambda ms: datetime.datetime.fromtimestamp(ms / 1000, UTC).strftime("%m-%d %H:%M:%S UTC")
print("сейчас", datetime.datetime.now(UTC).strftime("%m-%d %H:%M:%S UTC"))
for ex, base in (("upbit", "https://api.upbit.com"), ("bithumb", "https://api.bithumb.com")):
    for name, q in (("последние", {"market": "KRW-BTC", "count": 2}),
                    ("to=00:30:00", {"market": "KRW-BTC", "count": 2, "to": "00:30:00"}),
                    ("to=23:59:59,daysAgo=1", {"market": "KRW-BTC", "count": 2, "to": "23:59:59", "daysAgo": 1}),
                    ("to=20:00:00 (позже «сейчас» по UTC, раньше по… )", {"market": "KRW-BTC", "count": 2, "to": "20:00:00"})):
        s, j = get(f"{base}/v1/trades/ticks?" + urllib.parse.urlencode(q))
        if isinstance(j, list):
            print(ex, name, "→", s, [(f(int(x["timestamp"])), x.get("trade_date_utc"), x.get("trade_time_utc"), x.get("ask_bid"), x.get("sequential_id")) for x in j])
            if name == "последние" and j:
                print("   ключи:", sorted(j[0].keys()))
        else:
            print(ex, name, "→", s, j)
        time.sleep(0.4)
