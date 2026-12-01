"""🏦: журнал на наборах в соглашениях прошлого бэктеста (без возраста перпа)."""
import pickle
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, "/home/user/mc_audit"); sys.path.insert(0, "/home/user/mc_audit/r_channel")
import aud  # noqa: E402
from ch import BAR, CUT_S9, DAY, H, stats, ts  # noqa: E402
import bf_bt  # noqa: E402

st = aud.Store("P3")
selO = pickle.load(open("bf_sel_old.pkl", "rb"))
days = {T: [x[0] for x in v[1]] for T, v in selO.items()}
age = {(T, x[0]): x[5] for T, v in selO.items() for x in v[1]}
for nm, kw in (("старые соглашения (без возраста), без стопа", dict(sl=None)), ("то же, стоп +100%", dict(sl=1.0)), ("то же, стоп +300%", dict(sl=3.0))):
    R = bf_bt.journal(days, st, **kw)
    R["age"] = [age[(T, s)] for T, s in zip(R["T"], R.s)]
    R.to_pickle(f"bf_old_{kw['sl']}.pkl")
    bf_bt.show(R, nm)
    y = R[R.age < 30]; o = R[R.age >= 30]
    print(f"   перп моложе 30 сут: {len(y)} сделок, шорт {y.net.mean() * 100:+.2f}%, с хеджем {y.h.mean() * 100:+.2f}% (сумма {y.h.sum():+.1f}); "
          f"старше: {len(o)}, шорт {o.net.mean() * 100:+.2f}%, с хеджем {o.h.mean() * 100:+.2f}% (сумма {o.h.sum():+.1f})")
