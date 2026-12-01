"""Перепроверка 🌊 «отлив после фандинга»: независимый пересчёт на 10.2024–09.2026 (свечи и фандинг ветки data).
Правило (s23, бот): начисление со ставкой ≤ −1% при интервале ≥ 4 ч, следующее начисление не раньше T + 2,5 ч →
шорт по закрытию свечи [T, T+15 мин), выход через 2 ч, стоп +15% (худшая из цены стопа и открытия, +0,2%), комиссия 0,1%.
Крипто-перпы: без акций и металлов (s12/perp_kind.pkl) — и вариант «все перпы»."""
import pickle
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, "/home/user/mc_audit")
import aud  # noqa: E402

D = "/home/user/mc_data"
st = aud.Store("P3")
kind = pd.read_pickle(f"{D}/s12/perp_kind.pkl")
print("perp_kind:", type(kind), (list(kind.items())[:5] if isinstance(kind, dict) else kind.head() if hasattr(kind, "head") else kind))
rows = []
for s in st.syms():
    f = st.F.get(s)
    k = st.k(s)
    if f is None or k is None or len(f) < 3:
        continue
    f = np.asarray(f, float); f = f[np.argsort(f[:, 0], kind="stable")]
    for n in range(len(f) - 1):
        tf, ih, rate = f[n]
        if rate > -0.01:
            continue
        tf = int(tf)
        nxt = int(f[n + 1, 0])
        i = aud.idx_close_at(k, tf + 900)                     # свеча [tf, tf+15 мин)
        if i < 1:
            continue
        x = aud.trade(st, s, i, side=-1, tp=None, sl=0.15, bars=8)
        x0 = aud.trade(st, s, i, side=-1, tp=None, sl=None, bars=8)
        if x is None:
            continue
        rows.append(dict(s=s, T=tf, ih=ih, rate=rate, nxt_h=(nxt - tf) / 3600, net=x["net"], why=x["why"], net0=x0["net"], fund=x["fund"]))
R = pd.DataFrame(rows)
R.to_pickle(f"{D}/audit/fe_trades.pkl")
print("начислений ≤ −1% со свечами:", len(R), "; по интервалу:", R.ih.value_counts().to_dict())
print("до следующего начисления, ч:", R.nxt_h.round(1).value_counts().head(8).to_dict())


def show(lab, g):
    s = aud.tstat(g.net, g["T"]); med = g["T"].median()
    print(f"  {lab}: {s['m']:+.2%} (t {s['t']:+.1f}, n {s['n']}; половины {g[g['T'] <= med].net.mean():+.2%} / {g[g['T'] > med].net.mean():+.2%}; "
          f"стопов {(g.why == 'стоп').mean():.0%}; без стопа {g.net0.mean():+.2%}; фандинг в сделке {g.fund.mean():+.3%})")


crypto = None
if isinstance(kind, dict):
    vals = set(map(str, kind.values()))
    print("виды:", vals)
for lab, g in (("все перпы, интервал ≥ 4 ч, след. начисление ≥ 2,5 ч", R[(R.ih >= 4) & (R.nxt_h >= 2.5)]),
               ("то же, только интервал ≥ 4 ч (без проверки следующего)", R[R.ih >= 4]),
               ("интервал < 4 ч или следующее < 2,5 ч (бот пропускает)", R[~((R.ih >= 4) & (R.nxt_h >= 2.5))])):
    show(lab, g)
