"""Перепроверка 🇰🇷🆕: листинги к воне на Upbit и Bithumb с 01.10.2024 по своим данным. Новый рынок — первая часовая свеча
(kr_bulk.py, данные с 20.09.2024) не раньше 01.10.2024; точная минута первой сделки — по минутным свечам первого часа.
Правило: у монеты перп Binance, торгующийся не меньше суток → шорт на закрытии 15-мин свечи, в которой открылись торги,
7 сут без тейка, стоп +50%; монета на обеих биржах в пределах 6 ч — одно событие; одна открытая сделка на перп.
Запуск: python3 -I kl_bt.py"""
import glob
import json
import os
import sys
import time
import urllib.parse
import urllib.request

import numpy as np
import pandas as pd

sys.path.insert(0, "/home/user/mc_audit")
import aud  # noqa: E402

D = "/home/user/mc_data/audit"
UA = {"User-Agent": "research-script/1.0"}
API = {"upbit": "https://api.upbit.com", "bithumb": "https://api.bithumb.com"}
SINCE = int(pd.Timestamp("2024-10-01", tz="UTC").timestamp())
DAY, H, BAR = 86400, 3600, 900
STABLE = {"USDT", "USDC", "USDE", "USD1", "USDS", "DAI", "FDUSD", "TUSD", "PYUSD", "RLUSD"}


def to_param(ex, T):
    if ex == "upbit":
        return pd.Timestamp(T, unit="s").strftime("%Y-%m-%dT%H:%M:%SZ")
    return (pd.Timestamp(T, unit="s") + pd.Timedelta(hours=9)).strftime("%Y-%m-%d %H:%M:%S")


def first_minute(ex, m, h0):
    """Первая минута с торгами в часе h0 (минутные свечи есть только у минут со сделками)."""
    for i in range(6):
        try:
            u = f"{API[ex]}/v1/candles/minutes/1?{urllib.parse.urlencode(dict(market=m, to=to_param(ex, h0 + H), count=200))}"
            with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=30) as r:
                j = json.load(r)
            ts = [int(pd.Timestamp(x["candle_date_time_utc"], tz="UTC").timestamp()) for x in j if isinstance(x, dict) and "candle_date_time_utc" in x]
            ts = [t for t in ts if t >= h0]
            return min(ts) if ts else h0
        except Exception:
            time.sleep(1 + 2 * i)
    return h0


def listings():
    p = f"{D}/kl_listings.json"
    if os.path.exists(p):
        return json.load(open(p))
    out = []
    for ex in API:
        for f in sorted(glob.glob(f"{D}/kr1h/{ex}/KRW-*.npz")):
            z = np.load(f)
            if not len(z["t"]) or int(z["t"][0]) < SINCE:
                continue
            m = os.path.basename(f)[:-4]
            t = first_minute(ex, m, int(z["t"][0])); time.sleep(0.15)
            out.append(dict(ex=ex, market=m, base=m[4:], t=t))
    json.dump(out, open(p, "w"))
    return out


def main():
    L = [x for x in listings() if x["base"] not in STABLE]
    print("новых рынков к воне с 01.10.2024:", {ex: sum(x["ex"] == ex for x in L) for ex in API}, flush=True)
    ev = []
    for x in sorted(L, key=lambda x: x["t"]):
        prev = [e for e in ev if e["base"] == x["base"]]
        if prev and x["t"] - prev[-1]["t"] < 6 * H:
            prev[-1]["both"] = True
            continue
        ev.append(dict(x, both=False, second=bool(prev)))
    st = aud.Store("P3"); perps = set(st.syms())
    out, busy = [], {}
    why = {"нет перпа": 0, "перп моложе суток": 0, "нет свечей": 0, "сделка ещё открыта": 0}
    for e in ev:
        s = next((p + e["base"] for p in ("", "1000", "10000", "100000", "1000000") if p + e["base"] in perps), None)
        k = st.k(s) if s else None
        if k is None:
            why["нет перпа"] += 1; continue
        if k["t"][0] > e["t"] - DAY:
            why["перп моложе суток"] += 1; continue
        j = int(np.searchsorted(k["t"], e["t"], "right")) - 1
        if j < 8 or k["t"][j] < e["t"] - BAR:
            why["нет свечей"] += 1; continue
        T = int(k["t"][j]) + BAR
        if busy.get(s, 0) > T:
            why["сделка ещё открыта"] += 1; continue
        d = dict(e, s=s, T=T)
        for nm, kw in (("J", dict(sl=0.50, bars=672)), ("J25", dict(sl=0.25, bars=672)), ("J48", dict(sl=0.50, bars=192))):
            x = aud.trade(st, s, j, side=-1, tp=None, **kw)
            d[nm] = x["net"] if x else np.nan
            if nm == "J":
                d["why"] = x["why"] if x else None; d["fund"] = x["fund"] if x else np.nan
                if x:
                    busy[s] = x["t1"]
        pl = []
        for dd in (14, 28, 42):
            jj = aud.idx_close_at(k, T - dd * DAY)
            if jj >= 96:
                y = aud.trade(st, s, jj, side=-1, tp=None, sl=0.50, bars=672)
                if y:
                    pl.append(y["net"])
        d["J_pl"] = np.mean(pl) if pl else np.nan
        out.append(d)
    R = pd.DataFrame(out)
    R.to_pickle(f"{D}/kl_trades.pkl")
    print("событий", len(ev), "| отсев:", why, flush=True)
    x = R[R.J.notna()]
    s = aud.tstat(x.J, x["T"]); e = aud.tstat((x.J - x.J_pl).dropna(), x["T"][(x.J - x.J_pl).notna()]); med = x["T"].median()
    print(f"🇰🇷🆕 7 сут, стоп 50%: {s['m']:+.2%} (t по неделям {s['t']:+.1f}, обычный {s['t_iid']:+.1f}, n {s['n']}, {s['n'] / 24.3:.1f} в мес.); "
          f"в плюсе {np.mean(x.J > 0):.0%}; половины {x[x['T'] <= med].J.mean():+.2%} / {x[x['T'] > med].J.mean():+.2%}; "
          f"сверх плацебо той же монеты {e['m']:+.2%} (t {e['t']:+.1f}); стопов {np.mean(x.why == 'стоп'):.0%}; фандинг {x.fund.mean():+.2%}")
    print(f"   стоп 25%: {x.J25.mean():+.2%}; 48 ч: {x.J48.mean():+.2%}; по биржам: " +
          ", ".join(f"{ex} {g.J.mean():+.2%} ({len(g)})" for ex, g in x.groupby("ex")))


if __name__ == "__main__":
    main()
