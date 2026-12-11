"""s309 — только частоты событий для записи порогов Г19–Г23 (доходы не считаются)."""
import sys
import numpy as np, pandas as pd
sys.path.insert(0, "/home/user/mc_research/research/s307"); sys.path.insert(0, "/home/user/mc_research/research/s303")
import pos, mj
G = mj.grid()
D0 = mj.G0 + 86400
nd = (mj.G1 - D0) // 86400
def daily(a, d):  # значение на закрытии свечи, кончающейся в 00:00 суток d
    j = (D0 + d * 86400 - mj.G0) // mj.BAR - 1
    return a[j]
res = {}
dv = {c: pos.dvol(c) for c in ("BTC", "ETH")}
for c, g in G.items():
    m = pos.metrics(c)
    A = np.array([daily(m["count_long_short_ratio"], d) for d in range(nd)])
    Tp = np.array([daily(m["sum_toptrader_long_short_ratio"], d) for d in range(nd)])
    OI = np.array([daily(m["sum_open_interest"], d) for d in range(nd)])
    P = np.array([daily(g["c"], d) for d in range(nd)])
    tk = m["sum_taker_long_short_vol_ratio"]
    TK = np.array([np.nanmean(np.log(tk[max(0,(D0 + d * 86400 - mj.G0)//mj.BAR - 96):(D0 + d * 86400 - mj.G0)//mj.BAR])) if d>0 else np.nan for d in range(nd)])
    t = D0 + np.arange(nd) * 86400
    per = lambda mask: [round(mask[(t >= a) & (t < b)].sum() / mj.months(a, b), 1) for a, b in mj.PER.values()]
    a = pd.Series(A)
    pr = a.rolling(91, min_periods=60).apply(lambda x: (x[:-1] < x[-1]).mean(), raw=True)
    res.setdefault("Г19 толпа ≥90/≤10 пц", []).append(per(((pr >= .9) | (pr <= .1)).values))
    Dd = pd.Series(np.log(Tp) - np.log(A))
    z = (Dd - Dd.shift(1).rolling(30, min_periods=20).mean()) / Dd.shift(1).rolling(30, min_periods=20).std()
    for k in (1.25, 1.5, 2.0):
        res.setdefault(f"Г20 |z крупные−толпа| ≥ {k}", []).append(per((z.abs() >= k).values))
    dOI = OI / np.r_[np.nan, OI[:-1]] - 1; dP = P / np.r_[np.nan, P[:-1]] - 1
    for k in (0.05, 0.08, 0.10):
        res.setdefault(f"Г21 OI24 ≥ +{k:.0%}, |цена| ≤ 2%", []).append(per((dOI >= k) & (np.abs(dP) <= 0.02)))
    zt = (pd.Series(TK) - pd.Series(TK).shift(1).rolling(30, min_periods=20).mean()) / pd.Series(TK).shift(1).rolling(30, min_periods=20).std()
    for k in (1.5, 2.0):
        res.setdefault(f"Г23 |z тейкеров| ≥ {k} и цена против", []).append(per(((zt >= k) & (dP <= 0)) | ((zt <= -k) & (dP >= 0))))
    if c in dv:
        V = np.array([daily(dv[c], d) for d in range(nd)])
        dV = V / np.r_[np.nan, V[:-1]] - 1
        for k in (0.08, 0.10, 0.15):
            res.setdefault(f"Г22 DVOL24 ≥ +{k:.0%} и цена ≤ −3% (BTC, ETH)", []).append(per((dV >= k) & (dP <= -0.03)))
for k, v in res.items():
    print(f"{k:45s} P1/P2/P3 в месяц, сумма монет: {np.round(np.sum(v, axis=0), 1)}")
