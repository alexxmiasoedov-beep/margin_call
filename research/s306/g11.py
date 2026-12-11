"""s306 — Г11 «кэрри спот против перпа» (s306/ВЫВОДЫ.md): по суткам 00:00–24:00 UTC, f3 ≥ 0,01%/8 ч → лонг спота +
шорт перпа; доход — ход спота − ход перпа + фандинг; издержки 0,1% при открытии пары и 0,1% при закрытии.
Плацебо — кэрри каждые сутки без отбора. Запуск: python3 -I g11.py"""
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, "/home/user/mc_research/research/s303")
from mj import BAR, COINS, DAY, G0, N, PER, fund, grid, report, tstat  # noqa: E402

G = grid()
SP = "/home/user/mc_data/s306/try"
OPEN = CLOSE = 0.001


def spot(c):
    a = np.full(N, np.nan); z = np.load(f"{SP}/{c}USDT.npz")
    j = (z["t"] - G0) // BAR; ok = (j >= 0) & (j < N); a[j[ok]] = z["c"][ok]
    return a


rows = []
for c in COINS:
    g, s = G[c], spot(c)
    ft, fr = g["ft"], g["fr"]
    gap = np.r_[8 * 3600, np.diff(ft)].clip(3600, 8 * 3600)
    f8 = fr / (gap / (8 * 3600))
    days = np.arange(PER["P1"][0], PER["P3"][1], DAY)
    k = np.searchsorted(ft, days, "right")
    f3 = np.array([f8[max(0, i - 3):i].mean() if i >= 3 else np.nan for i in k])
    on = f3 >= 0.0001
    j = (days - G0) // BAR - 1                                     # свеча, закрывающаяся в 00:00
    for n, d in enumerate(days[:-1]):
        j0, j1 = j[n], j[n + 1]
        if j1 >= N:
            break
        sp0, sp1, pp0, pp1 = s[j0], s[j1], g["c"][j0], g["c"][j1]
        if not all(np.isfinite([sp0, sp1, pp0, pp1])):
            continue
        gross = (sp1 / sp0 - 1) - (pp1 / pp0 - 1) + fund(g, d, d + DAY)
        prev_on = bool(on[n - 1]) if n else False
        nxt_on = bool(on[n + 1]) if n + 1 < len(on) else False
        r = gross - (OPEN if not prev_on else 0) - (CLOSE if not nxt_on else 0) if on[n] else np.nan
        pl = gross - (OPEN if n == 0 else 0)                       # без отбора: позиция всегда, комиссия только на входе
        rows.append(dict(c=c, T=int(d), on=bool(on[n]), r=r, pl=pl, gross=gross, f3=f3[n],
                         basis=(pp0 / sp0 - 1)))
R = pd.DataFrame(rows)
R.to_pickle("/home/user/mc_data/s306/g11.pkl")
X = R[R.on]
ok = report(X, "r", "pl", "Г11 основная: кэрри при f3 ≥ 0,01%/8 ч (сделка = сутки с позицией)")
for p, (a, b) in PER.items():
    x = R[(R["T"] >= a) & (R["T"] < b)]
    on_ = x[x.on]
    runs = int((on_.groupby("c").T.apply(lambda t: (np.diff(np.r_[-10 ** 12, t.to_numpy()]) > DAY).sum())).sum())
    print(f"  {p}: суток с позицией {len(on_) / len(x):.0%}; позиций (непрерывных) {runs}; доход за год на сумму пары "
          f"{on_.r.sum() / 5 / ((b - a) / 365.25 / DAY):+.1%}; без отбора {x.pl.sum() / 5 / ((b - a) / 365.25 / DAY):+.1%}; "
          f"худшие сутки {on_.r.min():+.2%}")
for c in COINS:
    x = X[X.c == c]
    print(f"     {c}: суток {len(x)}, в среднем {x.r.mean():+.4%} в сутки, разрыв спот–перп в среднем {x.basis.mean():+.3%}")
print("Г11:", "ПОДХОДИТ" if ok else "нет")
