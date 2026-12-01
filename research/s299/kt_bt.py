"""Перепроверка 🔝 и корейской части 👀: независимый бэктест на 10.2024–10.2026 по своим часовым свечам Upbit и Bithumb
(kr_bulk.py) и своему движку. 🔝: раз в час — оборот за 24 ч (Upbit + Bithumb, в $ по KRW-USDT своей биржи) у монет
с живым перпом Binance, без 10 лидеров и стейблкоинов; монета в пятёрке, которой там не было 7 сут, перп старше суток →
шорт 10/25/48, одна сделка на монету за 7 сут; первые 7 сут — только история. 👀 (Upbit и Bithumb по отдельности, свои
лидеры): то же, без входа 🔝 за 7 сут. Список пар к лире здесь не считается."""
import glob
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, "/home/user/mc_audit")
import aud  # noqa: E402

D = "/home/user/mc_data/audit"
DAY, H = 86400, 3600
KT_MAJORS = {"XRP", "BTC", "ETH", "DOGE", "SOL", "SUI", "ONDO", "ADA", "WLD", "SHIB"}
RT_MAJORS = {"upbit": {"XRP", "BTC", "ETH", "DOGE", "SOL", "SUI", "ONDO", "ADA", "SHIB", "XLM"},
             "bithumb": {"XRP", "BTC", "ETH", "DOGE", "SOL", "WLD", "VIRTUAL", "SUI", "PEPE", "ONDO"}}
STABLE = {"USDT", "USDC", "USDE", "USD1", "USDS", "DAI", "FDUSD", "TUSD", "PYUSD", "RLUSD", "BUSD", "EUR", "AEUR", "EURI", "USDP"}
T0 = int(pd.Timestamp("2024-10-01", tz="UTC").timestamp())
T1 = int(pd.Timestamp("2026-10-18", tz="UTC").timestamp())
G0 = T0 - 10 * DAY
NH = (T1 - G0) // H


def load_ex(ex):
    """Матрица оборотов по часам (воны) и курс KRW-USDT: {монета: массив NH}, fx[NH]."""
    out = {}
    for f in glob.glob(f"{D}/kr1h/{ex}/KRW-*.npz"):
        z = np.load(f)
        if not len(z["t"]):
            continue
        a = np.zeros(NH)
        i = (z["t"] - G0) // H
        ok = (i >= 0) & (i < NH)
        a[i[ok]] = z["v"][ok]
        out[os.path.basename(f)[4:-4]] = a
    z = np.load(f"{D}/kr1h/{ex}/KRW-USDT.npz")
    fx = np.full(NH, np.nan)
    i = (z["t"] - G0) // H; ok = (i >= 0) & (i < NH)
    fx[i[ok]] = z["c"][ok]
    fx = pd.Series(fx).ffill().bfill().values
    return out, fx


def main():
    st = aud.Store("P3")
    perps = set(st.syms())
    V = {}
    for ex in ("upbit", "bithumb"):
        vol, fx = load_ex(ex)
        V[ex] = {}
        for c, a in vol.items():
            cs = np.r_[0.0, np.cumsum(a)]
            v24 = np.zeros(NH + 1)
            v24[24:] = cs[24:] - cs[:-24]                   # сумма 24 часов, кончающихся в начале часа i (момент T)
            V[ex][c] = v24 / np.r_[fx, fx[-1]]              # курс последнего закрытого часа ≈ курс в момент T
        print(ex, "рынков", len(vol), flush=True)
    coins = sorted(set(V["upbit"]) | set(V["bithumb"]))

    def perp_of(c):
        return next((p + c for p in ("", "1000", "10000", "100000", "1000000") if p + c in perps), None)

    fs_of = {c: perp_of(c) for c in coins}
    live = {}
    for c, fs in fs_of.items():
        if fs:
            k = st.k(fs)
            if k is not None:
                live[c] = (int(k["t"][0]), int(k["t"][-1]) + 900)
    lists = {"kt": (lambda c, i: V["upbit"].get(c, ZERO)[i] + V["bithumb"].get(c, ZERO)[i], KT_MAJORS),
             "upbit": (lambda c, i: V["upbit"].get(c, ZERO)[i], RT_MAJORS["upbit"]),
             "bithumb": (lambda c, i: V["bithumb"].get(c, ZERO)[i], RT_MAJORS["bithumb"])}
    hist = {k: {} for k in lists}
    ev = []
    i0 = (T0 - G0) // H
    for i in range(i0, NH + 1):
        T = G0 + i * H
        alive = [c for c, (a, b) in live.items() if a <= T < b]
        for name, (fn, maj) in lists.items():
            rows = sorted(((fn(c, i), c) for c in alive if c not in maj and c not in STABLE), reverse=True)[:5]
            for rank, (v, c) in enumerate(rows, 1):
                if v <= 0:
                    continue
                prev = hist[name].get(c); hist[name][c] = T
                if prev is not None and T - prev <= 168 * H:
                    continue
                if T - T0 < 168 * H:
                    continue
                ev.append(dict(lst=name, c=c, s=fs_of[c], T=T, rank=rank, v=v))
    E = pd.DataFrame(ev)
    print("событий «впервые за 7 сут в пятёрке»:", E.lst.value_counts().to_dict(), flush=True)
    out = []
    for r in E.itertuples():
        k = st.k(r.s); j = aud.idx_close_at(k, r.T)
        if j < 96:                                             # перп моложе суток или нет свечи
            continue
        d = r._asdict()
        x = aud.trade(st, r.s, j, side=-1, tp=0.10, sl=0.25, bars=192)
        d["J"] = x["net"] if x else np.nan
        pl = []
        for dd in (7, 14, 21):
            jj = aud.idx_close_at(k, r.T - dd * DAY)
            if jj >= 96:
                y = aud.trade(st, r.s, jj, side=-1, tp=0.10, sl=0.25, bars=192)
                if y:
                    pl.append(y["net"])
        d["J_pl"] = np.mean(pl) if pl else np.nan
        out.append(d)
    R = pd.DataFrame(out).sort_values("T")
    R.to_pickle(f"{D}/kt_trades.pkl")
    report(R)


def cool(df, hours):
    keep, last = [], {}
    for r in df.itertuples():
        ok = r.s not in last or r.T - last[r.s] >= hours * H
        keep.append(ok)
        if ok:
            last[r.s] = r.T
    return df[np.array(keep)]


def report(R):
    mo = 24.5
    kt = cool(R[(R.lst == "kt") & R.J.notna()], 168)

    def show(lab, x):
        s = aud.tstat(x.J, x["T"]); med = x["T"].median(); e = aud.tstat(x.J - x.J_pl, x["T"])
        print(f"  {lab}: {s['m']:+.2%} (t {s['t']:+.1f}, n {s['n']}, {s['n'] / mo:.1f} в мес.); половины {x[x['T'] <= med].J.mean():+.2%} / "
              f"{x[x['T'] > med].J.mean():+.2%}; сверх плацебо {e['m']:+.2%} (t {e['t']:+.1f})")

    show("🔝 10/25/48", kt)
    ktT = {}
    for r in kt.itertuples():
        ktT.setdefault(r.s, []).append(r.T)
    rt = R[R.lst.isin(["upbit", "bithumb"]) & R.J.notna()].sort_values("T")
    keep = [not any(0 <= r.T - t <= 168 * H or 0 <= t - r.T <= 600 for t in ktT.get(r.s, [])) for r in rt.itertuples()]
    rt = cool(rt[np.array(keep)], 168)
    show("👀, корейские списки (без пар к лире) 10/25/48", rt)


ZERO = np.zeros(NH + 1)
if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "report":
        report(pd.read_pickle(f"{D}/kt_trades.pkl"))
    else:
        main()
