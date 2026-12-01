"""Сверка сопоставления «проект DefiLlama → перп» по цене.
Этап 1 (грубо): недельные цены токена (cache/ll_chart) против дневных закрытий всех перпов (out/daily_*.pkl):
кандидат — совпал тикер, либо ≥ 8 общих точек и ≥ 40% из них в пределах ±6% при множителе 1, 1000 или 1e6.
Этап 2 (точно): закрытие 15-мин свечи перпа в момент точки DefiLlama; перп подтверждён, если ≥ 8 точек и ≥ 50% в ±2,5%
(у DefiLlama бывают «залипшие» цены — поэтому не требуем все точки); при < 8 общих точек — «мало точек».
Выход out/ll_pmap.pkl: slug → [dict(per, perp, mult, n, n_ok, frac, tick, good, few)]."""
import glob
import json
import os
import pickle
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, "/home/user/mc_audit")
import aud  # noqa: E402

D = "/home/user/mc_audit/r_unlock"
DAY = 86400
PREF = ("", "1000", "10000", "100000", "1000000")
ST = {p: pickle.load(open(f"{D}/out/daily_{p}.pkl", "rb")) for p in ("P1", "P3")}


def coarse(ts, px, d):
    day = np.round(ts / DAY).astype(np.int64) - d["d0"]
    ok = (day >= 0) & (day < len(d["c"]))
    if not ok.any():
        return 0, 0.0, 1.0
    c = d["c"][day[ok]]; p = px[ok]
    m = np.isfinite(c) & (p > 0)
    if not m.any():
        return 0, 0.0, 1.0
    r = c[m] / p[m]
    best = (int(m.sum()), 0.0, 1.0)
    for mu in (1.0, 1e3, 1e4, 1e5, 1e6):
        f = float((np.abs(r / mu - 1) <= 0.06).mean())
        if f > best[1]:
            best = (int(m.sum()), f, mu)
    return best


def main():
    M = pd.read_pickle(f"{D}/out/ll_map.pkl").set_index("slug")
    charts, cands = {}, {}
    for f in sorted(glob.glob(f"{D}/cache/ll_chart/*.json")):
        slug = os.path.basename(f)[:-5]
        j = json.load(open(f))
        v = next((x for x in j.values() if x and len(x.get("prices") or []) >= 5), None)
        if v is None:
            continue
        ts = np.array([p["timestamp"] for p in v["prices"]], float); px = np.array([p["price"] for p in v["prices"]], float)
        charts[slug] = (ts, px, (v.get("symbol") or "").upper())
        sym = M.at[slug, "sym"] if isinstance(M.at[slug, "sym"], str) else charts[slug][2]
        for per, S in ST.items():
            for s, d in S.items():
                tick = bool(sym) and any(s == p + sym for p in PREF)
                n, fr, mu = coarse(ts, px, d)
                if tick or (n >= 8 and fr >= 0.4 and mu in (1.0, 1e3, 1e6)):
                    cands.setdefault((per, s), []).append((slug, tick, mu))
    print("кандидатов (хранилище, перп):", len(cands), flush=True)
    out = {s: [] for s in charts}
    stores = {p: aud.Store(p) for p in ("P1", "P3")}
    for (per, s), lst in sorted(cands.items()):
        k = stores[per].k(s)
        if k is None:
            continue
        t, c = k["t"], k["c"]
        for slug, tick, mu0 in lst:
            ts, px, _ = charts[slug]
            i = np.searchsorted(t, ts - 900, "right") - 1          # свеча, закрытая к моменту точки
            ok = (i >= 0) & (ts - (t[np.clip(i, 0, len(t) - 1)] + 900) < 3600) & (px > 0)
            n = int(ok.sum())
            best = dict(per=per, perp=s, mult=mu0, n=n, n_ok=0, frac=0.0, tick=tick, good=False, few=n < 8, lo=None, hi=None)
            if n:
                r = c[i[ok]] / px[ok]
                for mu in ((1.0, 1e3, 1e4, 1e5, 1e6) if tick else (mu0,)):
                    hit = np.abs(r / mu - 1) <= 0.025
                    if hit.sum() > best["n_ok"]:
                        tt = ts[ok][hit]
                        best.update(mult=mu, n_ok=int(hit.sum()), frac=float(hit.mean()), lo=float(tt.min()), hi=float(tt.max()))
                best["good"] = best["n_ok"] >= 8 and best["frac"] >= 0.5
            if best["good"] or tick:
                out[slug].append(best)
        stores[per].drop(s)
    pickle.dump(out, open(f"{D}/out/ll_pmap.pkl", "wb"))
    rows = []
    for slug in sorted(M.index):
        sym = M.at[slug, "sym"]
        if slug not in charts:
            rows.append(dict(slug=slug, sym=sym, status="нет цен")); continue
        h = out[slug]
        f = lambda x: f"{x['per']}:{x['perp']}" + ("" if x["mult"] == 1 else f"×{x['mult']:g}") + f"({x['n_ok']}/{x['n']})"
        rows.append(dict(slug=slug, sym=sym, status="ок",
                         good_tick=" ".join(f(x) for x in h if x["good"] and x["tick"]),
                         good_price=" ".join(f(x) for x in h if x["good"] and not x["tick"]),
                         tick_few=" ".join(f(x) for x in h if x["tick"] and not x["good"] and x["few"]),
                         tick_bad=" ".join(f(x) for x in h if x["tick"] and not x["good"] and not x["few"])))
    R = pd.DataFrame(rows).fillna("")
    R.to_pickle(f"{D}/out/ll_verify.pkl")
    pd.set_option("display.width", 250); pd.set_option("display.max_rows", 500); pd.set_option("display.max_colwidth", 110)
    C = R[R.status == "ок"]
    print("проектов с ценами:", len(C))
    print("тикер и цена совпали:", (C.good_tick != "").sum())
    print("\nперп только по цене (тикер другой):\n", C[C.good_price != ""][["slug", "sym", "good_tick", "good_price"]].to_string())
    print("\nтикер совпал, цена не совпала (≥ 8 точек):\n", C[C.tick_bad != ""][["slug", "sym", "good_tick", "tick_bad"]].to_string())
    print("\nтикер совпал, общих точек < 8 (не сверить):\n", C[C.tick_few != ""][["slug", "sym", "good_tick", "tick_few"]].to_string())


if __name__ == "__main__":
    main()
