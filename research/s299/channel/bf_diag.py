import pickle, sys, numpy as np, pandas as pd
sys.path.insert(0, "/home/user/mc_audit"); sys.path.insert(0, "/home/user/mc_audit/r_channel")
import aud
from ch import ts, DAY
st = aud.Store("P3")
F = list(st.F)
print("порядок fund2y отсортирован по алфавиту:", F == sorted(F), F[:12])
R = pd.read_pickle("bf_A.pkl")
print(R[R.cut][["s", "T", "net", "hedge", "h", "why", "t1"]].assign(T=lambda d: d["T"].map(ts), t1=lambda d: d.t1.map(ts)))
print("худшие:"); print(R.nsmallest(12, "net")[["s", "T", "net", "h", "why"]].assign(T=lambda d: d["T"].map(ts)))
print("лучшие:"); print(R.nlargest(8, "net")[["s", "T", "net", "h", "why"]].assign(T=lambda d: d["T"].map(ts)))
# сделки с выходом после 30.09.2026 16:00 и перпы без фандинга октября
import os
late = {f[:-4] for f in os.listdir("/home/user/mc_data/audit/fund_late")}
o = R[R.t1 > 1790784000]
print("выход после 01.10.2026:", len(o), "без fund_late:", sorted(set(o.s) - late))
