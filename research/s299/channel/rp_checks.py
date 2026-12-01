"""↩️: вход позже, без условия «первый всплеск», другие сроки; месяцы."""
import sys
import numpy as np, pandas as pd
sys.path.insert(0, "/home/user/mc_audit"); sys.path.insert(0, "/home/user/mc_audit/r_channel")
import aud
from ch import BAR, CUT_S9, DAY, H, load_channel, perp_of, stats, ts
import rp_bt
G, PT = load_channel()
st = aud.Store("P3"); syms = set(st.syms())
base = pd.read_pickle("rp_chain_192.pkl")
months = (base["T"].max() - base["T"].min()) / (30.4375 * DAY)
for sh in (1, 2, 4):
    R = rp_bt.run(G, PT, st, syms, shift=sh)
    print(stats(R.net, R["T"], cut=CUT_S9, label=f"↩️ вход на {sh * 15} мин позже", months=months))
for nm, kw in (("↩️ 10/25/72 ч", dict(bars=288)), ("↩️ 10/25/240 ч", dict(bars=960)), ("↩️ без тейка, стоп 25, 168 ч", dict(tp=None, bars=672)),
               ("↩️ ход за сутки ≥ 5%", dict(mv_min=0.05))):
    R = rp_bt.run(G, PT, st, syms, **kw)
    print(stats(R.net, R["T"], cut=CUT_S9, label=nm, months=months))
m = base.groupby(pd.to_datetime(base["T"], unit="s").dt.to_period("Q")).net.agg(["mean", "size"])
print("кварталы ↩️: " + ", ".join(f"{k} {v['mean'] * 100:+.1f}% ({int(v['size'])})" for k, v in m.iterrows()))
r7 = pd.read_pickle("rp_chain_672.pkl")
d = r7.set_index(["s", "T"]).net - base.set_index(["s", "T"]).net
d = d.dropna()
print(f"168 ч против 48 ч на тех же {len(d)} входах: {d.mean() * 100:+.2f}%, t iid {d.mean() / d.std() * np.sqrt(len(d)):+.2f}; лучше {(d > 1e-9).sum()}, хуже {(d < -1e-9).sum()}")
