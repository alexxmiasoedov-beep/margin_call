"""s305 — Г9 «спрос США (премия Coinbase)» (s304): премия = цена Coinbase (к USD) / (цена перпа Binance × USDT-USD
Coinbase) − 1 по часам; рост премии за час ≥ 99-го перцентиля часовых изменений за 30 сут → лонг перпа Binance по
закрытию часа на 24 ч, стоп −10%; одно на монету за 24 ч. Застывшие свечи Coinbase (цена не менялась ≥ 6 ч подряд —
торги остановлены, как у XRP в 2021–2023 гг.) отбрасываются. Запуск: python3 -I g9.py"""
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, "/home/user/mc_research/research/s303")
from mj import G0, H, N, bar_end, grid, report, trade  # noqa: E402

G = grid()
CB = "/home/user/mc_data/s305/cb"
NH = (N + 3) // 4


def cb(p):
    a = np.full(NH, np.nan)
    z = np.load(f"{CB}/{p}.npz")
    h = (z["t"] - G0) // H; ok = (h >= 0) & (h < NH)
    a[h[ok]] = z["c"][ok]
    s = pd.Series(a)
    run = s.groupby((s != s.shift()).cumsum()).transform("size")             # длина серии одинаковых цен
    a[(run >= 6).to_numpy()] = np.nan
    return a


usdt = pd.Series(cb("USDT-USD")).ffill(limit=6).fillna(1.0).to_numpy()
rows = []
for c, p in (("BTC", "BTC-USD"), ("ETH", "ETH-USD"), ("SOL", "SOL-USD"), ("XRP", "XRP-USD")):
    bh = G[c]["c"][3::4][:NH]                                                 # закрытие перпа в конце часа h
    prem = cb(p) / (bh * usdt) - 1
    d = np.r_[np.nan, np.diff(prem)]
    s = pd.Series(d)
    hi = s.rolling(720, min_periods=500).quantile(0.99).shift(1).to_numpy()
    lo = s.rolling(720, min_periods=500).quantile(0.01).shift(1).to_numpy()
    print(f"{c}: часов с премией {np.isfinite(prem).sum()}, медиана премии {np.nanmedian(prem):+.3%}, "
          f"99-й перцентиль часового изменения {np.nanmedian(hi):+.3%}")
    for side, sel in ((1, d >= hi), (-1, d <= lo)):
        busy = -1
        for h in np.flatnonzero(sel & np.isfinite(d) & np.isfinite(hi)):
            if h < busy:
                continue
            busy = h + 24
            j = 4 * h + 3
            x = trade(G[c], j, side, 96, 0.10)
            pl = [trade(G[c], j + k * 96, side, 96, 0.10) for k in (-21, -14, -7, 7, 14, 21) if 0 <= j + k * 96 < N - 100]
            pl = [y[0] for y in pl if y]
            rows.append(dict(c=c, side=side, T=int(bar_end(j)), d=d[h], r=x[0] if x else np.nan, pl=np.mean(pl) if pl else np.nan))
R = pd.DataFrame(rows)
R.to_pickle("/home/user/mc_data/s305/g9.pkl")
ok = report(R[R.side == 1], "r", "pl", "Г9 основная: рост премии Coinbase ≥ 99-го перцентиля → лонг 24 ч, стоп −10%")
report(R[R.side == -1], "r", "pl", "Г9 зеркало для отчёта: падение премии ≤ 1-го перцентиля → шорт 24 ч")
for c in ("BTC", "ETH", "SOL", "XRP"):
    x = R[(R.c == c) & (R.side == 1)]
    print(f"     {c}: n {len(x)}, среднее {x.r.mean():+.2%}")
print("Г9:", "ПОДХОДИТ" if ok else "нет")
