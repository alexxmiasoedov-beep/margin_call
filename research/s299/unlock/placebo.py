"""Плацебо: та же монета, тот же шорт (8 сут, стоп +50%), вход на 45 / 90 / 135 сут раньше.
🔑/🔑⁺ — как в s139/s142 (среднее из доступных, разница сделка − плацебо); 🔓 — как в s28 (без плацебо-дат, у которых
в ±10 сут есть разлок монеты ≥ 1% по CMC; среднее плацебо-сделок). Выход out/placebo_ll.pkl, out/placebo_cmc.pkl."""
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, "/home/user/mc_audit")
import aud  # noqa: E402

D = "/home/user/mc_audit/r_unlock"
DAY, BAR = 86400, 900
ts = lambda d: int(pd.Timestamp(d, tz="UTC").timestamp())
ST = {"P1": aud.Store("P1"), "P3": aud.Store("P3")}


def shifted(store, s, t_entry_close, back):
    st = ST[store]; k = st.k(s)
    if k is None:
        return None
    i = aud.idx_close_at(k, int(t_entry_close - back * DAY))
    if i < 0 or k["t"][0] + DAY > t_entry_close - back * DAY:
        return None
    x = aud.trade(st, s, i, side=-1, tp=None, sl=0.5, bars=768)
    return x["net"] if x else None


def ll():
    X = pd.read_pickle(f"{D}/out/ll_trades_diag2.pkl")
    pl = []
    for (store, s), G in X.groupby(["store", "perp"]):
        for r in G.itertuples():
            v = [shifted(store, s, r.t0, b) for b in (45, 90, 135)]
            v = [x for x in v if x is not None]
            pl.append((r.Index, np.mean(v) if v else np.nan, len(v)))
        ST[store].drop(s)
    P = pd.DataFrame(pl, columns=["i", "pl", "npl"]).set_index("i")
    X = X.join(P)
    X.to_pickle(f"{D}/out/placebo_ll.pkl")
    for who in ("ins", "all"):
        for per in ("P1", "P2", "P3"):
            x = X[(X.who == who) & (X.per == per) & X.pl.notna()]
            d = aud.tstat((x.net - x.pl).values, x.t0.values)
            print(f"  {who} {per}: с плацебо {len(x)} сделок; сделка {x.net.mean() * 100:+.2f}%, плацебо {x.pl.mean() * 100:+.2f}%, "
                  f"разница {d['m'] * 100:+.2f}% (t нед {d['t']:+.1f})")
        x = X[(X.who == who) & X.pl.notna()]
        d = aud.tstat((x.net - x.pl).values, x.t0.values)
        print(f"  {who} шесть лет: разница {d['m'] * 100:+.2f}% (t нед {d['t']:+.1f})")


def cmc():
    E = pd.read_pickle(f"{D}/out/cmc_events.pkl")
    allt = {s: g.t.values for s, g in E.groupby("s")}
    for name, store in (("P3", "P3"), ("OOS_p3", "P1")):
        X = pd.read_pickle(f"{D}/out/cmc_trades_{name}.pkl")
        X = X[(X.cliff & (X["size"] >= 5)) | (X["size"] >= 25)]
        rows = []
        for s, G in X.groupby("s"):
            for r in G.itertuples():
                for b in (45, 90, 135):
                    if np.any(np.abs(allt[s] - (r.t - b * DAY)) < 10 * DAY):
                        continue
                    v = shifted(store, s, r.t0, b)
                    if v is not None:
                        rows.append(dict(s=s, t=r.t - b * DAY, t0=r.t0 - b * DAY, net=v, i=r.Index))
            ST[store].drop(s)
        P = pd.DataFrame(rows)
        P.to_pickle(f"{D}/out/placebo_cmc_{name}.pkl")
        st = aud.tstat(P.net.values, P.t0.values)
        pm = P.groupby("i").net.mean()
        j = X.join(pm.rename("pl"), how="inner")
        d = aud.tstat((j.net - j.pl).values, j.t0.values)
        print(f"  🔓 {name}: плацебо-сделок {len(P)}, среднее {st['m'] * 100:+.2f}% (t нед {st['t']:+.1f}); парная разница по {len(j)} "
              f"сделкам {d['m'] * 100:+.2f}% (t нед {d['t']:+.1f})")


if __name__ == "__main__":
    ll(); cmc()
