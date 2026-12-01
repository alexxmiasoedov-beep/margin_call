"""Перепроверка 📢 virtual_AN «объявления Binance» — свой код по scanner.announce_rule и research/s12 (стратегия B).
Событие: объявление «Monitoring Tag … Include …», «Binance Will Delist … on <дата>» (спот), «… Futures Will Delist … XXXUSDT»
(с 01.10.2024). Монеты из заголовка → перп (scanner._fut_sym), без TradFi (s12/perp_kind.pkl). Вход — шорт на закрытии
15-мин свечи: «как в s12» — первая граница не раньше чем через 15 мин после публикации; «как бот» — первая граница после
публикации. Последний начисленный фандинг (на 8 ч) не ниже −0,1%. 7 суток, стоп +25%, без тейка; одна открытая сделка на перп.
Если перп снят раньше 7 суток — выход по последней свече (расчёт). Запуск: python3 -I an_bt.py"""
import pickle
import re
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, "/home/user/mc_audit"); sys.path.insert(0, "/home/user/mc_audit/r_channel")
import aud  # noqa: E402
from ch import BAR, DAY, H, PREF_BOT, stats, ts  # noqa: E402

CUT12 = 1759276800                       # 01.10.2025 — граница половин в s12
KIND = pickle.load(open("/home/user/mc_data/s12/perp_kind.pkl", "rb"))
TF = KIND["tradfi"] | {"BZ", "CL", "COPPER", "NATGAS", "XAG", "XPD", "XPT", "XAU", "GIGADEV", "POPMART", "QNTX", "SPCX", "USDBRL"}


def ann_events():
    A = pickle.load(open("/home/user/mc_data/s10/ann.pkl", "rb"))
    ev = []
    for a in A.values():
        if not a["ts"] or a["ts"] < 1727740800000:
            continue
        t, t0 = a["title"], a["ts"] / 1000
        if re.search(r"Monitoring Tag", t) and re.search(r"Include", t):
            m = re.search(r"Include (.+?) on \d", t) or re.search(r"Include (.+)$", t)
            if m:
                ev += [("MT", c.strip(), t0, t) for c in re.split(r",|&| and ", m.group(1)) if c.strip()]
        elif re.search(r"^Binance Will Delist", t):
            m = re.search(r"Delist (.+?) on \d", t)
            if m:
                ev += [("DL", c.strip(), t0, t) for c in re.split(r",|&| and ", m.group(1)) if c.strip()]
        elif re.search(r"Futures Will Delist", t):
            ev += [("FD", c, t0, t) for c in sorted(set(re.findall(r"\b([A-Z0-9]{2,20})USDT\b", t)))]
    return sorted(ev, key=lambda x: x[2])


def f8_at(st, s, t):
    f = st.F.get(s)
    if f is None or not len(f):
        return None
    f = np.asarray(f)
    k = int(np.searchsorted(f[:, 0], t, "right")) - 1
    return float(f[k, 2] / f[k, 1] * 8) if k >= 0 else None


def run(st, syms, delay_m=15, sl=0.25, bars=672, guard=True, tf=True, END=None):
    ev = ann_events()
    rows, stat = [], dict(ev=len(ev), noperp=0, tf=0, dead=0, fund=0, busy=0, end=0)
    busy = {}
    for kind, c, t0, title in ev:
        s = next((p + c for p in PREF_BOT if p + c in syms), None)
        if s is None:
            stat["noperp"] += 1; continue
        if tf and s in TF:
            stat["tf"] += 1; continue
        te = int((t0 + delay_m * 60) // BAR + 1) * BAR
        if te >= END - DAY:
            stat["end"] += 1; continue
        k = st.k(s)
        i = aud.idx_close_at(k, te) if k is not None else -1
        if i < 0:
            stat["dead"] += 1; continue                       # перп в этот момент не торгуется (ещё нет или уже снят)
        f8 = f8_at(st, s, te)
        if guard and f8 is not None and f8 < -0.001:
            stat["fund"] += 1; continue
        if busy.get(s, 0) > te:
            stat["busy"] += 1; continue
        rest = len(k["t"]) - 1 - i
        cut = rest < bars and k["t"][-1] + BAR < END - DAY     # перп снят раньше срока — выход по последней свече
        if rest <= 0:
            stat["dead"] += 1; continue
        x = aud.trade(st, s, i, side=-1, tp=None, sl=sl, bars=min(bars, rest) if cut else bars)
        if x is None:
            stat["end"] += 1; continue
        busy[s] = x["t1"]
        rows.append(dict(kind=kind, s=s, ts=t0, T=te, cut=cut, f8=f8, **x))
    return pd.DataFrame(rows), stat


if __name__ == "__main__":
    st = aud.Store("P3"); syms = set(st.syms()); END = int(st.k("BTC")["t"][-1]) + BAR
    for nm, kw in (("как в s12: вход через 15–30 мин, стоп +25%, 7 сут", dict()),
                   ("как бот: вход на первой границе после публикации (0–15 мин)", dict(delay_m=0)),
                   ("вход через 60–75 мин", dict(delay_m=60)),
                   ("как в s12, без фильтра фандинга", dict(guard=False))):
        R, stat = run(st, syms, END=END, **kw)
        months = (R["T"].max() - R["T"].min()) / (30.4375 * DAY)
        print(f"{nm}: событий {stat['ev']}, без перпа {stat['noperp']}, TradFi {stat['tf']}, перп не торгуется {stat['dead']}, фандинг < −0,1% {stat['fund']}, "
              f"занята {stat['busy']}, конец данных {stat['end']}")
        print("   " + stats(R.net, R["T"], cut=CUT12, label="сделки (половины по 01.10.2025)", months=months)
              + f" | стопов {(R.why == 'стоп').mean():.0%}, оборвано делистингом {int(R.cut.sum())}, сумма {R.net.sum():+.1f}")
        print("   по типам: " + "; ".join(f"{k}: {g.net.mean() * 100:+.1f}% ({len(g)}, в плюсе {(g.net > 0).mean():.0%})" for k, g in R.groupby("kind"))
              + " | по годам: " + "; ".join(f"{y}: {g.net.mean() * 100:+.1f}% ({len(g)})" for y, g in R.groupby(pd.to_datetime(R["T"], unit="s").dt.year)))
        if nm.startswith("как в s12:"):
            R.to_pickle("/home/user/mc_audit/r_channel/an_trades.pkl")
