"""Перепроверка 🔝/👀: часовые свечи всех рынков к воне Upbit и Bithumb за 20.09.2024–20.10.2026 (свой загрузчик).
audit/kr1h/<биржа>/<рынок>.npz: t (начало часа, с), c (закрытие, воны), v (оборот часа, воны). Повторный запуск продолжает.
Запуск: python3 -I kr_bulk.py <upbit|bithumb>"""
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

import numpy as np
import pandas as pd

D = "/home/user/mc_data/audit/kr1h"
UA = {"User-Agent": "research-script/1.0"}
API = {"upbit": "https://api.upbit.com", "bithumb": "https://api.bithumb.com"}
T0 = int(pd.Timestamp("2024-09-20", tz="UTC").timestamp())
T1 = int(pd.Timestamp("2026-10-20", tz="UTC").timestamp())
GAP = 1 / 6.0


def http(url):
    for i in range(8):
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


def to_param(ex, T):
    if ex == "upbit":
        return pd.Timestamp(T, unit="s").strftime("%Y-%m-%dT%H:%M:%SZ")
    return (pd.Timestamp(T, unit="s") + pd.Timedelta(hours=9)).strftime("%Y-%m-%d %H:%M:%S")


import threading
from concurrent.futures import ThreadPoolExecutor
RATE = {"upbit": 5.0, "bithumb": 14.0}
_lk = threading.Lock()
_last = [0.0]


def market(ex, m):
    p = f"{D}/{ex}/{m}.npz"
    if os.path.exists(p):
        return -1
    rows, to = {}, T1
    while to > T0:
        with _lk:
            w = _last[0] + 1.0 / RATE[ex] - time.time()
            if w > 0:
                time.sleep(w)
            _last[0] = time.time()
        j = http(f"{API[ex]}/v1/candles/minutes/60?{urllib.parse.urlencode(dict(market=m, to=to_param(ex, to), count=200))}")
        if not isinstance(j, list) or not j:
            break
        ts = []
        for x in j:
            if isinstance(x, dict) and "candle_date_time_utc" in x:
                st = int(pd.Timestamp(x["candle_date_time_utc"], tz="UTC").timestamp())
                rows[st] = (float(x["trade_price"]), float(x["candle_acc_trade_price"])); ts.append(st)
        if not ts or min(ts) >= to or len(j) < 200:
            break
        to = min(ts)
    t = np.array(sorted(k for k in rows if T0 <= k < T1), np.int64)
    np.savez_compressed(p + ".tmp.npz", t=t, c=np.array([rows[k][0] for k in t]), v=np.array([rows[k][1] for k in t]))
    os.replace(p + ".tmp.npz", p)
    return len(t)


if __name__ == "__main__":
    ex = sys.argv[1]
    allm = http(f"{API[ex]}/v1/market/all")
    ms = sorted(str(x["market"]) for x in allm if str(x.get("market", "")).startswith("KRW-"))
    if len(sys.argv) > 2 and sys.argv[2] == "rev":         # второй процесс — с конца списка, навстречу первому
        ms = ms[::-1]; RATE[ex] = float(sys.argv[3]) if len(sys.argv) > 3 else RATE[ex]
    print(ex, "рынков к воне:", len(ms), flush=True)
    t0 = time.time()
    with ThreadPoolExecutor(6 if ex == "upbit" else 16) as pool:
        for i, n in enumerate(pool.map(lambda m: market(ex, m), ms)):
            if i % 20 == 0:
                print(f"  {i}/{len(ms)} часов {n}, {time.time() - t0:.0f} с", flush=True)
    print(f"готово {ex} за {time.time() - t0:.0f} с", flush=True)
