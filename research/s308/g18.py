"""s308 — Г18: рывок мажора, который ведёт перп, а не спот → против хода 24 ч (research/s307/ВЫВОДЫ.md).
Спот — 15-мин свечи Binance к USDT (/home/user/mc_data/s306/try). Запуск: python3 -I g18.py"""
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, "/home/user/mc_research/research/s308")
import lib  # noqa: E402
from lib import mj  # noqa: E402

G = mj.grid()


def spot_qv(c):
    z = np.load(f"/home/user/mc_data/s306/try/{c}USDT.npz")
    j = ((z["t"] - mj.G0) // mj.BAR).astype(np.int64)
    ok = (j >= 0) & (j < mj.N)
    a = np.full(mj.N, np.nan); a[j[ok]] = z["qv"][ok]
    return a


def events():
    rows = []
    for c, g in G.items():
        nh = mj.N // 4
        ch = g["c"][3:4 * nh:4]                         # закрытие часа h — свеча 4h + 3
        pq = g["qv"][:4 * nh].reshape(nh, 4).sum(1)
        sq = spot_qv(c)[:4 * nh].reshape(nh, 4).sum(1)
        rh = np.r_[np.nan, ch[1:] / ch[:-1] - 1]
        q = sq / (sq + pq)
        sig = pd.Series(rh).rolling(720, min_periods=500).std().shift(1).values
        qmed = pd.Series(q).rolling(720, min_periods=500).median().shift(1).values
        qrel = q / qmed
        last = -10 ** 9
        hist = []                                        # (час, q_rel) прошлых событий
        for h in range(721, nh - 1):
            if not (np.isfinite(rh[h]) and np.isfinite(sig[h]) and abs(rh[h]) >= 2 * sig[h]):
                continue
            if h - last < 24:
                continue
            last = h
            if not np.isfinite(qrel[h]):
                continue
            past = [v for (hh, v) in hist if h - hh <= 180 * 24]
            hist.append((h, qrel[h]))
            if len(past) < 10:
                continue
            p33, p67 = np.percentile(past, [100 / 3, 200 / 3])
            kind = "перп" if qrel[h] <= p33 else ("спот" if qrel[h] >= p67 else "середина")
            j = 4 * h + 3
            side = -1 if rh[h] > 0 else 1
            x = mj.trade(g, j, side, 96, 0.10)
            x8 = mj.trade(g, j, side, 32, 0.10)
            if not x:
                continue
            rows.append(dict(c=c, T=mj.bar_end(j), j=j, side=side, kind=kind, rh=rh[h], qrel=qrel[h], r=x[0],
                             r8=x8[0] if x8 else np.nan, pl=lib.placebo(g, j, side, 96, 0.10)))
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
    print("рывков в месяц на P3 (все):", round(len(E[E["T"] >= mj.PER["P3"][0]]) / mj.months(*mj.PER["P3"]), 1))
    M = E[E.kind == "перп"]
    ok = mj.report(M, "r", "pl", "Г18 основная: рывок «ведёт перп» → против хода 24 ч, стоп 10%")
    print("  по монетам:\n" + lib.by_coin(M).to_string())
    print("  «ведёт спот», та же сделка: " + per(E[E.kind == "спот"]))
    print("  середина: " + per(E[E.kind == "середина"]))
    print("  срок 8 ч, «ведёт перп»: " + per(M, "r8") + "\n  срок 8 ч, «ведёт спот»: " + per(E[E.kind == "спот"], "r8"))
    print("  «ведёт перп» после роста: " + per(M[M.rh > 0]) + "\n  «ведёт перп» после падения: " + per(M[M.rh < 0]))
    print("ИТОГ: Г18", ok)
