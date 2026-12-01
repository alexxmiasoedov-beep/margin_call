"""Перепроверка ⏰ и ⏰²⁴: независимый бэктест. События — свои (o9_cands.py + kr_hour.py), сделки — свой движок (aud.py).
Запуск: python3 -I o9_bt.py P3 → audit/o9_trades_<P>.pkl и печать сводки."""
import json
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, "/home/user/mc_audit")
import aud  # noqa: E402

D = "/home/user/mc_data/audit"
DAY, H = 86400, 3600
MONTHS = {"P1": 24.0, "P2": 24.0, "P3": 24.5}
EXITS = {"J_10_25_48": dict(tp=0.10, sl=0.25, bars=192), "A24_sl10": dict(tp=None, sl=0.10, bars=96),
         "A2375_sl10": dict(tp=None, sl=0.10, bars=95), "A8_sl10": dict(tp=None, sl=0.10, bars=32),
         "S24_sl15": dict(tp=None, sl=0.15, bars=96)}


def kr_cache():
    C = {}
    for ln in open(f"{D}/kr_hour.jsonl"):
        d = json.loads(ln)
        C[(d["ex"], d["m"], d["T"])] = d
    return C


def events(per, st):
    X = pd.read_pickle(f"{D}/o9_cands_{per}.pkl")
    C = kr_cache()
    btc = st.k("BTC")
    rows = []
    for r in X.itertuples():
        T = int(r.T)
        ib = aud.idx_close_at(btc, T)
        pb = btc["c"][ib] if ib >= 0 else np.nan
        kr = 0.0; has = []; fxs = {}; px = {}
        miss = False
        for ex in ("upbit", "bithumb"):
            d = C.get((ex, f"KRW-{r.coin}", T))
            if d is None:
                miss = True; continue
            if d["ok"] == -1:
                continue
            u = C.get((ex, "KRW-USDT", T)); b = C.get((ex, "KRW-BTC", T))
            fx_u = u["c"] if u and u["ok"] == 1 else np.nan
            fx_b = b["c"] / pb if b and b["ok"] == 1 and pb == pb else np.nan
            fx = fx_u if fx_u == fx_u else fx_b
            fxs[ex] = (fx_u, fx_b)
            has.append(ex)
            if d["ok"] == 1 and fx == fx:
                kr += d["krw"] / fx
                px[ex] = d["c"] / fx
        if not has:
            continue
        share = kr / (kr + r.fut) if kr + r.fut > 0 else 0.0
        # сверка цены: корейская цена в $ к цене перпа на одну монету (перп 1000X — цена за 1000 монет)
        ratio = np.nanmedian([p / (r.c / r.mult) for p in px.values()]) if px else np.nan
        rows.append(dict(s=r.s, coin=r.coin, T=T, rise=r.rise, fut=r.fut, kr=kr, share=share, exs="+".join(has), ratio=ratio,
                         fx_u=np.nanmean([v[0] for v in fxs.values()]) if fxs else np.nan,
                         fx_b=np.nanmean([v[1] for v in fxs.values()]) if fxs else np.nan, miss=miss))
    return pd.DataFrame(rows)


def run(per):
    st = aud.Store(per)
    E = events(per, st)
    out = []
    for r in E.itertuples():
        k = st.k(r.s)
        i = aud.idx_close_at(k, r.T)
        d = dict(s=r.s, T=r.T, rise=r.rise, share=r.share, ratio=r.ratio, exs=r.exs, fut=r.fut, kr=r.kr)
        for nm, kw in EXITS.items():
            x = aud.trade(st, r.s, i, side=-1, **kw) if i >= 0 else None
            d[nm] = x["net"] if x else np.nan
            d[nm + "_why"] = x["why"] if x else None
            d[nm + "_t1"] = x["t1"] if x else np.nan
            pl = []
            for dd in (7, 14, 21):
                j = aud.idx_close_at(k, r.T - dd * DAY)
                if j >= 96:
                    y = aud.trade(st, r.s, j, side=-1, **kw)
                    if y:
                        pl.append(y["net"])
            d[nm + "_pl"] = np.mean(pl) if pl else np.nan
        out.append(d)
    R = pd.DataFrame(out)
    R.to_pickle(f"{D}/o9_trades_{per}.pkl")
    return R


def line(lab, x, T, mo):
    s = aud.tstat(x, T)
    return f"{lab}: {s['m']:+.2%} (t {s['t']:+.1f}, n {s['n']}, {s['n'] / mo:.1f} в мес.)"


def report(per, R):
    mo = MONTHS[per]
    print(f"== {per}: кандидатов с рынком к воне {len(R)}; доля Кореи ≥ 20% — {(R.share >= 0.2).sum()} ==")
    ev = R[R.share >= 0.2].copy()
    bad = ev[(ev.ratio.notna()) & (np.abs(np.log(ev.ratio)) > np.log(1.3))]
    print(f"  сверка цены Корея/перп: медиана {ev.ratio.median():.4f}; вне ±30% — {len(bad)} событий: "
          + ", ".join(f"{s}×{n}" for s, n in bad.s.value_counts().head(12).items()))
    for nm in EXITS:
        x = ev[ev[nm].notna()]
        med = x["T"].median()
        h1, h2 = x[x["T"] <= med][nm].mean(), x[x["T"] > med][nm].mean()
        ex = aud.tstat(x[nm] - x[nm + "_pl"], x["T"])
        why = x[nm + "_why"].value_counts(normalize=True)
        print("  " + line(nm, x[nm], x["T"], mo) + f"; половины {h1:+.2%} / {h2:+.2%}; сверх плацебо {ex['m']:+.2%} (t {ex['t']:+.1f}); "
              + f"стопов {why.get('стоп', 0):.0%}, тейков {why.get('тейк', 0):.0%}")
    # как в боте: ⏰ не входит, пока прежняя сделка монеты открыта, и раньше 24 ч от прошлого входа
    ev = ev.sort_values("T")
    for strict in (False, True):
        keep = []
        last = {}
        for r in ev.itertuples():
            lo = last.get(r.s)
            if r.J_10_25_48 != r.J_10_25_48:
                keep.append(False); continue
            if lo is not None and (r.T < lo[1] or r.T - lo[0] < DAY + (1 if strict else 0)):
                keep.append(False); continue
            keep.append(True); last[r.s] = (r.T, r.J_10_25_48_t1)
        b = ev[np.array(keep)]
        print("  " + line(f"⏰ как в боте (одна открытая сделка на монету{', повтор ровно через 24 ч запрещён' if strict else ''})",
                          b.J_10_25_48, b["T"], mo))
    return ev


if __name__ == "__main__":
    per = sys.argv[1]
    R = run(per)
    report(per, R)
