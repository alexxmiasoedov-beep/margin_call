"""s305 — Г6 «перегрев плеча» (s304): раз в сутки в 00:00 UTC по каждой монете f3 — средняя трёх последних ставок
(в пересчёте на 8 ч по шагу начислений), место среди f3 за 90 сут; ≥ 90-го перцентиля и ≥ 0,02%/8 ч → шорт 72 ч,
стоп +15%; ≤ 10-го и < 0 → лонг 72 ч, стоп −15%; новая сделка — после закрытия прежней. Запуск: python3 -I g6.py"""
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, "/home/user/mc_research/research/s303")
from mj import BAR, COINS, DAY, G0, N, PER, grid, report, trade  # noqa: E402

G = grid()
rows = []
for c in COINS:
    g = G[c]
    ft, fr = g["ft"], g["fr"]
    gap = np.r_[8 * 3600, np.diff(ft)].clip(3600, 8 * 3600)
    f8 = fr / (gap / (8 * 3600))                              # ставка в пересчёте на 8 ч
    days = np.arange(PER["P1"][0], PER["P3"][1] - 3 * DAY, DAY)
    f3 = np.array([f8[max(0, k - 3):k].mean() if k >= 3 else np.nan for k in np.searchsorted(ft, days, "right")])
    s = pd.Series(f3)
    hi = s.rolling(90, min_periods=60).quantile(0.9).shift(1).to_numpy()
    lo = s.rolling(90, min_periods=60).quantile(0.1).shift(1).to_numpy()
    busy = 0
    for k, d in enumerate(days):
        if d < busy or not np.isfinite(f3[k]) or not np.isfinite(hi[k]):
            continue
        side = -1 if (f3[k] >= hi[k] and f3[k] >= 0.0002) else 1 if (f3[k] <= lo[k] and f3[k] < 0) else 0
        if not side:
            continue
        j = (d - G0) // BAR - 1                               # свеча, закрывающаяся в 00:00
        x = trade(g, j, side, 288, 0.15)
        if not x:
            continue
        pl = [trade(g, j + dd * 96, side, 288, 0.15) for dd in (-21, -14, -7, 7, 14, 21) if 0 <= j + dd * 96 < N - 300]
        pl = [y[0] for y in pl if y]
        rows.append(dict(c=c, T=int(d), side=side, f3=f3[k], r=x[0], why=x[1], pl=np.mean(pl) if pl else np.nan))
        busy = d + 3 * DAY
R = pd.DataFrame(rows)
R.to_pickle("/home/user/mc_data/s305/g6.pkl")
ok = report(R, "r", "pl", "Г6 основная: перегрев плеча — обе стороны, 72 ч")
report(R[R.side == -1], "r", "pl", "Г6 для отчёта: шорт при высоком фандинге")
report(R[R.side == 1], "r", "pl", "Г6 для отчёта: лонг при отрицательном фандинге")
for c in COINS:
    x = R[R.c == c]
    print(f"     {c}: шортов {(x.side == -1).sum()} ({x[x.side == -1].r.mean():+.2%}), лонгов {(x.side == 1).sum()} "
          f"({x[x.side == 1].r.mean():+.2%})")
print("Г6:", "ПОДХОДИТ" if ok else "нет")
