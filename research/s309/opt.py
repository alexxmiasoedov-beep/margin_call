"""s309 — гипотезы Г24, Г25 (правила — research/s309/ВЫВОДЫ.md): гамма и дельта дилеров опционов Deribit (gex.py) против
хода BTC и ETH на перпах Binance (s303/mj.py). Режим freq — только частоты и описание рядов (без доходов), режим test —
доходы. Окно — 01.02.2025–30.11.2026 (до 01.02.2025 позиции дилеров не накоплены)."""
import sys
import numpy as np
import pandas as pd

sys.path.insert(0, "/home/user/mc_research/research/s303"); sys.path.insert(0, "/home/user/mc_research/research/s308")
import mj
import lib

D = "/home/user/mc_data/s309"
W0, W1 = mj.ts("2025-02-01"), mj.ts("2026-11-30")
H4 = 4 * 3600


def gx(coin):
    z = np.load(f"{D}/gex_{coin}.npz")
    return {k: z[k] for k in z.files}


def at(x, t, field):
    """Значение ряда gex на момент t (закрытие часа t, кратно 3600)."""
    i = np.searchsorted(x["t"], t)
    return x[field][i] if i < len(x["t"]) and x["t"][i] == t else np.nan


def ev24(G, coin, x):
    """Г24: отметки 00, 04, …, 20 UTC; ход за 4 ч ≥ 1σ (σ — 180 прошлых 4-ч ходов на этой сетке); GEX < 0 → по ходу,
    > 0 → против; сделка 4 ч, стоп 5%."""
    g = G[coin]; c = g["c"]
    j0 = lib.jclose(W0); j1 = lib.jclose(W1)
    js = np.arange(j0, j1 + 1); js = js[(mj.bar_end(js) % H4) == 0]
    jall = np.arange(16 * 200, mj.N); jall = jall[(mj.bar_end(jall) % H4) == 0]
    r4all = c[jall] / c[jall - 16] - 1
    s = pd.Series(r4all).shift(1).rolling(180, min_periods=150).std().values
    pos = {j: k for k, j in enumerate(jall)}
    rows = []
    for j in js:
        k = pos.get(j)
        if k is None or not np.isfinite(r4all[k]) or not np.isfinite(s[k]):
            continue
        z = r4all[k] / s[k]
        t = int(mj.bar_end(j))
        ge = at(x, t, "gex")
        rows.append(dict(coin=coin, j=j, T=t, z=z, gex=ge, vol=np.nan))
    E = pd.DataFrame(rows)
    qv = g["qv"]
    E["vol"] = [np.nansum(qv[j - 96 * 30 + 1:j + 1]) / 30 for j in E["j"]]   # средний суточный оборот перпа, $
    E["G"] = E["gex"] / E["vol"]
    return E


def ev25(G, coin, x):
    """Г25: 07:00 UTC — дельта дилеров в опционах с экспирацией 08:00 (dlx на закрытии часа 07:00); вход в сторону
    знака dlx, выход в 08:00."""
    g = G[coin]; qv = g["qv"]; c = g["c"]
    rows = []
    for d in range(W0, W1, 86400):
        t = d + 7 * 3600
        j = lib.jclose(t)
        dx = at(x, t, "dlx")
        F = c[j]
        hv = np.nansum(qv[j - 96 * 7 + 1:j + 1]) / (7 * 24)                 # средний часовой оборот перпа за 7 сут, $
        rows.append(dict(coin=coin, j=j, T=t, dlx=dx, usd=dx * F, hv=hv, fri=pd.Timestamp(d, unit="s").weekday() == 4))
    E = pd.DataFrame(rows)
    E["q"] = E["usd"].abs() / E["hv"]
    return E


def freq(G):
    mo = mj.months(W0, W1)
    for coin in ("BTC", "ETH"):
        x = gx(coin)
        ok = (x["t"] >= W0) & (x["t"] < W1) & np.isfinite(x["gex"])
        ge = x["gex"][ok]
        print(f"== {coin}: часов {ok.sum()}, GEX < 0 в {np.mean(ge < 0):.0%} часов; медиана |GEX| {np.median(np.abs(ge)) / 1e6:.1f} млн $"
              f" на 1%; сред. опционов с позицией {np.nanmean(x['nlive'][ok]):.0f}")
        # устойчивость режима: длина серий одного знака
        sg = np.sign(ge); ch = np.flatnonzero(np.diff(sg) != 0)
        runs = np.diff(np.r_[0, ch + 1, len(sg)])
        print(f"   серий знака {len(runs)}, медиана {np.median(runs):.0f} ч, средняя {runs.mean():.0f} ч; доля по месяцам GEX<0:")
        m = pd.Series(ge < 0, index=pd.to_datetime(x["t"][ok], unit="s")).resample("MS").mean()
        print("   " + " ".join(f"{i:%y-%m}:{v:.0%}" for i, v in m.items()))
        E = ev24(G, coin, x)
        for k in (0.5, 1.0, 1.5):
            e = E[E["z"].abs() >= k]
            print(f"   Г24 |z| ≥ {k}: {len(e) / mo:.1f} в месяц; из них GEX<0 {np.mean(e['gex'] < 0):.0%};"
                  f" медиана |G| (GEX к суточному обороту) {np.nanmedian(np.abs(e['G'])):.4f}")
        F = ev25(G, coin, x)
        for q in (0.005, 0.01, 0.02, 0.05):
            e = F[F["q"] >= q]
            print(f"   Г25 |дельта истекающих| ≥ {q:.1%} часового оборота: {len(e) / mo:.1f} в месяц (пятниц {e['fri'].sum() / mo:.1f});"
                  f" знак + {np.mean(e['dlx'] > 0):.0%}")
        print(f"   Г25 медиана |дельта истекающих| {np.nanmedian(F['usd'].abs()) / 1e6:.1f} млн $, по пятницам "
              f"{np.nanmedian(F.loc[F['fri'], 'usd'].abs()) / 1e6:.1f} млн $; часовой оборот перпа {np.nanmedian(F['hv']) / 1e6:.0f} млн $")


def rep(E, col, pl, label, need=True):
    """Окно W0–W1: сделок в месяц, среднее, t по неделям, половины по медиане входа, сверх плацебо; порог s309."""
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


def clus_diff(y, D, T):
    """Разница средних y при D=1 и D=0, t с кластерами по неделям (МНК y = a + b·D)."""
    y = np.asarray(y, float); D = np.asarray(D, float); T = np.asarray(T, np.int64)
    ok = np.isfinite(y); y, D, T = y[ok], D[ok], T[ok]
    X = np.c_[np.ones(len(y)), D]; XtXi = np.linalg.inv(X.T @ X); b = XtXi @ X.T @ y; u = y - X @ b
    meat = np.zeros((2, 2))
    for w in np.unique(T // mj.WEEK):
        m = (T // mj.WEEK) == w; v = X[m].T @ u[m]; meat += np.outer(v, v)
    V = XtXi @ meat @ XtXi
    return b[1], b[1] / np.sqrt(V[1, 1])


def test(G):
    res = {}
    # ---------------- Г24
    E = pd.concat([ev24(G, c, gx(c)) for c in ("BTC", "ETH")], ignore_index=True)
    E = E[(E["z"].abs() >= 1.0) & E["gex"].notna()].reset_index(drop=True)
    E["side"] = np.sign(E["z"]) * np.where(E["gex"] < 0, 1, -1)
    def run(E, sidecol, bars, sl, rc, pc):
        r, p = [], []
        for _, e in E.iterrows():
            g = G[e["coin"]]; x = mj.trade(g, int(e["j"]), int(e[sidecol]), bars, sl)
            r.append(x[0] if x else np.nan); p.append(lib.placebo(g, int(e["j"]), int(e[sidecol]), bars, sl))
        E[rc] = r; E[pc] = p
    run(E, "side", 16, 0.05, "r", "pl")
    res["Г24"] = rep(E, "r", "pl", "Г24 основная: GEX < 0 → по ходу 4 ч, GEX > 0 → против; |z| ≥ 1, BTC + ETH, 4 ч, стоп 5%")
    E["fol"] = np.sign(E["z"]).astype(int); E["fad"] = -E["fol"]
    run(E, "fol", 16, 0.05, "rf", "plf"); run(E, "fad", 16, 0.05, "rd", "pld")
    b, t = clus_diff(E["rf"], (E["gex"] < 0).astype(float), E["T"])
    print(f"  механизм: «по ходу» при GEX<0 минус при GEX>0: {b:+.3%} (t {t:+.2f}); всегда по ходу {E['rf'].mean():+.3%},"
          f" всегда против {E['rd'].mean():+.3%}; доля GEX<0 {np.mean(E['gex'] < 0):.0%}")
    for c in ("BTC", "ETH"):
        e = E[E["coin"] == c]
        print(f"  {c}: n {len(e)}, {e['r'].mean():+.3%}; по ходу при GEX<0 {e.loc[e['gex'] < 0, 'rf'].mean():+.3%},"
              f" против при GEX>0 {e.loc[e['gex'] > 0, 'rd'].mean():+.3%}")
    res["Г24_mech"] = t >= 2
    E.to_pickle(f"{D}/g24.pkl")
    # для отчёта: 2026 г. (полные позиции), сильный режим, сроки 1 ч и 8 ч
    rep(E[E["T"] >= mj.ts("2026-01-01")], "r", "pl", "  для отчёта: только 2026 г. (позиции полные)", need=False)
    q = E["G"].abs(); rep(E[q >= q.median()], "r", "pl", "  для отчёта: |GEX к обороту| выше медианы", need=False)
    for bars, nm in ((4, "1 ч"), (32, "8 ч")):
        e = E[["coin", "j", "T", "side"]].copy(); run(e, "side", bars, 0.05, "r", "pl")
        rep(e, "r", "pl", f"  для отчёта: срок {nm}", need=False)
    # ---------------- Г25
    F = pd.concat([ev25(G, c, gx(c)) for c in ("BTC", "ETH")], ignore_index=True)
    F = F[F["q"] >= Q25].reset_index(drop=True)
    F["side"] = np.sign(F["dlx"]).astype(int)
    run(F, "side", 4, None, "r", "pl")
    res["Г25"] = rep(F, "r", "pl", f"Г25 основная: 07:00 → 08:00 UTC в сторону знака дельты дилеров в истекающих опционах, |·| ≥ {Q25:.0%} часового оборота")
    rep(F[F["fri"]], "r", "pl", "  для отчёта: только пятницы", need=False)
    e = F[["coin", "j", "T", "side"]].copy(); run(e, "side", 3, None, "r", "pl")
    rep(e, "r", "pl", "  для отчёта: выход 07:45", need=False)
    e = F[["coin", "j", "T", "side"]].copy(); e["j"] = e["j"] + 4; e["side"] = -e["side"]; run(e, "side", 8, None, "r", "pl")
    rep(e, "r", "pl", "  для отчёта: после экспирации 08:00 → 10:00 против знака", need=False)
    F.to_pickle(f"{D}/g25.pkl")
    print("ИТОГ:", res)


Q25 = 0.01   # порог Г25 — записан в ВЫВОДЫ.md до расчёта доходов (по частоте)

if __name__ == "__main__":
    G = mj.grid()
    if sys.argv[1:] == ["freq"]:
        freq(G)
    elif sys.argv[1:] == ["test"]:
        test(G)
