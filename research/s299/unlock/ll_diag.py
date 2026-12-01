"""Разбор сделок 🔑/🔑⁺ (out/ll_trades_floor_old.pkl): границы периодов старого бэктеста, t по суткам (как в старом ct),
состав по сопоставлению, события kind=continuous, фандинг 10.2026, годы, вклад монет."""
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, "/home/user/mc_audit")
import aud  # noqa: E402

D = "/home/user/mc_audit/r_unlock"
DAY = 86400
ts = lambda d: int(pd.Timestamp(d, tz="UTC").timestamp())
PER = {"P1": ("2020-10-01", "2022-10-01", "2021-10-01"), "P2": ("2022-10-01", "2024-10-01", "2023-10-01"),
       "P3": ("2024-10-01", "2026-10-19", "2025-12-01")}


def ct_day(x, T):
    """t с кластерами по суткам входа и поправкой G/(G−1) — как s43/oi_test.ct старого бэктеста."""
    y = np.asarray(x, float); g = (np.asarray(T, float) // DAY).astype(np.int64)
    u = pd.Series(y - y.mean()).groupby(g).sum().values
    G = len(u)
    se = np.sqrt((u ** 2).sum() * G / (G - 1)) / len(y)
    return y.mean() / se


def st(x, lab, months=None):
    if len(x) < 5:
        print(f"  {lab:46s} n={len(x)}"); return
    s = aud.tstat(x.net.values, x.t0.values)
    m = f" ({len(x) / months:4.1f}/мес)" if months else ""
    print(f"  {lab:46s} n={s['n']:4d}{m} {s['m'] * 100:+6.2f}% t нед {s['t']:+.1f} | t сут {ct_day(x.net.values, x.te.values):+.1f} | "
          f"медиана {x.net.median() * 100:+.1f}% стопов {(x.why == 'стоп').mean():.0%}")


X = pd.read_pickle(f"{D}/out/ll_trades_floor_old.pkl")
M = pd.read_pickle(f"{D}/out/ll_map.pkl").set_index("slug")
X["per"] = np.where(X["T"] < ts("2022-10-01"), "P1", np.where(X["T"] < ts("2024-10-01"), "P2", "P3"))
X = X[(X["T"] >= ts("2020-10-01")) & (X["T"] < ts("2026-10-19"))].copy()
# осуществимо в старых архивах по периодам: вход ≥ начало + 1 сут + 15 мин, выход ≤ конец периода
X["old_ok"] = [(r.te >= ts(PER[r.per][0]) + DAY + 900) and (r.te + 8 * DAY <= ts(PER[r.per][1]) - (0 if r.per != "P3" else DAY))
               for r in X.itertuples()]
X["cur_tick"] = [isinstance(M.at[r.slug, "fut3"], str) and M.at[r.slug, "fut3"] == r.perp for r in X.itertuples()]
for who, lab in (("ins", "🔑 U2"), ("all", "🔑⁺ U6")):
    A = X[X.who == who]
    print(f"\n===== {lab}")
    for per, (a, b, c) in PER.items():
        x = A[A.per == per]; months = (ts(b) - ts(a)) / (30.4 * DAY)
        st(x, f"{per} все", months)
        st(x[x.old_ok], f"{per} только осуществимые в старом архиве", months)
        if per == "P3":
            st(x[x.te < ts(c)], "P3 первая половина (вход < 01.12.2025)")
            st(x[x.te >= ts(c)], "P3 вторая половина")
            st(x[x.tick], "P3 тикер совпал (сверен по цене)")
            st(x[~x.tick], "P3 перп по цене, тикер другой (переименования)")
            st(x[x.cur_tick], "P3 перп = нынешний тикер DefiLlama (как бот)")
            st(x[x.big_kind == "continuous"], "P3 крупнейшее событие kind=continuous")
            st(x[x.kinds.str.contains("continuous")], "P3 есть часть kind=continuous")
            st(x[~x.kinds.str.contains("continuous")], "P3 без continuous")
            st(x[~x.fund_ok], "P3 фандинг неполный (10.2026)")
            st(x[x.share >= 5], "P3 доля ≥ 5%")
            st(x[(x.share >= 1) & (x.share < 2)], "P3 доля 1–2%")
            st(x[(x.share >= 2) & (x.share < 5)], "P3 доля 2–5%")
            if who == "all":
                st(x[x.ins_share < 1], "P3 U6с: инсайдерам < 1% (вне 🔑)")
                st(x[x.ins_share >= 1], "P3 инсайдерам ≥ 1% (есть в 🔑)")
            top = x.groupby("perp").net.sum().sort_values(ascending=False)
            st(x[~x.perp.isin(top.index[:5])], "P3 без 5 самых прибыльных монет")
            print("   монет:", x.perp.nunique(), "| сделок на монету: медиана", x.groupby("perp").size().median(), "максимум",
                  x.groupby("perp").size().max(), "| топ-5 монет:", top.head(5).round(2).to_dict())
            q = x.assign(q=pd.to_datetime(x.te, unit="s").dt.to_period("Q").astype(str)).groupby("q").net.agg(["size", "mean"])
            print("   кварталы:", {k: f"{int(v['size'])}: {v['mean'] * 100:+.1f}%" for k, v in q.iterrows()})
    st(A, "шесть лет")
    yr = A.assign(y=pd.to_datetime(A.te, unit="s").dt.year).groupby("y").net.agg(["size", "mean"])
    print("   годы:", {int(k): f"{int(v['size'])}: {v['mean'] * 100:+.1f}%" for k, v in yr.iterrows()})
X.to_pickle(f"{D}/out/ll_trades_diag.pkl")
