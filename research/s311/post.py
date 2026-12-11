# после расчёта: касание круглого уровня → В СТОРОНУ уровня (сквозь), 24 ч и 48 ч; ранг круглой сетки среди сдвигов
import sys
sys.path.insert(0, "/home/user/mc_research/research/s311"); sys.path.insert(0, "/home/user/mc_research/research/s303"); sys.path.insert(0, "/home/user/mc_research/research/s308")
import numpy as np, pandas as pd
import levels as L
import mj, lib
G = mj.grid(); L.PRE = {c: L.prep(G[c]) for c in mj.COINS}
def tab(delta, bars, pl=False):
    rows = []
    for coin in mj.COINS:
        g = G[coin]; js, sd = L.events(g, L.PRE[coin], delta, "touch", cool=bars)
        js, sd = js[js + bars < mj.N], -sd[js + bars < mj.N]          # сторона — к уровню
        d = pd.DataFrame(dict(c=coin, j=js, side=sd, T=mj.bar_end(js).astype(np.int64), r=L.vtrade(g, js, sd, bars)))
        if pl: d["pl"] = [lib.placebo(g, int(j), int(s), bars, L.SL) for j, s in zip(js, sd)]
        rows.append(d)
    E = pd.concat(rows, ignore_index=True)
    return E[(E["T"] >= mj.PER["P1"][0]) & (E["T"] < mj.PER["P3"][1])]
for bars, nm in ((96, "24 ч"), (192, "48 ч")):
    E = tab(0.0, bars, True); mj.report(E, "r", "pl", f"после расчёта: касание → к уровню, {nm}")
    m = [E["r"].mean()] + [tab(d, bars)["r"].mean() for d in np.round(np.arange(0.05, 1, 0.05), 2)]
    print(f"  круглая {m[0]:+.3%}, выше {sum(x < m[0] for x in m[1:])} из {len(m) - 1} сдвигов (медиана {np.median(m[1:]):+.3%})")
    print(lib.by_coin(E).to_string())
