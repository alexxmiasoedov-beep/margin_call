"""Перепроверка ⏰: оборот и цена рынка к воне за час [T − 1 ч, T) на Upbit и Bithumb для кандидатов (свой код).
Для каждой пары (монета, T): часовая свеча KRW-<монета>; курс — KRW-USDT и KRW-BTC той же биржи за тот же час.
Кэш — audit/kr_hour.jsonl: {"ex", "m" (рынок), "T", "ok", "krw" (оборот часа, воны), "c" (закрытие)}; ok=0 — свечи
за этот час нет (нет рынка или не было сделок). Запуск: python3 -I kr_hour.py P3"""
import json
import os
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

import pandas as pd

D = "/home/user/mc_data/audit"
CACHE = f"{D}/kr_hour.jsonl"
UA = {"User-Agent": "research-script/1.0"}
BASE = {"upbit": "https://api.upbit.com/v1/candles/minutes/60", "bithumb": "https://api.bithumb.com/v1/candles/minutes/60"}
RATE = 6.0
_lock = {e: threading.Lock() for e in BASE}
_last = {e: 0.0 for e in BASE}
_wlock = threading.Lock()


def to_param(ex, T):
    if ex == "upbit":
        return pd.Timestamp(T, unit="s").strftime("%Y-%m-%dT%H:%M:%SZ")
    return (pd.Timestamp(T, unit="s") + pd.Timedelta(hours=9)).strftime("%Y-%m-%d %H:%M:%S")


def get(ex, market, T):
    """Свеча часа [T − 3600, T): (ok, оборот в вонах, закрытие). Нет рынка (404/400) → ('none')."""
    url = f"{BASE[ex]}?{urllib.parse.urlencode(dict(market=market, to=to_param(ex, T), count=1))}"
    for i in range(7):
        with _lock[ex]:
            w = _last[ex] + 1.0 / RATE - time.time()
            if w > 0:
                time.sleep(w)
            _last[ex] = time.time()
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
                j = json.load(r)
            if isinstance(j, dict) and "error" in j:
                return "none"
            if not isinstance(j, list):
                raise ValueError("ответ не список")
            for x in j:
                st = int(pd.Timestamp(x["candle_date_time_utc"], tz="UTC").timestamp())
                if st == T - 3600:
                    return 1, float(x["candle_acc_trade_price"]), float(x["trade_price"])
            return 0, 0.0, None
        except urllib.error.HTTPError as e:
            if e.code in (400, 404):
                return "none"
            time.sleep(1 + 2 * i)
        except Exception:
            time.sleep(1 + 2 * i)
    raise RuntimeError(f"не скачалось: {url}")


def main(per):
    X = pd.read_pickle(f"{D}/o9_cands_{per}.pkl")
    done = {}
    if os.path.exists(CACHE):
        for ln in open(CACHE):
            d = json.loads(ln)
            done[(d["ex"], d["m"], d["T"])] = d
    fo = open(CACHE, "a")

    def put(ex, m, T, r):
        d = dict(ex=ex, m=m, T=int(T), ok=-1) if r == "none" else dict(ex=ex, m=m, T=int(T), ok=r[0], krw=r[1], c=r[2])
        with _wlock:
            fo.write(json.dumps(d) + "\n"); fo.flush()
        done[(ex, m, int(T))] = d
        return d

    def need(ex, m, T):
        k = (ex, m, int(T))
        return done[k] if k in done else put(ex, m, T, get(ex, m, T))

    # 1) есть ли рынок монеты на бирже: проба по первому кандидату монеты; при «нет свечи» — ещё по двум другим дням
    coins = sorted(X.coin.unique())
    has = {}

    def probe(args):
        ex, coin = args
        Ts = sorted(X["T"][X.coin == coin].unique())
        for T in (Ts[0], Ts[len(Ts) // 2], Ts[-1]):
            d = need(ex, f"KRW-{coin}", T)
            if d["ok"] == -1:
                return (ex, coin), False
        return (ex, coin), True

    with ThreadPoolExecutor(8) as pool:
        for k, v in pool.map(probe, [(ex, c) for ex in BASE for c in coins]):
            has[k] = v
    print(per, "монет-кандидатов", len(coins), "с рынком к воне: Upbit", sum(v for (e, c), v in has.items() if e == "upbit"),
          "Bithumb", sum(v for (e, c), v in has.items() if e == "bithumb"), flush=True)
    # 2) все часы кандидатов у монет с рынком; курс — KRW-USDT и KRW-BTC за те же часы
    jobs = []
    for ex in BASE:
        for coin, g in X.groupby("coin"):
            if has[(ex, coin)]:
                jobs += [(ex, f"KRW-{coin}", int(T)) for T in g["T"].unique()]
        for T in sorted(X["T"].unique()):
            jobs += [(ex, "KRW-USDT", int(T)), (ex, "KRW-BTC", int(T))]
    jobs = [j for j in jobs if j not in done]
    print("запросов осталось", len(jobs), flush=True)
    t0 = time.time()
    with ThreadPoolExecutor(8) as pool:
        for i, _ in enumerate(pool.map(lambda j: need(*j), jobs)):
            if i % 1000 == 0:
                print(f"  {i}/{len(jobs)} {time.time() - t0:.0f} с", flush=True)
    print(f"готово {per} за {time.time() - t0:.0f} с", flush=True)


if __name__ == "__main__":
    main(sys.argv[1])
