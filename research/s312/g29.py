"""s312 — Г29 на независимой выборке 2018–2020 гг. (спот Binance, BTC ETH XRP TRX). Правило — лонговая часть
s308/intraday.g13 (тот же код: модуль s308 переключается на сетку s312). Запись до расчёта — ВЫВОДЫ.md.
Запуск: python3 -I g29.py (после data.py)"""
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, "/home/user/mc_research/research/s308")
import intraday as I  # noqa: E402  (загружает сетку s303 — дальше подменяется)
import lib  # noqa: E402
from lib import mj  # noqa: E402

mj.D = "/home/user/mc_data/s312/spot"
mj.COINS = ["BTC", "ETH", "XRP", "TRX"]
mj.G0 = mj.ts("2017-12-01"); mj.G1 = mj.ts("2020-10-01")
mj.N = (mj.G1 - mj.G0) // mj.BAR
mj.PER = {"A": (mj.ts("2018-01-01"), mj.ts("2019-10-01")), "B": (mj.ts("2019-10-01"), mj.ts("2020-10-01"))}
I.G = mj.grid()
I.DAY0 = mj.G0 + 86400
I.NDAYS = (mj.G1 - I.DAY0) // 86400
ALL = (mj.ts("2018-01-01"), mj.ts("2020-10-01"))


def stat(x, col="r"):
    s = mj.tstat(x[col], x["T"]); d = x[col] - x["pl"]; ok = d.notna(); sp = mj.tstat(d[ok], x["T"][ok])
    return s, sp


def line(E, label, col="r"):
    parts = []
    for p, (a, b) in list(mj.PER.items()) + [("всё", ALL)]:
        x = E[(E["T"] >= a) & (E["T"] < b) & E[col].notna()]
        s, sp = stat(x, col)
        parts.append(f"{p}: n {s['n']} ({s['n'] / mj.months(a, b):.1f}/мес) {s['m']:+.3%} (t {s['t']:+.2f}); "
                     f"плацебо {x['pl'].mean():+.3%}, сверх {sp['m']:+.3%} (t {sp['t']:+.2f})")
    print(f"--- {label}\n  " + "\n  ".join(parts))


def variant(E, shift=0, hold=None):
    """Те же входы: вход на shift свечей позже; выход в 24:00 или через hold свечей."""
    rows = []
    for _, e in E.iterrows():
        g = I.G[e.c]; j = int(e.j) + shift
        bars = int(e.bars) - shift if hold is None else hold
        x = mj.trade(g, j, int(e.side), bars)
        if x:
            rows.append(dict(c=e.c, T=mj.bar_end(j), r=x[0], pl=lib.placebo(g, j, int(e.side), bars)))
    return pd.DataFrame(rows)


if __name__ == "__main__":
    res = {}
    for k in (1.0, 1.5, 2.0):
        E = I.g13(k)
        E.to_pickle(f"/home/user/mc_data/s312/g29_k{k}.pkl")
        res[k] = E
        line(E[E.side == 1], f"k {k}: лонг (Г29{' — основная' if k == 1.0 else ''})")
        line(E[E.side == -1], f"k {k}: шорт (для отчёта)")
    L = res[1.0][res[1.0].side == 1]
    x = L[(L["T"] >= ALL[0]) & (L["T"] < ALL[1])]
    s, sp = stat(x)
    sub = [x[(x["T"] >= a) & (x["T"] < b)]["r"].mean() for a, b in mj.PER.values()]
    ok = [("среднее > 0 и t ≥ 2", s["m"] > 0 and s["t"] >= 2), ("сверх плацебо > 0 и t ≥ 1,5", sp["m"] > 0 and sp["t"] >= 1.5),
          ("A и B > 0", all(v > 0 for v in sub))]
    print("\nПОДТВЕРЖДЕНИЕ Г29 (k 1,0): " + "; ".join(f"{a} — {'да' if b else 'НЕТ'}" for a, b in ok)
          + ("  → ПОДТВЕРЖДЕНО" if all(b for _, b in ok) else "  → НЕ подтверждено"))
    print("\nДля отчёта (k 1,0, лонг):")
    line(variant(L, hold=32), "выход через 8 ч")
    line(variant(L, shift=1), "вход на свечу позже (+15 мин)")
    print("  по монетам (всё): " + "; ".join(
        f"{c} {g['r'].mean():+.2%} (n {len(g)}, сверх {(g['r'] - g['pl']).mean():+.2%})" for c, g in x.groupby("c")))
    print("  по часу входа (всё): " + "; ".join(
        f"{a}–{b} ч {g['r'].mean():+.2%} (n {len(g)})" for (a, b), g in
        ((ab, x[(x.hh >= ab[0]) & (x.hh <= ab[1])]) for ab in ((1, 4), (5, 8), (9, 12), (13, 16), (17, 20)))))
    print("  по годам: " + "; ".join(f"{y} {g['r'].mean():+.2%} (n {len(g)}, сверх {(g['r'] - g['pl']).mean():+.2%})"
                                    for y, g in x.groupby(pd.to_datetime(x["T"], unit="s").dt.year)))
