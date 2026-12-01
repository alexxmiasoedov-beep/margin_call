"""🏦: ежедневная панель перпов на 01:00 UTC (свой расчёт): возраст, объём за 7 суток, волатильность, последний фандинг.
Выход: bf_panel.pkl — {sym: dict(T, age_d, n, v7, vol, f8, f8_next, px)}; T — только дни, где есть свеча, закрытая в T."""
import pickle
import sys

import numpy as np

sys.path.insert(0, "/home/user/mc_audit"); sys.path.insert(0, "/home/user/mc_audit/r_channel")
import aud  # noqa: E402
from ch import BAR, DAY, H  # noqa: E402

T0, T1 = 1741568400, 1791162000 + DAY          # 10.03.2025 01:00 … 05.10.2026 01:00 (с запасом на день)
TT = np.arange(T0, T1 + 1, DAY, dtype=np.int64)

st = aud.Store("P3")
out = {}
for s in st.syms():
    k = st.k(s)
    if k is None:
        continue
    t, c, qv = k["t"], k["c"], k["qv"]
    i = np.searchsorted(t, TT - BAR)
    ok = (i < len(t)) & (t[np.minimum(i, len(t) - 1)] == TT - BAR)
    if not ok.any():
        st.drop(s); continue
    Tn, i = TT[ok], i[ok]
    n = i + 1                                             # закрытых свечей к моменту T
    cq = np.r_[0.0, np.cumsum(qv)]
    lc = np.log(c)
    v7 = np.full(len(Tn), np.nan); vol = np.full(len(Tn), np.nan)
    for j, ii in enumerate(i):
        if ii >= 672:
            v7[j] = (cq[ii + 1] - cq[ii - 671]) / 7        # 672 свечи, последняя закрыта в T
            lr = np.diff(lc[ii - 672:ii + 1])              # 672 лог-доходности по 673 закрытиям
            vol[j] = lr.std() * np.sqrt(96)
    f = st.F.get(s)
    f8 = np.full(len(Tn), np.nan); f8n = np.full(len(Tn), np.nan)
    if f is not None and len(f):
        f = np.asarray(f); ft = f[:, 0]; fr8 = f[:, 2] / f[:, 1] * 8
        a = np.searchsorted(ft, Tn - H, "right") - 1        # последнее начисление не позже 00:00
        f8 = np.where(a >= 0, fr8[np.maximum(a, 0)], np.nan)
        b = np.searchsorted(ft, Tn, "right")                 # первое начисление после 01:00 (заглядывание — только для сравнения)
        f8n = np.where(b < len(ft), fr8[np.minimum(b, len(ft) - 1)], np.nan)
    out[s] = dict(T=Tn, age_d=(Tn - (t[0])) / DAY, n=n, v7=v7, vol=vol, f8=f8, f8_next=f8n, px=c[i], first=int(t[0]), last=int(t[-1]))
    st.drop(s)
pickle.dump(out, open("/home/user/mc_audit/r_channel/bf_panel.pkl", "wb"))
print("перпов в панели:", len(out), "дней:", len(TT))
