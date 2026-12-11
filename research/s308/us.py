"""s308 — Г16 (неожиданный поток спотовых BTC-ETF → дрейф следующего дня в часы NYSE) и Г17 (ребаланс ETF с плечом:
ход дня продолжается до 16:00 ET). Правила — research/s307/ВЫВОДЫ.md. Запуск: python3 -I us.py"""
import datetime as dt
import json
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, "/home/user/mc_research/research/s308")
import lib  # noqa: E402
from lib import mj  # noqa: E402

G = mj.grid()
DAYS, SHORT = lib.nyse_days("2020-08-01", "2026-12-01")
NEXT = {DAYS[i]: DAYS[i + 1] for i in range(len(DAYS) - 1)}
PREV = {DAYS[i + 1]: DAYS[i] for i in range(len(DAYS) - 1)}
MAIN16 = ["BTC", "ETH", "SOL", "XRP"]
MAIN17 = ["BTC", "ETH", "XRP", "SOL"]
MINI = (lib.mj.ts("2024-01-01"), lib.mj.ts("2024-10-01"))


def px(c, d, hh, mm):
    j = lib.jclose(lib.et_ts(d, hh, mm))
    return G[c]["c"][j] if 0 <= j < mj.N else np.nan


def flows():
    """Таблица торговых дней NYSE с потоком F (TFTC), доходом BTC за день, остатком u и его σ."""
    E = json.load(open("/home/user/mc_data/s307/etf/tftc_btc.json"))["days"]
    fl = {dt.date.fromisoformat(x["date"]): float(x["netFlowUsd"]) for x in E if x["netFlowUsd"] is not None}
    ds = [d for d in DAYS if d in fl]
    F = np.array([fl[d] for d in ds])
    r = np.array([px("BTC", d, 16, 0) / px("BTC", PREV[d], 16, 0) - 1 for d in ds])
    n = len(ds)
    X = np.full((n, 5), np.nan)
    for t in range(5, n):
        X[t] = [1.0, F[t - 1], F[t - 5:t - 1].mean(), r[t], r[t - 1]]
    u = np.full(n, np.nan)
    for i in range(65, n):
        lo = max(5, i - 120)
        rows = [t for t in range(lo, i) if np.isfinite(X[t]).all()]
        if len(rows) < 60 or not np.isfinite(X[i]).all():
            continue
        b, *_ = np.linalg.lstsq(X[rows], F[rows], rcond=None)
        u[i] = F[i] - X[i] @ b
    su = np.full(n, np.nan)
    for i in range(n):
        p = u[max(0, i - 60):i]
        p = p[np.isfinite(p)]
        if len(p) >= 20:
            su[i] = p.std(ddof=1)
    return pd.DataFrame(dict(d=ds, F=F, r=r, u=u, su=su))


def trade_day(d, side, coins, h0=(9, 30), h1=(16, 0), hold_days=0):
    """Сделки следующего торгового дня после d по coins: вход h0 ET, выход h1 ET (через hold_days торговых дней)."""
    out = []
    if d not in NEXT:
        return out
    d1 = NEXT[d]
    if d1 in SHORT:
        return out
    dx = d1
    for _ in range(hold_days):
        dx = NEXT.get(dx)
        if dx is None:
            return out
    jE = lib.jclose(lib.et_ts(d1, *h0)); jX = lib.jclose(lib.et_ts(dx, *h1))
    if jX + 1 >= mj.N:
        return out
    for c in coins:
        g = G[c]
        x = mj.trade(g, jE, side, jX - jE)
        if x:
            out.append(dict(c=c, T=mj.bar_end(jE), j=jE, side=side, bars=jX - jE, r=x[0],
                            pl=lib.placebo(g, jE, side, jX - jE)))
    return out


def verdict16(E, label):
    ok = mj.report(E, "r", "pl", label)
    x = E[(E["T"] >= MINI[0]) & (E["T"] < MINI[1])]
    s = mj.tstat(x["r"], x["T"])
    print(f"  отрезок 01–09.2024 (вместо P1, P2): n {s['n']}, {s['m']:+.3%} (t {s['t']:+.2f})")
    # порог: всё, кроме «P1, P2 ≥ 0», плюс отрезок 01–09.2024 ≥ 0
    P3 = E[(E["T"] >= mj.PER["P3"][0]) & (E["T"] < mj.PER["P3"][1])]
    s3 = mj.tstat(P3["r"], P3["T"])
    med = P3["T"].median()
    h1, h2 = P3[P3["T"] <= med], P3[P3["T"] > med]
    d = (P3["r"] - P3["pl"]).dropna()
    sp = mj.tstat(d, P3.loc[d.index, "T"])
    conds = [len(P3) / mj.months(*mj.PER["P3"]) >= 20, s3["m"] > 0, s3["t"] >= 3, h1["r"].mean() > 0 and h2["r"].mean() > 0,
             sp["t"] >= 2, s["m"] >= 0]
    print("  порог Г16 (P3 + отрезок 01–09.2024):", "ПОДХОДИТ" if all(conds) else "не подходит", conds)
    return all(conds)


def g16():
    T = flows()
    print(f"дней с потоком {len(T)}, с остатком {T.u.notna().sum()} (с {T.d[T.u.notna()].min()}), "
          f"|u| ≥ σ: {(T.u.abs() >= T.su).sum()}, автокорреляция F {np.corrcoef(T.F[1:], T.F[:-1])[0, 1]:.2f}")
    ev = T[(T.u.abs() >= T.su) & T.u.notna() & T.su.notna()]
    rows, ctrl = [], []
    for e in ev.itertuples():
        side = 1 if e.u > 0 else -1
        rows += trade_day(e.d, side, MAIN16)
        ctrl += trade_day(e.d, side, ["TRX"])
    E = pd.DataFrame(rows)
    ok = verdict16(E, "Г16 основная: |u| ≥ σ → по знаку u, 09:30–16:00 ET следующего дня, BTC ETH SOL XRP")
    print("  по монетам:\n" + lib.by_coin(E).to_string())
    C = pd.DataFrame(ctrl)
    print(lib.line(C["r"], C["T"], "контроль TRX"))
    # плацебо сдвига потока
    idx = {d: i for i, d in enumerate(T.d)}
    for s in (-15, -10, -5, 5, 10, 15):
        rr = []
        for e in T.itertuples():
            i = idx[e.d] + s
            if not (0 <= i < len(T)):
                continue
            u, su = T.u.iloc[i], T.su.iloc[i]
            if not (np.isfinite(u) and np.isfinite(su) and abs(u) >= su):
                continue
            rr += trade_day(e.d, 1 if u > 0 else -1, MAIN16)
        R = pd.DataFrame(rr)
        print(lib.line(R["r"], R["T"], f"сдвиг потока {s:+d} торговых дней"))
    # варианты для отчёта
    rr = []
    for e in T[T.F.abs() >= 2e8].itertuples():
        rr += trade_day(e.d, 1 if e.F > 0 else -1, MAIN16)
    R = pd.DataFrame(rr); print(lib.line(R["r"], R["T"], "(а) |F| ≥ 200 млн $ без модели"))
    rr, busy = [], {}
    for e in ev.itertuples():
        if busy.get("x") and e.d <= busy["x"]:
            continue
        got = trade_day(e.d, 1 if e.u > 0 else -1, MAIN16, hold_days=2)
        if got:
            rr += got
            d1 = NEXT[e.d]; busy["x"] = NEXT.get(NEXT.get(d1, d1), d1)
    R = pd.DataFrame(rr); print(lib.line(R["r"], R["T"], "(б) до 16:00 ET дня T + 3 без перекрытия"))
    rr = []
    for e in T[T.u.notna()].itertuples():
        rr += trade_day(e.d, 1 if e.u > 0 else -1, ["BTC"])
    R = pd.DataFrame(rr); print(lib.line(R["r"], R["T"], "(в) только BTC, каждый день по знаку u"))
    rr = []
    for e in T[T.F.abs() >= 2e8].itertuples():
        rr += trade_day(e.d, 1 if e.F > 0 else -1, MAIN16, h0=(15, 0), h1=(16, 0))
    R = pd.DataFrame(rr); print(lib.line(R["r"], R["T"], "(г) окно NAV 15:00–16:00 ET по знаку F при |F| ≥ 200 млн $"))
    return ok


def g17():
    def run(coins, thr=0.03, h0=(15, 30), leg2=False):
        rows = []
        for d in DAYS:
            if d in SHORT or d not in PREV or d < dt.date(2020, 9, 2):
                continue
            jA = lib.jclose(lib.et_ts(d, *h0)); jP = lib.jclose(lib.et_ts(PREV[d], 16, 0))
            if jA + 100 >= mj.N:
                continue
            for c in coins:
                g = G[c]
                r = g["c"][jA] / g["c"][jP] - 1
                if not np.isfinite(r) or abs(r) < thr:
                    continue
                side = 1 if r > 0 else -1
                if leg2:
                    if d not in NEXT:
                        continue
                    j0 = lib.jclose(lib.et_ts(d, 16, 0)); j1 = lib.jclose(lib.et_ts(NEXT[d], 10, 0))
                    x = mj.trade(g, j0, -side, j1 - j0)
                    if x:
                        rows.append(dict(c=c, T=mj.bar_end(j0), r=x[0], pl=np.nan))
                    continue
                j1 = lib.jclose(lib.et_ts(d, 16, 0))
                x = mj.trade(g, jA, side, j1 - jA)
                if x:
                    rows.append(dict(c=c, T=mj.bar_end(jA), r=x[0], pl=lib.placebo(g, jA, side, j1 - jA)))
        return pd.DataFrame(rows)

    E = run(MAIN17)
    ok = mj.report(E, "r", "pl", "Г17 основная: |ход с 16:00 вчера до 15:30| ≥ 3% → по ходу 15:30–16:00 ET")
    print("  (P1 — ETF с плечом ещё не было: естественное плацебо; порог Г17 — P3 и P2 ≥ 0)")
    print("  по монетам:\n" + lib.by_coin(E).to_string())
    C = run(["TRX"]); print(lib.line(C["r"], C["T"], "контроль TRX"))
    for nm, R in (("(а) 15:45 → 16:00", run(MAIN17, h0=(15, 45))), ("(в) порог 4%", run(MAIN17, thr=0.04)),
                  ("(б) вторая нога против хода 16:00 → 10:00", run(MAIN17, leg2=True))):
        out = []
        for p, (a, b) in mj.PER.items():
            x = R[(R["T"] >= a) & (R["T"] < b)]
            s = mj.tstat(x["r"], x["T"]); out.append(f"{p} {s['m']:+.3%} (t {s['t']:+.2f}, {s['n'] / mj.months(a, b):.1f}/мес)")
        print(f"  {nm}: " + "; ".join(out))
    return ok


if __name__ == "__main__":
    print("=== Г16 — неожиданный поток BTC-ETF")
    ok16 = g16()
    print("\n=== Г17 — ребаланс ETF с плечом")
    ok17 = g17()
    print("\nИТОГ: Г16", ok16, "Г17", ok17)
