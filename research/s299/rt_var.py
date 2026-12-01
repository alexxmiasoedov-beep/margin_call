"""Перепроверка 👀/🔝: чувствительность к составу рейтинга. Вариант «all»: в рейтинге все монеты, у которых перп Binance
есть в архиве хоть когда-то (как в прежних расчётах s65/s73 по k2y); вариант «alive» (kt_bt.py) — только монеты с перпом,
живым в момент T (как бот: _fut_sym по текущему списку контрактов). Запуск: python3 -I rt_var.py"""
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, "/home/user/mc_audit")
import aud  # noqa: E402
import kt_bt as B  # noqa: E402

D, H, DAY = B.D, 3600, 86400


def run(mode):
    st = aud.Store("P3"); perps = set(st.syms())
    V = {}
    for ex in ("upbit", "bithumb"):
        vol, fx = B.load_ex(ex)
        V[ex] = {}
        for c, a in vol.items():
            cs = np.r_[0.0, np.cumsum(a)]
            v24 = np.zeros(B.NH + 1); v24[24:] = cs[24:] - cs[:-24]
            V[ex][c] = v24 / np.r_[fx, fx[-1]]
    coins = sorted(set(V["upbit"]) | set(V["bithumb"]))
    pref = ("", "1000", "1000000") if mode == "all" else ("", "1000", "10000", "100000", "1000000")
    fs_of = {c: next((p + c for p in pref if p + c in perps), None) for c in coins}
    live = {}
    for c, fs in fs_of.items():
        if fs:
            k = st.k(fs)
            if k is not None:
                live[c] = (int(k["t"][0]), int(k["t"][-1]) + 900)
    Z = np.zeros(B.NH + 1)
    lists = {"kt": (lambda c, i: V["upbit"].get(c, Z)[i] + V["bithumb"].get(c, Z)[i], B.KT_MAJORS),
             "upbit": (lambda c, i: V["upbit"].get(c, Z)[i], B.RT_MAJORS["upbit"]),
             "bithumb": (lambda c, i: V["bithumb"].get(c, Z)[i], B.RT_MAJORS["bithumb"])}
    hist = {k: {} for k in lists}; ev = []
    for i in range((B.T0 - B.G0) // H, B.NH + 1):
        T = B.G0 + i * H
        pool = list(live) if mode == "all" else [c for c, (a, b) in live.items() if a <= T < b]
        for name, (fn, maj) in lists.items():
            rows = sorted(((fn(c, i), c) for c in pool if c not in maj and c not in B.STABLE), reverse=True)[:5]
            for rank, (v, c) in enumerate(rows, 1):
                if v <= 0:
                    continue
                prev = hist[name].get(c); hist[name][c] = T
                if (prev is not None and T - prev <= 168 * H) or T - B.T0 < 168 * H:
                    continue
                ev.append(dict(lst=name, c=c, s=fs_of[c], T=T))
    out = []
    for r in pd.DataFrame(ev).itertuples():
        k = st.k(r.s); j = aud.idx_close_at(k, r.T)
        if j < 96:
            continue
        x = aud.trade(st, r.s, j, side=-1, tp=0.10, sl=0.25, bars=192)
        if x:
            out.append(dict(lst=r.lst, s=r.s, T=r.T, J=x["net"]))
    R = pd.DataFrame(out).sort_values("T")
    kt = B.cool(R[R.lst == "kt"], 168)
    ktT = {}
    for r in kt.itertuples():
        ktT.setdefault(r.s, []).append(r.T)
    kr = R[R.lst != "kt"]
    keep = [not any(-600 <= r.T - t <= 168 * H for t in ktT.get(r.s, [])) for r in kr.itertuples()]
    kr = B.cool(kr[np.array(keep)], 168)
    for lab, x in (("🔝", kt), ("Корея по одной бирже без 🔝 за 7 сут (как s73)", kr)):
        s = aud.tstat(x.J, x["T"]); med = x["T"].median()
        print(f"[{mode}] {lab}: n {s['n']} ({s['n'] / 24.5:.1f} в мес.), {s['m']:+.2%} (t нед. {s['t']:+.1f}, обычный {s['t_iid']:+.1f}); "
              f"половины {x[x['T'] <= med].J.mean():+.2%} / {x[x['T'] > med].J.mean():+.2%}", flush=True)
    kt.to_pickle(f"{D}/rtvar_kt_{mode}.pkl"); R[R.lst != "kt"].to_pickle(f"{D}/rtvar_kr_{mode}.pkl")
    return kr


for m in ("all", "alive"):
    run(m)
