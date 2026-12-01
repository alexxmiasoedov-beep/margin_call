import pickle, re, sys, numpy as np, pandas as pd, collections
sys.path.insert(0, "/home/user/mc_audit"); sys.path.insert(0, "/home/user/mc_audit/r_channel")
from ch import ts, DAY, CUT_S9
strip = lambda s: re.sub(r"^(1000000|100000|10000|1000)", "", s)
P = pickle.load(open("bf_panel.pkl", "rb"))
g = collections.defaultdict(list)
for s in P: g[strip(s)].append(s)
print("перпы с одинаковым именем после отбрасывания 1000…:", {k: v for k, v in g.items() if len(v) > 1})
sel = pickle.load(open("bf_sel_bot.pkl", "rb"))
bad = [(ts(T), x) for T, v in sel.items() for x in v[0] if not np.isfinite(x[4])]
print("нечисловая волатильность в топ-10:", bad[:5], len(bad))
# близкие ранги волатильности на границе 5/6
close = []
for T, v in sel.items():
    vs = sorted((x[4] for x in v[0]), reverse=True)
    if len(vs) >= 6 and (vs[4] - vs[5]) / vs[4] < 0.003:
        close.append((ts(T), round(vs[4], 5), round(vs[5], 5)))
print("дней с разрывом 5-го и 6-го по волатильности < 0,3%:", len(close), close[:10])
