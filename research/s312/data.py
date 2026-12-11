"""s312 — независимая выборка для Г29: 15-мин свечи спота Binance (пары к USDT) BTC, ETH, XRP, TRX за 12.2017–09.2020
из архива data.binance.vision. Формат — как s303/<МОНЕТА>.npz (t — начало свечи, с; o h l c; qv — оборот $; tb — покупки
тейкеров $), фандинга нет (ft, fr пустые). Выход: /home/user/mc_data/s312/spot/<МОНЕТА>.npz. Запуск: python3 -I data.py"""
import io
import os
import time
import urllib.error
import urllib.request
import zipfile

import numpy as np
import pandas as pd

OUT = "/home/user/mc_data/s312/spot"
COINS = ["BTC", "ETH", "XRP", "TRX"]
MONTHS = [f"{p.year}-{p.month:02d}" for p in pd.period_range("2017-12", "2020-09", freq="M")]
UA = {"User-Agent": "research-script/1.0"}


def get(url):
    for i in range(5):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r:
                z = zipfile.ZipFile(io.BytesIO(r.read()))
            return pd.read_csv(io.BytesIO(z.read(z.namelist()[0])), header=None)
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
        except Exception:
            pass
        time.sleep(2 + 3 * i)
    raise RuntimeError(url)


def main():
    os.makedirs(OUT, exist_ok=True)
    for c in COINS:
        parts, miss = [], []
        for m in MONTHS:
            x = get(f"https://data.binance.vision/data/spot/monthly/klines/{c}USDT/15m/{c}USDT-15m-{m}.zip")
            if x is None:
                miss.append(m); continue
            x = x.iloc[:, [0, 1, 2, 3, 4, 7, 10]].astype(float)
            x.columns = ["t", "o", "h", "l", "c", "qv", "tb"]
            x["t"] = (x["t"] // 1000).astype(np.int64)
            parts.append(x)
        k = pd.concat(parts).sort_values("t").drop_duplicates("t", keep="last")
        k = k[(k.qv > 0) & (k.t % 900 == 0)].reset_index(drop=True)
        np.savez_compressed(f"{OUT}/{c}.npz", **{x: k[x].to_numpy() for x in k.columns},
                            ft=np.zeros(0, np.int64), fr=np.zeros(0))
        dt = np.diff(k.t.to_numpy())
        print(f"{c}: свечей {len(k)} ({pd.Timestamp(k.t.iloc[0], unit='s'):%Y-%m-%d} … "
              f"{pd.Timestamp(k.t.iloc[-1], unit='s'):%Y-%m-%d %H:%M}); нет месяцев в архиве: {miss[:3]}{'…' if len(miss) > 3 else ''} "
              f"({len(miss)}); разрывов сетки {int((dt != 900).sum())}, крупнейший {dt.max() / 3600:.1f} ч")


if __name__ == "__main__":
    main()
