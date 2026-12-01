"""Сделки 🔓 по своим событиям CMC (cmc_events) на движке aud. Правило: cliff и доля ≥ 5% или любая доля ≥ 25%;
сверка цены CMC (запись за день до разлока) с закрытием перпа в T − 1 сут: 0,8–1,25 (нет цены CMC — пропускаем сверку,
нет свечи перпа — событие отброшено, как в старом бэктесте); шорт: вход в закрытии 15-мин свечи, открывшейся не позже
T − 7 сут, срок 768 свечей (до T + 1 сут), стоп +50%, без тейка. Без запрета повторов (как старый бэктест);
вариант bot — не входить, пока прошлая сделка по монете открыта. Выход out/cmc_trades.pkl."""
import pickle
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, "/home/user/mc_audit")
import aud  # noqa: E402

D = "/home/user/mc_audit/r_unlock"
DAY, BAR = 86400, 900
P3_START, P3_END = 1727740800, 1792368000          # 01.10.2024 … 18.10.2026 (как в старом бэктесте)
ts = lambda d: int(pd.Timestamp(d, tz="UTC").timestamp())
STORES = {}


def store(per):
    if per not in STORES:
        STORES[per] = aud.Store(per)
    return STORES[per]


def mult_of(s):
    for p, m in (("1000000", 1e6), ("100000", 1e5), ("10000", 1e4), ("1000", 1e3)):
        if s.startswith(p):
            return m
    return 1.0


def run(E, per, sl=0.5, need_px=True):
    """E — события (уже отобранные по размеру); per — хранилище. Возвращает сделки и причины отказа."""
    rows, rej = [], []
    st = store(per)
    for s, G in E.groupby("s"):
        k = st.k(s)
        if k is None:
            rej += [(r.cid, s, r.t, "нет свечей перпа") for r in G.itertuples()]
            continue
        t, c = k["t"], k["c"]
        for r in G.sort_values("t").itertuples():
            # сверка цены: закрытие свечи, закрывающейся в первый 15-мин момент не раньше T − 1 сут
            j = aud.idx_close_at(k, int(-(-(r.t - DAY) // BAR) * BAR))
            ratio = c[j] / (r.px * mult_of(s)) if j >= 0 and r.px == r.px and r.px > 0 else np.nan
            if need_px:
                if r.px == r.px and r.px > 0:
                    if j < 0:
                        rej.append((r.cid, s, r.t, "нет свечи в T − 1 сут")); continue
                    if not 0.8 <= ratio <= 1.25:
                        rej.append((r.cid, s, r.t, f"цена {ratio:.3g}")); continue
            te = r.t - 7 * DAY
            i = aud.idx_close_at(k, int(te // BAR * BAR + BAR))
            x = aud.trade(st, s, i, side=-1, tp=None, sl=sl, bars=768) if i >= 0 else None
            if not x:
                rej.append((r.cid, s, r.t, "нет свечей на срок сделки")); continue
            ft, _ = st.fund(s)
            rows.append(dict(cid=r.cid, sym=r.sym, s=s, t=r.t, size=r.size, cliff=r.cliff, pct_circ=r.pct_circ, n_ev=r.n_ev,
                             vt=r.vt, names=r.names, first=r.first, ratio=ratio, self_rep=r.self_rep, circ_age=r.circ_age,
                             net=x["net"], price=x["price"], fund=x["fund"], why=x["why"], t0=x["t0"], t1=x["t1"],
                             fund_ok=bool(len(ft) and ft[-1] >= x["t1"] - 8 * 3600)))
        st.drop(s)
    return pd.DataFrame(rows), pd.DataFrame(rej, columns=["cid", "s", "t", "why"])


def ct_day(x, T):
    """Как s22/common22.ct старого бэктеста: среднее по суткам события, t по суткам."""
    d = pd.Series(np.asarray(x, float), index=(np.asarray(T) // DAY).astype(np.int64))
    g = d.groupby(level=0).mean()
    return g.mean() / g.std() * np.sqrt(len(g)) if len(g) > 2 and g.std() > 0 else np.nan


def line(x, lab, cut=None, months=None):
    if len(x) < 5:
        print(f"  {lab:40s} n={len(x)}" + (f" {x.net.mean() * 100:+.2f}%" if len(x) else "")); return
    s = aud.tstat(x.net.values, x.t0.values)
    h = f" | половины {x[x.t < cut].net.mean() * 100:+.2f} / {x[x.t >= cut].net.mean() * 100:+.2f}%" if cut else ""
    m = f" ({len(x) / months:4.1f}/мес)" if months else ""
    print(f"  {lab:40s} n={s['n']:4d}{m} {s['m'] * 100:+6.2f}% (t нед {s['t']:+.1f}, сут {ct_day(x.net.values, x.t.values):+.1f}){h} | "
          f"медиана {x.net.median() * 100:+.1f}% в плюсе {(x.net > 0).mean():.0%} стопов {(x.why == 'стоп').mean():.0%} "
          f"фандинг {x.fund.mean() * 100:+.2f}%")


RULE = lambda x: (x.cliff & (x["size"] >= 5)) | (x["size"] >= 25)
SETS = {"cliff ≥ 5% или ≥ 25% (правило)": RULE, "≥ 25%": lambda x: x["size"] >= 25, "cliff ≥ 5%": lambda x: x.cliff & (x["size"] >= 5),
        "≥ 10%": lambda x: x["size"] >= 10, "≥ 5%": lambda x: x["size"] >= 5}


def no_overlap(X):
    """Как бот: не входить, пока прошлая сделка по тому же перпу открыта."""
    keep, until = [], {}
    for r in X.sort_values("t0").itertuples():
        if r.t0 >= until.get(r.s, -1):
            keep.append(r.Index); until[r.s] = r.t1
    return X.loc[keep]


if __name__ == "__main__":
    E = pd.read_pickle(f"{D}/out/cmc_events.pkl")
    P3 = set(pickle.load(open(f"{D}/out/daily_P3.pkl", "rb")))
    # ---------- основная часть: 10.2024–10.2026
    W = E[(E.t >= P3_START) & (E.t <= P3_END) & (E["size"] >= 5) & E.s.isin(P3)]
    X, R = run(W, "P3")
    X.to_pickle(f"{D}/out/cmc_trades_P3.pkl"); R.to_pickle(f"{D}/out/cmc_rej_P3.pkl")
    months = (P3_END - P3_START) / (30.4 * DAY)
    print(f"=== основная часть 10.2024–10.2026: событий ≥ 5%: {len(W)}, сделок {len(X)}; отказы: {R.why.str.replace(r'цена .*', 'цена вне 0,8–1,25', regex=True).value_counts().to_dict()}")
    for name, f in SETS.items():
        line(X[f(X)], name, ts("2025-12-01"), months)
    line(no_overlap(X[RULE(X)]), "правило, без входа при открытой сделке", ts("2025-12-01"), months)
    Xn, _ = run(W[RULE(W)], "P3", sl=None)
    line(Xn, "правило, без стопа", ts("2025-12-01"), months)
    x = X[RULE(X)]
    yr = x.assign(h=pd.to_datetime(x.t, unit="s").dt.year.astype(str) + "H" + ((pd.to_datetime(x.t, unit="s").dt.month - 1) // 6 + 1).astype(str))
    print("   полугодия (правило):", {k: f"{len(v)}: {v.net.mean() * 100:+.1f}%" for k, v in yr.groupby("h")})
    print("   монет:", x.s.nunique(), "| фандинг неполный (10.2026):", int((~x.fund_ok).sum()))
    # ---------- вне выборки: 01.2023–09.2024
    T0, T1 = ts("2023-01-01"), ts("2024-10-01")
    O = E[(E.t >= T0) & (E.t < T1)].copy()
    # в старой проверке: доля в обращении — только если запись CMC не старше 5 сут
    stale = ~(O.circ_age < 5)
    O.loc[stale, "size"] = O.loc[stale, "pct_total"]; O.loc[stale, "px"] = np.nan
    O = O[O["size"] >= 5]
    for lab, sel in (("монеты с перпом в архиве 2024–2026 (как старая проверка)", O.s.isin(P3)), ("все монеты с перпом", O.s == O.s)):
        Xo, Ro = run(O[sel], "P1")
        Xo.to_pickle(f"{D}/out/cmc_trades_OOS_{'p3' if 'архиве' in lab else 'all'}.pkl")
        print(f"\n=== вне выборки 01.2023–09.2024, {lab}: событий ≥ 5%: {int(sel.sum())}, монет {O[sel].s.nunique()}, сделок {len(Xo)}; "
              f"отказы: {Ro.why.str.replace(r'цена .*', 'цена вне 0,8–1,25', regex=True).value_counts().to_dict()}")
        for name, f in SETS.items():
            line(Xo[f(Xo)], name, ts("2024-01-01"))
