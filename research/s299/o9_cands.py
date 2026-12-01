"""Перепроверка ⏰: кандидаты «рост перпа за час 00–01 UTC ≥ 5%» по 15-мин свечам (свой код).
Период 3 — s2/k2y.pkl (ветка data); периоды 1–2 — audit/k15 (свой загрузчик). Выход: audit/o9_cands_<P>.pkl."""
import glob
import os
import pickle
import re
import sys

import numpy as np
import pandas as pd

D = "/home/user/mc_data"
DAY, H, BAR = 86400, 3600, 900
PER = {"P1": ("2020-10-01", "2022-10-01"), "P2": ("2022-10-01", "2024-10-01"), "P3": ("2024-10-01", "2026-10-18")}


def ts(s):
    return int(pd.Timestamp(s, tz="UTC").timestamp())


def series(per):
    """Итератор (перп без USDT, t, c, qv) — только свечи с объёмом."""
    if per == "P3":
        K = pickle.load(open(f"{D}/s2/k2y.pkl", "rb"))
        for s, a in K.items():
            nz = np.flatnonzero(a["qv"] > 0)                      # от первой до последней свечи с объёмом (без заглушек)
            if not len(nz):
                continue
            sl = slice(nz[0], nz[-1] + 1)
            yield s, a["t"][sl].astype(np.int64), a["c"][sl].astype(np.float64), a["qv"][sl].astype(np.float64)
    else:
        for f in sorted(glob.glob(f"{D}/audit/k15/*.npz")):
            z = np.load(f)
            if not len(z["t"]):
                continue
            nz = np.flatnonzero(z["qv"] > 0)
            if not len(nz):
                continue
            sl = slice(nz[0], nz[-1] + 1)
            yield os.path.basename(f)[:-8], z["t"][sl], z["c"][sl], z["qv"][sl].astype(np.float64)


def main(per):
    a0, a1 = ts(PER[per][0]), ts(PER[per][1])
    rows = []
    for s, t, c, qv in series(per):
        if len(t) < 200:
            continue
        first = int(t[0])
        # свеча, закрывающаяся в 01:00 UTC, — открытие 00:45; час 00–01 — четыре свечи 00:00…00:45; база — закрытие в 00:00
        i = np.flatnonzero((t % DAY == 2700) & (t + BAR >= a0 + H) & (t + BAR < a1))
        i = i[i >= 4]
        full = (t[i - 3] == t[i] - 2700) & (t[i - 4] == t[i] - 3600)        # все четыре свечи часа и базовая — на месте
        i = i[full]
        rise = c[i] / c[i - 4] - 1
        fut = qv[i] + qv[i - 1] + qv[i - 2] + qv[i - 3]
        T = t[i] + BAR
        k = (rise >= 0.05) & (T - first >= DAY)
        for j in np.flatnonzero(k):
            rows.append(dict(s=s, T=int(T[j]), rise=float(rise[j]), fut=float(fut[j]), c=float(c[i[j]]), first=first))
    X = pd.DataFrame(rows)
    X["coin"] = [re.sub(r"^(1000000|100000|10000|1000)", "", s) for s in X.s]
    X["mult"] = [float(re.match(r"^(1000000|100000|10000|1000)?", s).group(1) or 1) for s in X.s]
    X.to_pickle(f"{D}/audit/o9_cands_{per}.pkl")
    print(per, "кандидатов (рост ≥ 5% за 00–01 UTC, перп старше суток):", len(X), "монет", X.s.nunique(), "дней", X["T"].nunique())


if __name__ == "__main__":
    main(sys.argv[1])
