"""Дневные закрытия (свеча, закрывающаяся в 00:00 UTC) всех перпов двух хранилищ aud + время первой и последней свечи
с объёмом. out/daily_P3.pkl, out/daily_P1.pkl: {sym: dict(d0=первые сутки, c=массив закрытий (nan — нет), lo, hi)}."""
import pickle
import sys

import numpy as np

sys.path.insert(0, "/home/user/mc_audit")
import aud  # noqa: E402

DAY = 86400
for per in ("P3", "P1"):
    st = aud.Store(per)
    out = {}
    for s in st.syms():
        k = st.k(s)
        if k is None:
            continue
        t = k["t"]; c = k["c"]
        tc = t + 900
        m = tc % DAY == 0
        d = tc[m] // DAY
        if not len(d):
            st.drop(s); continue
        arr = np.full(int(d[-1] - d[0] + 1), np.nan)
        arr[(d - d[0]).astype(int)] = c[m]
        out[s] = dict(d0=int(d[0]), c=arr, lo=int(t[0]), hi=int(t[-1]) + 900, n=len(t))
        st.drop(s)
    pickle.dump(out, open(f"/home/user/mc_audit/r_unlock/out/daily_{per}.pkl", "wb"))
    print(per, len(out), flush=True)
