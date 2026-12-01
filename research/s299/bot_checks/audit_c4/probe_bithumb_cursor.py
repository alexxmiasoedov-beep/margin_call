"""Bithumb: сколько сделок теряет листание cursor = sequential_id последней строки (как в боте) в окне 20 мин вокруг
00:00 по Сеулу. Эталон — листание с cursor = id + 1 (группа сделок с одним id приходит целиком) и подсчёт по наибольшей
кратности id на странице."""
import json, time, urllib.request, urllib.parse, collections, datetime
UA = {"User-Agent": "research-script/1.0", "Accept": "application/json"}
def get(q):
    time.sleep(0.25)
    with urllib.request.urlopen(urllib.request.Request("https://api.bithumb.com/v1/trades/ticks?" + urllib.parse.urlencode(q), headers=UA), timeout=20) as r:
        return json.loads(r.read())
import sys
MK = "KRW-" + (sys.argv[1] if len(sys.argv) > 1 else "BTC")
now = time.time(); D = 86400
mid = int((now + 9 * 3600) // D * D) - 9 * 3600            # сегодня 00:00 по Сеулу
a, b = mid - 600, mid + 600
q0 = {"market": MK, "count": 500, "to": "00:10:00"}
def crawl(inclusive):
    pages, cur, n = [], None, 0
    while n < 12:
        q = dict(q0);
        if cur: q["cursor"] = cur
        p = get(q); n += 1
        if not p: break
        pages.append(p)
        if min(x["timestamp"] for x in p) < a * 1000 or len(p) < 500: break
        cur = p[-1]["sequential_id"] + (1 if inclusive else 0)
    return pages
bot = crawl(False); ref = crawl(True)
def count(pages, mode):
    c = collections.Counter()
    for p in pages:
        pc = collections.Counter(x["sequential_id"] for x in p if a * 1000 <= x["timestamp"] <= b * 1000)
        for k, v in pc.items():
            c[k] = max(c[k], v) if mode == "max" else c[k] + v
    return c
cb = count(bot, "sum"); cr = count(ref, "max")
print(f"{MK}: страниц как у бота {len(bot)}, сделок в окне {sum(cb.values())}; эталон: страниц {len(ref)}, сделок {sum(cr.values())}; "
      f"потеряно на границах страниц {sum(cr.values()) - sum(cb.values())} ({(sum(cr.values()) - sum(cb.values())) / sum(cr.values()):.2%}); "
      f"id с недобором: {sum(1 for k in cr if cr[k] > cb.get(k, 0))}")
