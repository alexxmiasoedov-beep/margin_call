"""Перепроверка 🏦 virtual_BF «фактор займа» и 🏦³ — свой код по scanner.borrow_factor_rule / bf_pick.
Каждый день T = 01:00 UTC: число постов канала с монетой за 7 суток до 00:00; по убыванию числа постов (при равенстве — по
имени) идём по монетам: перп Binance (scanner._fut_sym), старше 30 суток, ≥ 673 закрытых свечей, объём за 672 свечи / 7 ≥ 10 млн $,
последний фандинг (на 8 ч) не ниже −0,1% → первые 10; из них 5 с наибольшей волатильностью (σ 15-мин лог-доходностей × √96)
→ шорт на закрытии свечи T, 7 суток, без тейка, стоп +100% (🏦) / +300% (🏦³) / без стопа. Одна открытая сделка на перп.
Запуск: python3 -I bf_bt.py"""
import pickle
import re
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, "/home/user/mc_audit"); sys.path.insert(0, "/home/user/mc_audit/r_channel")
import aud  # noqa: E402
from ch import BAR, CUT_S9, DAY, H, PREF_BOT, load_channel, stats, ts  # noqa: E402

T_FIRST, T_LAST = 1741568400, 1759453200 + 365 * DAY      # 10.03.2025 01:00 … 03.10.2026 01:00
T_LAST = 1790989200                                        # 03.10.2026 01:00 UTC
strip = lambda s: re.sub(r"^(1000000|100000|10000|1000)", "", s)


def load():
    G, PT = load_channel()
    P = pickle.load(open("/home/user/mc_audit/r_channel/bf_panel.pkl", "rb"))
    ch = {c: np.unique(g[:, 0]) for c, g in G.items()}
    return G, np.sort(PT), P, ch


def at(P, s, T):
    """Строка панели перпа s на момент T или None."""
    p = P.get(s)
    if p is None:
        return None
    j = int(np.searchsorted(p["T"], T))
    if j >= len(p["T"]) or p["T"][j] != T:
        return None
    return dict(age_d=p["age_d"][j], n=p["n"][j], v7=p["v7"][j], vol=p["vol"][j], f8=p["f8"][j], f8_next=p["f8_next"][j], px=p["px"][j])


def pick_bot(T, ch, P, age_d=30.0, vmin=10e6, fmin=-0.001, top=10, keep=5, fund="f8", look_d=7, need=673):
    """Выбор как scanner.bf_pick. Возвращает (топ-10, выбранные 5): списки (монета, перп, постов, v7, vol, f8)."""
    day0 = T - H; lo = day0 - look_d * DAY
    cnt = {}
    for c, tt in ch.items():
        n = int(np.searchsorted(tt, day0, "left") - np.searchsorted(tt, lo, "left"))
        if n > 0:
            cnt[c] = n
    out = []
    for c in sorted(cnt, key=lambda c: (-cnt[c], c)):
        s = next((p + c for p in PREF_BOT if p + c in P), None)
        if s is None:
            continue
        r = at(P, s, T)
        if r is None or r["age_d"] < age_d - 1e-9 or r["n"] < need or not np.isfinite(r["v7"]):
            continue
        if r["v7"] < vmin:
            continue
        f8 = r[fund]
        if np.isfinite(f8) and f8 < fmin:
            continue
        out.append((c, s, cnt[c], r["v7"], r["vol"], f8))
        if len(out) == top:
            break
    return out, sorted(out, key=lambda x: -x[4])[:keep]


def btc_leg(st, t0, t1):
    k = st.k("BTC")
    i = aud.idx_close_at(k, t0)
    n = int((t1 - t0) // BAR)
    x = aud.trade(st, "BTC", i, side=+1, tp=None, sl=None, bars=n) if i >= 0 and n > 0 else None
    return x["net"] if x else np.nan


def journal(days, st, sl=1.0, regap=0, delist="last", hold=672):
    """days: {T: [перпы]}. Одна открытая сделка на перп; после выхода по времени повторный вход не раньше t1 + regap
    (бот: правило идёт раньше virt_manage — сделка, открытая в 01:00 дня D, в 01:00 дня D+7 ещё открыта → regap = 1 с).
    delist="last": если свечей на весь срок нет из-за делистинга — выход по закрытию последней свечи перпа."""
    busy, rows = {}, []
    for T in sorted(days):
        for s in days[T]:
            if busy.get(s, 0) > T:
                continue
            k = st.k(s)
            i = aud.idx_close_at(k, T)
            if i < 0:
                continue
            n = hold
            x = aud.trade(st, s, i, side=-1, tp=None, sl=sl, bars=n)
            cut = False
            if x is None:
                rest = len(k["t"]) - 1 - i
                if delist == "last" and 0 < rest < hold and k["t"][-1] < st.k("BTC")["t"][-1] - DAY:
                    x = aud.trade(st, s, i, side=-1, tp=None, sl=sl, bars=rest); cut = True
                if x is None:
                    continue
            busy[s] = x["t1"] + (regap if x["why"] == "время" and not cut else 0)
            rows.append(dict(s=s, T=T, cut=cut, hedge=btc_leg(st, x["t0"], x["t1"]), **x))
    R = pd.DataFrame(rows)
    R["h"] = R.net + R.hedge
    return R


def show(R, name):
    days = (R["T"].max() - R["T"].min()) / DAY
    months = days / 30.4375
    print(f"{name}: сделок {len(R)} ({len(R) / days * 7:.1f} в неделю), стопов {(R.why == 'стоп').sum()}, оборванных делистингом {int(R.cut.sum())}")
    print("   " + stats(R.net, R["T"], cut=CUT_S9, label="шорт", months=months) + f" | сумма {R.net.sum():+.1f} USDT (1 × 1)")
    print("   " + stats(R.h, R["T"], cut=CUT_S9, label="шорт + лонг BTC", months=months)
          + f" | сумма {R.h.sum():+.1f} USDT (половины {R.h[R['T'] < CUT_S9].sum():+.1f} / {R.h[R['T'] >= CUT_S9].sum():+.1f})")


if __name__ == "__main__":
    G, PT, P, ch = load()
    st = aud.Store("P3")
    TT = np.arange(T_FIRST, T_LAST + 1, DAY, dtype=np.int64)
    sel = {int(T): pick_bot(int(T), ch, P) for T in TT}
    pickle.dump(sel, open("/home/user/mc_audit/r_channel/bf_sel_bot.pkl", "wb"))
    days = {T: [x[1] for x in v[1]] for T, v in sel.items()}
    print(f"наборов {len(days)}; дней с 10 монетами в топе {sum(len(v[0]) == 10 for v in sel.values())}, с 5 выбранными {sum(len(v[1]) == 5 for v in sel.values())}")
    for nm, kw in (("A. правило бота, без стопа, повтор сразу через 7 сут (как в s10/s13)", dict(sl=None)),
                   ("B. правило бота, стоп +100%, повтор сразу", dict(sl=1.0)),
                   ("C. правило бота, стоп +300%, повтор сразу", dict(sl=3.0)),
                   ("D. правило бота, стоп +100%, повтор на 8-е сутки (как работает бот)", dict(sl=1.0, regap=1)),
                   ("E. правило бота, стоп +300%, повтор на 8-е сутки", dict(sl=3.0, regap=1)),
                   ("F. правило бота, без стопа, повтор на 8-е сутки", dict(sl=None, regap=1))):
        R = journal(days, st, **kw)
        R.to_pickle(f"/home/user/mc_audit/r_channel/bf_{nm[0]}.pkl")
        show(R, nm)
