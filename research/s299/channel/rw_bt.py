"""Перепроверка 💸 virtual_RW «широкая отдача» — свой код по правилу scanner.repay_wide_rule.
На закрытии часа T: у монеты канала есть пост в (T − 30 мин, T] и пост в (T − 4 ч − 30 мин, T − 4 ч]; REP ≥ 1,5 × REP(4 ч назад)
и REP ≥ 20 тыс. $; не (BOR ≥ 1,5 × BOR(4 ч назад) и BOR ≥ 50 тыс. $); перп Binance со свечой, закрытой в T, и ≥ 97 свечами;
|c(T)/c(T − 4 ч) − 1| ≥ 5% → шорт на закрытии свечи T, 7 суток, без тейка, стоп +50%. По перпу: прежняя сделка закрыта
и с её входа ≥ 24 ч. Запуск: python3 -I rw_bt.py"""
import pickle
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, "/home/user/mc_audit")
sys.path.insert(0, "/home/user/mc_audit/r_channel")
import aud  # noqa: E402
from ch import BAR, CUT_S9, DAY, H, RW_STABLE, load_channel, perp_of, stats, ts  # noqa: E402


def signals(coin, g, k, x=1.5, rmin=20e3, mv=0.05, no_bor=True):
    """Все часы T, где правило выполнено (без учёта кулдауна): список (T, i, r4, rep0, rep, bor0, bor)."""
    tp, bor, rep = g[:, 0], g[:, 1], g[:, 2]
    T = np.arange((int(tp[0]) // H + 1) * H, int(tp[-1]) + H, H, dtype=np.int64)
    a = np.searchsorted(tp, T, "right") - 1                       # последний пост не позже T
    b = np.searchsorted(tp, T - 4 * H, "right") - 1               # последний пост не позже T − 4 ч
    ok = (a >= 0) & (b >= 0)
    T, a, b = T[ok], a[ok], b[ok]
    ok = (T - tp[a] <= 1800) & (T - 4 * H - tp[b] <= 1800)
    T, a, b = T[ok], a[ok], b[ok]
    ok = (rep[a] >= x * rep[b]) & (rep[a] >= rmin)
    if no_bor:
        ok &= ~((bor[a] >= 1.5 * bor[b]) & (bor[a] >= 50e3))
    T, a, b = T[ok], a[ok], b[ok]
    out = []
    t, c = k["t"], k["c"]
    for Tn, an, bn in zip(T, a, b):
        i = aud.idx_close_at(k, int(Tn))
        if i < 96:                                                # нет свечи T или у перпа меньше 97 закрытых свечей
            continue
        if t[i - 16] != Tn - BAR - 4 * H:
            continue
        r4 = c[i] / c[i - 16] - 1
        if abs(r4) < mv:
            continue
        out.append((int(Tn), i, float(r4), float(rep[bn]), float(rep[an]), float(bor[bn]), float(bor[an])))
    return out


def journal(st, s, sig, sl=0.5, bars=672, tp=None, gap=DAY, shift=0):
    """Журнал по одному перпу: вход, если прежняя сделка закрыта и с её входа ≥ gap. shift — вход на shift свечей позже."""
    out, last_in, last_out = [], -1e18, -1e18
    for (T, i, r4, rep0, rep, bor0, bor) in sig:
        if T - last_in < gap or T < last_out:
            continue
        x = aud.trade(st, s, i + shift, side=-1, tp=tp, sl=sl, bars=bars)
        if x is None:
            continue
        last_in, last_out = T, x["t1"]
        out.append(dict(s=s, T=T, r4=r4, rep0=rep0, rep=rep, bor0=bor0, bor=bor, **x))
    return out


def run(kw_sig=None, kw_j=None, G=None, st=None, syms=None):
    kw_sig, kw_j = kw_sig or {}, kw_j or {}
    rows = []
    for coin, g in G.items():
        if coin in RW_STABLE:
            continue
        s = perp_of(coin, syms)
        if s is None:
            continue
        k = st.k(s)
        if k is None:
            continue
        sig = signals(coin, g, k, **kw_sig)
        rows += journal(st, s, sig, **kw_j)
        if s != "BTC":
            st.drop(s)
    return pd.DataFrame(rows).sort_values("T").reset_index(drop=True)


if __name__ == "__main__":
    G, PT = load_channel()
    st = aud.Store("P3"); syms = set(st.syms())
    R = run(G=G, st=st, syms=syms)
    R.to_pickle("/home/user/mc_audit/r_channel/rw_trades.pkl")
    months = (R["T"].max() - R["T"].min()) / (30.4375 * DAY)
    print(f"💸 основной вариант: входы {ts(R['T'].min())} — {ts(R['T'].max())}, {months:.1f} мес.")
    print(stats(R.net, R["T"], cut=CUT_S9, label="  стоп 50%, 168 ч (половины по 01.12.2025)", months=months))
    print(stats(R.net, R["T"], label="  то же, половины по медиане времени", months=months))
    print(f"  стопов {(R.why == 'стоп').mean():.1%}, после роста {R.net[R.r4 > 0].mean() * 100:+.2f}% ({(R.r4 > 0).sum()}), после падения "
          f"{R.net[R.r4 < 0].mean() * 100:+.2f}% ({(R.r4 < 0).sum()}); цена {R.price.mean() * 100:+.2f}%, фандинг {R.fund.mean() * 100:+.2f}%")
    q = R.groupby(pd.to_datetime(R["T"], unit="s").dt.to_period("Q")).net.agg(["mean", "size"])
    print("  кварталы: " + ", ".join(f"{k} {v['mean'] * 100:+.1f}% ({int(v['size'])})" for k, v in q.iterrows()))
