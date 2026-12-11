"""s305 — данные для Г9 и Г10 (s304): 15-мин свечи спотовых пар Binance к лире (BTC, ETH, XRP, SOL, TRX, USDT; архив
data.binance.vision) и часовые свечи Coinbase (BTC, ETH, SOL, XRP, USDT к USD; публичный API) за 09.2020–11.2026.
Выход: /home/user/mc_data/s305/try/<ПАРА>.npz (t — начало свечи, c, qv — оборот в лирах), cb/<ПРОДУКТ>.npz (t, c).
Запуск: python3 -I fetch.py"""
import io
import json
import os
import time
import urllib.error
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd

OUT = "/home/user/mc_data/s305"
UA = {"User-Agent": "research-script/1.0"}
MONTHS = [f"{y}-{m:02d}" for y in range(2020, 2027) for m in range(1, 13) if "2020-09" <= f"{y}-{m:02d}" <= "2026-11"]
T0, T1 = int(pd.Timestamp("2020-09-01", tz="UTC").timestamp()), int(pd.Timestamp("2026-12-01", tz="UTC").timestamp())


def get(url, tries=6):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code in (400, 404):
                return None
            time.sleep(2 + 3 * i)
        except Exception:
            time.sleep(2 + 3 * i)
    return None


def try_pair(p):
    path = f"{OUT}/try/{p}.npz"
    if os.path.exists(path):
        return p, -1

    def one(m):
        d = get(f"https://data.binance.vision/data/spot/monthly/klines/{p}/15m/{p}-15m-{m}.zip")
        if not d:
            return None
        raw = zipfile.ZipFile(io.BytesIO(d)).read(zipfile.ZipFile(io.BytesIO(d)).namelist()[0])
        return pd.read_csv(io.BytesIO(raw), header=(0 if not raw[:1].isdigit() else None), usecols=[0, 4, 7]).values.astype(float)
    with ThreadPoolExecutor(6) as ex:
        parts = [x for x in ex.map(one, MONTHS) if x is not None and len(x)]
    a = np.concatenate(parts) if parts else np.zeros((0, 3))
    t = a[:, 0].astype(np.int64); t = np.where(t > 10 ** 14, t // 1000, t) // 1000
    o = np.argsort(t, kind="stable"); t, a = t[o], a[o]; keep = np.r_[True, np.diff(t) > 0] if len(t) else np.zeros(0, bool)
    os.makedirs(f"{OUT}/try", exist_ok=True)
    np.savez_compressed(path, t=t[keep], c=a[keep, 1], qv=a[keep, 2])
    return p, int(keep.sum())


def cb_product(p):
    path = f"{OUT}/cb/{p}.npz"
    if os.path.exists(path):
        return p, -1
    rows, end = {}, T1
    while end > T0:
        start = max(T0, end - 300 * 3600)
        d = get(f"https://api.exchange.coinbase.com/products/{p}/candles?granularity=3600&start="
                f"{pd.Timestamp(start, unit='s'):%Y-%m-%dT%H:%M:%SZ}&end={pd.Timestamp(end, unit='s'):%Y-%m-%dT%H:%M:%SZ}")
        if d:
            for x in json.loads(d):
                rows[int(x[0])] = float(x[4])
        end = start
        time.sleep(0.15)
    t = np.array(sorted(rows), np.int64)
    os.makedirs(f"{OUT}/cb", exist_ok=True)
    np.savez_compressed(path, t=t, c=np.array([rows[k] for k in t]))
    return p, len(t)


if __name__ == "__main__":
    t0 = time.time()
    for p, n in map(try_pair, ["BTCTRY", "ETHTRY", "XRPTRY", "SOLTRY", "TRXTRY", "USDTTRY"]):
        print(f"{p}: свечей {n}, {time.time() - t0:.0f} с", flush=True)
    with ThreadPoolExecutor(2) as ex:
        for p, n in ex.map(cb_product, ["BTC-USD", "ETH-USD", "SOL-USD", "XRP-USD", "USDT-USD"]):
            print(f"{p}: часов {n}, {time.time() - t0:.0f} с", flush=True)
