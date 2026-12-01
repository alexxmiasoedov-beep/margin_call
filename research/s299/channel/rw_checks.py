"""💸: проверки устойчивости и отброшенные сигналы."""
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, "/home/user/mc_audit"); sys.path.insert(0, "/home/user/mc_audit/r_channel")
import aud  # noqa: E402
from ch import BAR, CUT_S9, DAY, H, RW_STABLE, load_channel, perp_of, stats, ts  # noqa: E402
import rw_bt  # noqa: E402

G, PT = load_channel()
st = aud.Store("P3"); syms = set(st.syms())
R = pd.read_pickle("rw_trades.pkl")
months = (R["T"].max() - R["T"].min()) / (30.4375 * DAY)

# 1. фандинг октября 2026: у каких сделок его может не быть
late = {f[:-4] for f in os.listdir("/home/user/mc_data/audit/fund_late")}
oct_ = R[R.t1 > 1790784000]            # 01.10.2026 00:00
print(f"сделок с выходом после 01.10.2026: {len(oct_)}, из них перп без файла fund_late: {(~oct_.s.isin(late)).sum()} "
      f"({sorted(set(oct_.s[~oct_.s.isin(late)]))})")

# 2. вход на свечу позже (бот входит по марк-цене в первые 10 мин часа)
for sh in (1, 2, 4):
    X = rw_bt.run(kw_j=dict(shift=sh), G=G, st=st, syms=syms)
    print(stats(X.net, X["T"], cut=CUT_S9, label=f"вход на {sh * 15} мин позже", months=months))

# 3. стоп 25%, сроки
for nm, kw in (("стоп 25%, 168 ч", dict(sl=0.25)), ("стоп 50%, 48 ч", dict(bars=192)), ("стоп 50%, 72 ч", dict(bars=288)),
               ("стоп 50%, 120 ч", dict(bars=480)), ("стоп 50%, 240 ч", dict(bars=960)), ("без стопа, 168 ч", dict(sl=None))):
    X = rw_bt.run(kw_j=kw, G=G, st=st, syms=syms)
    print(stats(X.net, X["T"], cut=CUT_S9, label=nm, months=months))

# 4. без условия «займ не вырос», пороги
for nm, kw in (("без условия «займ не вырос»", dict(no_bor=False)), ("от 100 тыс. $", dict(rmin=100e3)), ("ход 3%", dict(mv=0.03)),
               ("ход 10%", dict(mv=0.10)), ("×2", dict(x=2.0))):
    X = rw_bt.run(kw_sig=kw, G=G, st=st, syms=syms)
    print(stats(X.net, X["T"], cut=CUT_S9, label=nm, months=months))
