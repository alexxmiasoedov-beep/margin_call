import pickle, re, sys, numpy as np, pandas as pd
sys.path.insert(0, "/home/user/mc_audit"); sys.path.insert(0, "/home/user/mc_audit/r_channel")
from ch import ts, DAY
A = pickle.load(open("/home/user/mc_data/s10/ann.pkl", "rb"))
old = {}
for a in A.values():                      # как s12/common.py: только первая монета заголовка, setdefault в порядке словаря
    if not a["ts"]: continue
    m = re.search(r"Binance Will List (.+?)\s*\(([A-Z0-9]+)\)", a["title"]) or re.search(r"Introducing .*?\(([A-Z0-9]+)\) on Binance (?:HODLer|Launchpool|Megadrop)", a["title"])
    if m: old.setdefault(m.group(m.lastindex), a["ts"] // 1000)
R = pd.read_pickle("nt_trades.pkl")
for r in R.itertuples():
    sa = old.get(r.c)
    ok = sa is not None and abs(sa - r.post) <= 10 * DAY
    if not ok:
        tl = [a["title"] for a in A.values() if f"({r.c})" in a["title"] and abs(a["ts"] / 1000 - r.post) <= 10 * DAY]
        print(r.c, ts(r.T), f"{r.net * 100:+.0f}%", "| в старом разборе:", None if sa is None else ts(sa), "| заголовки:", tl[:3])
