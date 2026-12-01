"""Сверка двух источников расписаний на одних монетах (10.2024–10.2026).
(а) Каждое событие-сутки DefiLlama из сделок 🔑⁺: сколько токенов разблокирует CMC у той же монеты в окне ±1,5 / ±3,5 / ±7,5 сут
    (все события CMC, включая линейные). «Совпало» — объём CMC в окне ≥ 50% объёма DefiLlama.
(б) Каждое событие 🔓 (CMC, по правилу): сколько токенов по DefiLlama (все события metadata.events типа cliff, кроме
    noncirculating/burned) в таких же окнах.
Монеты связываются через общий перп; монета CMC — та, чья нынешняя цена в 0,8–1,25 от нынешней цены DefiLlama."""
import bisect
import datetime
import glob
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
M = pd.read_pickle(f"{D}/out/ll_map.pkl").set_index("slug")
L = {int(r["cryptoId"]): r for r in cmc_fetch.listing()}
by_fut = {}
for cid, sym, fut in cmc_fetch.tokens():
    by_fut.setdefault(fut, []).append(cid)


def cmc_series(cid):
    ev = json.load(open(f"{D}/cache/cmc_ev/{cid}.json"))["ev"]
    x = sorted((ts(e["time"]), float(e["amount"] or 0)) for e in ev)
    return [a for a, _ in x], np.cumsum([0.0] + [b for _, b in x])


def ll_series(slug):
    E = json.load(open(f"{D}/cache/ll/{slug}.json"))
    x = []
    for ev in (E.get("metadata") or {}).get("events") or []:
        if ev.get("unlockType") != "cliff" or ev.get("category") in ("noncirculating", "burned"):
            continue
        n = sum(float(v) for v in (ev.get("noOfTokens") or [0]))
        if n > 0:
            x.append((float(ev["timestamp"]), n))
    x.sort()
    return [a for a, _ in x], np.cumsum([0.0] + [b for _, b in x])


def win(ser, t, w):
    tt, cs = ser
    return cs[bisect.bisect_right(tt, t + w * DAY)] - cs[bisect.bisect_left(tt, t - w * DAY)]


def cid_for(slug, perp):
    px = M.at[slug, "px_now"]
    out = []
    for cid in by_fut.get(perp, []):
        q = ((L[cid].get("quotes") or [{}])[0] or {}).get("price") or 0
        m = 1.0
        if px and q and 0.8 <= q / px <= 1.25:
            out.append(cid)
    return out[0] if len(out) == 1 else None


X = pd.read_pickle(f"{D}/out/ll_trades_diag2.pkl")
X = X[(X.per == "P3") & X.tick]
rows = []
cache = {}
for who in ("ins", "all"):
    for r in X[X.who == who].itertuples():
        cid = cid_for(r.slug, r.perp)
        if cid is None:
            rows.append(dict(who=who, slug=r.slug, T=r.T, tracked=False)); continue
        if cid not in cache:
            cache[cid] = cmc_series(cid)
        n = r.n_all
        rows.append(dict(who=who, slug=r.slug, perp=r.perp, T=r.T, tracked=True, n=n, share=r.share, net=r.net,
                         **{f"w{w}": win(cache[cid], r.T, w) / n for w in (1.5, 3.5, 7.5, 15.5)}))
A = pd.DataFrame(rows)
A.to_pickle(f"{D}/out/cross_ll.pkl")
for who, lab in (("ins", "🔑"), ("all", "🔑⁺")):
    a = A[A.who == who]; t = a[a.tracked]
    print(f"{lab}: сделок P3 {len(a)}, у монет с расписанием CMC {len(t)} ({t.slug.nunique()} проектов)")
    c1 = t["w1.5"] >= 0.5; c3 = t["w3.5"] >= 0.5; c7 = t["w7.5"] >= 0.5; c15 = t["w15.5"] >= 0.5
    print(f"   CMC даёт ≥ 50% того же объёма в ±1,5 сут: {c1.mean():.0%}; только в ±3,5 сут: {(c3 & ~c1).mean():.0%}; только в ±7,5: "
          f"{(c7 & ~c3).mean():.0%}; только в ±15,5: {(c15 & ~c7).mean():.0%}; нет и в ±15,5 сут: {(~c15).mean():.0%}")
    for lab2, m in (("совпало ±1,5 сут", c1), ("сдвиг 2–15 сут", c15 & ~c1), ("нет в CMC в ±15,5 сут", ~c15)):
        x = t[m]
        print(f"   {lab2}: n={len(x)}, доход {x.net.mean() * 100:+.2f}%")
    bad = t[~c15].groupby("slug").size().sort_values(ascending=False)
    print("   проекты без совпадения:", bad.head(15).to_dict())

# (б) события 🔓 против DefiLlama
C = pd.read_pickle(f"{D}/out/cmc_trades_P3.pkl")
C = C[(C.cliff & (C["size"] >= 5)) | (C["size"] >= 25)]
E = pd.read_pickle(f"{D}/out/cmc_events.pkl").set_index(["cid", "t"])
slug_of = {}
for slug in M.index:
    for col in ("fut3",):
        if isinstance(M.at[slug, col], str):
            slug_of.setdefault(M.at[slug, col], []).append(slug)
rows, lc = [], {}
for r in C.itertuples():
    sl = [s for s in slug_of.get(r.s, []) if cid_for(s, r.s) == r.cid]
    if not sl:
        rows.append(dict(s=r.s, t=r.t, tracked=False, net=r.net)); continue
    slug = sl[0]
    if slug not in lc:
        lc[slug] = ll_series(slug)
    amt = E.at[(r.cid, r.t), "amount"]
    rows.append(dict(s=r.s, t=r.t, tracked=True, slug=slug, net=r.net, size=r.size,
                     **{f"w{w}": win(lc[slug], r.t, w) / amt for w in (1.5, 3.5, 7.5, 15.5)}))
B = pd.DataFrame(rows)
B.to_pickle(f"{D}/out/cross_cmc.pkl")
t = B[B.tracked]
print(f"\n🔓: сделок P3 по правилу {len(B)}, у монет с расписанием DefiLlama {len(t)} ({t.s.nunique()} монет)")
c1 = t["w1.5"] >= 0.5; c7 = t["w7.5"] >= 0.5; c15 = t["w15.5"] >= 0.5
print(f"   DefiLlama даёт ≥ 50% того же объёма разовыми разлоками в ±1,5 сут: {c1.mean():.0%}; только в ±7,5: {(c7 & ~c1).mean():.0%}; "
      f"только в ±15,5: {(c15 & ~c7).mean():.0%}; нет: {(~c15).mean():.0%}")
for lab2, m in (("совпало ±1,5 сут", c1), ("сдвиг 2–15 сут", c15 & ~c1), ("нет в DefiLlama", ~c15)):
    x = t[m]
    print(f"   {lab2}: n={len(x)}, доход {x.net.mean() * 100:+.2f}%")
print("   вне DefiLlama (монеты без расписания там): n=%d, доход %+.2f%%" % (len(B[~B.tracked]), B[~B.tracked].net.mean() * 100))
