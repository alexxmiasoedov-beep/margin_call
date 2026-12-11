"""s312 — разбор сделок s308 Г13 по сторонам на P1–P3 с плацебо (k 1,0 / 1,5 / 2,0). Запуск: python3 -I g13side.py"""
import sys
sys.path.insert(0, "/home/user/mc_research/research/s308")
import numpy as np, pandas as pd
import intraday as I
from lib import mj
out = {}
for k in (1.5, 1.0, 2.0):
    E = I.g13(k)
    E.to_pickle(f"/home/user/mc_data/s312/g13_k{k}.pkl")
    for side, nm in ((1, "лонг"), (-1, "шорт")):
        x = E[E.side == side]
        row = []
        for p, (a, b) in mj.PER.items():
            y = x[(x["T"] >= a) & (x["T"] < b)]
            s = mj.tstat(y["r"], y["T"]); d = (y["r"] - y["pl"]); ok = d.notna()
            sp = mj.tstat(d[ok], y["T"][ok])
            row.append(f"{p} {s['m']:+.2%} (t {s['t']:+.1f}, {s['n']/mj.months(a,b):.1f}/м; пл {y['pl'].mean():+.2%}; сверх {sp['m']:+.2%} t {sp['t']:+.1f})")
        s = mj.tstat(x["r"], x["T"]); d = x["r"] - x["pl"]; ok = d.notna(); sp = mj.tstat(d[ok], x["T"][ok])
        print(f"k {k} {nm}: " + " | ".join(row))
        print(f"     шесть лет: {s['m']:+.3%} (t {s['t']:+.2f}, n {s['n']}); сверх плацебо {sp['m']:+.3%} (t {sp['t']:+.2f})")
