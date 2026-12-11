"""s311 — круглые уровни у пятёрки мажоров (Osler 2003, 2005; правила — research/s311/ВЫВОДЫ.md, записаны до расчёта
доходов). Г27: первое за сутки закрытие 15-мин свечи за круглым уровнем → по ходу 4 ч (каскад стопов за уровнем).
Г28: первое за сутки касание уровня тенью с закрытием по свою сторону → против касания 4 ч (тейки на самом уровне).
Уровни — кратные шага s = 10^k, где s / цена ∈ [0,7%; 7%) по закрытию прошлой свечи; контроль — те же сетки,
сдвинутые на δ·s, δ = 0,01…0,99. Режимы: freq (частоты, без доходов), check (сверка vtrade с mj.trade), test."""
import sys
import numpy as np
import pandas as pd

sys.path.insert(0, "/home/user/mc_research/research/s303"); sys.path.insert(0, "/home/user/mc_research/research/s308")
import mj
import lib

D = "/home/user/mc_data/s311"
BARS, SL, WIN = 16, 0.03, 96


def rolling(a, w, fn):
    """fn (max/min) по окну w прошлых свечей (без текущей): out[j] = fn(a[j−w..j−1]), NaN не мешают."""
    s = pd.Series(a).shift(1)
    return (s.rolling(w, min_periods=w // 2).max() if fn == "max" else s.rolling(w, min_periods=w // 2).min()).values


def prep(g):
    c, h, l = g["c"], g["h"], g["l"]
    cp = np.r_[np.nan, c[:-1]]
    with np.errstate(invalid="ignore", divide="ignore"):
        s = 10.0 ** np.ceil(np.log10(0.007 * cp))
    return dict(cp=cp, s=s, cmax=rolling(c, WIN, "max"), cmin=rolling(c, WIN, "min"),
                hmax=rolling(h, WIN, "max"), lmin=rolling(l, WIN, "min"))


def events(g, P, delta, kind, cool=BARS):
    c, h, l = g["c"], g["h"], g["l"]
    cp, s = P["cp"], P["s"]
    with np.errstate(invalid="ignore"):
        off = delta * s
        up = s * np.ceil((cp - off) / s) + off            # ближайший уровень строго выше (или на) прошлом закрытии
        up = np.where(up <= cp, up + s, up)
        dn = s * np.floor((cp - off) / s) + off            # ближайший уровень ниже или на прошлом закрытии
        if kind == "cross":
            e_up = (c >= up) & (P["cmax"] < up)
            e_dn = (c < dn) & (P["cmin"] >= dn)
            side = np.where(e_up, 1, np.where(e_dn, -1, 0))
        else:
            e_up = (h >= up) & (c < up) & (P["hmax"] < up)       # коснулись сопротивления, закрылись ниже → шорт
            e_dn = (l <= dn) & (c > dn) & (P["lmin"] > dn)       # коснулись поддержки, закрылись выше → лонг
            side = np.where(e_up, -1, np.where(e_dn, 1, 0))
    js = np.flatnonzero(side != 0)
    js = js[(js >= WIN) & (js + BARS < mj.N)]
    keep, last = [], -10 ** 9
    for j in js:                                        # не больше одной сделки за раз по монете
        if j >= last + cool:
            keep.append(j); last = j
    keep = np.array(keep, dtype=np.int64)
    return keep, side[keep].astype(int)


def vtrade(g, js, sides, bars=BARS, sl=SL):
    """Векторный аналог mj.trade: вход по закрытию свечи j, выход через bars свечей или по стопу; комиссия, проскальзывание
    стопа и фандинг — как в mj.trade. → доходы (NaN, если данных нет)."""
    if len(js) == 0:
        return np.array([])
    c, o, h, l = g["c"], g["o"], g["h"], g["l"]
    idx = js[:, None] + np.arange(1, bars + 1)[None, :]
    p0 = c[js]; sd = sides.astype(float)
    hh, ll, oo = h[idx], l[idx], o[idx]
    lim_l = p0 * (1 - sl); lim_s = p0 * (1 + sl)
    hit = np.where(sd[:, None] > 0, ll <= lim_l[:, None], hh >= lim_s[:, None])
    hit &= np.isfinite(np.where(sd[:, None] > 0, ll, hh))
    any_hit = hit.any(1)
    k = np.where(any_hit, hit.argmax(1), bars - 1)
    xj = js + 1 + k
    o_k = oo[np.arange(len(js)), k]
    px_stop = np.where(sd > 0, np.minimum(lim_l, o_k) * (1 - mj.SLIP), np.maximum(lim_s, o_k) * (1 + mj.SLIP))
    px = np.where(any_hit, px_stop, c[js + bars])
    xj = np.where(any_hit, xj, js + bars)
    t0 = mj.bar_end(js); t1 = mj.bar_end(xj)
    a = np.searchsorted(g["ft"], t0, "right"); b = np.searchsorted(g["ft"], t1, "right")
    fnd = g["cf"][b] - g["cf"][a]
    r = sd * (px / p0 - 1) - sd * fnd - mj.FEE
    ok = np.isfinite(p0) & np.isfinite(c[js + bars])
    return np.where(ok, r, np.nan)


def table(G, kind, delta, with_pl=False, bars=BARS):
    rows = []
    for coin in mj.COINS:
        g = G[coin]; P = PRE[coin]
        js, sd = events(g, P, delta, kind, cool=bars)
        js, sd = js[js + bars < mj.N], sd[js + bars < mj.N]
        r = vtrade(g, js, sd, bars)
        d = pd.DataFrame(dict(c=coin, j=js, side=sd, T=mj.bar_end(js).astype(np.int64), r=r))
        if with_pl:
            d["pl"] = [lib.placebo(g, int(j), int(s), bars, SL) for j, s in zip(js, sd)]
        rows.append(d)
    E = pd.concat(rows, ignore_index=True)
    a, b = mj.PER["P1"][0], mj.PER["P3"][1]
    return E[(E["T"] >= a) & (E["T"] < b)].reset_index(drop=True)


def freq(G):
    for kind in ("cross", "touch"):
        E = table(G, kind, 0.0)
        for p, (a, b) in mj.PER.items():
            x = E[(E["T"] >= a) & (E["T"] < b)]
            per = x.groupby("c").size() / mj.months(a, b)
            print(f"{kind} {p}: {len(x) / mj.months(a, b):.1f} в месяц; по монетам " +
                  ", ".join(f"{k} {v:.1f}" for k, v in per.items()) + f"; доля лонгов {np.mean(x['side'] > 0):.0%}")


def check(G):
    """Сверка vtrade с mj.trade на 3000 случайных входах."""
    rng = np.random.default_rng(1)
    bad = 0; n = 0
    for coin in mj.COINS:
        g = G[coin]
        js = rng.integers(200, mj.N - 100, 600); sd = rng.choice([-1, 1], 600)
        v = vtrade(g, js, sd)
        for j, s, x in zip(js, sd, v):
            t = mj.trade(g, int(j), int(s), BARS, SL)
            ref = t[0] if t else np.nan
            if not ((np.isnan(ref) and np.isnan(x)) or abs(ref - x) < 1e-12):
                bad += 1
            n += 1
    print(f"сверка vtrade и mj.trade: {n} входов, расхождений {bad}")


def test(G):
    res = {}
    names = {"cross": "Г27 пробой круглого уровня → по ходу", "touch": "Г28 касание круглого уровня → против"}
    a, b = mj.PER["P3"]
    for kind in ("cross", "touch"):
        E = table(G, kind, 0.0, with_pl=True)
        ok = mj.report(E, "r", "pl", f"{names[kind]}, 4 ч, стоп 3%")
        m6, m3 = [], []
        for d in np.round(np.arange(0, 1, 0.01), 2):
            X = E if d == 0 else table(G, kind, d)
            m6.append(X["r"].mean()); m3.append(X.loc[(X["T"] >= a) & (X["T"] < b), "r"].mean())
        m6, m3 = np.array(m6), np.array(m3)
        r6 = int((m6[1:] < m6[0]).sum()); r3 = int((m3[1:] < m3[0]).sum())
        mech = r6 >= 95
        print(f"  механизм: круглая сетка за шесть лет {m6[0]:+.3%}, выше {r6} из 99 сдвигов (медиана сдвигов {np.median(m6[1:]):+.3%},"
              f" 5–95% {np.percentile(m6[1:], 5):+.3%} … {np.percentile(m6[1:], 95):+.3%}) → {'да' if mech else 'нет'};"
              f" на P3 выше {r3} из 99")
        res[names[kind]] = (ok, mech)
        print("  по монетам и периодам (средний доход):")
        print(lib.by_coin(E).to_string())
        for bars, nm in ((4, "1 ч"), (96, "24 ч")):
            mj.report(table(G, kind, 0.0, with_pl=True, bars=bars), "r", "pl", f"  для отчёта: {names[kind]}, срок {nm}")
        E.to_pickle(f"{D}/{kind}.pkl")
    print("ИТОГ (порог, механизм):", res)


if __name__ == "__main__":
    G = mj.grid()
    PRE = {c: prep(G[c]) for c in mj.COINS}
    mode = sys.argv[1] if len(sys.argv) > 1 else "freq"
    if mode == "freq":
        freq(G)
    elif mode == "check":
        check(G)
    elif mode == "test":
        test(G)
