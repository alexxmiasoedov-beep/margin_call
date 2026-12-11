"""s310 — Г26: поток тейкеров опционов Deribit, взвешенный по дельте, как сигнал направления BTC и ETH (правила —
research/s310/ВЫВОДЫ.md, записаны до расчёта доходов). Данные — выгрузка s309 (`/home/user/mc_data/s309/drb`, сделки
по часам и опционам с 21.11.2024), перпы — s303/mj.py.
Режимы: build — часовые ряды потока (OTM: |дельта| < 0,4; ATM: остальные) → /home/user/mc_data/s310/flow_<CUR>.npz;
freq — частоты событий без доходов; test — доходы и порог."""
import math
import sys
import numpy as np
import pandas as pd

sys.path.insert(0, "/home/user/mc_research/research/s303"); sys.path.insert(0, "/home/user/mc_research/research/s308")
sys.path.insert(0, "/home/user/mc_research/research/s309")
import mj
import lib
from gex import ncdf, parse, load

D = "/home/user/mc_data/s310"
W0, W1 = mj.ts("2025-01-01"), mj.ts("2026-11-30")
H4 = 4 * 3600
ZK = 1.0          # порог |z| — выбран по частоте (≥ 20 в месяц), записан в ВЫВОДЫ.md до расчёта доходов
HOLD = 96         # 24 ч в 15-мин свечах
SL = 0.05         # стоп 5%
YR = 365 * 86400.0


def build(cur):
    df, fs = load(cur)
    insts = df["inst"].unique()
    meta = {s: parse(s) for s in insts}
    m = df["inst"].map(lambda s: meta[s] is not None).values
    df = df[m & (df["iv"] > 0) & (df["F"] > 0)].copy()
    exp = df["inst"].map(lambda s: meta[s][0]).values
    K = df["inst"].map(lambda s: meta[s][1]).values
    cp = df["inst"].map(lambda s: meta[s][2]).values
    te = df["h"].values + 3600
    T = (exp - te) / YR
    df = df[T >= 3600 / YR]                       # опционы, которым до экспирации ≥ 1 ч после конца часа
    keep = T >= 3600 / YR
    exp, K, cp, T = exp[keep], K[keep], cp[keep], T[keep]
    F = df["F"].values; s = df["iv"].values / 100
    d1 = (np.log(F / K) + 0.5 * s * s * T) / (s * np.sqrt(T))
    dl = ncdf(d1) - (cp < 0)
    usd = df["net"].values * dl * F                # дельта, купленная тейкерами, в долларах
    otm = np.abs(dl) < 0.4
    h = df["h"].values
    hours = np.arange(h.min(), h.max() + 3600, 3600)
    idx = ((h - hours[0]) // 3600).astype(int)
    rec = {}
    for name, mask in (("fo", otm), ("fa", ~otm)):
        rec[name] = np.bincount(idx[mask], weights=usd[mask], minlength=len(hours))
    rec["fc"] = np.bincount(idx[cp > 0], weights=usd[cp > 0], minlength=len(hours))   # колл
    rec["fp"] = np.bincount(idx[cp < 0], weights=usd[cp < 0], minlength=len(hours))   # пут
    rec["n"] = np.bincount(idx, weights=df["n"].values, minlength=len(hours))
    np.savez(f"{D}/flow_{cur}.npz", t=hours + 3600, **rec)
    print(cur, "часов", len(hours), "строк", len(df), "доля OTM по |потоку|", f"{np.abs(usd[otm]).sum() / np.abs(usd).sum():.0%}")


def marks(cur, col):
    """4-ч суммы потока на отметках 00, 04, …, 20 UTC и z к 180 прошлым отметкам (среднее и СКО, со сдвигом)."""
    z = np.load(f"{D}/flow_{cur}.npz")
    t = z["t"]; v = z[col]
    mk = ((t - 3600) // H4 + 1) * H4                # час [h, h+1) входит в окно отметки mk, если h + 1 ч ≤ mk
    S = pd.Series(v).groupby(mk).sum()
    S = S[S.index >= t[0] + H4]                    # первая неполная отметка — вон
    mu = S.shift(1).rolling(180, min_periods=150).mean(); sd = S.shift(1).rolling(180, min_periods=150).std()
    return pd.DataFrame({"T": S.index.astype(np.int64), "S": S.values, "z": ((S - mu) / sd).values})


def events(G, col, zk=ZK, cool=HOLD, follow=True):
    rows = []
    for cur in ("BTC", "ETH"):
        M = marks(cur, col)
        M = M[(M["T"] >= W0) & (M["T"] < W1) & M["z"].notna()]
        last = -10 ** 9
        for T, z in zip(M["T"], M["z"]):
            if abs(z) < zk:
                continue
            j = lib.jclose(int(T))
            if j < last + cool:
                continue
            last = j
            rows.append(dict(coin=cur, j=j, T=int(T), z=z, side=int(np.sign(z)) * (1 if follow else -1)))
    return pd.DataFrame(rows)


def freq(G):
    mo = mj.months(W0, W1)
    for col, nm in (("fo", "OTM"), ("fa", "ATM")):
        for zk in (1.0, 1.5, 2.0):
            E = events(G, col, zk)
            print(f"{nm} |z| ≥ {zk}: {len(E) / mo:.1f} в месяц (BTC {np.sum(E['coin'] == 'BTC') / mo:.1f}, ETH"
                  f" {np.sum(E['coin'] == 'ETH') / mo:.1f}); знак + {np.mean(E['side'] > 0):.0%}")
    for cur in ("BTC", "ETH"):
        M = marks(cur, "fo"); M = M[(M["T"] >= W0) & (M["T"] < W1)]
        print(f"{cur}: медиана |4-ч потока OTM| {M['S'].abs().median() / 1e6:.1f} млн $ дельты;"
              f" автокорреляция S(t), S(t−4 ч) {M['S'].autocorr():+.2f}")


def rep(E, col, pl, label, need=True):
    """Окно W0–W1: сделок в месяц, среднее, t по неделям, половины по медиане входа, сверх плацебо; порог s309/s310."""
    x = E[E[col].notna()].copy()
    if len(x) < 10:
        print(f"--- {label}: мало сделок ({len(x)})"); return False
    s = mj.tstat(x[col], x["T"]); mo = mj.months(W0, W1)
    med = x["T"].median(); h1, h2 = x[x["T"] <= med], x[x["T"] > med]
    s1, s2 = mj.tstat(h1[col], h1["T"]), mj.tstat(h2[col], h2["T"])
    d = (x[col] - x[pl]); okd = d.notna(); sp = mj.tstat(d[okd], x["T"][okd])
    print(f"--- {label}\n  n {s['n']} ({s['n'] / mo:.1f}/мес) {s['m']:+.3%} (t {s['t']:+.2f}) | половины {s1['m']:+.3%} (t {s1['t']:+.1f})"
          f" / {s2['m']:+.3%} (t {s2['t']:+.1f}) | плацебо {x[pl].mean():+.3%}, сверх {sp['m']:+.3%} (t {sp['t']:+.2f})")
    if not need:
        return False
    ok = [("≥ 20 в мес.", s["n"] / mo >= 20), ("среднее > 0", s["m"] > 0), ("t ≥ 3", s["t"] >= 3),
          ("половины > 0", s1["m"] > 0 and s2["m"] > 0), ("сверх плацебо t ≥ 2", sp["t"] >= 2)]
    print("  порог: " + "; ".join(f"{a} {'да' if b else 'НЕТ'}" for a, b in ok))
    return all(b for _, b in ok)


def run(G, E, bars=HOLD, sl=SL, shift=0):
    r, p = [], []
    for _, e in E.iterrows():
        g = G[e["coin"]]; j = int(e["j"]) + shift
        x = mj.trade(g, j, int(e["side"]), bars, sl)
        r.append(x[0] if x else np.nan); p.append(lib.placebo(g, j, int(e["side"]), bars, sl))
    E = E.copy(); E["r"] = r; E["pl"] = p
    return E


def test(G):
    E = run(G, events(G, "fo"))
    ok = rep(E, "r", "pl", f"Г26 основная: поток OTM, |z| ≥ {ZK}, за тейкерами, 24 ч, стоп 5%, BTC + ETH")
    A = run(G, events(G, "fa"))
    rep(A, "r", "pl", "  механизм: то же на потоке ATM", need=False)
    y = np.r_[E["r"].values, A["r"].values]; Dm = np.r_[np.ones(len(E)), np.zeros(len(A))]
    T = np.r_[E["T"].values, A["T"].values]
    sys.path.insert(0, "/home/user/mc_research/research/s309")
    from opt import clus_diff
    b, t = clus_diff(y, Dm, T)
    print(f"  механизм: OTM − ATM {b:+.3%} (t {t:+.2f})")
    for c in ("BTC", "ETH"):
        rep(E[E["coin"] == c], "r", "pl", f"  для отчёта: {c}", need=False)
    for bars, nm in ((16, "4 ч"), (288, "72 ч")):
        rep(run(G, events(G, "fo", cool=bars), bars), "r", "pl", f"  для отчёта: срок {nm}", need=False)
    rep(run(G, events(G, "fo"), shift=1), "r", "pl", "  для отчёта: вход на 15 мин позже", need=False)
    for zk in (1.5, 2.0):
        rep(run(G, events(G, "fo", zk)), "r", "pl", f"  для отчёта: |z| ≥ {zk}", need=False)
    rep(run(G, events(G, "fo", follow=False)), "r", "pl", "  для отчёта: против тейкеров", need=False)
    for col, nm in (("fc", "колл"), ("fp", "пут")):
        rep(run(G, events(G, col)), "r", "pl", f"  для отчёта: только {nm} (все дельты)", need=False)
    E.to_pickle(f"{D}/g26.pkl")
    print("ИТОГ: Г26", ok)


if __name__ == "__main__":
    if sys.argv[1:2] == ["build"]:
        for c in ("BTC", "ETH"):
            build(c)
    elif sys.argv[1:2] == ["freq"]:
        freq(mj.grid())
    elif sys.argv[1:2] == ["test"]:
        test(mj.grid())
