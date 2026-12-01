"""Перепроверка ↩️ virtual_RP и ↩️⁷ virtual_RP7 — свой код по правилу scanner.repay_rule.
Пост монеты в свече [T − 15 мин, T): серия в канале (разрывы ≤ 30 мин) ≥ 6 ч; REP ≥ 2 × max(REP поста часовой давности, 1)
и прирост ≥ 20 тыс. $ (пост часовой давности — последний не позже ts − 60 мин, не старше 75 мин); пост — первый за час
«всплеск» (×1,5 и +10 тыс. $ при серии ≥ 2 ч; час — от прошлого такого поста); перп с ≥ 97 свечами; |c(T)/c(T − 24 ч) − 1| ≥ 10%
→ шорт на закрытии свечи T: тейк 10 / стоп 25 / 48 ч (↩️) или 168 ч (↩️⁷). По перпу: прежняя сделка закрыта и ≥ 24 ч с её входа.
Вариант "bot": цепочка всплесков считается только по окну постов 10 ч (как scanner.repay_rule). Запуск: python3 -I rp_bt.py"""
import bisect
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, "/home/user/mc_audit"); sys.path.insert(0, "/home/user/mc_audit/r_channel")
import aud  # noqa: E402
from ch import BAR, CUT_S9, DAY, H, load_channel, perp_of, stats, ts  # noqa: E402


def chain_signals(g):
    """Посты-сигналы по всей истории монеты: (ts, run_h, x, dr). Цепочка «первый всплеск за час» — по всей серии."""
    tt, rep = g[:, 0], g[:, 2]
    n = len(tt)
    brk = np.r_[True, np.diff(tt) > 1800]
    start = tt[np.maximum.accumulate(np.where(brk, np.arange(n), 0))]       # начало серии для каждого поста
    k = np.searchsorted(tt, tt - 3600, "right") - 1
    ok = (k >= 0)
    kk = np.maximum(k, 0)
    ok &= (tt - tt[kk] <= 75 * 60) & (tt - start >= 2 * H)
    r1 = np.maximum(rep[kk], 1.0)
    jump = ok & (rep >= 1.5 * r1) & (rep - rep[kk] >= 10e3)
    out, last = [], -1e18
    for i in np.flatnonzero(jump):
        if tt[i] - last < 3600:
            continue
        last = tt[i]
        run = (tt[i] - start[i]) / H
        if run >= 6 and rep[i] >= 2 * r1[i] and rep[i] - rep[kk[i]] >= 20e3:
            out.append((float(tt[i]), run, rep[i] / r1[i], rep[i] - rep[kk[i]]))
    return out


def bot_hit(g, T, PT, depth_h=10.0):
    """Точная эмуляция scanner.repay_rule для одной монеты на свече T: посты канала в окне [граница, T), где граница —
    время самого старого поста канала, который бот получил (первый пост канала не позже T + 60 − depth_h). Возвращает
    (ts, run_h) первого попадания или None."""
    now = T + 60
    lo_all = np.searchsorted(PT, now - depth_h * H, "left") - 1          # последний пост канала старше окна — он тоже в выборке
    t_lo = PT[max(lo_all, 0)]
    tt, rep = g[:, 0], g[:, 2]
    a, b = np.searchsorted(tt, t_lo, "left"), np.searchsorted(tt, T, "left")
    times = tt[a:b].tolist(); rp = rep[a:b].tolist()
    if not times or times[-1] < T - 900:
        return None
    start = times[0]; last_jump = -1e18
    for i, t_ in enumerate(times):
        if i and t_ - times[i - 1] > 1800:
            start = t_
        k = bisect.bisect_right(times, t_ - 3600) - 1
        if t_ - start < 2 * 3600 or k < 0 or t_ - times[k] > 75 * 60:
            continue
        r, r1 = rp[i], rp[k]
        if r < 1.5 * max(r1, 1.0) or r - r1 < 10e3:
            continue
        if t_ - last_jump < 3600:
            continue
        last_jump = t_
        run_h = (t_ - start) / 3600
        if t_ >= T - 900 and run_h >= 6.0 and r >= 2.0 * max(r1, 1.0) and r - r1 >= 20e3:
            return (t_, run_h)
    return None


def candidates_bot(g, PT, depth_h=10.0):
    """Свечи T, где scanner.repay_rule дал бы попадание (до проверки цены). Сначала грубый отбор: в свече есть пост
    с REP ≥ 2 × REP часовой давности и +20 тыс. $ (необходимое условие), потом точная эмуляция окна."""
    tt, rep = g[:, 0], g[:, 2]
    k = np.searchsorted(tt, tt - 3600, "right") - 1
    kk = np.maximum(k, 0)
    need = (k >= 0) & (tt - tt[kk] <= 75 * 60) & (rep >= 2 * np.maximum(rep[kk], 1.0)) & (rep - rep[kk] >= 20e3)
    Ts = sorted({(int(x) // BAR + 1) * BAR for x in tt[need]})
    out = []
    for T in Ts:
        h = bot_hit(g, T, PT, depth_h)
        if h:
            out.append((h[0], h[1], T))
    return out


def run(G, PT, st, syms, mode="chain", tp=0.10, sl=0.25, bars=192, shift=0, mv_min=0.10, depth_h=10.0, need97=True):
    rows = []
    for coin, g in G.items():
        s = perp_of(coin, syms)
        if s is None:
            continue
        if mode == "chain":
            sig = [(t_, run_h, (int(t_) // BAR + 1) * BAR) for t_, run_h, _, _ in chain_signals(g)]
        else:
            sig = candidates_bot(g, PT, depth_h)
        if not sig:
            continue
        k = st.k(s)
        if k is None:
            continue
        seen, last_in, last_out = set(), -1e18, -1e18
        for t_, run_h, T in sig:
            if T in seen:
                continue
            seen.add(T)
            i = aud.idx_close_at(k, T)
            if i < (96 if need97 else 0) or i < 96:
                continue
            mv = k["c"][i] / k["c"][i - 96] - 1
            if abs(mv) < mv_min:
                continue
            if T - last_in < DAY or T < last_out:
                continue
            x = aud.trade(st, s, i + shift, side=-1, tp=tp, sl=sl, bars=bars)
            if x is None:
                continue
            last_in, last_out = T, x["t1"]
            rows.append(dict(s=s, T=T, post=t_, run_h=run_h, mv=mv, **x))
        if s != "BTC":
            st.drop(s)
    return pd.DataFrame(rows).sort_values("T").reset_index(drop=True)


if __name__ == "__main__":
    G, PT = load_channel()
    st = aud.Store("P3"); syms = set(st.syms())
    for mode in ("chain", "bot"):
        print(f"--- цепочка всплесков: {'по всей серии (как в описании s9)' if mode == 'chain' else 'по окну постов 10 ч (как в боте)'}")
        for nm, kw in (("↩️ 10/25/48 ч", dict(bars=192)), ("↩️⁷ 10/25/168 ч", dict(bars=672))):
            R = run(G, PT, st, syms, mode=mode, **kw)
            R.to_pickle(f"/home/user/mc_audit/r_channel/rp_{mode}_{kw['bars']}.pkl")
            months = (R["T"].max() - R["T"].min()) / (30.4375 * DAY)
            print(f"  входы {ts(R['T'].min())} — {ts(R['T'].max())}")
            print("  " + stats(R.net, R["T"], cut=CUT_S9, label=nm + " (половины по 01.12.2025)", months=months))
            print("  " + stats(R.net, R["T"], label=nm + " (половины по медиане)", months=months))
            print(f"    выходы: " + ", ".join(f"{w} {(R.why == w).mean():.0%}" for w in ("тейк", "стоп", "время"))
                  + f"; после роста {R.net[R.mv > 0].mean() * 100:+.2f}% ({(R.mv > 0).sum()}), после падения {R.net[R.mv < 0].mean() * 100:+.2f}% ({(R.mv < 0).sum()})")
