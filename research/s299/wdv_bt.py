"""Перепроверка 🐋ᵛ: те же события, что у 🐋 (audit/wd_events.pkl, wd_trades.pkl), фильтр λ = завод по цене входа /
среднесуточный оборот перпа за 7 сут до свечи входа (672 свечи, свеча входа не считается) ≥ 5%; перп моложе 7 сут — без входа.
Запуск: python3 -I wdv_bt.py"""
import re
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, "/home/user/mc_audit")
import aud  # noqa: E402

D = "/home/user/mc_data/audit"
E = pd.read_pickle(f"{D}/wd_events.pkl")
R = pd.read_pickle(f"{D}/wd_trades.pkl")
amt = {(r.perp, int(r.te)): float(r.amt) for r in E.itertuples()}
MO = {"P1": 24.0, "P2": 24.0, "P3": 24.5}


def mult(fs):
    m = re.match(r"^(1000000|100000|10000|1000|1M)(.+)$", fs)
    if m and not m.group(2)[0].isdigit():
        return 1e6 if m.group(1) in ("1M", "1000000") else float(m.group(1))
    return 1.0


out = []
for per in ("P1", "P2", "P3"):
    st = aud.Store(per)
    g = R[R.per == per]
    lam = []
    for r in g.itertuples():
        k = st.k(r.s); i = aud.idx_close_at(k, int(r.te))
        a = amt.get((r.s, int(r.te)))
        if a is None or i < 672:
            lam.append(np.nan); continue
        if k["t"][i] - k["t"][i - 672] != 672 * 900:
            lam.append(np.nan); continue
        adv = float(k["qv"][i - 672:i].sum()) / 7
        lam.append(a * float(k["c"][i]) / mult(r.s) / adv if adv > 0 else np.nan)
    g = g.assign(lam=lam)
    out.append(g)
    calm = g[g.mv.abs() <= 0.05]
    v = calm[calm.lam >= 0.05]
    rest = calm[~(calm.lam >= 0.05)]
    for lab, x in (("🐋 (спокойный рынок)", calm), ("🐋ᵛ λ ≥ 5%", v), ("остальные (λ < 5% или нет данных)", rest)):
        x = x[x.W24.notna()]
        s = aud.tstat(x.W24.values, x.te.values); e = aud.tstat((x.W24 - x.W24_pl).dropna().values, x.te[(x.W24 - x.W24_pl).notna()].values)
        med = x.te.median()
        print(f"{per} {lab}: {s['m']:+.2%} (t {s['t']:+.1f}, n {s['n']}, {s['n'] / MO[per]:.1f} в мес.); половины "
              f"{x[x.te <= med].W24.mean():+.2%} / {x[x.te > med].W24.mean():+.2%}; сверх плацебо {e['m']:+.2%} (t {e['t']:+.1f})")
    print(f"   λ: медиана {np.nanmedian(calm.lam):.3f}, доля ≥ 5% — {np.nanmean(calm.lam >= 0.05):.0%}, без данных {int(calm.lam.isna().sum())}")
A = pd.concat(out)
A.to_pickle(f"{D}/wdv_trades.pkl")
