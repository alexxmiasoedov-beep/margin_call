"""Перепроверка 🇹🇷: 15-мин свечи спотовых пар Binance к лире (и USDTTRY) из data.binance.vision за 09.2024–10.2026 —
свой загрузчик. Выход: audit/try15/<ПАРА>.npz (t — начало свечи, с; c; qv — оборот в лирах). Запуск: python3 -I tr_load.py"""
import io
import os
import re
import subprocess
import sys
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd

sys.path.insert(0, "/home/user/mc_audit")
from load_old import fetch, listing  # noqa: E402

OUT = "/home/user/mc_data/audit/try15"
MONTHS = {f"{y}-{m:02d}" for y in (2024, 2025, 2026) for m in range(1, 13) if "2024-09" <= f"{y}-{m:02d}" <= "2026-10"}


def symbols():
    syms, marker = [], ""
    while True:
        x = subprocess.run(["curl", "-sS", "-m", "60", "-A", "research-script/1.0",
                            "https://s3-ap-northeast-1.amazonaws.com/data.binance.vision?prefix=data/spot/monthly/klines/"
                            f"&delimiter=/&marker={marker}"], capture_output=True, text=True).stdout
        got = re.findall(r"klines/([A-Z0-9]+)/</Prefix>", x)
        syms += got
        if "<IsTruncated>true" not in x or not got:
            break
        marker = f"data/spot/monthly/klines/{got[-1]}/"
    return sorted({s for s in syms if s.endswith("TRY")})


def one(sym):
    p = f"{OUT}/{sym}.npz"
    if os.path.exists(p):
        return sym, -1
    kk = [k for k in listing(f"data/spot/monthly/klines/{sym}/15m/") if k[-11:-4] in MONTHS]

    def grab(key):
        d = fetch(f"https://data.binance.vision/{key}")
        if d is None:
            return None
        z = zipfile.ZipFile(io.BytesIO(d)); raw = z.read(z.namelist()[0])
        return pd.read_csv(io.BytesIO(raw), header=(0 if not raw[:1].isdigit() else None), usecols=[0, 4, 7]).values.astype(np.float64)

    with ThreadPoolExecutor(6) as ex:
        parts = [x for x in ex.map(grab, sorted(kk)) if x is not None and len(x)]
    if not parts:
        np.savez_compressed(p, t=np.zeros(0, np.int64), c=np.zeros(0), qv=np.zeros(0))
        return sym, 0
    a = np.concatenate(parts)
    t = a[:, 0].astype(np.int64)
    t = np.where(t > 10 ** 14, t // 1000, t) // 1000
    o = np.argsort(t, kind="stable"); t, a = t[o], a[o]
    keep = np.r_[True, np.diff(t) > 0]
    np.savez_compressed(p, t=t[keep], c=a[keep, 1], qv=a[keep, 2])
    return sym, int(keep.sum())


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    S = symbols()
    print("пар к лире в архиве:", len(S), flush=True)
    t0 = time.time(); n = 0
    with ThreadPoolExecutor(8) as ex:
        for i, (s, k) in enumerate(ex.map(one, S)):
            n += k > 0
            if i % 50 == 0:
                print(f"  {i}/{len(S)} {s} свечей {k}, {time.time() - t0:.0f} с", flush=True)
    print(f"готово: пар со свечами {n}, {time.time() - t0:.0f} с", flush=True)
