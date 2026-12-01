"""🏦: журнал по всему топ-10 (как s10/journal_sim.py: 1495 сделок, +2,24%, итог +33,5; топ-5 по займу: 859, +2,39%, +20,5)."""
import pickle, sys, numpy as np, pandas as pd
sys.path.insert(0, "/home/user/mc_audit"); sys.path.insert(0, "/home/user/mc_audit/r_channel")
import aud
from ch import ts, DAY, CUT_S9
import bf_bt
st = aud.Store("P3")
sel = pickle.load(open("bf_sel_bot.pkl", "rb"))
for nm, days in (("топ-10 без фильтра волатильности", {T: [x[1] for x in v[0]] for T, v in sel.items()}),
                 ("топ-5 по займу", {T: [x[1] for x in v[0][:5]] for T, v in sel.items()})):
    R = bf_bt.journal(days, st, sl=None)
    bf_bt.show(R, nm)
