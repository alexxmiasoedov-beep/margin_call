"""s301 — статистика комитета по наблюдениям (obs_<режим>.pkl) и сделкам (trades.pkl); метод и порог — ВЫВОДЫ.md.
t — с кластерами по неделям входа (mc_audit/aud.tstat, тот же файл — research/s299/aud.py); рядом — по суткам.
Запуск: python3 -I stats.py [режим …]   (по умолчанию live)"""
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, "/home/user/mc_audit" if os.path.exists("/home/user/mc_audit/aud.py") else os.path.join(HERE, "..", "s299"))
import cfg  # noqa: E402
from aud import tstat  # noqa: E402

K = 3


def tw(x, T):
    return tstat(x, T)


def td(x, T):
    return tstat(x, np.asarray(T, np.int64) * 7)             # кластеры по суткам: (7·T) // неделя = T // сутки


def load(mode):
    R = pd.read_pickle(f"{cfg.OUT}/obs_{mode}.pkl")
    X = pd.read_pickle(f"{cfg.OUT}/trades.pkl")
    # у наблюдений есть признак net (займ − отдача) — в имени совпадает с доходом сделки; признак переименован
    R = R.rename(columns={c: "f_" + c for c in R.columns if c in X.columns and c not in ("s", "T")})
    M = R.merge(X, on=["s", "T"], how="left")
    M["seg"] = cfg.seg_of(M["T"].to_numpy())
    return M


def pct(x):
    return "—" if x != x else f"{x * 100:+.2f}%"


def row(M, sel, col, T0, T1, mid=None, pl=None):
    d = M[sel & M[col].notna()]
    T = d["T"].to_numpy(np.int64)
    a, b = tw(d[col], T), td(d[col], T)
    net = col.replace("hed_a", "net").replace("hed_b", "net").replace("hed_c", "net")
    stop = col.replace("hed_a", "stop").replace("hed_b", "stop").replace("hed_c", "stop")
    out = dict(n=len(d), mon=len(d) / cfg.months(T0, T1), raw=d[net].mean() if len(d) else np.nan, m=a["m"], t_w=a["t"], t_d=b["t"],
               stop=float(d[stop].astype(float).mean()) if len(d) else np.nan)
    if mid is not None:
        out["h1"] = d.loc[d["T"] < mid, col].mean(); out["h2"] = d.loc[d["T"] >= mid, col].mean()
        out["t1"] = tw(d.loc[d["T"] < mid, col], d.loc[d["T"] < mid, "T"])["t"]
        out["t2"] = tw(d.loc[d["T"] >= mid, col], d.loc[d["T"] >= mid, "T"])["t"]
    if pl is not None:
        e = d[d[pl].notna()]
        p = tw(e[col] - e[pl], e["T"].to_numpy(np.int64))
        out.update(pl_n=len(e), pl_m=e[pl].mean() if len(e) else np.nan, pl_d=p["m"], pl_t=p["t"])
    return out


def fmt(name, r):
    s = (f"{name:22s} n {r['n']:5d} ({r['mon']:6.1f}/мес) без хеджа {pct(r['raw'])} | с хеджем {pct(r['m'])} "
         f"(t нед {r['t_w']:+.2f}, t сут {r['t_d']:+.2f}) | стопов {r['stop'] * 100:.1f}%")
    if "h1" in r:
        s += f" | половины {pct(r['h1'])} (t {r['t1']:+.1f}) / {pct(r['h2'])} (t {r['t2']:+.1f})"
    if "pl_d" in r:
        s += f" | плацебо {pct(r['pl_m'])} (n {r['pl_n']}), сверх {pct(r['pl_d'])} (t {r['pl_t']:+.2f})"
    return s


def same_mark(M, sel, col):
    """Сделки сигнала минус среднее наблюдений без сигнала в той же отметке T («канал без сигнала»)."""
    ns = M[(M.votes >= 0) & (M.votes < K) & M[col].notna()].groupby("T")[col].mean()
    d = M[sel & M[col].notna()]
    x = d[col].to_numpy() - ns.reindex(d["T"]).to_numpy()
    ok = np.isfinite(x)
    return tw(x[ok], d["T"].to_numpy(np.int64)[ok]), float(ns.mean()), int(ok.sum())


def verdict(M, col, pl, label):
    sel = (M.votes >= K) & (M.seg != "")
    r = row(M, sel, col, cfg.C0, cfg.END, cfg.MID_CD, pl)
    ok = [("доход > 0", r["m"] > 0), ("t по неделям ≥ 3", r["t_w"] >= 3), ("обе половины в плюсе", r["h1"] > 0 and r["h2"] > 0),
          ("сверх плацебо t ≥ 2", r["pl_t"] >= 2), ("≥ 20 сделок в месяц", r["mon"] >= 20)]
    print(f"  ПОРОГ ({label}): " + "; ".join(f"{a} — {'да' if b else 'НЕТ'}" for a, b in ok)
          + ("  → ПОДТВЕРЖДЁН" if all(b for _, b in ok) else "  → НЕ ПОДТВЕРЖДЁН"))


def report(mode):
    M = load(mode)
    ok = M[M.votes >= 0]
    print(f"\n================ режим {mode}: наблюдений {len(M)}, с признаками {len(ok)}, со сделкой {int(ok.net.notna().sum())}; "
          f"C {int((ok.seg == 'C').sum())}, D {int((ok.seg == 'D').sum())}; голосов ≥ {K}: {int((ok.votes >= K).sum())}")
    segs = (("C", cfg.C0, cfg.D0, cfg.MID_C), ("D", cfg.D0, cfg.END, None), ("C + D", cfg.C0, cfg.END, cfg.MID_CD))
    for suf, title in (("", "ОСНОВНАЯ СДЕЛКА (вход по закрытию T)"), ("_d", "КАК БОТ (вход на свечу позже)")):
        for hed, hname in (("hed_a", "хедж (а) — индекс альтов прежнего бэктеста"), ("hed_b", "хедж (б) — корзина бота, −0,1% второй ноги")):
            col, pl = hed + suf, ("pl_a" if hed == "hed_a" else "pl_b") + suf
            print(f"\n--- {title}; {hname}")
            for name, a, b, mid in segs:
                sel = (M.votes >= K) & (M["T"] >= a) & (M["T"] < b)
                print(fmt(name, row(M, sel, col, a, b, mid, pl)))
            verdict(M, col, pl, f"{title.split(' (')[0].lower()}, {hed[-1]}")
            for name, a, b, mid in segs:
                sel = (M.votes >= 0) & (M["T"] >= a) & (M["T"] < b)
                print(fmt(f"все наблюдения {name}", row(M, sel, col, a, b)))
            sm, nsm, nn = same_mark(M, (M.votes >= K) & (M.seg != ""), col)
            print(f"  C + D: сигнал минус наблюдения без сигнала в той же отметке: {pct(sm['m'])} (t нед {sm['t']:+.2f}, n {nn}); "
                  f"без сигнала в среднем {pct(nsm)}")
            if suf == "" and hed == "hed_a":
                d = M[(M.votes >= K) & (M.seg != "") & M[col].notna()].copy()
                d["mon"] = pd.to_datetime(d["T"], unit="s").dt.strftime("%Y-%m")
                print("  по месяцам: " + "; ".join(f"{m} {pct(g[col].mean())} (n {len(g)})" for m, g in d.groupby("mon")))
                d["hr"] = (d["T"] % cfg.DAY) // 3600
                print("  по часу входа: " + "; ".join(f"{int(h):02d} {pct(g[col].mean())} (n {len(g)})" for h, g in d.groupby("hr")))
                for k in (1, 2, 3, 5, 10, 20):
                    r = row(M, (M.votes >= k) & (M.seg != ""), col, cfg.C0, cfg.END, cfg.MID_CD, pl)
                    print(fmt(f"  голосов ≥ {k}", r))
                for name, a, b, mid in segs:
                    print(fmt(f"  индекс без акций {name}", row(M, (M.votes >= K) & (M["T"] >= a) & (M["T"] < b), "hed_c", a, b, mid)))
                print(f"  медиана сделки {pct(d[col].median())}, в плюсе {np.mean(d[col] > 0) * 100:.0f}%, ст. откл. {d[col].std() * 100:.1f}%; "
                      f"разных монет {d.s.nunique()}, недель {d['T'].floordiv(cfg.WEEK).nunique()}; "
                      f"средний ход хеджа (а) {pct(d['alt_a'].mean())}, (б) {pct(d['alt_b'].mean())}")
    return M


if __name__ == "__main__":
    for m in sys.argv[1:] or ["live"]:
        report(m)
