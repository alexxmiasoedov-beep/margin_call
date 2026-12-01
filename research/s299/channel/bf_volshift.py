"""🏦: чувствительность выбора 5 из 10 к сдвигу окна волатильности на одну свечу (попытка объяснить остаток 888 против 884)."""
import pickle, sys, numpy as np, pandas as pd
sys.path.insert(0, "/home/user/mc_audit"); sys.path.insert(0, "/home/user/mc_audit/r_channel")
import aud
from ch import BAR, DAY, H, ts, CUT_S9
import bf_bt
st = aud.Store("P3")
sel = pickle.load(open("bf_sel_bot.pkl", "rb"))
need = sorted({x[1] for v in sel.values() for x in v[0]})
VOL = {}
for s in need:
    k = st.k(s); lc = np.log(k["c"]); t = k["t"]
    for T, v in sel.items():
        if any(x[1] == s for x in v[0]):
            i = aud.idx_close_at(k, T)
            VOL[(s, T, -1)] = np.diff(lc[i - 673:i]).std()
            VOL[(s, T, +1)] = np.diff(lc[i - 671:i + 2]).std() if i + 1 < len(lc) else np.nan
            VOL[(s, T, 671)] = np.diff(lc[i - 671:i + 1]).std()
    st.drop(s)
for sh, nm in ((-1, "окно на свечу раньше"), (+1, "окно на свечу позже (заглядывание 15 мин)"), (671, "671 доходность вместо 672")):
    days = {T: [x[1] for x in sorted(v[0], key=lambda x: -VOL[(x[1], T, sh)])[:5]] for T, v in sel.items()}
    nd = sum(set(days[T]) != {x[1] for x in sel[T][1]} for T in sel)
    R = bf_bt.journal(days, st, sl=None)
    print(f"{nm}: дней с другим набором {nd}; сделок {len(R)}, шорт {R.net.mean() * 100:+.2f}% (сумма {R.net.sum():+.1f}), с хеджем {R.h.mean() * 100:+.2f}% (сумма {R.h.sum():+.1f}; половины {R.h[R['T'] < CUT_S9].sum():+.1f}/{R.h[R['T'] >= CUT_S9].sum():+.1f})")
