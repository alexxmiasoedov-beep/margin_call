"""Перепроверка 🇰🇷: оборот рынка к воне на Upbit и Bithumb за 4 закрытые 15-мин свечи до T (как scanner._kr_volume)
для пампов из audit/sp_trades_<P>.pkl. Кэш audit/kr_q.jsonl: {"ex","m","T","krw"} (krw = −1 — рынка нет).
Курс — суточные свечи KRW-USDT и KRW-BTC той же биржи (audit/kr_fx_<биржа>.json). Запуск: python3 -I kr_pump.py P3"""
import json
import os
import re
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

import pandas as pd

D = "/home/user/mc_data/audit"
CACHE = f"{D}/kr_q.jsonl"
UA = {"User-Agent": "research-script/1.0"}
API = {"upbit": "https://api.upbit.com", "bithumb": "https://api.bithumb.com"}
RATE = {"upbit": 4.0, "bithumb": 10.0}
_lock = {e: threading.Lock() for e in API}
_last = {e: 0.0 for e in API}
_w = threading.Lock()


def to_param(ex, T):
    if ex == "upbit":
        return pd.Timestamp(T, unit="s").strftime("%Y-%m-%dT%H:%M:%SZ")
    return (pd.Timestamp(T, unit="s") + pd.Timedelta(hours=9)).strftime("%Y-%m-%d %H:%M:%S")


def http(ex, path, q):
    url = f"{API[ex]}{path}?{urllib.parse.urlencode(q)}"
    for i in range(8):
        with _lock[ex]:
            w = _last[ex] + 1.0 / RATE[ex] - time.time()
            if w > 0:
                time.sleep(w)
            _last[ex] = time.time()
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
                j = json.load(r)
            return None if isinstance(j, dict) else j
        except urllib.error.HTTPError as e:
            if e.code in (400, 404):
                return None
            time.sleep(1 + 2 * i)
        except Exception:
            time.sleep(1 + 2 * i)
    raise RuntimeError(url)


def fx_daily(ex):
    """Суточные закрытия KRW-USDT и KRW-BTC: {рынок: {начало суток UTC: закрытие}} с 09.2020."""
    p = f"{D}/kr_fx_{ex}.json"
    if os.path.exists(p):
        return json.load(open(p))
    out = {}
    for m in ("KRW-USDT", "KRW-BTC"):
        rows, to = {}, int(pd.Timestamp("2026-10-25", tz="UTC").timestamp())
        while to > int(pd.Timestamp("2020-09-01", tz="UTC").timestamp()):
            j = http(ex, "/v1/candles/days", dict(market=m, to=to_param(ex, to), count=200))
            if not j:
                break
            ts = []
            for x in j:
                st = int(pd.Timestamp(x["candle_date_time_utc"], tz="UTC").timestamp())
                rows[str(st)] = float(x["trade_price"]); ts.append(st)
            if min(ts) >= to or len(j) < 200:
                break
            to = min(ts)
        out[m] = rows
    json.dump(out, open(p, "w"))
    return out


def main(per):
    X = pd.read_pickle(f"{D}/sp_trades_{per}.pkl")[["s", "T"]].copy()
    X["coin"] = [re.sub(r"^(1000000|100000|10000|1000)", "", s) for s in X.s]
    mk = {}
    for ex in API:
        j = http(ex, "/v1/market/all", {})
        mk[ex] = {str(x["market"])[4:] for x in j if str(x.get("market", "")).startswith("KRW-")}
        fx_daily(ex)
    done = set()
    if os.path.exists(CACHE):
        for ln in open(CACHE):
            d = json.loads(ln); done.add((d["ex"], d["m"], d["T"]))
    jobs = [(ex, f"KRW-{r.coin}", int(r.T)) for ex in API for r in X.itertuples() if r.coin in mk[ex]]
    jobs = [j for j in jobs if j not in done]
    print(per, "пампов", len(X), "с рынком к воне сейчас: Upbit", sum(c in mk["upbit"] for c in X.coin), "Bithumb",
          sum(c in mk["bithumb"] for c in X.coin), "запросов", len(jobs), flush=True)
    fo = open(CACHE, "a")

    def job(a):
        ex, m, T = a
        j = http(ex, "/v1/candles/minutes/15", dict(market=m, to=to_param(ex, T), count=4))
        if j is None:
            krw = -1.0
        else:
            krw = sum(float(x["candle_acc_trade_price"]) for x in j
                      if T - 3600 <= int(pd.Timestamp(x["candle_date_time_utc"], tz="UTC").timestamp()) < T)
        with _w:
            fo.write(json.dumps(dict(ex=ex, m=m, T=T, krw=krw)) + "\n"); fo.flush()

    t0 = time.time()
    with ThreadPoolExecutor(8) as pool:
        for i, _ in enumerate(pool.map(job, jobs)):
            if i % 2000 == 0:
                print(f"  {i}/{len(jobs)} {time.time() - t0:.0f} с", flush=True)
    print(f"готово {per} за {time.time() - t0:.0f} с", flush=True)


if __name__ == "__main__":
    main(sys.argv[1])
