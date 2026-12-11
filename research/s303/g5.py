"""s303 — Г5 «окна суток» (s302): по каждой монете на первой половине P3 выбирается 4-часовое окно суток (UTC)
с наибольшим |средним| ходом и знак; сделка каждый день в этом окне; проверка — вторая половина P3, P1 и P2.
Плацебо — среднее того же направления по всем 24 окнам этого дня (случайное окно). Запуск: python3 -I g5.py"""
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, "/home/user/mc_research/research/s303")
from mj import BAR, COINS, DAY, FEE, G0, H, N, PER, bar_end, fund, grid, months, tstat  # noqa: E402

G = grid()
a3, b3 = PER["P3"]
MID = a3 + (b3 - a3) // 2


def win_ret(g, day0, s, side):
    """Сделка в окне [day0 + s ч, +4 ч]: по закрытию свечей, комиссия и фандинг."""
    j0 = (day0 + s * H - G0) // BAR - 1; j1 = j0 + 16
    if j0 < 0 or j1 >= N:
        return np.nan
    p0, p1 = g["c"][j0], g["c"][j1]
    if not (np.isfinite(p0) and np.isfinite(p1)):
        return np.nan
    t0, t1 = bar_end(j0), bar_end(j1)
    return side * (p1 / p0 - 1) - side * fund(g, t0, t1) - FEE


rows = []
for c in COINS:
    g = G[c]
    days = np.arange(PER["P1"][0], b3 - DAY, DAY)
    gross = np.array([[win_ret(g, d, s, 1) + FEE for s in range(24)] for d in days])   # лонг без комиссии — для отбора
    ins = (days >= a3) & (days < MID)
    m = np.nanmean(gross[ins], axis=0)
    s_best = int(np.nanargmax(np.abs(m))); side = 1 if m[s_best] > 0 else -1
    print(f"{c}: окно {s_best:02d}:00–{(s_best + 4) % 24:02d}:00 UTC, {'лонг' if side > 0 else 'шорт'}; на отборе ход "
          f"{m[s_best]:+.3%} в день (до комиссии)")
    for k, d in enumerate(days):
        r = win_ret(g, d, s_best, side)
        pl = np.nanmean([win_ret(g, d, s, side) for s in range(24)])
        rows.append(dict(c=c, T=int(d + s_best * H), r=r, pl=pl, ins=bool(ins[k])))
R = pd.DataFrame(rows)
R.to_pickle("/home/user/mc_data/s303/g5.pkl")
for lab, sel in (("P1", (R["T"] < PER["P1"][1])), ("P2", (R["T"] >= PER["P2"][0]) & (R["T"] < PER["P2"][1])),
                 ("P3, первая половина (отбор)", R.ins), ("P3, вторая половина (проверка)", (R["T"] >= MID) & (R["T"] < b3))):
    x = R[sel & R.r.notna()]
    s = tstat(x.r, x["T"]); d = tstat((x.r - x.pl).dropna(), x["T"][(x.r - x.pl).notna()])
    print(f"  {lab}: n {s['n']} ({s['n'] / months(x['T'].min(), x['T'].max()):.0f}/мес) {s['m']:+.3%} (t {s['t']:+.2f}); "
          f"сверх случайного окна {d['m']:+.3%} (t {d['t']:+.2f})")
