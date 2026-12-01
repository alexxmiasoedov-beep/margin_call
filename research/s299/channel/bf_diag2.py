import pickle, sys, numpy as np, pandas as pd
sys.path.insert(0, "/home/user/mc_audit"); sys.path.insert(0, "/home/user/mc_audit/r_channel")
from ch import ts, DAY, CUT_S9
P = pickle.load(open("bf_panel.pkl", "rb"))
R = pd.read_pickle("bf_A.pkl")
R["age"] = [(T - P[s]["first"]) / DAY for s, T in zip(R.s, R["T"])]
y = R[R.age < 45].sort_values("age")
print(y[["s", "T", "age", "net", "h"]].assign(T=lambda d: d["T"].map(ts)).to_string())
print("1-я половина: n", (R["T"] < CUT_S9).sum(), "сумма шорт", R.net[R["T"] < CUT_S9].sum(), "хедж", R.h[R["T"] < CUT_S9].sum())
B = pd.read_pickle("bf_B.pkl")
print("стопы (стоп +100%):"); print(B[B.why == "стоп"][["s", "T", "net", "h"]].assign(T=lambda d: d["T"].map(ts)).to_string())
