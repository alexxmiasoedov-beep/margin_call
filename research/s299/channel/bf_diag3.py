import pickle, sys, numpy as np, pandas as pd
sys.path.insert(0, "/home/user/mc_audit"); sys.path.insert(0, "/home/user/mc_audit/r_channel")
from ch import ts, DAY, CUT_S9
R = pd.read_pickle("bf_A.pkl")
print(R[R.s.isin(["AERGO", "MAVIA", "PUMP", "LIT", "AIA"])][["s", "T", "net", "h", "why"]].assign(T=lambda d: d["T"].map(ts)).to_string())
sel = pickle.load(open("bf_sel_bot.pkl", "rb"))
for T in sorted(sel):
    k = [x[1] for x in sel[T][1]]; t10 = [x[1] for x in sel[T][0]]
    if set(t10) & {"AERGO", "MAVIA", "PUMP", "LIT", "AIA"}:
        print(ts(T), "топ-10:", t10, "| 5:", k)
