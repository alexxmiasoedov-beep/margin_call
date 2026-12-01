"""Итоговые числа 🔓: A — как старый бэктест (cmc_trades.py: доля и цена CMC за день до разлока, без запрета повторов);
B — как видел бы бот: доля и сверка цены по записи CMC на момент входа (T − 7 сут), без входа при открытой сделке,
без событий, которых на входе не могло быть на CMC (монета добавлена на CMC позже чем за 49 сут до входа — по сегодняшнему
срезу ни у одной монеты моложе 49 сут расписания нет; первое событие расписания — TGE)."""
import bisect
import json
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, "/home/user/mc_audit/r_unlock"); sys.path.insert(0, "/home/user/mc_audit")
import aud  # noqa: E402
import cmc_events as ce  # noqa: E402
import cmc_trades as ct  # noqa: E402

D = "/home/user/mc_audit/r_unlock"
DAY = 86400
ts = ct.ts
rows = []
for start in (1, 5001):
    rows += json.load(open(f"{D}/cache/cmc_all_{start}.json"))["cryptoCurrencyList"]
ADDED = {r["id"]: pd.Timestamp(r["dateAdded"]).timestamp() for r in rows}
I15 = {}
for p in ("P1", "P3"):
    z = np.load(f"{D}/out/altidx15_{p}_all.npz"); I15[p] = (z["t"], z["lvl"])


def mv15(st_, a, b):
    T, I = I15[st_]
    i = int(np.searchsorted(T, a - 900, "right")) - 1; j = int(np.searchsorted(T, b - 900, "right")) - 1
    return I[j] / I[i] - 1 if 0 <= i <= j < len(I) else np.nan


HS = {}


def at(cid, t):
    if cid not in HS:
        HS[cid] = ce.hist(cid)
    h = HS[cid]
    if h is None:
        return np.nan, np.nan
    i = bisect.bisect_right(h[0], t) - 1
    if i < 0:
        return np.nan, np.nan
    return (h[2][i] or np.nan), (h[1][i] or np.nan)


def bot_like(E, per, t_lo, t_hi, syms):
    W = E[(E.t >= t_lo) & (E.t < t_hi) & E.s.isin(syms)].copy()
    v = [at(r.cid, r.t - 7 * DAY) for r in W.itertuples()]
    W["circ7"] = [a for a, _ in v]; W["px7"] = [b for _, b in v]
    W["size"] = np.where(W.circ7 > 0, W.amount / W.circ7 * 100, W.pct_total); W["px"] = W.px7
    W = W[ct.RULE(W)]
    W["lead"] = (W.t - 7 * DAY - W.cid.map(ADDED)) / DAY
    W["tge"] = (W.t - W["first"]).abs() < DAY
    n0 = len(W)
    vis = W[~(W.lead < 49) & ~W.tge]
    st = ct.store(per); out = []
    for s, G in vis.groupby("s"):
        k = st.k(s)
        if k is None:
            continue
        until = -1
        for r in G.sort_values("t").itertuples():
            i = aud.idx_close_at(k, int((r.t - 7 * DAY) // 900 * 900 + 900))
            if i < 0:
                continue
            if r.px == r.px and r.px > 0 and not 0.8 <= k["c"][i] / (r.px * ct.mult_of(s)) <= 1.25:
                continue
            if k["t"][i] + 900 < until:
                continue
            x = aud.trade(st, s, i, side=-1, tp=None, sl=0.5, bars=768)
            if x:
                until = x["t1"]
                out.append(dict(s=s, t=r.t, t0=x["t0"], t1=x["t1"], net=x["net"], why=x["why"], fund=x["fund"], size=r.size))
        st.drop(s)
    return pd.DataFrame(out), n0, len(vis)


def line(x, per, lab, cut, months=None):
    x = x.copy(); x["hed"] = [r.net + mv15(per, r.t0, r.t1) for r in x.itertuples()]
    s = aud.tstat(x.net.values, x.t0.values); h = aud.tstat(x.hed.values, x.t0.values)
    m = f" ({len(x) / months:4.1f}/мес)" if months else ""
    print(f"  {lab:46s} n={len(x):3d}{m} {s['m'] * 100:+.2f}% | t нед {s['t']:+.1f} (по суткам события {ct.ct_day(x.net.values, x.t.values):+.1f}) | "
          f"половины {x[x.t < cut].net.mean() * 100:+.2f} / {x[x.t >= cut].net.mean() * 100:+.2f}% | хедж индексом {h['m'] * 100:+.2f}% (t нед {h['t']:+.1f}) | "
          f"медиана {x.net.median() * 100:+.1f}% в плюсе {(x.net > 0).mean():.0%} стопов {(x.why == 'стоп').mean():.0%}")


if __name__ == "__main__":
    import pickle
    E = pd.read_pickle(f"{D}/out/cmc_events.pkl")
    P3 = set(pickle.load(open(f"{D}/out/daily_P3.pkl", "rb")))
    months = (ct.P3_END - ct.P3_START) / (30.4 * DAY)
    A = pd.read_pickle(f"{D}/out/cmc_trades_P3.pkl")
    print("### 🔓 10.2024–10.2026")
    line(A[ct.RULE(A)], "P3", "A — как старый бэктест (правило)", ts("2025-12-01"), months)
    for name, f in list(ct.SETS.items())[1:]:
        line(A[f(A)], "P3", "A — " + name, ts("2025-12-01"), months)
    B, n0, n1 = bot_like(E, "P3", ct.P3_START, ct.P3_END + 1, P3)
    print(f"  B: событий по правилу с долей на входе {n0}, из них могли быть видны на CMC {n1}")
    line(B, "P3", "B — как видел бы бот", ts("2025-12-01"), months)
    B.to_pickle(f"{D}/out/final_cmc_B.pkl")
    print("### 🔓 вне выборки 01.2023–09.2024")
    O = pd.read_pickle(f"{D}/out/cmc_trades_OOS_p3.pkl")
    line(O[ct.RULE(O)], "P1", "A — как старая проверка (правило)", ts("2024-01-01"))
    Bo, n0, n1 = bot_like(E, "P1", ts("2023-01-01"), ts("2024-10-01"), P3)
    print(f"  B: событий по правилу с долей на входе {n0}, из них могли быть видны на CMC {n1}")
    line(Bo, "P1", "B — как видел бы бот", ts("2024-01-01"))
