"""s305 — Г10 «турецкий набег на мажоры» (s304): на закрытии 15-мин свечи доля пары к лире в обороте часа (спот к лире
в $ + перп) ≥ 3 × медианы часовых долей за 7 сут и рост перпа за 4 ч ≥ +2σ (σ 4-часовых доходностей за 30 сут) →
шорт 24 ч, тейк 5%, стоп +10%; одна сделка на монету за 48 ч. Запуск: python3 -I g10.py"""
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, "/home/user/mc_research/research/s303")
from mj import BAR, COINS, FEE, G0, N, SLIP, bar_end, fund, grid, report  # noqa: E402

G = grid()
TRY = "/home/user/mc_data/s305/try"


def on_grid(path, col):
    z = np.load(path); a = np.full(N, np.nan)
    j = (z["t"] - G0) // BAR; ok = (j >= 0) & (j < N)
    a[j[ok]] = z[col][ok]
    return a


def trade_tp(g, j, side, bars, tp, sl):
    if j + bars >= N:
        return None
    c, o, h, l = g["c"], g["o"], g["h"], g["l"]
    p0 = c[j]
    if not (np.isfinite(p0) and np.isfinite(c[j + bars])):
        return None
    px, xj = c[j + bars], j + bars
    for k in range(j + 1, j + bars + 1):
        adv, fav = (h[k], l[k]) if side < 0 else (l[k], h[k])
        if np.isfinite(adv) and side * (adv - p0 * (1 - side * sl)) <= 0:
            px = (max(p0 * (1 + sl), o[k]) * (1 + SLIP)) if side < 0 else (min(p0 * (1 - sl), o[k]) * (1 - SLIP)); xj = k; break
        if np.isfinite(fav) and side * (fav - p0 * (1 + side * tp)) >= 0:
            px = p0 * (1 + side * tp); xj = k; break
    return side * (px / p0 - 1) - side * fund(g, bar_end(j), bar_end(xj)) - FEE


fx = pd.Series(on_grid(f"{TRY}/USDTTRY.npz", "c")).ffill().to_numpy()
rows = []
for c in COINS:
    g = G[c]
    tq = np.nan_to_num(on_grid(f"{TRY}/{c}TRY.npz", "qv")) / fx                 # оборот пары к лире, $
    fq = np.nan_to_num(g["qv"])
    cs_t, cs_f = np.r_[0.0, np.cumsum(tq)], np.r_[0.0, np.cumsum(fq)]
    t1 = np.full(N, np.nan); f1 = np.full(N, np.nan)
    t1[3:] = cs_t[4:] - cs_t[:-4]; f1[3:] = cs_f[4:] - cs_f[:-4]
    sh = t1 / np.maximum(t1 + f1, 1e-9)
    hs = sh[3::4]                                                              # доля часа, кончающегося на свече 4h+3
    med_h = pd.Series(hs).rolling(168, min_periods=120).median().shift(1).to_numpy()
    med = np.repeat(med_h, 4)[:N]                                              # медиана по прошлым часам — для свечей часа
    r4 = np.full(N, np.nan); r4[16:] = g["c"][16:] / g["c"][:-16] - 1
    sig = pd.Series(r4).rolling(2880, min_periods=2000).std().shift(1).to_numpy()
    sel = (sh >= 3 * med) & (r4 >= 2 * sig) & np.isfinite(med) & np.isfinite(sig) & (t1 > 0)
    busy = -1
    for j in np.flatnonzero(sel):
        if j < busy:
            continue
        busy = j + 192
        r = trade_tp(g, j, -1, 96, 0.05, 0.10)
        pl = [trade_tp(g, j + d * 96, -1, 96, 0.05, 0.10) for d in (-21, -14, -7, 7, 14, 21) if 0 <= j + d * 96 < N - 100]
        pl = [x for x in pl if x is not None]
        rows.append(dict(c=c, T=int(bar_end(j)), sh=sh[j], med=med[j], z=r4[j] / sig[j], r=r, pl=np.mean(pl) if pl else np.nan))
R = pd.DataFrame(rows)
R.to_pickle("/home/user/mc_data/s305/g10.pkl")
ok = report(R, "r", "pl", "Г10 основная: доля лиры ≥ 3× обычной и рост за 4 ч ≥ +2σ → шорт 24 ч, тейк 5 / стоп 10")
for c in COINS:
    x = R[R.c == c]
    print(f"     {c}: n {len(x)}, среднее {x.r.mean():+.2%}, медиана доли лиры {x.sh.median():.1%} (обычная {x.med.median():.1%})")
print("Г10:", "ПОДХОДИТ" if ok else "нет")
