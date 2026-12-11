"""s308 — общее для проверки Г12–Г18 (правила — research/s307/ВЫВОДЫ.md): сетка s303/mj.py, плацебо s302, календарь NYSE,
перевод времени Нью-Йорка в номер свечи."""
import datetime as dt
import sys
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

sys.path.insert(0, "/home/user/mc_research/research/s303")
import mj  # noqa: E402

NY = ZoneInfo("America/New_York")
PLD = (-21, -14, -7, 7, 14, 21)
DAYB = 96


def placebo(g, j, side, bars, sl=None):
    """Средний доход той же сделки ±7, 14, 21 сут (s302)."""
    out = []
    for d in PLD:
        k = j + d * DAYB
        if 0 <= k and k + bars < mj.N:
            x = mj.trade(g, k, side, bars, sl)
            if x:
                out.append(x[0])
    return np.mean(out) if out else np.nan


def jclose(ts):
    """Номер свечи, которая закрывается в момент ts (секунды UTC, кратно 900)."""
    return int((ts - mj.G0) // mj.BAR) - 1


def day0(ts):
    """Номер первой свечи суток UTC, начавшихся в ts."""
    return int((ts - mj.G0) // mj.BAR)


def easter(y):
    a = y % 19; b, c = divmod(y, 100); d, e = divmod(b, 4); f = (b + 8) // 25; g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30; i, k = divmod(c, 4); l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451; mo, da = divmod(h + l - 7 * m + 114, 31)
    return dt.date(y, mo, da + 1)


def nth_weekday(y, m, wd, n):
    d = dt.date(y, m, 1)
    d += dt.timedelta((wd - d.weekday()) % 7)
    return d + dt.timedelta(7 * (n - 1))


def last_weekday(y, m, wd):
    d = dt.date(y + (m == 12), m % 12 + 1, 1) - dt.timedelta(1)
    return d - dt.timedelta((d.weekday() - wd) % 7)


def observed(d, sat_to_fri=True):
    if d.weekday() == 5:
        return d - dt.timedelta(1) if sat_to_fri else None
    if d.weekday() == 6:
        return d + dt.timedelta(1)
    return d


def nyse_holidays(y):
    h = {observed(dt.date(y, 1, 1), sat_to_fri=False), nth_weekday(y, 1, 0, 3), nth_weekday(y, 2, 0, 3),
         easter(y) - dt.timedelta(2), last_weekday(y, 5, 0), observed(dt.date(y, 7, 4)), nth_weekday(y, 9, 0, 1),
         nth_weekday(y, 11, 3, 4), observed(dt.date(y, 12, 25))}
    if y >= 2022:
        h.add(observed(dt.date(y, 6, 19)))
    if y == 2025:
        h.add(dt.date(2025, 1, 9))
    h.discard(None)
    return h


def nyse_days(a="2020-08-01", b="2026-12-01"):
    """Торговые дни NYSE (dt.date) и множество коротких дней (закрытие в 13:00)."""
    days, short = [], set()
    d = dt.date.fromisoformat(a)
    hol = {}
    while d < dt.date.fromisoformat(b):
        if d.year not in hol:
            hol[d.year] = nyse_holidays(d.year)
        if d.weekday() < 5 and d not in hol[d.year]:
            days.append(d)
            if (d.month == 7 and d.day == 3) or (d.month == 12 and d.day == 24) or \
                    (d.month == 11 and d.weekday() == 4 and d - dt.timedelta(1) == nth_weekday(d.year, 11, 3, 4)):
                short.add(d)
        d += dt.timedelta(1)
    return days, short


def et_ts(d, hh, mm):
    """Время Нью-Йорка (дата, часы, минуты) → секунды UTC."""
    return int(dt.datetime(d.year, d.month, d.day, hh, mm, tzinfo=NY).timestamp())


def period_of(T):
    for p, (a, b) in mj.PER.items():
        if a <= T < b:
            return p
    return None


def by_coin(E, col="r"):
    """Средний доход по монетам и периодам (для дозы)."""
    E = E.assign(P=E["T"].map(period_of))
    return E.pivot_table(index="c", columns="P", values=col, aggfunc="mean").round(5)


def line(x, T, label):
    s = mj.tstat(x, T)
    return f"  {label}: n {s['n']}, {s['m']:+.3%} (t {s['t']:+.2f})"
