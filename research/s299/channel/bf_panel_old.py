"""🏦: панель в соглашениях прошлого бэктеста (s10/daily_panel.py на архиве с заглушками): у каждого перпа «свеча» есть
в любой день; до запуска и после делистинга — заглушки без объёма с неизменной ценой. v7 — сумма объёма за 672 свечи / 7
(заглушки = 0), vol — σ 672 лог-доходностей (у заглушек 0) × √96. Выход: bf_panel_old.pkl."""
import pickle
import sys

import numpy as np

sys.path.insert(0, "/home/user/mc_audit"); sys.path.insert(0, "/home/user/mc_audit/r_channel")
import aud  # noqa: E402
from ch import BAR, DAY, H  # noqa: E402

T0, T1 = 1741568400, 1791162000 + DAY
TT = np.arange(T0, T1 + 1, DAY, dtype=np.int64)
GRID0 = 1727740800                                   # 01.10.2024 00:00 — начало сетки архива
st = aud.Store("P3")
END = int(st.k("BTC")["t"][-1])
out = {}
for s in st.syms():
    k = st.k(s)
    if k is None:
        continue
    t, c, o, qv = k["t"], k["c"], k["o"], k["qv"]
    # полная сетка: заглушки до первой свечи (цена = первое открытие) и после последней (цена = последнее закрытие)
    n0 = int((t[0] - GRID0) // BAR); n1 = int((END - t[-1]) // BAR)
    cc = np.r_[np.full(n0, o[0]), c, np.full(n1, c[-1])]
    qq = np.r_[np.zeros(n0), qv, np.zeros(n1)]
    tt = GRID0 + BAR * np.arange(len(cc), dtype=np.int64)
    i = ((TT - BAR - GRID0) // BAR).astype(int)
    ok = (i >= 672) & (i < len(cc))
    Tn, i = TT[ok], i[ok]
    cq = np.r_[0.0, np.cumsum(qq)]; lc = np.log(cc)
    v7 = (cq[i + 1] - cq[i - 671]) / 7
    vol = np.array([np.diff(lc[ii - 672:ii + 1]).std() * np.sqrt(96) for ii in i])
    f = st.F.get(s)
    f8 = np.full(len(Tn), np.nan)
    if f is not None and len(f):
        f = np.asarray(f); ft = f[:, 0]; fr8 = f[:, 2] / f[:, 1] * 8
        a = np.searchsorted(ft, Tn - H, "right") - 1
        f8 = np.where(a >= 0, fr8[np.maximum(a, 0)], np.nan)
    live = (Tn - BAR >= t[0]) & (Tn - BAR <= t[-1])
    keep = v7 >= 3e6
    out[s] = dict(T=Tn[keep], v7=v7[keep], vol=vol[keep], f8=f8[keep], live=live[keep], age_d=((Tn - t[0]) / DAY)[keep],
                  after_d=((Tn - BAR - t[-1]) / DAY)[keep], px=cc[i][keep])
    st.drop(s)
pickle.dump(out, open("/home/user/mc_audit/r_channel/bf_panel_old.pkl", "wb"))
print("перпов:", len(out))
