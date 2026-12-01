"""Проверка полноты audit/kr1h: у рынков, чья первая часовая свеча позже начала диапазона, не должно быть дневных свечей
до неё (иначе загрузка оборвалась). Запуск: python3 -I kr_check.py"""
import glob
import json
import os
import sys
import time
import urllib.parse
import urllib.request

import numpy as np
import pandas as pd

D = "/home/user/mc_data/audit/kr1h"
UA = {"User-Agent": "research-script/1.0"}
API = {"upbit": "https://api.upbit.com", "bithumb": "https://api.bithumb.com"}
T0 = int(pd.Timestamp("2024-09-20", tz="UTC").timestamp())


def to_param(ex, T):
    if ex == "upbit":
        return pd.Timestamp(T, unit="s").strftime("%Y-%m-%dT%H:%M:%SZ")
    return (pd.Timestamp(T, unit="s") + pd.Timedelta(hours=9)).strftime("%Y-%m-%d %H:%M:%S")


def get(u):
    for i in range(6):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=30) as r:
                return json.load(r)
        except Exception:
            time.sleep(1 + 2 * i)
    return "fail"


bad, n, empty = [], 0, []
for ex in API:
    for f in sorted(glob.glob(f"{D}/{ex}/KRW-*.npz")):
        z = np.load(f); m = os.path.basename(f)[:-4]
        if not len(z["t"]):
            empty.append((ex, m)); continue
        t0 = int(z["t"][0])
        if t0 <= T0 + 3600:
            continue
        n += 1
        j = get(f"{API[ex]}/v1/candles/days?{urllib.parse.urlencode(dict(market=m, to=to_param(ex, t0 - 3600), count=1))}")
        time.sleep(0.13)
        prev = isinstance(j, list) and j and int(pd.Timestamp(j[0]["candle_date_time_utc"], tz="UTC").timestamp()) + 86400 <= t0 - 3600
        if j == "fail" or prev:                                 # дневная свеча того же дня (листинг в середине суток) — не обрыв
            bad.append((ex, m, pd.Timestamp(t0, unit="s").strftime("%Y-%m-%d %H:%M"), "нет ответа" if j == "fail" else j[0].get("candle_date_time_utc")))
print("рынков с началом позже диапазона:", n, "| с более ранними дневными свечами (обрыв загрузки):", len(bad))
for b in bad[:40]:
    print("  ", b)
print("пустых файлов:", len(empty), empty[:30])
