import sys, re, datetime
sys.path.insert(0, "/home/user/mc_audit")
import aud, numpy as np
def d(t): return datetime.datetime.utcfromtimestamp(int(t)).strftime("%Y-%m-%d %H:%M")
for per in ("P3", "P1"):
    st = aud.Store(per)
    S = st.syms()
    print(per, len(S), S[:8])
    pre = [s for s in S if re.match(r"^\d", s)]
    print(" numeric-prefixed:", pre)
    for s in ("BTC", "ARB", "ETH"):
        k = st.k(s)
        if k is None: print(s, None); continue
        print(" ", s, len(k["t"]), d(k["t"][0]), d(k["t"][-1]), "bars continuous:", bool(np.all(np.diff(k["t"]) == 900)))
        f = st.fund(s); print("   fund", len(f[0]), d(f[0][0]) if len(f[0]) else None, d(f[0][-1]) if len(f[0]) else None)
        st.drop(s)
