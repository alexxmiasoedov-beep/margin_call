"""s301 — хвосты 15-мин свечей (с 19.10.2026 по 30.11.2026) и фандинг (с 30.09.2026) перпов USDT-M:
- свечи — все перпы архива ветки data, торговавшиеся в его конце, и новые перпы из exchangeInfo
  (www.binance.com/fapi/v1/klines; fapi.binance.com из облака отвечает 451) → s301/kl/<перп>.npz (t, o, h, l, c, qv, tb);
- фандинг — перпы монет канала (www.binance.com/fapi/v1/fundingRate, не чаще 1,2 запроса в секунду: у Binance лимит
  500 запросов за 5 мин) → s301/fund/<перп>.npy [время с, ставка].
Запуск: python3 -I fetch_klines.py klines | funding <перп …>"""
import glob
import json
import os
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cfg  # noqa: E402

WEB = "https://www.binance.com"
_lock = threading.Lock()
_next = [0.0]
RATE = [2.5]


def _wait():
    with _lock:
        now = time.time(); t = max(now, _next[0]); _next[0] = t + 1.0 / RATE[0]
    if t > now:
        time.sleep(t - now)


def web(path):
    """GET к www.binance.com с паузами: 418/429 — минута и больше; 400 — символа нет; прочее — нарастающая пауза."""
    for i in range(6):
        _wait()
        try:
            url = WEB + urllib.parse.quote(path, safe="/?&=:%")
            with urllib.request.urlopen(urllib.request.Request(url, headers=cfg.UA), timeout=40) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            if e.code in (418, 429):
                print("  пауза после", e.code, flush=True); time.sleep(60 * (i + 1)); continue
            if e.code == 400:
                return None
            time.sleep(3 * (i + 1))
        except Exception:
            time.sleep(3 * (i + 1))
    raise RuntimeError(f"нет ответа: {path}")


def klines():
    os.makedirs(f"{cfg.OUT}/kl", exist_ok=True)
    ex = json.load(open(f"{cfg.OUT}/meta/exchangeInfo.json"))
    cur = {x["symbol"][:-4]: int(x.get("onboardDate", 0)) // 1000 for x in ex["symbols"]
           if x.get("quoteAsset") == "USDT" and x["symbol"].endswith("USDT") and "PERPETUAL" in x.get("contractType", "")}
    old = []
    for f in sorted(glob.glob(f"{cfg.D}/audit/k15_p3/*USDT.npz")):
        z = np.load(f); nz = np.flatnonzero(z["qv"] > 0)
        if len(nz) and int(z["t"][nz[-1]]) >= cfg.KEND - cfg.DAY:
            old.append(os.path.basename(f)[:-8])
    have = {os.path.basename(f)[:-8] for f in glob.glob(f"{cfg.D}/audit/k15_p3/*USDT.npz")}
    new = sorted(s for s in cur if s not in have and cur[s] < cfg.KL_END)
    jobs = [(s, cfg.KEND + 900) for s in old] + [(s, max(cfg.KEND + 900, cur[s] // 900 * 900)) for s in new]
    print(f"перпов архива, живых в его конце: {len(old)}; новых: {len(new)}", flush=True)

    def one(job):
        s, t0 = job
        path = f"{cfg.OUT}/kl/{s}.npz"
        if os.path.exists(path):
            return s, -1
        rows, st = [], t0
        while st < cfg.KL_END:
            try:
                r = web(f"/fapi/v1/klines?symbol={s}USDT&interval=15m&startTime={st * 1000}&endTime={(cfg.KL_END - 1) * 1000}&limit=1500")
            except RuntimeError as e:
                print("  сбой:", s, e, flush=True)
                return s, None
            if r is None and not rows:
                open(f"{cfg.OUT}/kl/{s}.400", "w").close()         # API символа не знает — добор из архива (klines_arch)
                return s, None
            if not r:
                break
            rows += [[k[0] // 1000, float(k[1]), float(k[2]), float(k[3]), float(k[4]), float(k[7]), float(k[10])] for k in r]
            nxt = r[-1][0] // 1000 + 900
            if len(r) < 1500 or nxt <= st:
                break
            st = nxt
        a = np.array([x for x in rows if x[0] < cfg.KL_END], dtype=np.float64).reshape(-1, 7)
        np.savez_compressed(path, t=a[:, 0].astype(np.int64), o=a[:, 1], h=a[:, 2], l=a[:, 3], c=a[:, 4], qv=a[:, 5], tb=a[:, 6])
        return s, len(a)
    t0, done, bad = time.time(), 0, 0
    with ThreadPoolExecutor(3) as ex_:
        for s, n in ex_.map(one, jobs):
            done += 1; bad += n is None
            if done % 100 == 0:
                print(f"  {done}/{len(jobs)} за {time.time() - t0:.0f} с, без ответа {bad}", flush=True)
    print(f"свечи готовы: {done}, без ответа API {bad}", flush=True)


def funding(syms):
    os.makedirs(f"{cfg.OUT}/fund", exist_ok=True)
    RATE[0] = 1.2
    f0 = cfg.ts("2026-09-30")

    def one(s):
        path = f"{cfg.OUT}/fund/{s}.npy"
        if os.path.exists(path):
            return 0
        rows, st = [], f0
        while st < cfg.KL_END:
            try:
                r = web(f"/fapi/v1/fundingRate?symbol={s}USDT&startTime={st * 1000}&endTime={(cfg.KL_END - 1) * 1000}&limit=1000")
            except RuntimeError as e:
                print("  сбой:", s, e, flush=True)
                return 0
            if r is None and not rows:
                open(f"{cfg.OUT}/fund/{s}.400", "w").close()
                return 0
            if not r:
                break
            rows += [(int(x["fundingTime"]) // 1000, float(x["fundingRate"])) for x in r]
            if len(r) < 1000:
                break
            st = int(r[-1]["fundingTime"]) // 1000 + 1
        np.save(path, np.array(sorted(set(rows)), dtype=np.float64).reshape(-1, 2))
        return 1
    t0 = time.time()
    with ThreadPoolExecutor(2) as ex_:
        n = sum(ex_.map(one, syms))
    print(f"фандинг: скачано {n} из {len(syms)} за {time.time() - t0:.0f} с", flush=True)


if __name__ == "__main__":
    if sys.argv[1] == "klines":
        klines()
    else:
        funding(sys.argv[2:])
