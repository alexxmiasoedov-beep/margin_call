import json, time, urllib.request, urllib.error, urllib.parse, datetime, collections
UA = {"User-Agent": "research-script/1.0", "Accept": "application/json"}
def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=20) as r:
        return json.loads(r.read())
txt = lambda x: f'{x["timestamp"]},{x["trade_price"]:.10g},{x["trade_volume"]:.10g},{"B" if x["ask_bid"] == "BID" else "A"}'
out = {}
for ex, base in (("upbit", "https://api.upbit.com"), ("bithumb", "https://api.bithumb.com")):
    for mk in ("KRW-BTC", "KRW-XRP"):
        A = get(f"{base}/v1/trades/ticks?" + urllib.parse.urlencode({"market": mk, "to": "00:30:00", "count": 500})); time.sleep(0.4)
        out[f"{ex}_{mk}"] = A
        c = collections.Counter(txt(x) for x in A)
        dup = sum(v - 1 for v in c.values() if v > 1)
        seq = collections.Counter(x["sequential_id"] for x in A)
        vol = sum(x["trade_volume"] for x in A); vol_set = sum(float(r.split(",")[2]) for r in set(txt(x) for x in A))
        print(f"{ex} {mk}: строк {len(A)}, после set() бота осталось {len(c)} (потеряно {dup}, {dup / len(A):.1%}); объём {vol:.6g} → {vol_set:.6g} ({vol_set / vol - 1:+.1%}); "
              f"sequential_id: уникальных {len(seq)}, наибольшая группа с одним id {max(seq.values())}")
        ex_rows = [k for k, v in c.items() if v > 1][:2]
        for k in ex_rows:
            print("    пример одинаковых строк:", k, "×", c[k], "| sequential_id:", [x["sequential_id"] for x in A if txt(x) == k][:4])
        if ex == "bithumb":
            ids = [x["sequential_id"] for x in A]
            print("    sequential_id == timestamp*10000:", sum(x["sequential_id"] == x["timestamp"] * 10000 for x in A), "из", len(A),
                  "| последняя группа страницы (тот же id, что у последней строки):", ids.count(ids[-1]))
json.dump(out, open("ticks_sample.json", "w"))
