"""s309 — сделки опционов Deribit (BTC, ETH) с history.deribit.com без ключа → почасовой чистый поток тейкеров
по каждому опциону. Дилер (мейкер) берёт обратную сторону, позиция дилеров = −Σ потока тейкеров с первой сделки.
Берутся все сделки: обычные, блок-сделки, ноги комбо, ликвидации (все меняют позиции).
Файл суток: /home/user/mc_data/s309/drb/<CUR>/<YYYY-MM-DD>.csv.gz — «час (с),опцион,чистый поток (монет),число сделок,
IV последней сделки,индекс последней сделки». Прерванная выгрузка продолжается (готовые сутки пропускаются).
Запуск: python3 -I drb_pos.py [CUR ...] [--from YYYY-MM-DD] [--to YYYY-MM-DD] [--threads N]"""
import datetime as dt
import gzip
import json
import os
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor

UA = {"User-Agent": "research-script/1.0"}
OUT = "/home/user/mc_data/s309/drb"


def get(url, tries=10):
    for k in range(tries):
        try:
            return json.loads(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60).read())
        except Exception:
            time.sleep(min(60, 2 * (k + 1)))
    return None


def day(cur, d):
    fn = f"{OUT}/{cur}/{d}.csv.gz"
    if os.path.exists(fn):
        return 0
    st = int(dt.datetime.fromisoformat(d).replace(tzinfo=dt.timezone.utc).timestamp() * 1000)
    en = st + 86400_000
    cursor, seen, agg, req = st, set(), {}, 0
    while True:
        r = get(f"https://history.deribit.com/api/v2/public/get_last_trades_by_currency_and_time?currency={cur}"
                f"&kind=option&start_timestamp={cursor}&end_timestamp={en}&count=1000&sorting=asc&include_old=true")
        req += 1
        if r is None:
            return -1
        tr = r["result"]["trades"]
        new = [x for x in tr if x["trade_id"] not in seen]
        for x in new:
            seen.add(x["trade_id"])
            h = x["timestamp"] // 3600_000 * 3600
            k = (h, x["instrument_name"])
            a = agg.get(k)
            s = float(x["amount"]) * (1 if x["direction"] == "buy" else -1)
            if a is None:
                agg[k] = [s, 1, x.get("iv") or 0.0, x.get("index_price") or 0.0, x["timestamp"]]
            else:
                a[0] += s; a[1] += 1
                if x["timestamp"] >= a[4]:
                    a[2] = x.get("iv") or a[2]; a[3] = x.get("index_price") or a[3]; a[4] = x["timestamp"]
        if not r["result"].get("has_more") or not tr:
            break
        last = tr[-1]["timestamp"]
        cursor = last if new else last + 1
    os.makedirs(f"{OUT}/{cur}", exist_ok=True)
    tmp = fn + ".tmp"
    with gzip.open(tmp, "wt") as f:
        for (h, inst), a in sorted(agg.items()):
            f.write(f"{h},{inst},{a[0]:.6g},{a[1]},{a[2]:.4g},{a[3]:.8g}\n")
    os.replace(tmp, fn)
    return req


def main():
    a = sys.argv[1:]
    curs = [x for x in a if x.isalpha() and x.isupper()] or ["BTC", "ETH"]
    d0 = dt.date.fromisoformat(a[a.index("--from") + 1]) if "--from" in a else dt.date(2019, 10, 1)
    d1 = dt.date.fromisoformat(a[a.index("--to") + 1]) if "--to" in a else dt.date(2026, 12, 11)
    th = int(a[a.index("--threads") + 1]) if "--threads" in a else 8
    jobs = [(c, (d0 + dt.timedelta(k)).isoformat()) for k in range((d1 - d0).days) for c in curs]
    jobs = [j for j in jobs if not os.path.exists(f"{OUT}/{j[0]}/{j[1]}.csv.gz")]
    print("к выгрузке суток:", len(jobs), flush=True)
    t0, n, req, bad = time.time(), 0, 0, 0
    with ThreadPoolExecutor(th) as ex:
        for r in ex.map(lambda j: day(*j), jobs):
            n += 1
            if r < 0:
                bad += 1
            else:
                req += r
            if n % 100 == 0:
                print(f"{n}/{len(jobs)} суток, запросов {req}, сбоев {bad}, {time.time() - t0:.0f} с", flush=True)
    print(f"готово: {n} суток, запросов {req}, сбоев {bad}, {time.time() - t0:.0f} с", flush=True)


if __name__ == "__main__":
    main()
