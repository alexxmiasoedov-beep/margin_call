"""Перепроверка: фандинг за 10.2026 из архива Binance для монет-кандидатов (в ветке data фандинг — по 30.09.2026)."""
import io
import os
import sys
import urllib.error
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd

D = "/home/user/mc_data/audit"
UA = {"User-Agent": "research-script/1.0"}


def one(s):
    p = f"{D}/fund_late/{s}.npy"
    if os.path.exists(p):
        return 0
    rows = []
    for m in ("2026-10",):
        url = f"https://data.binance.vision/data/futures/um/monthly/fundingRate/{s}USDT/{s}USDT-fundingRate-{m}.zip"
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
                z = zipfile.ZipFile(io.BytesIO(r.read()))
            raw = z.read(z.namelist()[0])
            x = pd.read_csv(io.BytesIO(raw), header=0 if not raw[:1].isdigit() else None, usecols=[0, 2]).values.astype(float)
            rows.append(np.c_[(x[:, 0] // 1000).astype(np.int64), x[:, 1]])
        except urllib.error.HTTPError as e:
            if e.code != 404:
                raise
    np.save(p, np.concatenate(rows) if rows else np.zeros((0, 2)))
    return 1


if __name__ == "__main__":
    syms = sys.argv[1:]
    with ThreadPoolExecutor(12) as ex:
        print("фандинг 10.2026: скачано", sum(ex.map(one, syms)), "из", len(syms))
