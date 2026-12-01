"""Перепроверка 🇰🇷 и 🇰🇷ᶠ: независимый бэктест. Пампы и сделки — audit/sp_trades_<P>.pkl (sp_bt.py), оборот Кореи за час
до закрытия свечи пампа — audit/kr_q.jsonl (kr_pump.py), курс — суточные KRW-USDT (нет — KRW-BTC к BTCUSDT).
🇰🇷: доля Upbit + Bithumb в обороте часа (вместе с фьючерсом) ≥ 20% → шорт; 🇰🇷ᶠ — без входа при фандинге последнего
начисления < −0,1% за 8 ч. Запуск: python3 -I kr_bt.py P3"""
import json
import re
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, "/home/user/mc_audit")
import aud  # noqa: E402

D = "/home/user/mc_data/audit"
DAY, H, BAR = 86400, 3600, 900
MO = {"P1": 24.0, "P2": 24.0, "P3": 24.5}


def main(per):
    st = aud.Store(per)
    R = pd.read_pickle(f"{D}/sp_trades_{per}.pkl")
    Q = {}
    for ln in open(f"{D}/kr_q.jsonl"):
        d = json.loads(ln); Q[(d["ex"], d["m"], d["T"])] = d["krw"]
    FX = {ex: json.load(open(f"{D}/kr_fx_{ex}.json")) for ex in ("upbit", "bithumb")}
    btc = st.k("BTC")
    share, kr_usd = [], []
    for r in R.itertuples():
        coin = re.sub(r"^(1000000|100000|10000|1000)", "", r.s)
        k = st.k(r.s); j = r.j
        fut = float(k["qv"][j - 3:j + 1].sum())
        day = (int(r.T) // DAY - 1) * DAY                      # закрытие прошлых суток UTC
        got, any_mkt = 0.0, False
        for ex in ("upbit", "bithumb"):
            q = Q.get((ex, f"KRW-{coin}", int(r.T)))
            if q is None or q < 0:
                continue
            any_mkt = True
            fx = FX[ex]["KRW-USDT"].get(str(day))
            if fx is None:
                b = FX[ex]["KRW-BTC"].get(str(day)); ib = aud.idx_close_at(btc, day + DAY)
                fx = b / btc["c"][ib] if b and ib >= 0 else None
            if fx:
                got += q / fx
        share.append(got / (got + fut) if any_mkt and got + fut > 0 else np.nan)
        kr_usd.append(got)
    R["kr"] = share
    # фандинг последнего начисления до входа, в пересчёте на 8 ч
    f8 = []
    for r in R.itertuples():
        ft, fr = st.fund(r.s)
        i = int(np.searchsorted(ft, r.T, "right")) - 1
        if i < 1:
            f8.append(np.nan); continue
        iv = (ft[i] - ft[i - 1]) / H
        f8.append(fr[i] / iv * 8 if iv > 0 else np.nan)
    R["f8"] = f8
    R.to_pickle(f"{D}/kr_trades_{per}.pkl")
    mo = MO[per]
    E = R[R.kr >= 0.20].sort_values("T")

    def cool(df, hours):
        keep, last = [], {}
        for r in df.itertuples():
            ok = r.s not in last or r.T - last[r.s] >= hours * H
            keep.append(ok)
            if ok:
                last[r.s] = r.T
        return df[np.array(keep)]

    print(f"== {per}: пампов {len(R)}, с рынком к воне {R.kr.notna().sum()}, доля Кореи ≥ 20% — {len(E)} ==")
    for lab, g in (("все события", E), ("одна сделка на монету за 48 ч (как s277)", cool(E, 48))):
        for nm, ex in (("J", "10/25/48"), ("A8", "8 ч, стоп 10%")):
            x = g[g[nm].notna()]
            s = aud.tstat(x[nm], x["T"]); med = x["T"].median(); e = aud.tstat(x[nm] - x[nm + "_pl"], x["T"])
            print(f"  {lab}, {ex}: {s['m']:+.2%} (t {s['t']:+.1f}, n {s['n']}, {s['n'] / mo:.1f} в мес.); половины "
                  f"{x[x['T'] <= med][nm].mean():+.2%} / {x[x['T'] > med][nm].mean():+.2%}; сверх плацебо {e['m']:+.2%} (t {e['t']:+.1f})")
    g = E[E.J.notna()]
    veto = g[g.f8 < -0.001]; rest = g[~(g.f8 < -0.001)]
    sv, sr = aud.tstat(veto.J, veto["T"]), aud.tstat(rest.J, rest["T"])
    print(f"  🇰🇷ᶠ: под вето фандинга (< −0,1%/8 ч) {sv['n']} сделок по {sv['m']:+.2%}; остальные {sr['m']:+.2%} (t {sr['t']:+.1f}, n {sr['n']})")
    x = R[(R.kr < 0.20) | R.kr.isna()]
    s = aud.tstat(x.J, x["T"])
    print(f"  для сравнения, пампы без Кореи: 10/25/48 {s['m']:+.2%} (t {s['t']:+.1f}, n {s['n']})")


if __name__ == "__main__":
    main(sys.argv[1])
