import pickle, sys, numpy as np, pandas as pd
sys.path.insert(0, "/home/user/mc_audit"); sys.path.insert(0, "/home/user/mc_audit/r_channel")
import aud
from ch import ts, DAY, CUT_S9
import bf_bt
G, PT, P, ch = bf_bt.load()
st = aud.Store("P3")
TT = np.arange(bf_bt.T_FIRST, bf_bt.T_LAST + 1, DAY, dtype=np.int64)
selX = {int(T): bf_bt.pick_bot(int(T), ch, P, fmin=-9) for T in TT}
days = {T: [x[1] for x in v[1]] for T, v in selX.items()}
bf_bt.show(bf_bt.journal(days, st, sl=None), "без фильтра фандинга, без стопа, повтор сразу (в s12: +1,45%)")
selB = pickle.load(open("bf_sel_bot.pkl", "rb"))
# сколько дней фильтр фандинга меняет набор
print("дней, где фильтр фандинга меняет набор 5:", sum({x[1] for x in selX[T][1]} != {x[1] for x in selB[T][1]} for T in selX), "из", len(selX))
# сделки, которые фильтр убирает / добавляет
RX = bf_bt.journal(days, st, sl=1.0); RB = pd.read_pickle("bf_B.pkl")
kx = set(zip(RX.s, RX["T"])); kb = set(zip(RB.s, RB["T"]))
only_x = RX[[k not in kb for k in zip(RX.s, RX["T"])]]; only_b = RB[[k not in kx for k in zip(RB.s, RB["T"])]]
print(f"стоп +100%: только без фильтра {len(only_x)} сделок, шорт {only_x.net.mean() * 100:+.2f}% (фандинг {only_x.fund.mean() * 100:+.2f}%, цена {only_x.price.mean() * 100:+.2f}%); "
      f"только с фильтром {len(only_b)}, шорт {only_b.net.mean() * 100:+.2f}% (фандинг {only_b.fund.mean() * 100:+.2f}%); общие {len(kx & kb)}")
