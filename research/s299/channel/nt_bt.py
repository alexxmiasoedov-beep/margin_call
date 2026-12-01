"""Перепроверка 🆕 virtual_NT «первый займ свежего токена» — свой код по scanner.newtoken_rule и research/s12 (стратегия A).
Монета впервые появилась в канале (первый пост t1 ≥ 15.03.2025; архив канала с 20.02.2025), есть перп (не TradFi);
объявление о спотовом листинге Binance («Binance Will List …», «Introducing … on Binance HODLer/Launchpool/Megadrop»)
в пределах ±10 суток от t1; вход — шорт через 24 ч после t1, если последний фандинг (на 8 ч) ≥ −0,1%; 21 сутки, стоп +60%,
выход при фандинге ≤ −0,5%/8 ч два начисления подряд. Варианты: «как s12» (объявление в ±10 сут, даже если оно позже входа)
и «как бот» (объявление известно к моменту входа; ждём до 72 ч). Запуск: python3 -I nt_bt.py"""
import pickle
import re
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, "/home/user/mc_audit"); sys.path.insert(0, "/home/user/mc_audit/r_channel")
import aud  # noqa: E402
from ch import BAR, DAY, H, PREF_BOT, load_channel, stats, ts  # noqa: E402
import an_bt  # noqa: E402

F0 = 1741996800                      # 15.03.2025
strip = lambda s: re.sub(r"^(1000000|100000|10000|1000)", "", s)


def listings():
    """монета → отсортированные времена объявлений о спотовом листинге (все монеты в скобках заголовка, как scanner._listing_coins)."""
    A = pickle.load(open("/home/user/mc_data/s10/ann.pkl", "rb"))
    out = {}
    for a in A.values():
        t = a["title"]
        if re.search(r"^Binance Will List", t) or re.search(r"^Introducing .* on Binance (?:HODLer|Launchpool|Megadrop)", t):
            for c in re.findall(r"\(([A-Z0-9]{1,15})\)", t):
                out.setdefault(c, []).append(a["ts"] / 1000)
    return {c: sorted(v) for c, v in out.items()}


def nt_trade(st, s, i, hold_bars=2016, sl=0.6, fexit=-0.005):
    k = st.k(s)
    if i < 0 or i + hold_bars >= len(k["t"]):
        return None
    t0 = int(k["t"][i]) + BAR; tx = t0 + hold_bars * BAR
    f = st.F.get(s); bars = hold_bars; why_f = False
    if f is not None and len(f):
        f = np.asarray(f); m = (f[:, 0] > t0) & (f[:, 0] <= tx); ff = f[m]
        bad = ff[:, 2] / ff[:, 1] * 8 <= fexit
        two = np.flatnonzero(bad[1:] & bad[:-1])
        if len(two):
            te = int(ff[two[0] + 1, 0]); bars = int(-(-(te - t0) // BAR)); why_f = True      # выход на закрытии свечи начисления
    x = aud.trade(st, s, i, side=-1, tp=None, sl=sl, bars=bars)
    if x is None:
        return None
    if why_f and x["why"] == "время":
        x["why"] = "фандинг"
    return x


def run(st, syms, mode="s12", delay_h=24, late_h=72, win_d=10, guard=True, stale=False):
    G, PT = load_channel()
    ch = {}
    for c, g in G.items():
        ch.setdefault(strip(c), []).append(np.unique(g[:, 0]))
    ch = {k: np.unique(np.concatenate(v)) for k, v in ch.items()}
    L = listings()
    rows, stat = [], dict(first=0, noperp=0, tf=0, nofresh=0, late=0, fund=0, nodata=0)
    for c, tt in ch.items():
        t1 = float(tt[0])
        if t1 < F0:
            continue
        stat["first"] += 1
        s = next((p + c for p in PREF_BOT if p + c in syms), None)
        if s is None:
            stat["noperp"] += 1; continue
        if s in an_bt.TF:
            stat["tf"] += 1; continue
        la = [x for x in L.get(c, []) if abs(x - t1) <= win_d * DAY]
        if not la:
            stat["nofresh"] += 1; continue
        te = t1 + delay_h * H
        known = [x for x in la if x <= te]
        after = None
        if mode == "bot" and not known:
            nxt = [x for x in la if x <= t1 + late_h * H]
            if not nxt:
                stat["late"] += 1; continue                    # объявление вышло позже 72 ч после первого поста — бот не входит
            te = min(nxt)                                       # бот входит, когда объявление появилось (до 72 ч)
        if not known:
            after = (min(la) - (t1 + delay_h * H)) / H
        k = st.k(s)
        Te = int(te // BAR) * BAR if stale else int(-(-te // BAR)) * BAR
        i = aud.idx_close_at(k, Te) if k is not None else -1
        if i < 0:
            stat["nodata"] += 1; continue
        f8 = an_bt.f8_at(st, s, te)
        if guard and f8 is not None and f8 < -0.001:
            stat["fund"] += 1; continue
        x = nt_trade(st, s, i)
        if x is None:
            stat["nodata"] += 1; continue
        rows.append(dict(c=c, s=s, post=t1, T=Te, age=(t1 - k["t"][0]) / DAY, ann_after_h=after, f8=f8, **x))
    return pd.DataFrame(rows).sort_values("T").reset_index(drop=True), stat


if __name__ == "__main__":
    st = aud.Store("P3"); syms = set(st.syms())
    for nm, kw in (("как s12 (объявление в ±10 сут, вход через 24 ч)", dict()),
                   ("как s12, цена входа — открытие свечи с моментом входа (как px в s12)", dict(stale=True)),
                   ("как бот (объявление известно к входу, иначе ждём до 72 ч)", dict(mode="bot")),
                   ("как s12, без фильтра фандинга", dict(guard=False))):
        R, stat = run(st, syms, **kw)
        months = (R["T"].max() - R["T"].min()) / (30.4375 * DAY)
        print(f"{nm}: {stat}")
        print("   " + stats(R.net, R["T"], cut=an_bt.CUT12, label="сделки (половины по 01.10.2025)", months=months)
              + f" | выходы: " + ", ".join(f"{w} {(R.why == w).sum()}" for w in ("стоп", "фандинг", "время")) + f"; сумма {R.net.sum():+.1f}")
        print("   по годам: " + "; ".join(f"{y}: {g.net.mean() * 100:+.1f}% ({len(g)})" for y, g in R.groupby(pd.to_datetime(R["T"], unit="s").dt.year))
              + f" | объявление позже входа: {R.ann_after_h.notna().sum()}" + (f" (через {R.ann_after_h.dropna().round(0).tolist()} ч)" if R.ann_after_h.notna().any() else ""))
        if nm.startswith("как s12 ("):
            R.to_pickle("/home/user/mc_audit/r_channel/nt_trades.pkl")
            print("   сделки: " + ", ".join(f"{c} {ts(T)[:8]} {v * 100:+.0f}%" for c, T, v in R[["c", "T", "net"]].values))
