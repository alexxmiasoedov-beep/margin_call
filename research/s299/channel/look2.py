import sys, time, numpy as np
sys.path.insert(0, "/home/user/mc_audit")
import aud
st = aud.Store("P3")
S = st.syms(); print(len(S), S[:20])
f = lambda x: time.strftime('%Y-%m-%d %H:%M', time.gmtime(x))
for s in ("BTC","DOGE","1000PEPE"):
    k = st.k(s); print(s, len(k["t"]), f(k["t"][0]), f(k["t"][-1]), "gaps", (np.diff(k["t"])!=900).sum(), "zero qv", (k["qv"]==0).sum())
    ft, fr = st.fund(s); print("  fund", len(ft), f(ft[0]), f(ft[-1]))
