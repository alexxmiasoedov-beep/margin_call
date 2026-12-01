"""Итоговые числа 🔑 (U2) и 🔑⁺ (U6): своя выборка событий (ll_events.py, ll_vis.py), своё сопоставление (ll_map.py, ll_verify.py),
движок aud. Варианты:
  A — как старый бэктест: все перпы, подтверждённые по цене (тикер или переименование; без токенизированных акций),
      вход в закрытии последней свечи, закрытой к T − 7 сут, повтор по монете — не раньше 7 сут от прошлого входа;
  B — как видел бы бот: только нынешний тикер DefiLlama, без разделов «по факту» (share_vis ≥ 1%), вход в закрытии первой
      свечи после T − 7 сут, без входа при открытой сделке;
  C — B без разлоков в первые 90 сут расписания проекта.
Печатает таблицы; сделки — out/final_ll_<вариант>.pkl."""
import pickle
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, "/home/user/mc_audit")
import aud  # noqa: E402

D = "/home/user/mc_audit/r_unlock"
DAY, BAR = 86400, 900
P3_START = 1727740800
ts = lambda d: int(pd.Timestamp(d, tz="UTC").timestamp())
PER = {"P1": ("2020-10-01", "2022-10-01", "2021-10-01"), "P2": ("2022-10-01", "2024-10-01", "2023-10-01"),
       "P3": ("2024-10-01", "2026-10-19", "2025-12-01")}
STOCK = {"cbrs", "spcx"}                                     # токенизированные акции: перп — на саму акцию, не на токен
ST = {}


def store(p):
    if p not in ST:
        ST[p] = aud.Store(p)
    return ST[p]


def maps():
    PM = pickle.load(open(f"{D}/out/ll_pmap.pkl", "rb"))
    M = pd.read_pickle(f"{D}/out/ll_map.pkl").set_index("slug")
    ver, cur = {}, {}
    for slug, hits in PM.items():
        if slug in STOCK:
            continue
        good_any = any(h["good"] for h in hits)
        d = {"P1": [], "P3": []}
        for h in hits:
            # тикер совпал и не опровергнут ценой (в другом хранилище подтверждён либо точек мало) — берём; только по цене — берём
            if h["good"] or (h["tick"] and good_any and (h["few"] or h["n_ok"] >= 0.5 * h["n"])):
                d[h["per"]].append((h["perp"], h["tick"]))
        for p in d:
            d[p].sort(key=lambda x: (not x[1], x[0]))
        if d["P1"] or d["P3"]:
            ver[slug] = d
    for slug in M.index:
        if isinstance(M.at[slug, "fut3"], str) and slug not in STOCK:
            cur[slug] = {"P1": [(M.at[slug, "fut3"], True)], "P3": [(M.at[slug, "fut3"], True)]}
    return ver, cur


def events():
    E = pd.read_pickle(f"{D}/out/ll_events.pkl")
    V = pd.read_pickle(f"{D}/out/ll_vis.pkl")
    E = E.merge(V, on=["slug", "who", "day"], how="left")
    E["share_vis"] = E.share * E.n_vis / E.n_all
    return E.sort_values("T").reset_index(drop=True)


def run(E, MAP, entry, dedup):
    jobs = {}
    for r in E.itertuples():
        if r.slug not in MAP:
            continue
        te = r.T - 7 * DAY
        ta = te // BAR * BAR if entry == "floor" else -(-te // BAR) * BAR
        per = "P3" if ta >= P3_START + DAY else "P1"
        for perp, tick in MAP[r.slug][per]:
            jobs.setdefault((per, perp), []).append((r, ta, tick))
    rows, last, open_until, taken = [], {}, {}, set()
    for (per, perp), evs in sorted(jobs.items()):
        st = store(per); k = st.k(perp)
        if k is None:
            continue
        lo = int(k["t"][0])
        for r, ta, tick in sorted(evs, key=lambda x: x[0].T):
            key = (r.who, r.slug, r.day); ck = (r.who, perp)
            if key in taken or lo + DAY > ta or ta < last.get(ck, -1):
                continue
            if dedup == "bot" and ta < open_until.get(ck, -1):
                continue
            i = aud.idx_close_at(k, int(ta))
            x = aud.trade(st, perp, i, side=-1, tp=None, sl=0.5, bars=768) if i >= 0 else None
            if not x:
                continue
            taken.add(key); last[ck] = ta + 7 * DAY; open_until[ck] = x["t1"]
            ft, _ = st.fund(perp)
            rows.append(dict(who=r.who, slug=r.slug, perp=perp, store=per, T=r.T, te=ta, share=r.share, ins_share=r.ins_share,
                             share_vis=r.share_vis, tick=tick, net=x["net"], price=x["price"], fund=x["fund"], why=x["why"],
                             t0=x["t0"], t1=x["t1"], fund_ok=bool(len(ft) and ft[-1] >= x["t1"] - 8 * 3600)))
        st.drop(perp)
    X = pd.DataFrame(rows)
    X["per"] = np.where(X["T"] < ts("2022-10-01"), "P1", np.where(X["T"] < ts("2024-10-01"), "P2", "P3"))
    return X[(X["T"] >= ts("2020-10-01")) & (X["T"] < ts("2026-10-19"))].sort_values(["who", "T"]).reset_index(drop=True)


I15 = {}
for _p in ("P1", "P3"):
    _z = np.load(f"{D}/out/altidx15_{_p}_all.npz"); I15[_p] = (_z["t"], _z["lvl"])


def mv15(st_, a, b):
    T, I = I15[st_]
    i = int(np.searchsorted(T, a - 900, "right")) - 1; j = int(np.searchsorted(T, b - 900, "right")) - 1
    return I[j] / I[i] - 1 if 0 <= i <= j < len(I) else np.nan


def ct_day(x, T):
    y = np.asarray(x, float); g = (np.asarray(T, float) // DAY).astype(np.int64)
    u = pd.Series(y - y.mean()).groupby(g).sum().values; G = len(u)
    return y.mean() / (np.sqrt((u ** 2).sum() * G / (G - 1)) / len(y))


def table(X, title):
    print(f"\n### {title}")
    X = X.copy(); X["hed"] = [r.net + mv15(r.store, r.t0, r.t1) for r in X.itertuples()]
    for who, lab in (("ins", "🔑 U2"), ("all", "🔑⁺ U6")):
        A = X[X.who == who]
        for per, (a, b, c) in PER.items():
            x = A[A.per == per]
            if len(x) < 5:
                print(f"  {lab} {per}: n={len(x)}"); continue
            months = (ts(b) - ts(a)) / (30.4 * DAY)
            s = aud.tstat(x.net.values, x.t0.values); h = aud.tstat(x.hed.values, x.t0.values)
            h1, h2 = x[x.te < ts(c)].net.mean(), x[x.te >= ts(c)].net.mean()
            print(f"  {lab} {per}: n={s['n']:4d} ({s['n'] / months:4.1f}/мес) {s['m'] * 100:+.2f}% | t нед {s['t']:+.1f} (по суткам {ct_day(x.net, x.te):+.1f}) | "
                  f"половины {h1 * 100:+.2f} / {h2 * 100:+.2f}% | хедж индексом {h['m'] * 100:+.2f}% (t нед {h['t']:+.1f}) | стопов {(x.why == 'стоп').mean():.0%} | "
                  f"фандинг {x.fund.mean() * 100:+.2f}%")
        s = aud.tstat(A.net.values, A.t0.values); h = aud.tstat(A.hed.values, A.t0.values)
        print(f"  {lab} шесть лет: n={s['n']} {s['m'] * 100:+.2f}% (t нед {s['t']:+.1f}); хедж индексом {h['m'] * 100:+.2f}% (t нед {h['t']:+.1f})")
    return X


if __name__ == "__main__":
    ver, cur = maps()
    E = events()
    print("проектов с подтверждённым перпом:", len(ver), "| с перпом по нынешнему тикеру:", len(cur))
    A = table(run(E, ver, "floor", "old"), "A — как старый бэктест (сверенное сопоставление, вход floor)")
    A.to_pickle(f"{D}/out/final_ll_A.pkl")
    # осуществимость в старых архивах периодов
    for who in ("ins", "all"):
        x = A[(A.who == who)]
        ok = [(r.te >= ts(PER[r.per][0]) + DAY + 900) and (r.te + 8 * DAY <= ts(PER[r.per][1])) for r in x.itertuples()]
        y = x[ok]
        print(f"   {who}: только осуществимые в архивах периодов старого бэктеста: "
              + "; ".join(f"{p} n={len(y[y.per == p])} {y[y.per == p].net.mean() * 100:+.2f}%" for p in PER))
    A2 = table(run(E, ver, "ceil", "old"), "A′ — то же, вход в закрытии первой свечи после T − 7 сут")
    Eb = E[E.share_vis >= 1.0]
    B = table(run(Eb, cur, "ceil", "bot"), "B — как видел бы бот (нынешний тикер, без разделов «по факту», без входа при открытой сделке)")
    B.to_pickle(f"{D}/out/final_ll_B.pkl")
    import glob, json, os
    first = {}
    for f in glob.glob(f"{D}/cache/ll/*.json"):
        J = json.load(open(f)); tt = [float(e["timestamp"]) for e in (J.get("metadata") or {}).get("events") or [] if "timestamp" in e]
        if tt:
            first[os.path.basename(f)[:-5]] = min(tt)
    Ec = Eb[(Eb["T"] - Eb.slug.map(first)) >= 90 * DAY]
    C = table(run(Ec, cur, "ceil", "bot"), "C — B без разлоков в первые 90 сут расписания проекта")
    C.to_pickle(f"{D}/out/final_ll_C.pkl")
