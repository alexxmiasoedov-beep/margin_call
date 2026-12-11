"""s303 — Г3 «корейский утренний скачок мажоров» и Г4 «корейский спрос сверх BTC» (правила — s302/ВЫВОДЫ.md).
Корейские часовые свечи — kr_fetch.py. Запуск: python3 -I g3g4.py"""
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, "/home/user/mc_research/research/s303")
from mj import BAR, COINS, DAY, G0, H, N, PER, bar_end, grid, report, trade  # noqa: E402

G = grid()
K = "/home/user/mc_data/s303/kr"
NH = (N + 3) // 4
PLD = (-21, -14, -7, 7, 14, 21)


def kr(ex, c):
    """Часовая сетка (h — час, начинающийся в G0 + h·3600): закрытие и оборот в вонах; NaN — свечи нет."""
    cl, v = np.full(NH, np.nan), np.full(NH, np.nan)
    try:
        z = np.load(f"{K}/{ex}/KRW-{c}.npz")
    except FileNotFoundError:
        return cl, v
    h = (z["t"] - G0) // H; ok = (h >= 0) & (h < NH)
    cl[h[ok]] = z["c"][ok]; v[h[ok]] = z["v"][ok]
    return cl, v


KR = {(ex, c): kr(ex, c) for ex in ("upbit", "bithumb") for c in COINS}
BH = {c: G[c]["c"][3::4] for c in COINS}                     # закрытие Binance в конце часа h (свеча j = 4h + 3)
QV = {c: np.nansum(G[c]["qv"][:NH * 4].reshape(NH, 4), axis=1) for c in COINS}


def g3():
    rows = []
    for c in COINS:
        fx = {ex: KR[(ex, "BTC")][0] / BH["BTC"] for ex in ("upbit", "bithumb")}      # вон за доллар (с премией)
        kv = sum(np.nan_to_num(KR[(ex, c)][1] / fx[ex]) for ex in ("upbit", "bithumb"))
        share = kv / (kv + QV[c])
        days = np.arange(PER["P1"][0], PER["P3"][1] - DAY, DAY)
        h0 = ((days - G0) // H).astype(int)                     # час 00:00–01:00 UTC
        r = BH[c][h0] / BH[c][h0 - 1] - 1                       # закрытие 01:00 к закрытию 00:00
        s = pd.Series(r)
        sig = s.rolling(60, min_periods=40).std().shift(1).to_numpy()
        med = pd.Series(share[h0]).rolling(30, min_periods=20).median().shift(1).to_numpy()
        for k, d in enumerate(days):
            if not np.isfinite(r[k]) or not np.isfinite(sig[k]):
                continue
            rows.append(dict(c=c, T=int(d + H), j=4 * h0[k] + 3, z=r[k] / sig[k], sh=share[h0[k]], med=med[k]))
    E = pd.DataFrame(rows)
    out = []
    for e in E.itertuples():
        if abs(e.z) < 1:
            continue
        side = -1 if e.z > 0 else 1
        x = trade(G[e.c], e.j, side, 95, 0.10)
        pl = [trade(G[e.c], e.j + d * 96, side, 95, 0.10) for d in PLD if 0 <= e.j + d * 96 < N]
        pl = [y[0] for y in pl if y]
        out.append(dict(e._asdict(), side=side, r=x[0] if x else np.nan, pl=np.mean(pl) if pl else np.nan,
                        kr=bool(np.isfinite(e.sh) and np.isfinite(e.med) and e.sh >= e.med)))
    R = pd.DataFrame(out)
    R.to_pickle("/home/user/mc_data/s303/g3.pkl")
    ok = report(R[(R.side == -1) & R.kr], "r", "pl", "Г3 основная: 00–01 UTC ≥ +1σ и доля Кореи ≥ медианы → шорт до 00:45, стоп +10%")
    report(R[R.side == -1], "r", "pl", "Г3 для отчёта: без условия доли Кореи")
    report(R[(R.side == 1) & R.kr], "r", "pl", "Г3 зеркало для отчёта: ≤ −1σ и доля Кореи ≥ медианы → лонг")
    for c in COINS:
        x = R[(R.side == -1) & R.kr & (R.c == c)]
        print(f"     {c}: n {len(x)}, среднее {x.r.mean():+.3%}; доля Кореи в часе — медиана {np.nanmedian(R[R.c == c].sh):.0%}")
    return ok


def g4():
    out = []
    for c in COINS:
        if c == "BTC":
            continue
        q = (KR[("upbit", c)][0] / BH[c]) / (KR[("upbit", "BTC")][0] / BH["BTC"]) - 1
        dq = np.r_[np.nan, np.diff(q)]
        thr = pd.Series(dq).rolling(720, min_periods=500).quantile(0.99).shift(1).to_numpy()
        busy = -1
        for h in np.flatnonzero(np.isfinite(dq) & np.isfinite(thr) & (dq >= thr)):
            if h < busy:
                continue
            busy = h + 24
            j = 4 * h + 3
            x = trade(G[c], j, -1, 96, 0.10)
            pl = [trade(G[c], j + d * 96, -1, 96, 0.10) for d in PLD if 0 <= j + d * 96 < N]
            pl = [y[0] for y in pl if y]
            out.append(dict(c=c, T=int(bar_end(j)), dq=dq[h], q=q[h], r=x[0] if x else np.nan,
                            pl=np.mean(pl) if pl else np.nan))
    R = pd.DataFrame(out)
    R.to_pickle("/home/user/mc_data/s303/g4.pkl")
    ok = report(R, "r", "pl", "Г4 основная: рост премии Upbit сверх BTC за час ≥ 99-го перцентиля → шорт 24 ч, стоп +10%")
    for c in ("ETH", "XRP", "SOL", "TRX"):
        x = R[R.c == c]
        print(f"     {c}: n {len(x)}, среднее {x.r.mean():+.3%}, медиана скачка премии {x.dq.median():+.2%}")
    return ok


if __name__ == "__main__":
    for ex in ("upbit", "bithumb"):
        print(ex, {c: f"{np.isfinite(KR[(ex, c)][0]).sum()} ч, с {pd.Timestamp(G0 + int(np.flatnonzero(np.isfinite(KR[(ex, c)][0]))[0]) * H, unit='s'):%Y-%m}"
                   if np.isfinite(KR[(ex, c)][0]).any() else "нет" for c in COINS})
    print("Г3:", "ПОДХОДИТ" if g3() else "нет")
    print("Г4:", "ПОДХОДИТ" if g4() else "нет")
