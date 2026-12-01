"""Перепроверка 👀 целиком: три списка «впервые за 7 сут в пятёрке по обороту за 24 ч» — Upbit, Bithumb (события из
kt_bt.py, audit/kt_trades.pkl) и спотовые пары Binance к лире (свои свечи, tr_load.py). Правило бота
(scanner.retail_top_rule): свои 10 лидеров у списка, перп старше суток, нет входа 🔝 за 7 сут (для лиры — ещё и входов
🔝, 🛒, 🇰🇷 за прошлые сутки) → шорт 10/25/48, одна сделка на монету за 7 сут. Запуск: python3 -I rt_bt.py"""
import glob
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, "/home/user/mc_audit")
import aud  # noqa: E402
from kt_bt import cool  # noqa: E402

D = "/home/user/mc_data/audit"
DAY, H, BAR = 86400, 3600, 900
MAJ = {"XRP", "PEPE", "ETH", "BTC", "DOGE", "PNUT", "NEIRO", "SOL", "BONK", "ENA"}
STABLE = {"USDT", "USDC", "USDE", "USD1", "USDS", "DAI", "FDUSD", "TUSD", "PYUSD", "RLUSD", "BUSD", "EUR", "AEUR", "EURI", "USDP"}
T0 = int(pd.Timestamp("2024-10-01", tz="UTC").timestamp())
T1 = int(pd.Timestamp("2026-10-18", tz="UTC").timestamp())
G0 = T0 - 10 * DAY
NH = (T1 - G0) // H


def try_events(st):
    perps = set(st.syms())
    V, live, fs_of = {}, {}, {}
    for f in glob.glob(f"{D}/try15/*TRY.npz"):
        c = os.path.basename(f)[:-7]
        if c in STABLE or c in MAJ:
            continue
        fs = next((p + c for p in ("", "1000", "10000", "100000", "1000000") if p + c in perps), None)
        k = st.k(fs) if fs else None
        if k is None:
            continue
        z = np.load(f)
        if not len(z["t"]):
            continue
        q = np.zeros(NH * 4 + 4)
        i = (z["t"] - G0) // BAR; ok = (i >= 0) & (i < len(q))
        q[i[ok]] = z["qv"][ok]
        cs = np.r_[0.0, np.cumsum(q)]
        idx = np.arange(NH + 1) * 4                              # момент T = G0 + i·H → 96 свечей до него
        v24 = np.zeros(NH + 1)
        v24[24:] = cs[idx[24:]] - cs[idx[24:] - 96]
        V[c] = v24; fs_of[c] = fs; live[c] = (int(k["t"][0]), int(k["t"][-1]) + BAR)
    hist, ev = {}, []
    for i in range((T0 - G0) // H, NH + 1):
        T = G0 + i * H
        rows = sorted(((V[c][i], c) for c, (a, b) in live.items() if a <= T < b), reverse=True)[:5]
        for rank, (v, c) in enumerate(rows, 1):
            if v <= 0:
                continue
            prev = hist.get(c); hist[c] = T
            if prev is not None and T - prev <= 168 * H:
                continue
            if T - T0 < 168 * H:
                continue
            ev.append(dict(lst="try", c=c, s=fs_of[c], T=T, rank=rank, v=v))
    return pd.DataFrame(ev)


def main():
    st = aud.Store("P3")
    K = pd.read_pickle(f"{D}/kt_trades.pkl")
    E = try_events(st)
    print("событий списка лиры «впервые за 7 сут в пятёрке»:", len(E), flush=True)
    out = []
    for r in E.itertuples():
        k = st.k(r.s); j = aud.idx_close_at(k, r.T)
        if j < 96:
            continue
        d = r._asdict()
        x = aud.trade(st, r.s, j, side=-1, tp=0.10, sl=0.25, bars=192)
        d["J"] = x["net"] if x else np.nan
        pl = []
        for dd in (7, 14, 21):
            jj = aud.idx_close_at(k, r.T - dd * DAY)
            if jj >= 96:
                y = aud.trade(st, r.s, jj, side=-1, tp=0.10, sl=0.25, bars=192)
                if y:
                    pl.append(y["net"])
        d["J_pl"] = np.mean(pl) if pl else np.nan
        out.append(d)
    R = pd.concat([K, pd.DataFrame(out)], ignore_index=True)
    R.to_pickle(f"{D}/rt_all.pkl")
    kt = cool(R[(R.lst == "kt") & R.J.notna()].sort_values("T"), 168)
    ktT = {}
    for r in kt.itertuples():
        ktT.setdefault(r.s, []).append(r.T)
    P = pd.read_pickle(f"{D}/kr_trades_P3.pkl")
    pumpT = {}
    for r in P[(P.share >= 0.26) | (P.kr >= 0.20)].itertuples():
        pumpT.setdefault(r.s, []).append(int(r.T))
    order = {"upbit": 0, "bithumb": 1, "try": 2}
    rt = R[R.lst.isin(order) & R.J.notna()].copy()
    rt["o"] = rt.lst.map(order)
    rt = rt.sort_values(["T", "o"])
    keep = []
    for r in rt.itertuples():
        ok = not any(-600 <= r.T - t <= 168 * H for t in ktT.get(r.s, []))
        if ok and r.lst == "try":
            ok = not any(0 <= r.T - t <= 24 * H for t in ktT.get(r.s, []) + pumpT.get(r.s, []))
        keep.append(ok)
    rt = cool(rt[np.array(keep)], 168)
    mo = 24.5

    def show(lab, x):
        s = aud.tstat(x.J, x["T"]); med = x["T"].median(); e = aud.tstat((x.J - x.J_pl).dropna(), x["T"][(x.J - x.J_pl).notna()])
        h1, h2 = x[x["T"] <= med], x[x["T"] > med]
        t1, t2 = aud.tstat(h1.J, h1["T"]), aud.tstat(h2.J, h2["T"])
        print(f"  {lab}: {s['m']:+.2%} (t по неделям {s['t']:+.1f}, обычный {s['t_iid']:+.1f}, n {s['n']}, {s['n'] / mo:.1f} в мес.); половины "
              f"{t1['m']:+.2%} (t {t1['t']:+.1f}) / {t2['m']:+.2%} (t {t2['t']:+.1f}); сверх плацебо {e['m']:+.2%} (t {e['t']:+.1f})")

    show("👀 все три списка 10/25/48", rt)
    for lst in order:
        show(f"   из них список {lst}", rt[rt.lst == lst])


if __name__ == "__main__":
    main()
