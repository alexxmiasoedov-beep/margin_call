import sys, time, numpy as np
sys.path.insert(0, "/home/user/mc_audit")
import aud
st = aud.Store("P3")
f = st.F["DOGE"]; print(type(f), np.asarray(f).shape, np.asarray(f)[:3], np.asarray(f)[-3:])
import collections
c = collections.Counter()
for s, f in st.F.items():
    f = np.asarray(f)
    if len(f): c.update(np.unique(f[:,1]).tolist())
print(c)
print(len(st.F), "symbols with funding;", len(set(st.syms()) - set(st.F)), "store symbols w/o funding:", sorted(set(st.syms()) - set(st.F))[:50])
print("fund symbols not in store:", sorted(set(st.F) - set(st.syms()))[:50])
