"""s308 — Г15: отрицательный фандинг ниже своей нормы → лонг 24 ч (research/s307/ВЫВОДЫ.md). Запуск: python3 -I g15.py"""
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, "/home/user/mc_research/research/s308")
sys.path.insert(0, "/home/user/mc_research/research/s307")
import lib  # noqa: E402
import pos  # noqa: E402
from lib import mj  # noqa: E402

G = mj.grid()


def events(win=270, mode="main"):
    rows = []
    for c, g in G.items():
        ft, fr = g["ft"], g["fr"]
        oi = pos.metrics(c)["sum_open_interest"] if mode == "k33" else None
        last = -10 ** 12
        npos = 0
        for i in range(len(ft)):
            T = int(ft[i])
            f = fr[i]
            prev_pos = npos
            npos = npos + 1 if f > 0 else 0
            if T % 28800 != 0 or i < 200 or not np.isfinite(f):
                continue
            past = fr[max(0, i - win):i]
            if mode == "regime":
                ev = f < 0 and prev_pos >= 9
            else:
                ev = f < 0 and f <= np.nanpercentile(past, 10)
            if not ev or T - last < 86400:
                continue
            j = int((T - mj.G0) // mj.BAR)                  # свеча T … T + 15 мин, вход на её закрытии
            if j - 96 < 0 or j + 96 >= mj.N:
                continue
            if mode == "k33":
                cl = g["c"]
                if not (np.isfinite(oi[j]) and np.isfinite(oi[j - 96]) and oi[j] >= oi[j - 96]
                        and cl[j] / cl[j - 96] - 1 >= -0.01):
                    continue
            x = mj.trade(g, j, 1, 96, 0.10)
            if not x:
                continue
            last = T
            rows.append(dict(c=c, T=mj.bar_end(j), j=j, f=f, r=x[0], why=x[1], pl=lib.placebo(g, j, 1, 96, 0.10)))
    return pd.DataFrame(rows)


def per(E, col="r"):
    out = []
    for p, (a, b) in mj.PER.items():
        x = E[(E["T"] >= a) & (E["T"] < b)]
        s = mj.tstat(x[col], x["T"])
        out.append(f"{p} {s['m']:+.3%} (t {s['t']:+.2f}, {s['n'] / mj.months(a, b):.1f}/мес)")
    return "; ".join(out)


if __name__ == "__main__":
    E = events()
    ok = mj.report(E, "r", "pl", "Г15 основная: f < 0 и ≤ 10-го перцентиля 270 начислений → лонг 24 ч, стоп 10%")
    print("  по монетам:\n" + lib.by_coin(E).to_string())
    print("  стопов: " + f"{(E.why == 'стоп').mean():.1%}")
    print("  окно 180 сут: " + per(events(540)))
    print("  условие K33 (OI за 24 ч ≥ 0, цена ≥ −1%; позиции с 2021 г.): " + per(events(mode="k33")))
    print("  первое отрицательное после ≥ 9 положительных: " + per(events(mode="regime")))
    print("ИТОГ: Г15", ok)
