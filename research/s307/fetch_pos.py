"""s307 — данные позиций для мажоров: дневные архивы metrics Binance USDT-M (5-мин строки: открытый интерес, лонг/шорт
топ-трейдеров по счетам и позициям, всех счетов, отношение объёмов тейкеров) по BTC, ETH, XRP, SOL, TRX и индекс
волатильности Deribit DVOL (BTC, ETH, по часам). Выход: /home/user/mc_data/s307/met_<МОНЕТА>.npz, dvol_<МОНЕТА>.npz.
Повторный запуск продолжает. Запуск: python3 -I fetch_pos.py"""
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

OUT = "/home/user/mc_data/s307"
UA = {"User-Agent": "research-script/1.0"}
COLS = ["sum_open_interest", "sum_open_interest_value", "count_toptrader_long_short_ratio",
        "sum_toptrader_long_short_ratio", "count_long_short_ratio", "sum_taker_long_short_vol_ratio"]


def get(url):
    for i in range(6):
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


def metrics(c):
    p = f"{OUT}/met_{c}.npz"
    if os.path.exists(p):
        return c, -1
    days = pd.date_range("2021-06-01", "2026-11-30", freq="D").strftime("%Y-%m-%d")

    def one(d):
        z = get(f"https://data.binance.vision/data/futures/um/daily/metrics/{c}USDT/{c}USDT-metrics-{d}.zip")
        if not z:
            return None
        zf = zipfile.ZipFile(io.BytesIO(z))
        x = pd.read_csv(io.BytesIO(zf.read(zf.namelist()[0])))
        x["t"] = pd.to_datetime(x["create_time"]).astype("datetime64[s]").astype("int64")   # секунды при любом разрешении
        return x[["t"] + [k for k in COLS if k in x.columns]]
    with ThreadPoolExecutor(16) as ex:
        parts = [x for x in ex.map(one, days) if x is not None and len(x)]
    X = pd.concat(parts).sort_values("t").drop_duplicates("t")
    np.savez_compressed(p, t=X.t.to_numpy(np.int64), **{k: X[k].to_numpy(float) for k in COLS if k in X.columns})
    return c, len(X)


def dvol(c):
    p = f"{OUT}/dvol_{c}.npz"
    if os.path.exists(p):
        return c, -1
    rows, end = {}, int(pd.Timestamp("2026-12-01", tz="UTC").timestamp() * 1000)
    start0 = int(pd.Timestamp("2021-03-01", tz="UTC").timestamp() * 1000)
    while end > start0:
        st = max(start0, end - 1000 * 3600 * 1000)
        d = get(f"https://www.deribit.com/api/v2/public/get_volatility_index_data?currency={c}&start_timestamp={st}"
                f"&end_timestamp={end}&resolution=3600")
        data = (json.loads(d).get("result") or {}).get("data") if d else None
        for x in data or []:
            rows[int(x[0]) // 1000] = float(x[4])               # [время, open, high, low, close]
        end = st
        time.sleep(0.2)
    t = np.array(sorted(rows), np.int64)
    np.savez_compressed(p, t=t, c=np.array([rows[k] for k in t]))
    return c, len(t)


if __name__ == "__main__":
    t0 = time.time()
    for c, n in map(dvol, ["BTC", "ETH"]):
        print(f"DVOL {c}: часов {n}, {time.time() - t0:.0f} с", flush=True)
    for c, n in map(metrics, ["BTC", "ETH", "XRP", "SOL", "TRX"]):
        print(f"metrics {c}: строк {n}, {time.time() - t0:.0f} с", flush=True)
