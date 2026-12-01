"""💸 и ↩️: сигналы, по которым сделки нет из-за отсутствия свечей на весь срок (конец данных, снятие перпа, разрыв сетки)."""
import sys
import numpy as np, pandas as pd
sys.path.insert(0, "/home/user/mc_audit"); sys.path.insert(0, "/home/user/mc_audit/r_channel")
import aud
from ch import BAR, CUT_S9, DAY, H, RW_STABLE, load_channel, perp_of, stats, ts
import rw_bt, rp_bt

G, PT = load_channel()
st = aud.Store("P3"); syms = set(st.syms()); END = int(st.k("BTC")["t"][-1]) + BAR
rows = []
for coin, g in G.items():
    if coin in RW_STABLE: continue
    s = perp_of(coin, syms)
    if s is None: continue
    k = st.k(s)
    if k is None: continue
    sig = rw_bt.signals(coin, g, k)
    last_in, last_out = -1e18, -1e18
    for (T, i, r4, *_) in sig:
        if T - last_in < DAY or T < last_out: continue
        x = aud.trade(st, s, i, side=-1, tp=None, sl=0.5, bars=672)
        if x is None:
            rest = len(k["t"]) - 1 - i
            why = "конец данных" if k["t"][-1] + BAR >= END - BAR else ("перп снят" if k["t"][i] + 672 * BAR > k["t"][-1] else "разрыв сетки")
            y = aud.trade(st, s, i, side=-1, tp=None, sl=0.5, bars=rest) if why == "перп снят" and rest > 0 else None
            rows.append(dict(s=s, T=T, why=why, net=y["net"] if y else np.nan, hours=rest / 4))
            if y: last_in, last_out = T, y["t1"]
            continue
        last_in, last_out = T, x["t1"]
    st.drop(s)
D = pd.DataFrame(rows)
print("💸: сигналов без сделки:", D.why.value_counts().to_dict())
d = D[D.why == "перп снят"]
print(d.assign(T=d["T"].map(ts)).to_string())
R = pd.read_pickle("rw_trades.pkl")
if len(d):
    allx = np.r_[R.net.values, d.net.dropna().values]
    print(f"💸 с учётом сделок до снятия перпа: n={len(allx)}, среднее {allx.mean() * 100:+.2f}% (было {R.net.mean() * 100:+.2f}%)")
