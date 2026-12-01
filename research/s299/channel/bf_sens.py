"""🏦: чувствительность — фильтр фандинга по следующему начислению (прокси прогнозной ставки бота), вход на 15 мин позже."""
import pickle, sys, numpy as np, pandas as pd
sys.path.insert(0, "/home/user/mc_audit"); sys.path.insert(0, "/home/user/mc_audit/r_channel")
import aud
from ch import ts, DAY, CUT_S9
import bf_bt
G, PT, P, ch = bf_bt.load()
st = aud.Store("P3")
TT = np.arange(bf_bt.T_FIRST, bf_bt.T_LAST + 1, DAY, dtype=np.int64)
selN = {int(T): bf_bt.pick_bot(int(T), ch, P, fund="f8_next") for T in TT}
selB = pickle.load(open("bf_sel_bot.pkl", "rb"))
print("дней, где набор 5 при фильтре по следующему начислению тот же:", sum({x[1] for x in selN[T][1]} == {x[1] for x in selB[T][1]} for T in selN), "из", len(selN))
days = {T: [x[1] for x in v[1]] for T, v in selN.items()}
bf_bt.show(bf_bt.journal(days, st, sl=1.0, regap=1), "фильтр по следующему начислению, стоп +100%, повтор на 8-е сутки")
selX = {int(T): bf_bt.pick_bot(int(T), ch, P, fmin=-9) for T in TT}
days = {T: [x[1] for x in v[1]] for T, v in selX.items()}
bf_bt.show(bf_bt.journal(days, st, sl=1.0, regap=1), "без фильтра фандинга, стоп +100%, повтор на 8-е сутки")
