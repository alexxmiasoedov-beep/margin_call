"""s303 — единый ряд по мажорам: 15-мин свечи (t — начало свечи, с; o h l c; qv — оборот $; tb — покупки тейкеров $)
и фандинг (время, ставка) Binance USDT-M за 09.2020–11.2026. Источники: /home/user/mc_data/audit/k15 (до 10.2024),
audit/k15_p3 (10.2024–18.10.2026), архив data.binance.vision за 10–11.2026; фандинг — audit/fund, s2/fund2y.pkl,
архив за 10–11.2026. Выход: /home/user/mc_data/s303/<МОНЕТА>.npz. Запуск: python3 -I data.py"""
import io
import os
import pickle
import time
import urllib.request
import zipfile

import numpy as np
import pandas as pd

D = "/home/user/mc_data"
OUT = f"{D}/s303"
COINS = ["BTC", "ETH", "XRP", "SOL", "TRX"]
LATE = ["2026-10", "2026-11"]
UA = {"User-Agent": "research-script/1.0"}


def get_zip(url):
    for i in range(5):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r:
                z = zipfile.ZipFile(io.BytesIO(r.read()))
            raw = z.read(z.namelist()[0])
            return pd.read_csv(io.BytesIO(raw), header=(0 if not raw[:1].isdigit() else None))
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
        except Exception:
            pass
        time.sleep(2 + 3 * i)
    raise RuntimeError(url)


def main():
    F2 = pickle.load(open(f"{D}/s2/fund2y.pkl", "rb"))
    for c in COINS:
        parts = []
        for d in ("audit/k15", "audit/k15_p3"):
            z = np.load(f"{D}/{d}/{c}USDT.npz")
            tb = z["tb"] if "tb" in z else np.zeros(len(z["t"]))
            parts.append(pd.DataFrame(dict(t=z["t"].astype(np.int64), o=z["o"], h=z["h"], l=z["l"], c=z["c"], qv=z["qv"], tb=tb)))
        for m in LATE:
            x = get_zip(f"https://data.binance.vision/data/futures/um/monthly/klines/{c}USDT/15m/{c}USDT-15m-{m}.zip")
            if x is None:
                print(c, m, "свечей нет в архиве"); continue
            x = x.iloc[:, [0, 1, 2, 3, 4, 7, 10]].astype(float)
            x.columns = ["t", "o", "h", "l", "c", "qv", "tb"]
            x["t"] = (x["t"] // 1000).astype(np.int64)
            parts.append(x)
        k = pd.concat(parts).sort_values("t").drop_duplicates("t", keep="last")
        k = k[k.qv > 0].reset_index(drop=True)
        fr = [np.load(f"{D}/audit/fund/{c}USDT.npy")]
        f2 = np.asarray(F2[c]); fr.append(np.c_[f2[:, 0], f2[:, 2]])
        for m in ["2026-09"] + LATE:
            x = get_zip(f"https://data.binance.vision/data/futures/um/monthly/fundingRate/{c}USDT/{c}USDT-fundingRate-{m}.zip")
            if x is not None:
                fr.append(np.c_[x.iloc[:, 0].astype(np.int64) // 1000, x.iloc[:, 2].astype(float)])
        f = pd.DataFrame(np.concatenate(fr), columns=["t", "r"]).astype({"t": np.int64})
        f = f.sort_values("t").drop_duplicates("t").reset_index(drop=True)
        np.savez_compressed(f"{OUT}/{c}.npz", **{x: k[x].to_numpy() for x in k.columns}, ft=f.t.to_numpy(), fr=f.r.to_numpy())
        gaps = int((np.diff(k.t.to_numpy()) != 900).sum())
        print(f"{c}: свечей {len(k)} ({pd.Timestamp(k.t.iloc[0], unit='s'):%Y-%m-%d} … {pd.Timestamp(k.t.iloc[-1], unit='s'):%Y-%m-%d %H:%M}), "
              f"разрывов сетки {gaps}; начислений фандинга {len(f)} (до {pd.Timestamp(f.t.iloc[-1], unit='s'):%Y-%m-%d})")


if __name__ == "__main__":
    main()
