"""s312 — устойчивость Г29 (лонговая часть s308 Г13, k 1,0) на P1–P3: половины P3, годы, монеты, час входа, выход
через 8 ч, вход на 15 мин позже, стоп 5%, одновременные позиции, просадка; общий итог 2018–2026 гг. вместе с выборкой
s312. Только для отчёта: правило не меняется. Запуск: python3 -I robust.py (после g13side.py и g29.py)"""
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, "/home/user/mc_research/research/s308")
import intraday as I  # noqa: E402
import lib  # noqa: E402
from lib import mj  # noqa: E402

E = pd.read_pickle("/home/user/mc_data/s312/g13_k1.0.pkl")
L = E[E.side == 1].copy()
P3 = mj.PER["P3"]


def st(x, col="r"):
    s = mj.tstat(x[col], x["T"]); d = x[col] - x["pl"]; ok = d.notna(); sp = mj.tstat(d[ok], x["T"][ok])
    return f"{s['m']:+.3%} (t {s['t']:+.2f}, n {s['n']}); сверх плацебо {sp['m']:+.3%} (t {sp['t']:+.2f})"


def per(x, col="r"):
    return " | ".join(f"{p} {mj.tstat(x[(x['T'] >= a) & (x['T'] < b)][col], x[(x['T'] >= a) & (x['T'] < b)]['T'])['m']:+.2%}"
                      for p, (a, b) in mj.PER.items())


def variant(x, shift=0, hold=None, sl=None):
    rows = []
    for _, e in x.iterrows():
        g = I.G[e.c]; j = int(e.j) + shift
        bars = int(e.bars) - shift if hold is None else hold
        y = mj.trade(g, j, 1, bars, sl)
        if y:
            rows.append(dict(c=e.c, T=mj.bar_end(j), r=y[0], why=y[1], pl=lib.placebo(g, j, 1, bars, sl)))
    return pd.DataFrame(rows)


if __name__ == "__main__":
    print("Г29 на P1–P3 (k 1,0, лонг): " + per(L) + "\n  шесть лет: " + st(L))
    x3 = L[(L["T"] >= P3[0]) & (L["T"] < P3[1])]
    med = x3["T"].median()
    print("  P3 половины: " + st(x3[x3["T"] <= med]) + "  ||  " + st(x3[x3["T"] > med]))
    yr = pd.to_datetime(L["T"], unit="s").dt.year
    print("  по годам: " + "; ".join(f"{y} {g['r'].mean():+.2%} (n {len(g)}, сверх {(g['r'] - g['pl']).mean():+.2%})"
                                    for y, g in L.groupby(yr)))
    print("  по монетам: " + "; ".join(f"{c} {g['r'].mean():+.2%} (n {len(g)}, сверх {(g['r'] - g['pl']).mean():+.2%}; "
                                      f"{per(g)})" for c, g in L.groupby("c")))
    print("  по часу входа: " + "; ".join(
        f"{a}–{b} ч {g['r'].mean():+.2%} (n {len(g)}, сверх {(g['r'] - g['pl']).mean():+.2%})" for (a, b), g in
        ((ab, L[(L.hh >= ab[0]) & (L.hh <= ab[1])]) for ab in ((1, 4), (5, 8), (9, 12), (13, 16), (17, 20)))))
    for lab, kw in (("выход через 8 ч", dict(hold=32)), ("вход на 15 мин позже", dict(shift=1)), ("стоп 5%", dict(sl=0.05))):
        V = variant(L, **kw)
        print(f"  {lab}: {per(V)}; шесть лет {st(V)}" + (f"; стопов {(V.why == 'стоп').mean():.1%}" if "sl" in kw else ""))
    # одновременные позиции и просадка по сумме сделок (1 доля на сделку)
    T0 = L["j"].to_numpy(); T1 = T0 + L["bars"].to_numpy()
    ev = sorted([(a, 1) for a in T0] + [(b, -1) for b in T1]); cur = mx = 0
    for _, s in ev:
        cur += s; mx = max(mx, cur)
    cum = L.sort_values("T")["r"].cumsum().to_numpy()
    dd = (cum - np.maximum.accumulate(cum)).min()
    print(f"  одновременно позиций до {mx}; сумма доходов за шесть лет {cum[-1]:+.1%} на долю, худшая просадка {dd:+.1%}")
    S = pd.read_pickle("/home/user/mc_data/s312/g29_k1.0.pkl")
    S = S[(S.side == 1) & (S["T"] >= mj.ts("2018-01-01"))]
    A = pd.concat([S[["T", "r", "pl"]], L[["T", "r", "pl"]]])
    print("2018–2026 вместе (спот 2018–2020 + перпы 2020–2026): " + st(A))
