"""🏦: повтор прошлого бэктеста в его соглашениях (без возраста перпа, с заглушками, имена через отбрасывание 1000…)
и сравнение наборов с правилом бота."""
import pickle
import re
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, "/home/user/mc_audit"); sys.path.insert(0, "/home/user/mc_audit/r_channel")
import aud  # noqa: E402
from ch import BAR, CUT_S9, DAY, H, load_channel, stats, ts  # noqa: E402
import bf_bt  # noqa: E402

strip = lambda s: re.sub(r"^(1000000|100000|10000|1000)", "", s)
G, PT, P, ch = bf_bt.load()
PO = pickle.load(open("bf_panel_old.pkl", "rb"))
chs = {}
for c, tt in ch.items():
    chs.setdefault(strip(c), []).append(tt)
chs = {k: np.unique(np.concatenate(v)) for k, v in chs.items()}
ORDER = sorted(PO)                                  # порядок символов при равенстве долей (в прошлом — порядок словаря K)


def pick_old(T, order=ORDER, age_min=None, live_only=False):
    day0 = T - H; lo = day0 - 7 * DAY
    rows = []
    for n_, s in enumerate(order):
        p = PO[s]
        j = int(np.searchsorted(p["T"], T))
        if j >= len(p["T"]) or p["T"][j] != T:
            continue
        if p["v7"][j] < 10e6:
            continue
        tt = chs.get(strip(s))
        if tt is None:
            continue
        cnt = int(np.searchsorted(tt, day0, "left") - np.searchsorted(tt, lo, "left"))
        if cnt <= 0:
            continue
        f8 = p["f8"][j]
        if np.isfinite(f8) and f8 < -0.001:
            continue
        if age_min is not None and p["age_d"][j] < age_min:
            continue
        if live_only and not p["live"][j]:
            continue
        rows.append((s, cnt, p["v7"][j], p["vol"][j], f8, p["age_d"][j], bool(p["live"][j]), n_))
    rows.sort(key=lambda x: (-x[1], x[7]))
    top = rows[:10]
    keep = sorted(top, key=lambda x: -x[3])[:5]         # при равенстве vol — порядок в топе (как rank method="first")
    return top, keep


st = aud.Store("P3")
TT = np.arange(bf_bt.T_FIRST, bf_bt.T_LAST + 1, DAY, dtype=np.int64)
selO = {int(T): pick_old(int(T)) for T in TT}
selB = pickle.load(open("bf_sel_bot.pkl", "rb"))
same_top = sum({x[0] for x in selO[T][0]} == {x[1] for x in selB[T][0]} for T in selO)
same_keep = sum({x[0] for x in selO[T][1]} == {x[1] for x in selB[T][1]} for T in selO)
print(f"дней {len(selO)}: совпал топ-10 — {same_top}, совпали 5 выбранных — {same_keep}")
young = [(T, x) for T in selO for x in selO[T][1] if x[5] < 30]
dead = [(T, x) for T in selO for x in selO[T][1] if not x[6]]
print(f"в наборах прошлого бэктеста: мест «перп моложе 30 сут» {len(young)} (из {5 * len(selO)}), мест «перп уже снят» {len(dead)}")
print("  молодые:", sorted({x[0] for _, x in young}))
print("  снятые:", [(ts(T), x[0], round(x[2] / 1e6, 1)) for T, x in dead][:20])
pickle.dump(selO, open("bf_sel_old.pkl", "wb"))
