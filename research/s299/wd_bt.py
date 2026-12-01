"""Перепроверка 🐋 и 🐋⁸: независимый бэктест по сырым переводам ветки data (s160/raw) — свой отбор событий и свой движок.
Правило бота: перевод ERC-20 на адрес Binance (без кастоди), отправитель не биржа и не чеканка, сумма ≥ 0,5% монет
в обращении CMC на дату; первое такое событие у монеты за 48 ч; вход — закрытие первой 15-мин свечи не раньше чем через
15 мин после блока; фьючерс за 24 ч до входа в пределах ±5% и старше суток → шорт 24 ч, стоп +25% (🐋) / 8 ч, стоп +10% (🐋⁸).
Запуск: python3 -I wd_bt.py"""
import glob
import gzip
import json
import os
import re
import sys
import time
import urllib.request

import numpy as np
import pandas as pd

sys.path.insert(0, "/home/user/mc_audit")
import aud  # noqa: E402

D = "/home/user/mc_data"
DAY, H, BAR = 86400, 3600, 900
CUST = re.compile(r"prime|anchorage|falconx|bitcoin suisse|copper|bitgo|fireblocks|cumberland|galaxy|wintermute|amber|matrixport|"
                  r"ceffu|hex trust|komainu|cobo|paxos|custody", re.I)
PER = {"P1": ("2020-10-01", "2022-10-01", 24.0), "P2": ("2022-10-01", "2024-10-01", 24.0), "P3": ("2024-10-01", "2026-10-17", 24.5)}
UA = {"User-Agent": "research-script/1.0", "Content-Type": "application/json"}


def ts(s):
    return int(pd.Timestamp(s, tz="UTC").timestamp())


def block_times(blocks):
    cache = json.load(open(f"{D}/s160/cache_blocktime.json"))
    mine = f"{D}/audit/blocktime_extra.json"
    extra = json.load(open(mine)) if os.path.exists(mine) else {}
    out = {}
    need = []
    for b in blocks:
        v = cache.get(str(b), extra.get(str(b)))
        if v is None:
            need.append(int(b))
        else:
            out[int(b)] = int(v)
    for i in range(0, len(need), 50):
        part = need[i:i + 50]
        body = [{"jsonrpc": "2.0", "id": j, "method": "eth_getBlockByNumber", "params": [hex(b), False]} for j, b in enumerate(part)]
        for k in range(6):
            try:
                r = json.loads(urllib.request.urlopen(urllib.request.Request("https://gateway.tenderly.co/public/mainnet",
                               data=json.dumps(body).encode(), headers=UA), timeout=90).read())
                for x in r:
                    if x.get("result"):
                        out[part[x["id"]]] = int(x["result"]["timestamp"], 16); extra[str(part[x["id"]])] = out[part[x["id"]]]
                break
            except Exception:
                time.sleep(2 + 3 * k)
    json.dump(extra, open(mine, "w"))
    return out, len(need)


def events():
    S = json.load(open(f"{D}/s160/sets.json")); CEX, TOK = S["cex"], S["toks"]
    ids = json.load(open(f"{D}/s160/cmc_ids.json"))
    rows = []
    for p in sorted(glob.glob(f"{D}/s160/raw/b*.json.gz")):
        rows += json.load(gzip.open(p, "rt"))
    X = pd.DataFrame(rows, columns=["block", "tok", "frm", "to", "amt", "tx", "li"])
    n0 = len(X)
    lab = {a: v for a, v in CEX.items()}
    X = X[X.to.map(lambda a: a in lab and lab[a][0] == "Binance" and not CUST.search(" ".join(lab[a])))]
    n1 = len(X)
    X = X[~X.frm.isin(CEX.keys()) & (X.frm != "0x" + "0" * 40)].copy()
    n2 = len(X)
    # дата блока приблизительно (по опорным блокам) — для обращения; точное время — ниже, для событий
    bt = json.load(open(f"{D}/s160/cache_blocktime.json"))
    A = np.array(sorted((int(k), v) for k, v in bt.items()), float)
    X["t_approx"] = np.interp(X.block.values, A[:, 0], A[:, 1])
    circ = {}
    for tok, v in ids.items():
        p = f"{D}/s160/circ/{v['id']}.json"
        if os.path.exists(p):
            rows_c = [(d, c) for d, c, _ in json.load(open(p)) if c]
            if rows_c:
                s = pd.Series({pd.Timestamp(d): c for d, c in rows_c}).sort_index()
                circ[tok] = (s.index.values.astype("datetime64[s]").astype(np.int64), s.values.astype(float))
    fr = np.full(len(X), np.nan)
    for i, (tok, t, amt) in enumerate(zip(X.tok.values, X.t_approx.values, X.amt.values)):
        c = circ.get(tok)
        if c is None:
            continue
        d = int(t) // DAY * DAY
        k = int(np.searchsorted(c[0], d, "right")) - 1
        if k >= 0 and c[1][k] > 0:
            fr[i] = amt / c[1][k]
    X["frac"] = fr
    E = X[X.frac >= 0.005].copy()
    tm, fetched = block_times(sorted(E.block.unique()))
    E["t"] = E.block.map(tm)
    E = E[E.t.notna()].copy(); E["t"] = E.t.astype(np.int64)
    E["perp"] = E.tok.map(lambda a: TOK[a]["perp"])
    print(f"строк {n0}; на адреса Binance без кастоди {n1}; отправитель не биржа и не чеканка {n2}; ≥ 0,5% обращения {len(E)}; "
          f"времён блоков докачано {fetched}", flush=True)
    E = E.sort_values(["perp", "t", "li"])
    keep, last = [], {}
    for r in E.itertuples():
        ok = r.perp not in last or r.t - last[r.perp] >= 48 * H
        keep.append(ok)
        if ok:
            last[r.perp] = r.t
    E = E[np.array(keep)].copy()
    E["te"] = ((E.t + BAR + BAR - 1) // BAR) * BAR
    return E


def main():
    E = events()
    E.to_pickle(f"{D}/audit/wd_events.pkl")
    print("событий (первое у монеты за 48 ч):", len(E), flush=True)
    out = []
    for per, (a, b, mo) in PER.items():
        st = aud.Store(per)
        g = E[(E.te >= ts(a)) & (E.te < ts(b))]
        for r in g.itertuples():
            k = st.k(r.perp)
            if k is None:
                continue
            i = aud.idx_close_at(k, int(r.te))
            j = aud.idx_close_at(k, int(r.te) - DAY)
            if i < 0 or j < 0 or i < 96:
                continue
            mv = k["c"][i] / k["c"][j] - 1
            d = dict(per=per, s=r.perp, te=int(r.te), t=int(r.t), frac=r.frac, mv=mv)
            for nm, kw in (("W24", dict(tp=None, sl=0.25, bars=96)), ("W8", dict(tp=None, sl=0.10, bars=32))):
                x = aud.trade(st, r.perp, i, side=-1, **kw)
                d[nm] = x["net"] if x else np.nan
                d[nm + "_why"] = x["why"] if x else None
                pl = []
                for dd in (7, 14, 21):
                    jj = aud.idx_close_at(k, int(r.te) - dd * DAY)
                    if jj >= 96:
                        y = aud.trade(st, r.perp, jj, side=-1, **kw)
                        if y:
                            pl.append(y["net"])
                d[nm + "_pl"] = np.mean(pl) if pl else np.nan
            out.append(d)
        del st
    R = pd.DataFrame(out)
    R.to_pickle(f"{D}/audit/wd_trades.pkl")
    report(R)


def report(R):
    for per, (a, b, mo) in PER.items():
        g = R[R.per == per]
        calm = g[g.mv.abs() <= 0.05]
        print(f"== {per}: событий со свечами {len(g)}, спокойный рынок ±5% — {len(calm)} ({len(calm) / mo:.1f} в мес.) ==")
        for nm, lab in (("W24", "🐋 24 ч, стоп 25%"), ("W8", "🐋⁸ 8 ч, стоп 10%")):
            x = calm[calm[nm].notna()]
            s = aud.tstat(x[nm], x.te); med = x.te.median(); e = aud.tstat(x[nm] - x[nm + "_pl"], x.te)
            print(f"  {lab}: {s['m']:+.2%} (t {s['t']:+.1f}, n {s['n']}); половины {x[x.te <= med][nm].mean():+.2%} / {x[x.te > med][nm].mean():+.2%}; "
                  f"сверх плацебо {e['m']:+.2%} (t {e['t']:+.1f}); стопов {(x[nm + '_why'] == 'стоп').mean():.0%}")
        x = g[g.mv.abs() > 0.05]
        s = aud.tstat(x.W24, x.te)
        print(f"  для сравнения, рынок вне ±5%: 24 ч {s['m']:+.2%} (t {s['t']:+.1f}, n {s['n']})")
    ms, ses = [], []
    for nm in ("W24", "W8"):
        ms, ses = [], []
        for per in PER:
            x = R[(R.per == per) & (R.mv.abs() <= 0.05)]
            s = aud.tstat(x[nm], x.te); ms.append(s["m"]); ses.append(s["se"])
        m, t = aud.combine(ms, ses)
        print(f"вместе по трём периодам {nm}: {m:+.2%} (t {t:+.1f})")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "report":
        report(pd.read_pickle(f"{D}/audit/wd_trades.pkl"))
    else:
        main()
