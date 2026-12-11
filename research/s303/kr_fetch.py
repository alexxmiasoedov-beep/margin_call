"""s303 — часовые свечи KRW-BTC, ETH, XRP, SOL, TRX на Upbit и Bithumb за 09.2020–11.2026 (API бирж, без ключа).
Выход: /home/user/mc_data/s303/kr/<биржа>/KRW-<монета>.npz: t (начало часа UTC, с), c (закрытие, воны), v (оборот, воны).
Повторный запуск продолжает. Запуск: python3 -I kr_fetch.py"""
import json
import os
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd

OUT = "/home/user/mc_data/s303/kr"
UA = {"User-Agent": "research-script/1.0"}
API = {"upbit": "https://api.upbit.com", "bithumb": "https://api.bithumb.com"}
RATE = {"upbit": 5.0, "bithumb": 10.0}
T0 = int(pd.Timestamp("2020-08-25", tz="UTC").timestamp()); T1 = int(pd.Timestamp("2026-12-01", tz="UTC").timestamp())
_lk = {e: threading.Lock() for e in API}; _last = {e: 0.0 for e in API}


def to_param(ex, T):
    if ex == "upbit":
        return pd.Timestamp(T, unit="s").strftime("%Y-%m-%dT%H:%M:%SZ")
    return (pd.Timestamp(T, unit="s") + pd.Timedelta(hours=9)).strftime("%Y-%m-%d %H:%M:%S")


def http(ex, url):
    for i in range(8):
        with _lk[ex]:
            w = _last[ex] + 1 / RATE[ex] - time.time()
            if w > 0:
                time.sleep(w)
            _last[ex] = time.time()
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code in (400, 404):
                return None
            time.sleep(1 + 2 * i)
        except Exception:
            time.sleep(1 + 2 * i)
    raise RuntimeError(url)


def market(ex, m):
    p = f"{OUT}/{ex}/{m}.npz"
    if os.path.exists(p):
        return ex, m, -1
    rows, to = {}, T1
    while to > T0:
        j = http(ex, f"{API[ex]}/v1/candles/minutes/60?{urllib.parse.urlencode(dict(market=m, to=to_param(ex, to), count=200))}")
        if not isinstance(j, list) or not j:
            break
        tt = []
        for x in j:
            if isinstance(x, dict) and "candle_date_time_utc" in x:
                st = int(pd.Timestamp(x["candle_date_time_utc"], tz="UTC").timestamp())
                rows[st] = (float(x["trade_price"]), float(x["candle_acc_trade_price"])); tt.append(st)
        if not tt or min(tt) >= to:
            break
        to = min(tt)
        if len(j) < 200:
            break
    t = np.array(sorted(k for k in rows if T0 <= k < T1), np.int64)
    os.makedirs(f"{OUT}/{ex}", exist_ok=True)
    np.savez_compressed(p, t=t, c=np.array([rows[k][0] for k in t]), v=np.array([rows[k][1] for k in t]))
    return ex, m, len(t)


if __name__ == "__main__":
    jobs = [(ex, f"KRW-{c}") for ex in API for c in ("BTC", "ETH", "XRP", "SOL", "TRX")]
    t0 = time.time()
    with ThreadPoolExecutor(4) as pool:
        for ex, m, n in pool.map(lambda a: market(*a), jobs):
            p = f"{OUT}/{ex}/{m}.npz"
            z = np.load(p) if n != 0 else None
            first = pd.Timestamp(int(z["t"][0]), unit="s").strftime("%Y-%m-%d") if z is not None and len(z["t"]) else "—"
            print(f"{ex} {m}: часов {len(z['t']) if z is not None else 0}, с {first}; {time.time() - t0:.0f} с", flush=True)
