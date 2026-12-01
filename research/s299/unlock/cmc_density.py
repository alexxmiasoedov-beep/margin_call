"""CMC: плотность событий по правилу 🔓 (cliff ≥ 5% или любой ≥ 25%; группы в пределах 2 сут) до и после момента загрузки.
Прошлое — type=past (доля к обращению по дневной истории CMC за день до разлока), будущее — type=upcoming (доля к нынешнему
обращению из списка, как у бота). Если бы прошлые события дописывались задним числом, после «сейчас» их было бы заметно меньше."""
import datetime
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, "/home/user/mc_audit/r_unlock")
import cmc_fetch  # noqa: E402

D = "/home/user/mc_audit/r_unlock"
DAY = 86400
ts = lambda s: datetime.datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()
L = {int(r["cryptoId"]): r for r in cmc_fetch.listing()}
P3 = set(os.path.basename(f)[:-8] for f in __import__("glob").glob("/home/user/mc_data/audit/k15_p3/*USDT.npz"))
E = pd.read_pickle(f"{D}/out/cmc_events.pkl")
NOW = None
rows = []
for cid, sym, fut in cmc_fetch.tokens():
    p = f"{D}/cache/cmc_up/{cid}.json"
    if not os.path.exists(p):
        continue
    j = json.load(open(p)); NOW = NOW or j["fetched"]
    ev = sorted(j["ev"], key=lambda e: e["time"])
    circ = float(L[cid].get("circulatingSupply") or 0)
    grp = []
    for e in ev:
        t = ts(e["time"]); al = e.get("allocations") or []
        if grp and t - grp[-1]["t"] <= 2 * DAY:
            g = grp[-1]; g["amount"] += e["amount"]; g["pct"] += e["percentage"] or 0; g["cliff"] |= any(a.get("vestingType") == "cliff" for a in al)
        else:
            grp.append(dict(t=t, amount=e["amount"], pct=e["percentage"] or 0, cliff=any(a.get("vestingType") == "cliff" for a in al)))
    for g in grp:
        size = g["amount"] / circ * 100 if circ > 0 else g["pct"]
        rows.append(dict(cid=cid, s=fut, t=g["t"], size=size, cliff=g["cliff"], src="upcoming"))
U = pd.DataFrame(rows)
P = E[["cid", "s", "t", "size", "cliff"]].assign(src="past")
A = pd.concat([P, U], ignore_index=True)
A = A[A.s.isin(P3)]
A["rule"] = (A.cliff & (A["size"] >= 5)) | (A["size"] >= 25)
A["ge5"] = A["size"] >= 5
A["rel"] = (A.t - NOW) / DAY
print("момент загрузки upcoming:", datetime.datetime.fromtimestamp(NOW, datetime.timezone.utc))
print("окно 10 сут | по правилу | все ≥ 5% | cliff ≥ 1%")
for lo in range(-120, 40, 10):
    x = A[(A.rel >= lo) & (A.rel < lo + 10)]
    print(f"  [{lo:+4d},{lo + 10:+4d})  {int(x.rule.sum()):3d}   {int(x.ge5.sum()):3d}   {int((x.cliff & (x['size'] >= 1)).sum()):3d}   источник: {x.src.value_counts().to_dict()}")
past = A[(A.rel >= -360) & (A.rel < 0)]
fut = A[(A.rel >= 0) & (A.rel < 40)]
print(f"за 360 сут до загрузки: по правилу {past.rule.sum() / 36:.1f} на 10 сут, ≥ 5% — {past.ge5.sum() / 36:.1f}; "
      f"за 40 сут после: по правилу {fut.rule.sum() / 4:.1f} на 10 сут, ≥ 5% — {fut.ge5.sum() / 4:.1f}")
A.to_pickle(f"{D}/out/cmc_density.pkl")
