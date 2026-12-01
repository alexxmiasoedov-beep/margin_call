"""В ИТОГАХ НЕ ИСПОЛЬЗУЕТСЯ: суточное ограничение доходностей ±50% занижает индекс (см. altidx15.py и корзину «купил и держи»
в final_extra.py). Индекс альтов для оценки «сверх рынка» (приближение к индексу s103 старого исследования): равный вес, ежедневный ребаланс
в 00:00 UTC, перпы с оборотом за прошлые сутки ≥ 5 млн $, без BTC и без акций/ETF/сырья (P3 — по тегам CMC, P1/P2 —
акций тогда не было). Дневные доходности членов ограничены ±50%. out/altidx_<per>.pkl: (сутки, уровень)."""
import pickle
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, "/home/user/mc_audit")
import aud  # noqa: E402

D = "/home/user/mc_audit/r_unlock"
DAY = 86400
SKIP = {"BTC", "BTCDOM", "DEFI", "USDC", "FDUSD", "TUSD", "USDP", "BUSD", "USDE", "USD1", "DAI", "XAU", "XAG", "XPT", "XPD", "PAXG",
        "XAUT", "COPPER", "CL", "BZ", "NATGAS", "USDBRL"}
crypto3 = set(pd.read_pickle(f"{D}/out/cmc_age_crypto.pkl").s)
for per in ("P1", "P3"):
    st = aud.Store(per)
    C, V, d_lo, d_hi = {}, {}, 10 ** 9, 0
    for s in st.syms():
        if s in SKIP or (per == "P3" and s not in crypto3):
            continue
        k = st.k(s)
        if k is None:
            continue
        day = (k["t"] + 900 - 1) // DAY                     # сутки, которым принадлежит свеча (закрытие в 00:00 — прошлым суткам)
        df = pd.DataFrame({"d": day, "c": k["c"], "qv": k["qv"]})
        g = df.groupby("d").agg(c=("c", "last"), qv=("qv", "sum"), n=("c", "size"))
        g = g[g.n == 96]                                    # только полные сутки
        C[s] = g.c; V[s] = g.qv
        st.drop(s)
    Cm = pd.DataFrame(C).sort_index(); Vm = pd.DataFrame(V).reindex(Cm.index)
    r = (Cm / Cm.shift(1) - 1).clip(-0.5, 0.5)
    ok = (Vm.shift(1) >= 5e6) & r.notna()
    ret = r.where(ok).mean(axis=1).fillna(0.0)
    lvl = (1 + ret).cumprod()
    out = pd.Series(lvl.values, index=(Cm.index.values + 1) * DAY)       # уровень на 00:00 следующего дня
    out.to_pickle(f"{D}/out/altidx_{per}.pkl")
    print(per, "перпов", Cm.shape[1], "суток", len(out), "членов в среднем", round(ok.sum(axis=1).mean(), 1),
          "| индекс за период ×", round(float(lvl.iloc[-1]), 3), flush=True)
