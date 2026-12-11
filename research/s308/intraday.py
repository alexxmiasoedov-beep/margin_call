"""s308 — Г12 (пробой волатильности от корейских суток), Г13 (моментум «аномального дня»), Г14 (окно расчёта 07:30–08:00
UTC → против хода). Правила — research/s307/ВЫВОДЫ.md. Запуск: python3 -I intraday.py"""
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, "/home/user/mc_research/research/s308")
import lib  # noqa: E402
from lib import mj  # noqa: E402

G = mj.grid()
DAY0 = mj.G0 + 86400                                   # первые сутки с прошлыми сутками на сетке
NDAYS = (mj.G1 - DAY0) // 86400


def g12(shift_h=0, k=0.5, mode="close", filt=False, mirror=False):
    """Пробой от начала суток со сдвигом shift_h часов от 00 UTC. mode: close — вход на закрытии свечи касания;
    stop — по цене max(цель, открытие) + 0,05%."""
    rows = []
    for c, g in G.items():
        o, h, l, cl = g["o"], g["h"], g["l"], g["c"]
        dcl = []                                        # закрытия суток для фильтра средней
        for d in range(NDAYS):
            j0 = lib.day0(DAY0 + d * 86400) + shift_h * 4
            if j0 + 96 >= mj.N:
                break
            pv = slice(j0 - 96, j0)
            ph, pl_ = h[pv], l[pv]
            okp = np.isfinite(ph) & np.isfinite(pl_)
            dcl.append(cl[j0 - 1])
            if okp.sum() < 90 or not np.isfinite(o[j0]):
                continue
            R = np.nanmax(ph) - np.nanmin(pl_)
            O = o[j0]
            if filt:
                last5 = [x for x in dcl[-5:] if np.isfinite(x)]
                if len(last5) < 5 or not O > np.mean(last5):
                    continue
            tgt = O - k * R if mirror else O + k * R
            side = -1 if mirror else 1
            for kk in range(95):
                j = j0 + kk
                hit = (l[j] <= tgt) if mirror else (h[j] >= tgt)
                if np.isfinite(h[j]) and hit:
                    bars = j0 + 95 - j
                    if mode == "close":
                        x = mj.trade(g, j, side, bars)
                        if not x:
                            break
                        r = x[0]
                    else:
                        pe = (min(tgt, o[j]) * (1 - 0.0005)) if mirror else (max(tgt, o[j]) * (1 + 0.0005))
                        px = cl[j0 + 95]
                        if not np.isfinite(px):
                            break
                        r = side * (px / pe - 1) - side * mj.fund(g, mj.G0 + j * mj.BAR, mj.bar_end(j0 + 95)) - mj.FEE
                    rows.append(dict(c=c, T=mj.bar_end(j), j=j, side=side, bars=bars, r=r,
                                     pl=lib.placebo(g, j, side, bars) if mode == "close" else np.nan))
                    break
    return pd.DataFrame(rows)


def daily_ret(g):
    """Доход суток UTC d: закрытие 24:00 / закрытие 00:00 − 1, по индексу суток от DAY0."""
    c = g["c"]
    out = np.full(NDAYS, np.nan)
    for d in range(NDAYS):
        j0 = lib.day0(DAY0 + d * 86400)
        if j0 + 95 < mj.N:
            out[d] = c[j0 + 95] / c[j0 - 1] - 1
    return out


def g13(k=1.5):
    rows = []
    for c, g in G.items():
        cl = g["c"]
        dr = daily_ret(g)
        for d in range(30, NDAYS):
            j0 = lib.day0(DAY0 + d * 86400)
            if j0 + 96 >= mj.N:
                break
            past = dr[d - 30:d]
            if np.isfinite(past).sum() < 25 or not np.isfinite(cl[j0 - 1]):
                continue
            sig = np.nanstd(past, ddof=1)
            base = cl[j0 - 1]
            for hh in range(1, 21):
                jh = j0 + 4 * hh - 1
                if not np.isfinite(cl[jh]):
                    continue
                rh = cl[jh] / base - 1
                if abs(rh) >= k * sig:
                    side = 1 if rh > 0 else -1
                    bars = j0 + 95 - jh
                    x = mj.trade(g, jh, side, bars)
                    if x:
                        rows.append(dict(c=c, T=mj.bar_end(jh), j=jh, side=side, bars=bars, r=x[0], hh=hh,
                                         pl=lib.placebo(g, jh, side, bars)))
                    break
    return pd.DataFrame(rows)


def g14(w0=30, k=1.25, hold=8, fri=False):
    """Окно: свечи w0, w0 + 1 от начала суток (30 → 07:30–08:00); сделка против хода окна с закрытия свечи w0 + 1."""
    rows = []
    for c, g in G.items():
        o, cl = g["o"], g["c"]
        rw = np.full(NDAYS, np.nan)
        for d in range(NDAYS):
            j0 = lib.day0(DAY0 + d * 86400)
            if j0 + w0 + 1 + hold >= mj.N:
                break
            rw[d] = cl[j0 + w0 + 1] / o[j0 + w0] - 1
        for d in range(60, NDAYS):
            j0 = lib.day0(DAY0 + d * 86400)
            if j0 + w0 + 1 + hold >= mj.N or not np.isfinite(rw[d]):
                continue
            if fri and pd.Timestamp(DAY0 + d * 86400, unit="s").weekday() != 4:
                continue
            past = rw[d - 60:d]
            if np.isfinite(past).sum() < 40:
                continue
            sig = np.nanstd(past, ddof=1)
            if abs(rw[d]) < k * sig:
                continue
            side = -1 if rw[d] > 0 else 1
            j = j0 + w0 + 1
            x = mj.trade(g, j, side, hold, 0.03)
            if x:
                rows.append(dict(c=c, T=mj.bar_end(j), j=j, side=side, r=x[0], why=x[1],
                                 pl=lib.placebo(g, j, side, hold, 0.03)))
    return pd.DataFrame(rows)


def per(E, col="r"):
    out = []
    for p, (a, b) in mj.PER.items():
        x = E[(E["T"] >= a) & (E["T"] < b)]
        s = mj.tstat(x[col], x["T"])
        out.append(f"{p} {s['m']:+.3%} (t {s['t']:+.2f}, {s['n'] / mj.months(a, b):.1f}/мес)")
    return "; ".join(out)


if __name__ == "__main__":
    print("=== Г12 — пробой волатильности от 00 UTC, k 0,5, лонг до 24:00")
    E = g12()
    ok12 = mj.report(E, "r", "pl", "Г12 основная")
    print("  по монетам (доза: XRP, TRX против BTC, ETH):\n" + lib.by_coin(E).to_string())
    for sh in (6, 12, 18):
        print(f"  контроль — начало суток {sh:02d} UTC: " + per(g12(shift_h=sh)))
    print("  (а) вход по цене цели: " + per(g12(mode="stop")))
    print("  (б) фильтр средней 5 сут: " + per(g12(filt=True)))
    print("  (в) зеркальный шорт: " + per(g12(mirror=True)))

    print("\n=== Г13 — аномальный день, k 1,5, по ходу до 24:00")
    E = g13()
    ok13 = mj.report(E, "r", "pl", "Г13 основная")
    print("  стороны: лонг " + per(E[E.side == 1]) + "\n           шорт " + per(E[E.side == -1]))
    print("  k = 1,0: " + per(g13(1.0)))

    print("\n=== Г14 — окно 07:30–08:00 UTC ≥ 1,25σ → против, 08:00–10:00, стоп 3%")
    E = g14()
    ok14 = mj.report(E, "r", "pl", "Г14 основная")
    for w0, nm in ((26, "06:30–07:00 → 07:00–09:00"), (34, "08:30–09:00 → 09:00–11:00")):
        C = g14(w0=w0)
        print(f"  контроль {nm}: " + per(C))
    print("  порог 1,5σ: " + per(g14(k=1.5)))
    print("  пятницы: " + per(g14(fri=True)))
    print("  выход в 12:00: " + per(g14(hold=16)))
    print("\nИТОГ: Г12", ok12, "Г13", ok13, "Г14", ok14)
