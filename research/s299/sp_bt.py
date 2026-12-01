"""Перепроверка 🛒 и 🛒⁸: независимый бэктест (свои пампы, свои обороты спота, свой движок сделок).
Памп: свеча j — есть база i из [j−8, j−1], спокойная (|c[i]/c[i−8] − 1| ≤ 5%), и max(h[i+1…j]) ≥ 1,15·c[i]; первая такая
свеча за 24 ч; перп торгуется ≥ суток. Доля спота: оборот пары XXXUSDT за последний полный час по часам (H = ⌊T/3600⌋·3600,
час [H − 1 ч, H)) к сумме со фьючерсом; ≥ 26% → шорт по закрытию свечи j. Спот — data-api.binance.vision (кэш audit/spot_hour.jsonl).
Запуск: python3 -I sp_bt.py P3"""
import json
import os
import re
import sys
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd

sys.path.insert(0, "/home/user/mc_audit")
import aud  # noqa: E402

D = "/home/user/mc_data/audit"
CACHE = f"{D}/spot_hour.jsonl"
UA = {"User-Agent": "research-script/1.0"}
DAY, H, BAR = 86400, 3600, 900
PER = {"P1": ("2020-10-01", "2022-10-01", 24.0), "P2": ("2022-10-01", "2024-10-01", 24.0), "P3": ("2024-10-01", "2026-10-18", 24.5)}
_w = threading.Lock()


def ts(s):
    return int(pd.Timestamp(s, tz="UTC").timestamp())


def pumps(k):
    """Индексы свечей-пампов (первая за 24 ч)."""
    t, c, h, qv = k["t"], k["c"], k["h"], k["qv"]
    n = len(t)
    out, last_t = [], -10 ** 18
    for j in range(96, n):
        if t[j] - last_t < 96 * BAR or qv[j] <= 0:
            continue
        if t[j] - t[j - 16] != 16 * BAR:                       # разрыв сетки в окне — пропуск
            continue
        ok = False
        for i in range(j - 8, j):
            if abs(c[i] / c[i - 8] - 1) <= 0.05 and h[i + 1:j + 1].max() >= c[i] * 1.15:
                ok = True; break
        if ok:
            out.append(j); last_t = t[j]
    return out


def spot_get(sym, start):
    url = f"https://data-api.binance.vision/api/v3/klines?symbol={sym}&interval=1h&startTime={start * 1000}&limit=1"
    for i in range(6):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
                j = json.load(r)
            if isinstance(j, list):
                if j and int(j[0][0]) // 1000 == start:
                    return float(j[0][7])
                return 0.0
            raise ValueError("не список")
        except urllib.error.HTTPError as e:
            if e.code == 400:
                return None                                     # пары нет
            time.sleep(1 + 2 * i)
        except Exception:
            time.sleep(1 + 2 * i)
    raise RuntimeError(url)


def main(per):
    st = aud.Store(per)
    a0, a1, mo = ts(PER[per][0]), ts(PER[per][1]), PER[per][2]
    ev = []
    for s in st.syms():
        k = st.k(s)
        if k is None or len(k["t"]) < 200:
            continue
        # быстрый отсев: за период нет свечи с ростом максимума к закрытию 2 ч назад ≥ 15% — пампов нет
        for j in pumps_fast(k):
            T = int(k["t"][j]) + BAR
            if not a0 <= T < a1:
                continue
            Hh = T // H * H
            m = (k["t"] >= Hh - H) & (k["t"] < Hh)
            ev.append(dict(s=s, j=j, T=T, Hh=Hh, fut=float(k["qv"][m].sum())))
    E = pd.DataFrame(ev)
    print(per, "пампов:", len(E), "монет", E.s.nunique(), f"({len(E) / mo:.0f} в мес.)", flush=True)
    done = {}
    if os.path.exists(CACHE):
        for ln in open(CACHE):
            d = json.loads(ln); done[(d["s"], d["h"])] = d["v"]
    fo = open(CACHE, "a")

    def job(a):
        s, h0 = a
        if (s, h0) in done:
            return
        v = spot_get(f"{s}USDT", h0)
        if v is None:
            b = re.sub(r"^(1000000|100000|10000|1000)", "", s)
            v = spot_get(f"{b}USDT", h0) if b != s else None
        with _w:
            fo.write(json.dumps(dict(s=s, h=h0, v=v)) + "\n"); fo.flush()
        done[(s, h0)] = v

    jobs = sorted({(r.s, int(r.Hh - H)) for r in E.itertuples()})
    with ThreadPoolExecutor(8) as ex:
        list(ex.map(job, jobs))
    E["spot"] = [done.get((r.s, int(r.Hh - H))) for r in E.itertuples()]
    E["share"] = [np.nan if v is None or v != v else v / max(v + f, 1.0) for v, f in zip(E.spot, E.fut)]
    out = []
    for r in E.itertuples():
        d = r._asdict()
        for nm, kw in (("J", dict(tp=0.10, sl=0.25, bars=192)), ("A8", dict(tp=None, sl=0.10, bars=32))):
            x = aud.trade(st, r.s, r.j, side=-1, **kw)
            d[nm] = x["net"] if x else np.nan
            d[nm + "_why"] = x["why"] if x else None
            pl = []
            for dd in (7, 14, 21):
                jj = aud.idx_close_at(st.k(r.s), r.T - dd * DAY)
                if jj >= 96:
                    y = aud.trade(st, r.s, jj, side=-1, **kw)
                    if y:
                        pl.append(y["net"])
            d[nm + "_pl"] = np.mean(pl) if pl else np.nan
        out.append(d)
    R = pd.DataFrame(out)
    R.to_pickle(f"{D}/sp_trades_{per}.pkl")
    report(per, R)


def pumps_fast(k):
    """То же, что pumps(), но сначала грубый отсев свечей-кандидатов векторно."""
    t, c, h, qv = k["t"], k["c"], k["h"], k["qv"]
    n = len(t)
    if n < 100:
        return []
    cand = np.zeros(n, bool)
    cmin = pd.Series(c).rolling(9, min_periods=9).min().shift(0).values     # минимум закрытий свечей j−8…j
    hmax = pd.Series(h).rolling(8, min_periods=1).max().values             # максимум high свечей j−7…j
    cand[9:] = hmax[9:] >= 1.15 * np.nan_to_num(pd.Series(c).rolling(8, min_periods=8).min().shift(1).values[9:], nan=np.inf)
    out, last_t = [], -10 ** 18
    for j in np.flatnonzero(cand):
        if j < 96 or t[j] - last_t < 96 * BAR or qv[j] <= 0 or t[j] - t[j - 16] != 16 * BAR:
            continue
        for i in range(j - 8, j):
            if abs(c[i] / c[i - 8] - 1) <= 0.05 and h[i + 1:j + 1].max() >= c[i] * 1.15:
                out.append(int(j)); last_t = t[j]; break
    return out


def report(per, R):
    mo = PER[per][2]
    S = R[R.share >= 0.26].sort_values("T")
    # 🛒 как в боте: одна сделка на монету за 48 ч (кулдаун среди входов 🛒)
    keep, last = [], {}
    for r in S.itertuples():
        ok = r.s not in last or r.T - last[r.s] >= 48 * H
        keep.append(ok)
        if ok:
            last[r.s] = r.T
    S = S[np.array(keep)]
    print(f"== {per}: пампов {len(R)}, со спотом {R.share.notna().sum()}, доля спота ≥ 26% — {len(S)} ==")
    for nm, lab in (("J", "🛒 10/25/48"), ("A8", "🛒⁸ 8 ч, стоп 10%")):
        x = S[S[nm].notna()]
        s = aud.tstat(x[nm], x["T"]); med = x["T"].median(); e = aud.tstat(x[nm] - x[nm + "_pl"], x["T"])
        why = x[nm + "_why"].value_counts(normalize=True)
        print(f"  {lab}: {s['m']:+.2%} (t {s['t']:+.1f}, n {s['n']}, {s['n'] / mo:.1f} в мес.); половины {x[x['T'] <= med][nm].mean():+.2%} / "
              f"{x[x['T'] > med][nm].mean():+.2%}; сверх плацебо {e['m']:+.2%} (t {e['t']:+.1f}); стопов {why.get('стоп', 0):.0%}, тейков {why.get('тейк', 0):.0%}")
    for lab, g in (("спот 10–26%", R[(R.share >= 0.10) & (R.share < 0.26)]), ("спот < 10% или нет спота", R[~(R.share >= 0.10)])):
        s = aud.tstat(g.J, g["T"])
        print(f"  для сравнения, {lab}: 10/25/48 {s['m']:+.2%} (t {s['t']:+.1f}, n {s['n']})")


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[2] == "report":
        report(sys.argv[1], pd.read_pickle(f"{D}/sp_trades_{sys.argv[1]}.pkl"))
    else:
        main(sys.argv[1])
