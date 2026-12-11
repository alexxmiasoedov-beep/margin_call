"""s303 — общее для проверок по мажорам: сетка 15-мин свечей пяти монет, фандинг, сделка со стопом, статистика.
Порог и правила — research/s302/ВЫВОДЫ.md."""
import numpy as np
import pandas as pd

D = "/home/user/mc_data/s303"
COINS = ["BTC", "ETH", "XRP", "SOL", "TRX"]
BAR, H, DAY, WEEK = 900, 3600, 86400, 7 * 86400
FEE, SLIP = 0.001, 0.002
ts = lambda s: int(pd.Timestamp(s, tz="UTC").timestamp())
PER = {"P1": (ts("2020-10-01"), ts("2022-10-01")), "P2": (ts("2022-10-01"), ts("2024-10-01")),
       "P3": (ts("2024-10-01"), ts("2026-12-01"))}
G0 = ts("2020-09-01"); G1 = ts("2026-12-01")
N = (G1 - G0) // BAR                                     # сетка: свеча j начинается в G0 + j·900


def grid():
    """{монета: dict(o, h, l, c, qv, tb — массивы на сетке, NaN где свечи нет; ft, fr — фандинг)}."""
    out = {}
    for c in COINS:
        z = np.load(f"{D}/{c}.npz")
        j = ((z["t"] - G0) // BAR).astype(np.int64)
        ok = (j >= 0) & (j < N)
        g = {}
        for x in ("o", "h", "l", "c", "qv", "tb"):
            a = np.full(N, np.nan); a[j[ok]] = z[x][ok]; g[x] = a
        g["ft"], g["fr"] = z["ft"].astype(np.int64), z["fr"].astype(float)
        g["cf"] = np.r_[0.0, np.cumsum(g["fr"])]
        out[c] = g
    return out


def fund(g, t0, t1):
    """Сумма ставок начислений во (t0, t1]."""
    a = np.searchsorted(g["ft"], t0, "right"); b = np.searchsorted(g["ft"], t1, "right")
    return g["cf"][b] - g["cf"][a]


def bar_end(j):
    return G0 + (j + 1) * BAR


def trade(g, j, side, bars, sl=None):
    """Вход по закрытию свечи j, выход по закрытию свечи j + bars; side +1 лонг, −1 шорт; стоп sl — доля цены (худшая из
    цены стопа и открытия свечи, плюс 0,2%). → (доход после комиссии и фандинга, причина) или None."""
    if j + bars >= N:
        return None
    c, o, h, l = g["c"], g["o"], g["h"], g["l"]
    p0 = c[j]
    seg = c[j + 1:j + bars + 1]
    if not np.isfinite(p0) or not np.isfinite(seg[-1]):
        return None
    px, xj, why = c[j + bars], j + bars, "время"
    if sl is not None:
        for k in range(j + 1, j + bars + 1):
            if side > 0 and np.isfinite(l[k]) and l[k] <= p0 * (1 - sl):
                px, xj, why = min(p0 * (1 - sl), o[k]) * (1 - SLIP), k, "стоп"; break
            if side < 0 and np.isfinite(h[k]) and h[k] >= p0 * (1 + sl):
                px, xj, why = max(p0 * (1 + sl), o[k]) * (1 + SLIP), k, "стоп"; break
    r = side * (px / p0 - 1) - side * fund(g, bar_end(j), bar_end(xj)) - FEE
    return r, why


def tstat(x, T):
    x = np.asarray(x, float); T = np.asarray(T, np.int64)
    ok = np.isfinite(x); x, T = x[ok], T[ok]
    n = len(x)
    if n < 5:
        return dict(m=np.nan, t=np.nan, n=n)
    m = x.mean()
    g = pd.Series(x - m).groupby(T // WEEK).sum().values
    se = np.sqrt((g ** 2).sum()) / n
    return dict(m=m, t=m / se if se > 0 else np.nan, n=n)


def months(a, b):
    return (b - a) / (30.44 * DAY)


def report(E, col="r", pl="pl", label=""):
    """E — таблица сделок: T (время входа), col — доход, pl — средний доход плацебо. Печатает строки по периодам и
    проверку порога s302 на P3. → True, если порог пройден."""
    out = {}
    print(f"--- {label}")
    for p, (a, b) in PER.items():
        x = E[(E["T"] >= a) & (E["T"] < b) & E[col].notna()]
        s = tstat(x[col], x["T"])
        line = f"  {p}: n {s['n']:5d} ({s['n'] / months(a, b):5.1f}/мес) {s['m']:+.3%} (t {s['t']:+.2f})"
        if p == "P3" and len(x) >= 10:
            med = x["T"].median(); h1, h2 = x[x["T"] <= med], x[x["T"] > med]
            s1, s2 = tstat(h1[col], h1["T"]), tstat(h2[col], h2["T"])
            d = x[col] - x[pl]; okd = d.notna()
            sp = tstat(d[okd], x["T"][okd])
            line += (f" | половины {s1['m']:+.3%} (t {s1['t']:+.1f}) / {s2['m']:+.3%} (t {s2['t']:+.1f}) | плацебо "
                     f"{x[pl].mean():+.3%}, сверх {sp['m']:+.3%} (t {sp['t']:+.2f})")
            out.update(n_mo=s["n"] / months(a, b), m=s["m"], t=s["t"], h1=s1["m"], h2=s2["m"], tp=sp["t"])
        out[p] = s["m"]
        print(line)
    if "m" in out:
        ok = [("≥ 20 в мес.", out["n_mo"] >= 20), ("среднее > 0", out["m"] > 0), ("t ≥ 3", out["t"] >= 3),
              ("половины > 0", out["h1"] > 0 and out["h2"] > 0), ("сверх плацебо t ≥ 2", out["tp"] >= 2),
              ("P1, P2 ≥ 0", out["P1"] >= 0 and out["P2"] >= 0)]
        print("  порог: " + "; ".join(f"{a} {'да' if b else 'НЕТ'}" for a, b in ok)
              + ("  → ПОДХОДИТ" if all(b for _, b in ok) else "  → не подходит"))
        return all(b for _, b in ok)
    return False
