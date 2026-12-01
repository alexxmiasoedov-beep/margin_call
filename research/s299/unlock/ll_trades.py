"""Сделки 🔑 (U2) и 🔑⁺ (U6) по своим событиям (ll_events) и своему сопоставлению (ll_pmap, сверка по цене) на движке aud.
Шорт: вход в закрытии 15-мин свечи у момента T − 7 сут, срок 768 свечей (8 сут, до T + 1 сут), стоп +50%, без тейка.
Перп торгуется ≥ 1 сут до входа. Варианты: entry floor (как старый бэктест: последняя закрытая свеча) / ceil (первая
после срока); dedup old (от прошлого входа по монете ≥ 7 сут) / bot (ещё и прошлая сделка закрыта).
Выход out/ll_trades_<entry>_<dedup>.pkl."""
import pickle
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, "/home/user/mc_audit")
import aud  # noqa: E402

D = "/home/user/mc_audit/r_unlock"
DAY, BAR = 86400, 900
P3_START = 1727740800                    # 01.10.2024
STORES = {}


def store(per):
    if per not in STORES:
        STORES[per] = aud.Store(per)
    return STORES[per]


def load_map():
    """slug → {хранилище: [(перп, множитель, сверен по цене, тикер совпал)]}"""
    PM = pickle.load(open(f"{D}/out/ll_pmap.pkl", "rb"))
    M = pd.read_pickle(f"{D}/out/ll_map.pkl").set_index("slug")
    out = {}
    for slug in M.index:
        d = {"P1": [], "P3": []}
        if slug in PM:                                       # есть цены DefiLlama — берём только сверенные по цене
            for h in PM[slug]:
                if h["good"]:
                    d[h["per"]].append((h["perp"], h["mult"], True, h["tick"]))
        else:                                                # цен нет — тикер без сверки
            for per, col in (("P1", "fut1"), ("P3", "fut3")):
                if isinstance(M.at[slug, col], str):
                    d[per].append((M.at[slug, col], np.nan, False, True))
        for per in d:
            d[per].sort(key=lambda x: (not x[3], x[0]))      # сначала совпавшие по тикеру
        if d["P1"] or d["P3"]:
            out[slug] = d
    return out


def run(entry="floor", dedup="old", who_list=("ins", "all")):
    E = pd.read_pickle(f"{D}/out/ll_events.pkl")
    MAP = load_map()
    E = E[E.slug.isin(MAP)].sort_values("T")
    rows = []
    # задания: (хранилище, перп) → список событий
    jobs = {}
    for r in E.itertuples():
        te = r.T - 7 * DAY
        ta = te // BAR * BAR if entry == "floor" else -(-te // BAR) * BAR
        per = "P3" if ta >= P3_START + DAY else "P1"
        for perp, mult, good, tick in MAP[r.slug][per]:
            jobs.setdefault((per, perp), []).append((r, ta, mult, good, tick))
    last, open_until, taken = {}, {}, set()
    for (per, perp), evs in sorted(jobs.items()):
        st = store(per)
        k = st.k(perp)
        if k is None:
            continue
        lo = int(k["t"][0])
        for r, ta, mult, good, tick in sorted(evs, key=lambda x: x[0].T):
            key = (r.who, r.slug, r.day)
            if key in taken:                                 # событие уже отработано другим перпом проекта
                continue
            if lo + DAY > ta:
                continue
            ck = (r.who, perp)
            if ta < last.get(ck, -1):
                continue
            if dedup == "bot" and ta < open_until.get(ck, -1):
                continue
            i = aud.idx_close_at(k, ta)
            x = aud.trade(st, perp, i, side=-1, tp=None, sl=0.5, bars=768) if i >= 0 else None
            if not x:
                continue
            taken.add(key)
            last[ck] = ta + 7 * DAY
            open_until[ck] = x["t1"]
            ft, _ = st.fund(perp)
            rows.append(dict(who=r.who, slug=r.slug, perp=perp, store=per, T=r.T, te=ta, share=r.share, ins_share=r.ins_share,
                             big_cat=r.big_cat, big_kind=r.big_kind, kinds=r.kinds, cats=r.cats, good=good, tick=tick,
                             net=x["net"], price=x["price"], fund=x["fund"], why=x["why"], t0=x["t0"], t1=x["t1"], p0=x["p0"],
                             mult=mult, fund_ok=bool(len(ft) and ft[-1] >= x["t1"] - 8 * 3600)))
        st.drop(perp)
    X = pd.DataFrame(rows).sort_values(["who", "T"]).reset_index(drop=True)
    X.to_pickle(f"{D}/out/ll_trades_{entry}_{dedup}.pkl")
    return X


PER = {"P1 2020–2022": ("2020-10-01", "2022-10-01", "2021-10-01"), "P2 2022–2024": ("2022-10-01", "2024-10-01", "2023-10-01"),
       "P3 2024–2026": ("2024-10-01", "2026-10-19", "2025-12-01")}


def ts(d):
    return int(pd.Timestamp(d, tz="UTC").timestamp())


def line(x, months, cut, lab):
    if len(x) < 5:
        return f"  {lab:34s} n={len(x)}"
    s = aud.tstat(x.net.values, x.t0.values)
    h1, h2 = x[x.te < cut].net.mean(), x[x.te >= cut].net.mean()
    return (f"  {lab:34s} n={s['n']:4d} ({s['n'] / months:5.1f}/мес) {s['m'] * 100:+6.2f}% (t нед {s['t']:+.1f}, iid {s['t_iid']:+.1f}) "
            f"половины {h1 * 100:+.2f} / {h2 * 100:+.2f}% | медиана {x.net.median() * 100:+.1f}% в плюсе {(x.net > 0).mean():.0%} "
            f"стопов {(x.why == 'стоп').mean():.0%} фандинг {x.fund.mean() * 100:+.2f}%")


def report(X, title):
    print(f"\n=== {title}")
    for who, lab in (("ins", "🔑 U2 инсайдерам ≥ 1%"), ("all", "🔑⁺ U6 всем ≥ 1%")):
        A = X[X.who == who]
        for per, (a, b, c) in PER.items():
            x = A[(A["T"] >= ts(a)) & (A["T"] < ts(b))]
            months = (ts(b) - ts(a)) / (30.4 * DAY)
            print(line(x, months, ts(c), f"{lab} {per}"))
        x = A[(A["T"] >= ts("2020-10-01")) & (A["T"] < ts("2026-10-19"))]
        s = aud.tstat(x.net.values, x.t0.values)
        print(f"  {lab} шесть лет: n={s['n']} {s['m'] * 100:+.2f}% (t нед {s['t']:+.1f})")


if __name__ == "__main__":
    for entry, dedup in (("floor", "old"), ("ceil", "old"), ("ceil", "bot")):
        X = run(entry, dedup)
        report(X, f"вход {entry}, повтор {dedup}")
