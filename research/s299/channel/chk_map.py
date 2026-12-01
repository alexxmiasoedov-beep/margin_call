import pickle, sys, numpy as np, time
sys.path.insert(0, "/home/user/mc_audit")
import aud
st = aud.Store("P3")
S = set(st.syms())
G = pickle.load(open("/home/user/mc_data/s7/margin.pkl","rb"))["G"]
f = lambda x: time.strftime('%Y-%m-%d', time.gmtime(x))
PREF_BOT = ("", "1000", "10000", "100000", "1000000")
multi = []; none = []; m = {}
for c in G:
    cand = [p + c for p in PREF_BOT if p + c in S]
    if not cand: none.append(c)
    if len(cand) > 1: multi.append((c, cand))
    m[c] = cand
print("coins", len(G), "with perp", sum(1 for c in m if m[c]), "none", len(none))
print("none:", sorted(none))
print("multi:", multi)
# collisions: two coins → same perp
inv = {}
for c, cand in m.items():
    for s in cand: inv.setdefault(s, []).append(c)
print("collisions:", {s: v for s, v in inv.items() if len(v) > 1})
# special names
print([s for s in S if s[0].isdigit()])
