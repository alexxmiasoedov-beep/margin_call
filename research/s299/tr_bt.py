"""Перепроверка 🇹🇷 «турецкий набег»: независимый бэктест на 19.10.2024–15.10.2026 по своим свечам пар к лире (tr_load.py)
и своему движку. Правило бота (scanner.turkey_rule): на закрытии 15-мин свечи T у перпа с парой к лире — рост перпа за 4 ч
≥ 10%; доля лиры в обороте часа [T − 1 ч, T) (спот к лире в $ + перп) ≥ 10% и ≥ 3 × обычной (медиана 168 часовых долей,
последний час — [H − 2 ч, H − 1 ч), H — начало часа T); оборот часа ≥ 200 тыс. $; паре ≥ 8 сут → шорт, тейк 10 / стоп 15 / 24 ч,
одна сделка на монету за 48 ч. Запуск: python3 -I tr_bt.py"""
import glob
import os
import re
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, "/home/user/mc_audit")
import aud  # noqa: E402

D = "/home/user/mc_data/audit"
H, BAR, DAY = 3600, 900, 86400
T0 = int(pd.Timestamp("2024-10-19", tz="UTC").timestamp()); T1 = int(pd.Timestamp("2026-10-15", tz="UTC").timestamp())


def main():
    st = aud.Store("P3")
    fxz = np.load(f"{D}/try15/USDTTRY.npz")
    fx_t, fx_c = fxz["t"], fxz["c"]
    pairs = {os.path.basename(f)[:-7] for f in glob.glob(f"{D}/try15/*TRY.npz")} - {"USDT"}
    ev = []
    nperp = 0
    for s in st.syms():
        name = next((n for n in (s, re.sub(r"^(1000000|100000|10000|1000)", "", s)) if n in pairs), None)
        if not name:
            continue
        z = np.load(f"{D}/try15/{name}TRY.npz")
        if not len(z["t"]):
            continue
        k = st.k(s)
        if k is None or len(k["t"]) < 800:
            continue
        nperp += 1
        t = k["t"]; n = len(t)
        g0 = int(t[0]) // H * H
        # сетка 15-мин от g0: оборот перпа и пары к лире ($)
        m = (int(t[-1]) - g0) // BAR + 1
        fq = np.zeros(m); cl = np.full(m, np.nan)
        ii = (t - g0) // BAR
        fq[ii] = k["qv"]; cl[ii] = k["c"]
        tv = np.zeros(m)
        jj = (z["t"] - g0) // BAR
        ok = (jj >= 0) & (jj < m) & ((z["t"] - g0) % BAR == 0)
        tv[jj[ok]] = z["qv"][ok] / np.interp(z["t"][ok], fx_t, fx_c)
        has = np.zeros(m, bool); has[ii] = True
        c4 = np.r_[0.0, np.cumsum(fq)]; s4 = np.r_[0.0, np.cumsum(tv)]
        f1 = np.full(m, np.nan); t1 = np.full(m, np.nan)
        f1[3:] = c4[4:] - c4[:-4]; t1[3:] = s4[4:] - s4[:-4]            # час, кончающийся закрытием свечи j
        full = np.zeros(m, bool)
        hc = np.r_[0, np.cumsum(has)]
        full[3:] = (hc[4:] - hc[:-4]) == 4
        sh = t1 / np.maximum(t1 + f1, 1e-9)
        # часовые доли по часам от g0: час h = свечи 4h…4h+3
        nh = m // 4
        hf = fq[:nh * 4].reshape(nh, 4).sum(1); ht = tv[:nh * 4].reshape(nh, 4).sum(1)
        hhas = has[:nh * 4].reshape(nh, 4).any(1)
        hs = ht / (ht + hf + 1e-9)
        first_try = int(z["t"][0])
        last = -10 ** 18
        for j in range(16 + 3, m):
            if not full[j] or not has[j - 16]:
                continue
            T = g0 + (j + 1) * BAR
            if T < T0 or T > T1:
                continue
            r4 = cl[j] / cl[j - 16] - 1
            if not (r4 >= 0.10) or not (sh[j] >= 0.10) or t1[j] + f1[j] < 200e3:
                continue
            Hh = T // H * H
            h_end = (Hh - g0) // H - 1                              # последний час медианы: [H − 2 ч, H − 1 ч) → индекс h_end − 1
            a, b = h_end - 168, h_end                               # часы a … b − 1
            if a < 0:
                continue
            x = hs[a:b][hhas[a:b]]
            if len(x) < 150 or first_try > Hh - 192 * H:
                continue
            norm = float(np.median(x))
            if sh[j] < 3.0 * max(norm, 1e-4):
                continue
            if T - last < 48 * H:
                continue
            last = T
            ev.append(dict(s=s, T=T, r4=r4, share=sh[j], norm=norm, vol=t1[j] + f1[j]))
    E = pd.DataFrame(ev)
    print(f"перпов с парой к лире {nperp}; событий (одно на монету за 48 ч) {len(E)}, монет {E.s.nunique()}", flush=True)
    out = []
    for r in E.itertuples():
        k = st.k(r.s); i = aud.idx_close_at(k, r.T)
        d = r._asdict()
        x = aud.trade(st, r.s, i, side=-1, tp=0.10, sl=0.15, bars=96)
        d["J"] = x["net"] if x else np.nan; d["why"] = x["why"] if x else None
        # условность прошлого расчёта (rush.py): стоп ровно −15%, без проскальзывания
        d["J_old"] = (-0.15 + x["fund"] - 0.001) if x and x["why"] == "стоп" else d["J"]
        pl = []
        for dd in (7, 14, 21):
            jj = aud.idx_close_at(k, r.T - dd * DAY)
            if jj >= 96:
                y = aud.trade(st, r.s, jj, side=-1, tp=0.10, sl=0.15, bars=96)
                if y:
                    pl.append(y["net"])
        d["J_pl"] = np.mean(pl) if pl else np.nan
        out.append(d)
    R = pd.DataFrame(out).sort_values("T")
    R.to_pickle(f"{D}/tr_trades.pkl")
    x = R[R.J.notna()]
    s = aud.tstat(x.J, x["T"]); e = aud.tstat(x.J - x.J_pl, x["T"]); med = x["T"].median()
    print(f"🇹🇷 10/15/24: {s['m']:+.2%} (t по неделям {s['t']:+.1f}, обычный {s['t_iid']:+.1f}, n {s['n']}, {s['n'] / 23.9:.1f} в мес.); "
          f"в плюсе {np.mean(x.J > 0):.0%}; половины {x[x['T'] <= med].J.mean():+.2%} / {x[x['T'] > med].J.mean():+.2%}; "
          f"сверх плацебо {e['m']:+.2%} (t {e['t']:+.1f}); стопов {np.mean(x.why == 'стоп'):.0%}, тейков {np.mean(x.why == 'тейк'):.0%}")
    print(f"   по условности прошлого расчёта (стоп ровно −15%): {x.J_old.mean():+.2%}")
    q = x.assign(q=pd.to_datetime(x["T"], unit="s").dt.to_period("Q").astype(str)).groupby("q").J.agg(["mean", "size"])
    print("   кварталы: " + " ".join(f"{k[2:]}:{v['mean']:+.1%}({int(v['size'])})" for k, v in q.iterrows()))


if __name__ == "__main__":
    main()
