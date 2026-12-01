"""🏦: наборы в соглашениях прошлого бэктеста с возрастом ≥ 2900 свечей (30,2 сут) — сверка с правилом бота и журнал."""
import pickle
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, "/home/user/mc_audit"); sys.path.insert(0, "/home/user/mc_audit/r_channel")
import aud  # noqa: E402
from ch import BAR, CUT_S9, DAY, H, stats, ts  # noqa: E402
import bf_bt  # noqa: E402
import bf_old  # noqa: E402  (печатает сравнение без возраста)

st = bf_old.st
TT = bf_old.TT
selB = bf_old.selB
selO = {int(T): bf_old.pick_old(int(T), age_min=2900 / 96) for T in TT}
dif = [T for T in selO if {x[0] for x in selO[T][1]} != {x[1] for x in selB[T][1]}]
print(f"\nвозраст ≥ 30,2 сут: дней {len(selO)}, 5 выбранных совпали с правилом бота в {len(selO) - len(dif)}")
for T in dif[:40]:
    a = {x[0] for x in selO[T][1]}; b = {x[1] for x in selB[T][1]}
    ta = {x[0] for x in selO[T][0]}; tb = {x[1] for x in selB[T][0]}
    print("  ", ts(T), "только старый:", sorted(a - b), "только бот:", sorted(b - a), "| топ-10: только старый", sorted(ta - tb), "только бот", sorted(tb - ta))
days = {T: [x[0] for x in v[1]] for T, v in selO.items()}
for nm, kw in (("старые соглашения, возраст ≥ 30,2 сут, без стопа", dict(sl=None)), ("то же, стоп +100%", dict(sl=1.0)), ("то же, стоп +300%", dict(sl=3.0))):
    R = bf_bt.journal(days, st, **kw)
    R.to_pickle(f"bf_old30_{kw['sl']}.pkl")
    bf_bt.show(R, nm)
