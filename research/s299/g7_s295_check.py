"""Перепроверка s294 Г7 и s295 на своих событиях ⏰ (audit/o9_trades_<P>.pkl, свой движок):
Г7 — поток тейкеров перпа и спота Binance за 23:00–00:00 UTC накануне входа; s295 — премия Кореи сверх BTC в час входа.
Δ = среднее(верхняя треть) − среднее(нижняя треть) по шорту 10/25/48 (J), 24 ч и 8 ч со стопом 10%."""
import json
import os
import re
import sys
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd

sys.path.insert(0, "/home/user/mc_audit")
import aud  # noqa: E402

D = "/home/user/mc_data/audit"
H, BAR, DAY = 3600, 900, 86400
UA = {"User-Agent": "research-script/1.0"}
CACHE = f"{D}/spot_hour_tb.jsonl"
_w = threading.Lock()


def spot_get(sym, start):
    url = f"https://data-api.binance.vision/api/v3/klines?symbol={sym}&interval=1h&startTime={start * 1000}&limit=1"
    for i in range(6):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
                j = json.load(r)
            if j and int(j[0][0]) // 1000 == start:
                return [float(j[0][7]), float(j[0][10])]
            return [0.0, 0.0]
        except urllib.error.HTTPError as e:
            if e.code == 400:
                return None
            time.sleep(1 + 2 * i)
        except Exception:
            time.sleep(1 + 2 * i)
    raise RuntimeError(url)


def spot_all(keys):
    done = {}
    if os.path.exists(CACHE):
        for ln in open(CACHE):
            d = json.loads(ln); done[(d["s"], d["h"])] = d["v"]
    fo = open(CACHE, "a")

    def job(k):
        if k in done:
            return
        s, h0 = k
        v = spot_get(f"{s}USDT", h0)
        if v is None:
            b = re.sub(r"^(1000000|100000|10000|1000)", "", s)
            v = spot_get(f"{b}USDT", h0) if b != s else None
        with _w:
            fo.write(json.dumps(dict(s=s, h=h0, v=v)) + "\n"); fo.flush()
        done[k] = v

    with ThreadPoolExecutor(8) as ex:
        list(ex.map(job, keys))
    return done


def kr_cache():
    C = {}
    for ln in open(f"{D}/kr_hour.jsonl"):
        d = json.loads(ln); C[(d["ex"], d["m"], d["T"])] = d
    return C


def feats(per):
    st = aud.Store(per)
    R = pd.read_pickle(f"{D}/o9_trades_{per}.pkl")
    E = R[R.share >= 0.2].copy().reset_index(drop=True)
    SP = spot_all(sorted({(s, int(T) - 2 * H) for s, T in zip(E.s, E["T"])}))
    C = kr_cache(); btc = st.k("BTC")
    F, PI = [], []
    for r in E.itertuples():
        k = st.k(r.s); T = int(r.T); R0 = T - H                 # R0 — 00:00 UTC
        i0 = int(np.searchsorted(k["t"], R0 - H))
        f = np.nan
        if i0 + 4 <= len(k["t"]) and k["t"][i0] == R0 - H and k["t"][i0 + 3] == R0 - BAR:
            qv = k["qv"][i0:i0 + 4]; tb = k["tb"][i0:i0 + 4]
            pn, pq = float((2 * tb - qv).sum()), float(qv.sum())
            sp = SP.get((r.s, R0 - H))
            if sp and sp[0] > 0:
                pn += 2 * sp[1] - sp[0]; pq += sp[0]
            f = pn / pq if pq > 0 else np.nan
        F.append(f)
        # премия сверх BTC: C_b·m / ((KRW-BTC_b / BTCUSDT) · C_перп) − 1, вес — оборот часа
        coin = re.sub(r"^(1000000|100000|10000|1000)", "", r.s); m = float(re.match(r"^(1000000|100000|10000|1000)?", r.s).group(1) or 1)
        ib = aud.idx_close_at(btc, T); ic = aud.idx_close_at(k, T)
        num = den = 0.0
        for ex in ("upbit", "bithumb"):
            d = C.get((ex, f"KRW-{coin}", T)); b = C.get((ex, "KRW-BTC", T))
            if d and d["ok"] == 1 and b and b["ok"] == 1 and ib >= 0 and ic >= 0:
                p = d["c"] * m / (b["c"] / btc["c"][ib] * k["c"][ic]) - 1
                if abs(np.log1p(p)) < np.log(1.5):
                    num += p * d["krw"]; den += d["krw"]
        PI.append(num / den if den > 0 else np.nan)
    E["F"] = F; E["pi"] = PI
    return E


def delta(E, col, ex):
    Y = E[E[col].notna() & E[ex].notna()]
    q1, q2 = Y[col].quantile([1 / 3, 2 / 3])
    a, b = Y[Y[col] > q2], Y[Y[col] <= q1]
    sa, sb = aud.tstat(a[ex], a["T"]), aud.tstat(b[ex], b["T"])
    d, se = sa["m"] - sb["m"], np.hypot(sa["se"], sb["se"])
    return d, se, sa["m"], sb["m"], sa["n"], sb["n"]


if __name__ == "__main__":
    pers = sys.argv[1:] or ["P1", "P2", "P3"]
    T = {p: feats(p) for p in pers}
    for col, lab in (("F", "s294 Г7: поток тейкеров 23–00 UTC (перп + спот)"), ("pi", "s295: премия Кореи сверх BTC в час входа")):
        print(f"== {lab} ==")
        for ex, nm in (("J_10_25_48", "10/25/48"), ("A24_sl10", "24 ч"), ("A8_sl10", "8 ч")):
            ms, ses, cells = [], [], []
            for p in pers:
                d, se, ma, mb, na, nb = delta(T[p], col, ex)
                ms.append(d); ses.append(se)
                cells.append(f"{p}: верх {ma:+.2%} / низ {mb:+.2%}, Δ {d:+.2%} (t {d / se:+.1f}, n {na}/{nb})")
            m, t = aud.combine(ms, ses) if len(ms) > 1 else (ms[0], ms[0] / ses[0])
            print(f"  {nm}: вместе Δ {m:+.2%} (t {t:+.1f}) | " + " | ".join(cells))
    for p in pers:
        print(p, "с F:", int(T[p].F.notna().sum()), "с π:", int(T[p].pi.notna().sum()), "π медиана", f"{T[p].pi.median():+.2%}")
