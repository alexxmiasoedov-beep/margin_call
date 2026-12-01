"""Аудит 🛒: на таблице пампов независимого бэктеста вызывающего (audit/sp_trades_P3.pkl, только чтение) — набор сделок
«как в бэктесте s49» (48 ч между ЛЮБЫМИ пампами монеты, потом порог доли спота) против «как в боте» (порог доли, кулдаун 48 ч
только между входами 🛒)."""
import sys
import numpy as np, pandas as pd
R = pd.read_pickle(sys.argv[1]).sort_values("T").reset_index(drop=True)
H = 3600
print("пампов:", len(R), "| со спотом:", int(R.share.notna().sum()), "| колонки:", list(R.columns)[:14])
# как в s49/spot_test.py
keepB, last = [], {}
for r in R.itertuples():
    if r.T - last.get(r.s, -10 ** 18) < 48 * H or r.J != r.J:
        keepB.append(False); continue
    keepB.append(True); last[r.s] = r.T
R["dedup"] = keepB
B = set(R.index[R.dedup & (R.share >= 0.26)])
# как в боте
keepC, last = [], {}
for r in R.itertuples():
    ok = r.share == r.share and r.share >= 0.26 and r.J == r.J and r.T - last.get(r.s, -10 ** 18) >= 48 * H
    keepC.append(ok)
    if ok:
        last[r.s] = r.T
C = set(R.index[np.array(keepC)])
f = lambda ix: (len(ix), f"{R.loc[sorted(ix)].J.mean():+.2%}" if ix else "—")
print("пампов, выброшенных правилом 48 ч до порога доли:", int((~R.dedup & R.J.notna()).sum()), f"({(~R.dedup & R.J.notna()).mean():.1%})")
print("как в бэктесте (B):", f(B), "| как в боте (C):", f(C), "| общие:", f(B & C), "| только бэктест:", f(B - C), "| только бот:", f(C - B))
for nm in ("J", "A8"):
    if nm in R:
        g = lambda ix: f"{R.loc[sorted(ix)][nm].mean():+.2%} (n {len(ix)})"
        print(f"  {nm}: общие {g(B & C)}; только бэктест {g(B - C)}; только бот {g(C - B)}")
mo = 24.5
print(f"в месяц: бэктест {len(B) / mo:.1f}, бот {len(C) / mo:.1f}, только бот {len(C - B) / mo:.1f}")
