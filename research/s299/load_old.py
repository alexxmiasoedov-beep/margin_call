"""Перепроверка: независимая загрузка 15-мин свечей и фандинга всех USDT-M перпов Binance из data.binance.vision
за 09.2020–10.2024 (свой код, без скриптов прошлых исследований). Выход: audit/k15/<SYM>.npz (t, o, h, l, c, qv, tb),
audit/fund/<SYM>.npy ([время с, ставка]). Запуск: python3 -I load_old.py"""
import io
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd

OUT = "/home/user/mc_data/audit"
UA = {"User-Agent": "research-script/1.0"}
MONTHS = [f"{y}-{m:02d}" for y in range(2020, 2025) for m in range(1, 13) if "2020-09" <= f"{y}-{m:02d}" <= "2024-10"]
BASE = "https://data.binance.vision/data/futures/um/monthly"


def symbols():
    syms, marker = [], ""
    while True:
        x = subprocess.run(["curl", "-sS", "-m", "60", "-A", "research-script/1.0",
                            "https://s3-ap-northeast-1.amazonaws.com/data.binance.vision?prefix=data/futures/um/monthly/klines/"
                            f"&delimiter=/&marker={marker}"], capture_output=True, text=True).stdout
        got = re.findall(r"klines/([A-Z0-9]+)/</Prefix>", x)
        syms += got
        if "<IsTruncated>true" not in x or not got:
            break
        marker = f"data/futures/um/monthly/klines/{got[-1]}/"
    return sorted({s for s in syms if s.endswith("USDT")})


def fetch(url):
    for i in range(5):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
        except Exception:
            pass
        time.sleep(2 + 3 * i)
    raise RuntimeError(f"не скачалось: {url}")


def csv_of(data):
    z = zipfile.ZipFile(io.BytesIO(data))
    raw = z.read(z.namelist()[0])
    return raw, (0 if not raw[:1].isdigit() else None)


def listing(prefix):
    """Ключи архива с префиксом (S3-листинг): имена файлов .zip."""
    out, marker = [], ""
    while True:
        x = subprocess.run(["curl", "-sS", "-m", "60", "-A", "research-script/1.0",
                            f"https://s3-ap-northeast-1.amazonaws.com/data.binance.vision?prefix={prefix}&marker={marker}"],
                           capture_output=True, text=True).stdout
        got = re.findall(r"<Key>([^<]+)</Key>", x)
        out += got
        if "<IsTruncated>true" not in x or not got:
            break
        marker = got[-1]
    return [k for k in out if k.endswith(".zip")]


def one(sym):
    kp, fp = f"{OUT}/k15/{sym}.npz", f"{OUT}/fund/{sym}.npy"
    if os.path.exists(kp) and os.path.exists(fp):
        return sym, -1
    want = set(MONTHS)
    kk = [k for k in listing(f"data/futures/um/monthly/klines/{sym}/15m/") if k[-11:-4] in want]
    ff = [k for k in listing(f"data/futures/um/monthly/fundingRate/{sym}/") if k[-11:-4] in want]

    def grab(key, cols):
        d = fetch(f"https://data.binance.vision/{key}")
        if d is None:
            return None
        raw, hdr = csv_of(d)
        return pd.read_csv(io.BytesIO(raw), header=hdr, usecols=cols).values.astype(np.float64)

    with ThreadPoolExecutor(8) as ex:
        parts = [x for x in ex.map(lambda k: grab(k, [0, 1, 2, 3, 4, 7, 10]), sorted(kk)) if x is not None]
        fr = [x for x in ex.map(lambda k: grab(k, [0, 2]), sorted(ff)) if x is not None]
    if not parts:
        np.savez_compressed(kp, t=np.zeros(0, np.int64)); np.save(fp, np.zeros((0, 2)))
        return sym, 0
    a = np.concatenate(parts)
    t = a[:, 0].astype(np.int64)
    t = np.where(t > 10 ** 14, t // 1000, t) // 1000            # мкс → мс → с
    o = np.argsort(t, kind="stable"); t = t[o]; a = a[o]
    keep = np.r_[True, np.diff(t) > 0]
    t, a = t[keep], a[keep]
    np.savez_compressed(kp, t=t, o=a[:, 1], h=a[:, 2], l=a[:, 3], c=a[:, 4], qv=a[:, 5].astype(np.float32),
                        tb=a[:, 6].astype(np.float32))
    f = np.concatenate(fr) if fr else np.zeros((0, 2))
    if len(f):
        ft = f[:, 0].astype(np.int64)
        ft = np.where(ft > 10 ** 14, ft // 1000, ft) // 1000
        f = np.c_[ft, f[:, 1]]
        f = f[np.argsort(f[:, 0], kind="stable")]
    np.save(fp, f)
    return sym, len(t)


if __name__ == "__main__":
    S = symbols()
    print(f"символов USDT-M в архиве: {len(S)}", flush=True)
    t0 = time.time(); n = 0
    with ThreadPoolExecutor(8) as ex:
        for i, (s, k) in enumerate(ex.map(one, S)):
            n += k > 0
            if i % 50 == 0:
                print(f"  {i}/{len(S)} {s} свечей {k}, {time.time() - t0:.0f} с", flush=True)
    print(f"готово: с данными {n}, {time.time() - t0:.0f} с", flush=True)
