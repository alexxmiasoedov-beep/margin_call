"""s303 — Г1 (откат относительного падения мажора к BTC) и Г2 (отскок после каскада); правила — s302/ВЫВОДЫ.md.
Запуск: python3 -I g1g2.py"""
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, "/home/user/mc_research/research/s303")
from mj import BAR, COINS, DAY, FEE, G0, H, N, bar_end, fund, grid, report, trade  # noqa: E402

G = grid()
ALTS = [c for c in COINS if c != "BTC"]
PL = (-21, -14, -7, 7, 14, 21)


# ------------------------------------------------------------------ Г1
def hourly():
    """Часовые закрытия на сетке часов: индекс h ↔ свеча j = 4h + 3 (закрывается в G0 + (h + 1)·3600)."""
    return {c: G[c]["c"][3::4] for c in COINS}


def g1():
    P = hourly(); nh = len(P["BTC"])
    rb = np.r_[np.nan, P["BTC"][1:] / P["BTC"][:-1] - 1]
    rows = []
    for c in ALTS:
        ra = np.r_[np.nan, P[c][1:] / P[c][:-1] - 1]
        df = pd.DataFrame({"a": ra, "b": rb})
        va = df["a"].rolling(720, min_periods=600).var()
        vb = df["b"].rolling(720, min_periods=600).var()
        cab = df["a"].rolling(720, min_periods=600).cov(df["b"])
        beta = (cab / vb).shift(1).to_numpy()                   # окно кончается часом раньше
        sig = np.sqrt((va - cab ** 2 / vb).clip(lower=0)).shift(1).to_numpy()
        e = ra - beta * rb
        z = e / sig
        for side, sel in ((+1, z <= -2), (-1, z >= 2)):
            busy = -1
            for h in np.flatnonzero(sel & np.isfinite(z)):
                if h < busy:
                    continue
                busy = h + 4
                rows.append(dict(c=c, side=side, h=h, T=G0 + (h + 1) * H, beta=beta[h], z=z[h]))
    E = pd.DataFrame(rows)

    def pair(c, h, side, b):
        """Лонг (side +1) альта и шорт β BTC на 4 ч от закрытия часа h; издержки по обеим ногам."""
        j0, j1 = 4 * h + 3, 4 * (h + 4) + 3
        if j1 >= N:
            return np.nan, np.nan
        a0, a1, b0, b1 = G[c]["c"][j0], G[c]["c"][j1], G["BTC"]["c"][j0], G["BTC"]["c"][j1]
        if not all(np.isfinite([a0, a1, b0, b1, b])):
            return np.nan, np.nan
        t0, t1 = bar_end(j0), bar_end(j1)
        alt = side * (a1 / a0 - 1) - side * fund(G[c], t0, t1) - FEE
        btc = -side * b * (b1 / b0 - 1) + side * b * fund(G["BTC"], t0, t1) - FEE * abs(b)
        return alt + btc, alt

    out = []
    for r in E.itertuples():
        p, a = pair(r.c, r.h, r.side, r.beta)
        pl = [pair(r.c, r.h + d * 24, r.side, r.beta)[0] for d in PL]
        pla = [pair(r.c, r.h + d * 24, r.side, r.beta)[1] for d in PL]
        out.append(dict(r._asdict(), r=p, alt=a, pl=np.nanmean(pl) if np.isfinite(pl).any() else np.nan,
                        pla=np.nanmean(pla) if np.isfinite(pla).any() else np.nan))
    R = pd.DataFrame(out)
    R.to_pickle("/home/user/mc_data/s303/g1.pkl")
    ok = report(R[R.side == 1], "r", "pl", "Г1 основная: остаток ≤ −2σ → лонг альта / шорт β·BTC, 4 ч")
    report(R[R.side == 1], "alt", "pla", "Г1 для отчёта: только нога альта (лонг)")
    report(R[R.side == -1], "r", "pl", "Г1 зеркало для отчёта: остаток ≥ +2σ → шорт альта / лонг β·BTC")
    for c in ALTS:
        x = R[(R.side == 1) & (R.c == c)]
        print(f"     {c}: n {len(x)}, по периодам " + " / ".join(
            f"{x[(x['T'] >= a) & (x['T'] < b)].r.mean():+.3%}" for a, b in
            ((G0, 1664582400), (1664582400, 1727740800), (1727740800, 1796083200))))
    return ok


# ------------------------------------------------------------------ Г2
def g2():
    rows = []
    for c in COINS:
        g = G[c]
        lr = np.r_[np.nan, np.log(g["c"][1:] / g["c"][:-1])]
        s = pd.Series(lr)
        sig = s.rolling(672, min_periods=600).std().shift(1).to_numpy()
        med = pd.Series(g["qv"]).rolling(96, min_periods=80).median().shift(1).to_numpy()
        z = lr / sig
        vol = g["qv"] >= 3 * med
        for side, sel in ((+1, (z <= -3) & vol), (-1, (z >= 3) & vol)):
            busy = -1
            for j in np.flatnonzero(sel & np.isfinite(z)):
                if j < busy:
                    continue
                busy = j + 16
                rows.append(dict(c=c, side=side, j=j, T=bar_end(j), z=z[j]))
    E = pd.DataFrame(rows)
    out = []
    for r in E.itertuples():
        g = G[r.c]; d = dict(r._asdict())
        for nm, bars in (("r", 16), ("r1", 4), ("r24", 96)):
            x = trade(g, r.j, r.side, bars, 0.10)
            d[nm] = x[0] if x else np.nan
            pl = [trade(g, r.j + k * 96, r.side, bars, 0.10) for k in (-21, -14, -7, 7, 14, 21) if 0 <= r.j + k * 96 < N]
            pl = [y[0] for y in pl if y]
            d[nm + "_pl"] = np.mean(pl) if pl else np.nan
        out.append(d)
    R = pd.DataFrame(out)
    R.to_pickle("/home/user/mc_data/s303/g2.pkl")
    ok = report(R[R.side == 1], "r", "r_pl", "Г2 основная: падение ≤ −3σ при обороте ≥ 3 медиан → лонг 4 ч, стоп −10%")
    report(R[R.side == 1], "r1", "r1_pl", "Г2 для отчёта: лонг 1 ч")
    report(R[R.side == 1], "r24", "r24_pl", "Г2 для отчёта: лонг 24 ч")
    report(R[R.side == -1], "r", "r_pl", "Г2 зеркало для отчёта: рост ≥ +3σ → шорт 4 ч")
    for c in COINS:
        x = R[(R.side == 1) & (R.c == c)]
        print(f"     {c}: n {len(x)}, среднее {x.r.mean():+.3%}")
    return ok


if __name__ == "__main__":
    print("Г1:", "ПОДХОДИТ" if g1() else "нет")
    print("Г2:", "ПОДХОДИТ" if g2() else "нет")
