"""Перепроверка 🅱️ virtual_BL «листинг спота Binance при живом фьючерсе» — свой код по scanner.spot_listing_rule и s22.
Объявления Binance (s10/ann.pkl) без «Alpha» и «Futures» в заголовке трёх семейств: «Will List», HODLer Airdrops / Launchpool /
Megadrop, «Will Add … Margin» / «Binance Adds … Margin». Монеты — в скобках заголовка. Первое объявление о монете за 30 суток
(от первого в серии); перп USDT-M торгуется ≥ суток до публикации (иначе серия начата, сделки нет) → шорт на закрытии
ближайшего часа после публикации, 30 суток без тейка, стоп +50%. Запуск: python3 -I bl_bt.py"""
import pickle
import re
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, "/home/user/mc_audit"); sys.path.insert(0, "/home/user/mc_audit/r_channel")
import aud  # noqa: E402
from ch import BAR, CUT_S9, DAY, H, PREF_BOT, RW_STABLE, stats, ts  # noqa: E402

FAM = (("list", r"\bWill List\b"), ("hodler", r"HODLer Airdrops|Launchpool|Megadrop"),
       ("margin", r"Will Add .*\bMargin\b|^Binance Adds .*\bMargin\b"))
BL_SKIP = RW_STABLE | {"BTCDOM", "DEFI", "XAU", "XAG", "XPT", "XPD", "PAXG", "XAUT", "COPPER", "CL", "BZ", "AAPL", "AMD", "AMZN",
                       "COIN", "CRCL", "GOOGL", "HOOD", "INTC", "META", "MSFT", "MSTR", "NVDA", "PLTR", "QQQ", "SPY", "TSLA"}
T_MIN = 1727744400 + DAY          # 02.10.2024 01:00 — как в прошлом расчёте (первые сутки сетки не берутся)


def family(title):
    if "Alpha" in title or "Futures" in title:
        return None
    return next((k for k, p in FAM if re.search(p, title)), None)


def events(st, syms, first_d=30, age_d=1.0):
    A = pickle.load(open("/home/user/mc_data/s10/ann.pkl", "rb"))
    raw = []
    for a in A.values():
        t0 = a["ts"] / 1000; fam = family(a["title"])
        if fam is None or t0 < T_MIN:
            continue
        for c in re.findall(r"\(([^()\s,]{1,20})\)", a["title"]):
            raw.append((c, t0, fam, a["title"]))
    raw.sort(key=lambda x: x[1])
    first, out, nofut, young = {}, [], [], []
    for c, t0, fam, title in raw:
        if c in first and t0 - first[c] < first_d * DAY:
            continue                                   # не первое объявление о монете за 30 суток (от первого в серии)
        first[c] = t0
        if c in BL_SKIP:
            continue
        s = next((p + c for p in PREF_BOT if p + c in syms), None)
        if s is None:
            nofut.append((c, t0)); continue
        k = st.k(s)
        if k is None or k["t"][0] > t0 - age_d * DAY or k["t"][-1] + BAR < t0:
            young.append((c, t0, None if k is None else (t0 - k["t"][0]) / DAY)); continue
        out.append(dict(c=c, s=s, ts=t0, T=int(t0 // H + 1) * H, fam=fam, title=title, age=(t0 - k["t"][0]) / DAY))
    return pd.DataFrame(out), nofut, young


def trades(st, E, sl=0.5, bars=2880, shift=0, tp=None):
    rows = []
    for e in E.itertuples():
        k = st.k(e.s)
        i = aud.idx_close_at(k, e.T)
        if i < 0:
            continue
        x = aud.trade(st, e.s, i + shift, side=-1, tp=tp, sl=sl, bars=bars)
        if x is None:
            continue
        rows.append(dict(s=e.s, T=e.T, fam=e.fam, age=e.age, **x))
    return pd.DataFrame(rows)


if __name__ == "__main__":
    st = aud.Store("P3"); syms = set(st.syms())
    E, nofut, young = events(st, syms)
    E.to_pickle("/home/user/mc_audit/r_channel/bl_events.pkl")
    yr = pd.to_datetime(E["T"], unit="s").dt.year.value_counts().sort_index().to_dict()
    print(f"событий (первое за 30 сут, перп ≥ суток): {len(E)}; по годам {yr}; первое объявление {E.fam.value_counts().to_dict()}; "
          f"медиана возраста перпа {E.age.median():.0f} сут; дат {pd.to_datetime(E['T'], unit='s').dt.date.nunique()}")
    print(f"  {ts(E['T'].min())} — {ts(E['T'].max())}; без перпа {len(nofut)}, перп моложе суток/не торгуется {len(young)}")
    for nm, kw in (("30 сут, стоп +50%", dict()), ("7 сут, стоп +50%", dict(bars=672)), ("30 сут, стоп +100%", dict(sl=1.0)),
                   ("30 сут, стоп +50%, вход на 15 мин позже", dict(shift=1)), ("30 сут, стоп +50%, вход на 1 ч позже", dict(shift=4)),
                   ("30 сут, стоп +50%, вход через 24 ч", dict(shift=96))):
        R = trades(st, E, **kw)
        months = (R["T"].max() - R["T"].min()) / (30.4375 * DAY)
        print(stats(R.net, R["T"], cut=CUT_S9, label=nm, months=months) + f" | стопов {(R.why == 'стоп').mean():.0%}")
        if nm == "30 сут, стоп +50%":
            R.to_pickle("/home/user/mc_audit/r_channel/bl_trades.pkl")
            d = pd.Series(R.net.values, index=pd.to_datetime(R["T"], unit="s").dt.date)
            g = d.groupby(level=0).mean()
            print(f"   t по дням (как в прошлом расчёте): {g.mean() / g.std() * np.sqrt(len(g)):+.2f}, дней {len(g)}; "
                  f"перпу ≤ 30 сут: {R.net[R.age <= 30].mean() * 100:+.2f}% ({(R.age <= 30).sum()}), > 30 сут: {R.net[R.age > 30].mean() * 100:+.2f}% ({(R.age > 30).sum()})")
            print(f"   цена {R.price.mean() * 100:+.2f}%, фандинг {R.fund.mean() * 100:+.2f}%; последний вход {ts(R['T'].max())}")
