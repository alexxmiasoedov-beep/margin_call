"""События разлока CoinMarketCap — своя реализация правила 🔓 по ВЫВОДЫ s28 и правилу бота:
- монеты списка token-unlock/listing, чей тикер (с приставками 1000…) есть среди перпов;
- события монеты по времени; события в пределах 2 сут от первого в группе — один разлок (срок T — первое событие);
- доля = объём группы / монеты в обращении CMC × 100 (дневная запись CMC, закрытая не позже T − 6 ч; запись дня d
  считается известной с 00:00 d+1); нет записи — доля общего предложения (сумма percentage);
- cliff — в группе есть получатель с vestingType == "cliff";
- цена CMC той же записи — для сверки с перпом (0,8–1,25).
Выход out/cmc_events.pkl (все группы с долей ≥ 1% за 2022-12…2026-11)."""
import bisect
import datetime
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, "/home/user/mc_audit/r_unlock")
import cmc_fetch  # noqa: E402

D = "/home/user/mc_audit/r_unlock"
DAY, H = 86400, 3600


def ts(s):
    return datetime.datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()


def hist(cid):
    p = f"{D}/cache/cmc_hist/{cid}.json"
    if not os.path.exists(p):
        return None
    rows = json.load(open(p))
    if not rows:
        return None
    seen = {}
    for d, px, vol, mcap, circ in rows:
        t = int(datetime.datetime.fromisoformat(d + "T00:00:00+00:00").timestamp()) + DAY     # закрытие дня d
        seen[t] = (px, circ, vol)
    tt = sorted(seen)
    return tt, [seen[t][0] for t in tt], [seen[t][1] for t in tt], [seen[t][2] for t in tt]


def build(stale_d=None):
    L = {int(r["cryptoId"]): r for r in cmc_fetch.listing()}
    rows, dups = [], 0
    for cid, sym, fut in cmc_fetch.tokens():
        p = f"{D}/cache/cmc_ev/{cid}.json"
        if not os.path.exists(p):
            continue
        seen, ev = set(), []
        for e in json.load(open(p))["ev"]:
            k = (e["time"], e["amount"], json.dumps(e.get("allocations"), sort_keys=True))
            if k in seen:
                dups += 1; continue
            seen.add(k); ev.append(e)
        ev.sort(key=lambda e: e["time"])
        h = hist(cid)
        first = ts(ev[0]["time"]) if ev else None
        grp = []
        for e in ev:
            t = ts(e["time"])
            al = e.get("allocations") or []
            if grp and t - grp[-1]["t"] <= 2 * DAY:
                g = grp[-1]
                g["amount"] += e["amount"]; g["pct_total"] += e["percentage"] or 0; g["alloc"] += al; g["n"] += 1
                g["t_last"] = t; g["max_amt"] = max(g["max_amt"], e["amount"])
            else:
                grp.append(dict(t=t, amount=e["amount"], pct_total=e["percentage"] or 0, alloc=list(al), n=1, t_last=t,
                                max_amt=e["amount"]))
        for g in grp:
            circ = px = np.nan; age = np.nan
            if h is not None:
                i = bisect.bisect_left(h[0], g["t"] - 6 * H) - 1          # запись с закрытием < T − 6 ч
                if i >= 0:
                    circ, px, age = h[2][i], h[1][i], (g["t"] - h[0][i]) / DAY
                    circ = np.nan if circ is None else circ; px = np.nan if px is None else px
            pc = g["amount"] / circ * 100 if circ == circ and circ > 0 else np.nan
            size = pc if pc == pc else g["pct_total"]
            if not size >= 1:
                continue
            vt = {a.get("vestingType") for a in g["alloc"]}
            cl_amt = sum(a.get("amount") or 0 for a in g["alloc"] if a.get("vestingType") == "cliff")
            rows.append(dict(cid=cid, sym=sym, s=fut, t=g["t"], amount=g["amount"], pct_total=g["pct_total"], pct_circ=pc, size=size,
                             cliff="cliff" in vt, cliff_amt=cl_amt, vt="|".join(sorted(str(x) for x in vt)), n_ev=g["n"],
                             px=px, circ=circ, circ_age=age, first=first, self_rep=L[cid].get("selfReported"),
                             names="; ".join(sorted({str(a.get("allocationName")) for a in g["alloc"]}))[:150]))
    E = pd.DataFrame(rows).sort_values("t").reset_index(drop=True)
    E.to_pickle(f"{D}/out/cmc_events.pkl")
    print("групп ≥ 1%:", len(E), "монет:", E.cid.nunique(), "повторов событий выброшено:", dups)
    return E


if __name__ == "__main__":
    E = build()
    a, b = 1727740800, 1792368000
    W = E[(E.t >= a) & (E.t <= b)]
    print("10.2024–18.10.2026: групп ≥ 1%:", len(W), "с долей в обращении:", int(W.pct_circ.notna().sum()))
    R = W[(W.cliff & (W["size"] >= 5)) | (W["size"] >= 25)]
    print("по правилу (cliff ≥ 5% или ≥ 25%):", len(R), "монет", R.cid.nunique(), "перпов", R.s.nunique())
