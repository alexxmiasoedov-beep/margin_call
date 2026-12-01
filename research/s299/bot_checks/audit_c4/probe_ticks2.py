import json, time, urllib.request, urllib.error, urllib.parse, datetime, collections
UA = {"User-Agent": "research-script/1.0", "Accept": "application/json"}
def get(url):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=20) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        return {"err": e.code, "body": e.read()[:200]}
    except Exception as e:
        return {"err": repr(e)[:200]}
key = lambda x: (x["sequential_id"], x["timestamp"], x["trade_price"], x["trade_volume"], x["ask_bid"])
for ex, base in (("upbit", "https://api.upbit.com"), ("bithumb", "https://api.bithumb.com")):
    q = {"market": "KRW-BTC", "to": "00:30:00"}
    A = get(f"{base}/v1/trades/ticks?" + urllib.parse.urlencode(dict(q, count=200))); time.sleep(0.4)
    B1 = get(f"{base}/v1/trades/ticks?" + urllib.parse.urlencode(dict(q, count=100))); time.sleep(0.4)
    if not (isinstance(A, list) and isinstance(B1, list)):
        print(ex, A if not isinstance(A, list) else B1); continue
    B2 = get(f"{base}/v1/trades/ticks?" + urllib.parse.urlencode(dict(q, count=100, cursor=B1[-1]["sequential_id"]))); time.sleep(0.4)
    ka, kb = [key(x) for x in A], [key(x) for x in B1] + ([key(x) for x in B2] if isinstance(B2, list) else [])
    seqA = [x["sequential_id"] for x in A]
    dup_seq = sum(c - 1 for c in collections.Counter(seqA).values() if c > 1)
    dup_full = sum(c - 1 for c in collections.Counter(ka).values() if c > 1)
    txt = lambda x: f'{x["timestamp"]},{x["trade_price"]:.10g},{x["trade_volume"]:.10g},{"B" if x["ask_bid"] == "BID" else "A"}'
    dup_txt = sum(c - 1 for c in collections.Counter(txt(x) for x in A).values() if c > 1)
    print(f"{ex}: страница 200: строк {len(A)}, повторов sequential_id {dup_seq}, полностью одинаковых строк {dup_full}, одинаковых по тексту бота (время,цена,объём,сторона) {dup_txt}")
    print(f"   по убыванию sequential_id: {all(a >= b for a, b in zip(seqA, seqA[1:]))}; по убыванию времени: {all(a['timestamp'] >= b['timestamp'] for a, b in zip(A, A[1:]))}")
    ca, cb = collections.Counter(ka), collections.Counter(kb)
    print(f"   100 + курсор + 100: строк {len(kb)}; нет в постраничном, но есть в странице 200: {sum((ca - cb).values())}; лишних в постраничном: {sum((cb - ca).values())}")
    if isinstance(B2, list) and B2:
        print("   последняя строка стр.1:", key(B1[-1])[:2], "| первая строка стр.2:", key(B2[0])[:2], "| строк стр.2 с sequential_id >= курсора:", sum(x["sequential_id"] >= B1[-1]["sequential_id"] for x in B2))
    else:
        print("   стр.2:", B2)
