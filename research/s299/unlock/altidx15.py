"""Индекс альтов по определению старого исследования (s141/flow_test.alt_index): 15-мин доходности, равный вес, перпы с оборотом
за прошлые 24 ч ≥ 5 млн $ и оборотом в свече > 0, ограничение ±50%, без BTC. Два состава для 2024–2026: «все перпы» (как
в старом коде — вместе с акциями, ETF и сырьём) и «только крипто» (по тегам CMC). out/altidx15_<per>_<состав>.npz."""
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, "/home/user/mc_audit")
import aud  # noqa: E402

D = "/home/user/mc_audit/r_unlock"
crypto3 = set(pd.read_pickle(f"{D}/out/cmc_age_crypto.pkl").s)
for per in ("P3", "P1"):
    st = aud.Store(per)
    T = st.k("BTC")["t"].copy(); n = len(T); t0 = int(T[0])
    acc = {"all": [np.zeros(n), np.zeros(n)], "crypto": [np.zeros(n), np.zeros(n)]}
    for s in st.syms():
        if s == "BTC":
            continue
        k = st.k(s)
        if k is None or len(k["t"]) < 98:
            continue
        t, c, q = k["t"], k["c"], k["qv"]
        r = np.full(len(t), np.nan); r[1:] = c[1:] / c[:-1] - 1
        cs = np.cumsum(q); v24 = np.zeros(len(t)); v24[96:] = cs[96:] - cs[:-96]
        ok = np.zeros(len(t), bool); ok[1:] = (v24[:-1] >= 5e6) & (q[1:] > 0) & (np.diff(t) == 900)
        idx = ((t - t0) // 900).astype(np.int64)
        m = ok & (idx >= 0) & (idx < n)
        rr = np.clip(r[m], -0.5, 0.5)
        for name in ("all", "crypto"):
            if name == "crypto" and per == "P3" and s not in crypto3:
                continue
            acc[name][0][idx[m]] += rr; acc[name][1][idx[m]] += 1
        st.drop(s)
    for name, (sm, cn) in acc.items():
        mret = np.where(cn > 0, sm / np.maximum(cn, 1), 0.0)
        lvl = np.cumprod(1 + mret)
        np.savez(f"{D}/out/altidx15_{per}_{name}.npz", t=T, lvl=lvl, cnt=cn)
        print(per, name, "членов в среднем", round(float(cn[cn > 0].mean()), 1), "| индекс за период ×", round(float(lvl[-1]), 3), flush=True)
