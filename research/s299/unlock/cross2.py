"""Уточнение сверки DefiLlama ↔ CMC (сделки 🔑⁺ 10.2024–10.2026 на монетах, у которых есть расписание и в CMC).
Для события-суток DefiLlama (объём n) в CMC ищем сутки UTC в ±15 сут с наибольшей суммой разлоков:
  «разовый в CMC» — эта сумма ≥ 50% n; сдвиг дат = разница суток;
  «в CMC размазано» — такого дня нет, но сумма CMC за ±15 сут ≥ 50% n (линейный вестинг по дням);
  «в CMC нет» — сумма за ±15 сут < 50% n."""
import datetime
import json
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, "/home/user/mc_audit/r_unlock")
import cmc_fetch  # noqa: E402

D = "/home/user/mc_audit/r_unlock"
DAY = 86400
ts = lambda s: datetime.datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()
M = pd.read_pickle(f"{D}/out/ll_map.pkl").set_index("slug")
L = {int(r["cryptoId"]): r for r in cmc_fetch.listing()}
by_fut = {}
for cid, sym, fut in cmc_fetch.tokens():
    by_fut.setdefault(fut, []).append(cid)


def cid_for(slug, perp):
    px = M.at[slug, "px_now"]; out = []
    for cid in by_fut.get(perp, []):
        q = ((L[cid].get("quotes") or [{}])[0] or {}).get("price") or 0
        if px and q and 0.8 <= q / px <= 1.25:
            out.append(cid)
    return out[0] if len(out) == 1 else None


def days(cid):
    d = {}
    for e in json.load(open(f"{D}/cache/cmc_ev/{cid}.json"))["ev"]:
        k = int(ts(e["time"]) // DAY)
        d[k] = d.get(k, 0.0) + float(e["amount"] or 0)
    return d


X = pd.read_pickle(f"{D}/out/ll_trades_diag2.pkl")
X = X[(X.per == "P3") & X.tick & (X.who == "all")]
cache, rows = {}, []
for r in X.itertuples():
    cid = cid_for(r.slug, r.perp)
    if cid is None:
        continue
    if cid not in cache:
        cache[cid] = days(cid)
    d = cache[cid]; k0 = int(r.T // DAY)
    w = {k - k0: d.get(k, 0.0) for k in range(k0 - 15, k0 + 16)}
    best = max(w, key=lambda k: (w[k], -abs(k)))
    tot = sum(w.values())
    cls = "разовый в CMC" if w[best] >= 0.5 * r.n_all else ("в CMC размазано" if tot >= 0.5 * r.n_all else "в CMC нет")
    rows.append(dict(slug=r.slug, perp=r.perp, T=r.T, cls=cls, shift=best if cls == "разовый в CMC" else np.nan, net=r.net,
                     ins=r.ins_share >= 1, ratio=w[best] / r.n_all))
A = pd.DataFrame(rows)
A.to_pickle(f"{D}/out/cross2.pkl")
for lab, a in (("🔑⁺ (все)", A), ("🔑 (инсайдерам ≥ 1%)", A[A.ins])):
    print(f"\n{lab}: событий на монетах с расписанием CMC — {len(a)}")
    for c, g in a.groupby("cls"):
        print(f"   {c:16s} {len(g):4d} ({len(g) / len(a):.0%})  доход {g.net.mean() * 100:+.2f}%")
    o = a[a.cls == "разовый в CMC"]
    s = o["shift"].abs()
    print(f"   среди разовых в CMC: тот же день {np.mean(s == 0):.0%}, ±1 сут {np.mean(s == 1):.0%}, 2–3 сут {np.mean((s >= 2) & (s <= 3)):.0%}, "
          f"4–7 сут {np.mean((s >= 4) & (s <= 7)):.0%}, 8–15 сут {np.mean(s >= 8):.0%}")
    for lab2, m in (("сдвиг ≤ 1 сут", s <= 1), ("сдвиг 2–15 сут", s >= 2)):
        print(f"      {lab2}: n={int(m.sum())}, доход {o[m].net.mean() * 100:+.2f}%")
    print("   проекты со сдвигом ≥ 2 сут:", o[s >= 2].groupby("slug").size().sort_values(ascending=False).head(12).to_dict())
