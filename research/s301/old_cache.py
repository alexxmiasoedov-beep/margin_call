"""s301 — какие сутки метрик позиций были в кэше прежнего бэктеста (s22/metrics_full), по коду исследований:
1) s22/h12_fetch.py — 100 самых торгуемых перпов (сумма оборота за 10.2024–18.10.2026, без NONCRYPTO): все сутки
   от первой до последней свечи с оборотом (по 19.10.2026);
2) s172/features.py — события «займ ускорился» (часовая панель: монета была в канале 4 ч назад, займ ≥ 1,5 × займа 4 ч
   назад и ≥ 50 тыс. $; одно на перп за 24 ч): сутки T − 1 с и T − 1 сут − 1 с;
3) s216/fetch_metrics.py — наблюдения сетки 4 ч: сутки T и T − 1 сут;
4) для отрезка D (s224/d_fetch.py metrics) — часовые наблюдения с 30.09.2026: сутки T, T − 1 сут, T − 1 сут − 4 ч, T − 1 ч,
   T − 1 сут − 1 ч, T − 1 сут − 5 ч.
Панель — как research/s21/borrow_study.py (строка: пост не старше 30 мин, перп найден по префиксам «», 1000, 1000000
среди всех перпов архива, запущен ≥ суток назад и ещё торгуется); прежний архив кончался 21.10.2026 05:51 (посты)
и 18.10.2026 23:45 (свечи). Итог — s301/old_cache.pkl: {"C": {перп: сутки}, "D": {перп: сутки}} и доля суток окна в кэше.
Запуск: python3 -I old_cache.py"""
import glob
import os
import pickle
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cfg  # noqa: E402
import panel  # noqa: E402

H, DAY = cfg.H, cfg.DAY
STABLE = {"DAI", "USDC", "FDUSD", "TUSD", "USDP", "BUSD"}
NONCRYPTO = STABLE | {"USDE", "BTCDOM", "DEFI", "XAU", "XAG", "XPT", "XPD", "PAXG", "XAUT", "COPPER", "CL", "BZ", "AAPL", "AMD",
                      "AMZN", "COIN", "CRCL", "GOOGL", "HOOD", "INTC", "META", "MSFT", "MSTR", "NVDA", "PLTR", "QQQ", "SPY",
                      "TSLA"}                                       # s22/common22.NONCRYPTO


def day(t):
    return cfg.iso(t, "%Y-%m-%d")


def main():
    posts, t_arch = panel.load_posts()
    st = panel.build_st(posts)
    CT = panel.Contracts()
    # 1) топ-100 по обороту архива ветки data
    vol, lv_old = {}, {}
    for f in sorted(glob.glob(f"{cfg.D}/audit/k15_p3/*USDT.npz")):
        s = os.path.basename(f)[:-8]
        z = np.load(f); qv = z["qv"]; nz = np.flatnonzero(qv > 0)
        if len(nz):
            lv_old[s] = (int(z["t"][nz[0]]), int(z["t"][nz[-1]]))
            if s not in NONCRYPTO:
                vol[s] = float(qv.astype(np.float64).sum())
    top = sorted(vol, key=vol.get, reverse=True)[:100]
    base = {}
    for s in top:
        lo, hi = lv_old[s]
        for d in np.arange(lo // DAY * DAY, hi + DAY, DAY):
            base.setdefault(s, set()).add(day(d))
    # панель как s21: (перп, час) → (займ, была ли монета в канале 4 ч назад, займ 4 ч назад)
    names = set(CT.lv)

    def fut_of(coin):
        return next((p + coin for p in ("", "1000", "1000000") if p + coin in names), None)

    rows, old_rows = [], []                                         # (T, перп, займ, in4, займ 4 ч назад)
    for hs in sorted(st["rows"], key=int):
        T = int(hs)
        for coin, v in st["rows"][hs].items():
            if coin in STABLE:
                continue
            s = fut_of(coin)
            if s is None:
                continue
            r4 = (st["rows"].get(str(T - 4 * H)) or {}).get(coin)
            r = (T, s, v[1], r4 is not None, r4[1] if r4 is not None else 0.0)
            lo, hi = CT.lv[s]
            if T - 900 >= lo + DAY and T <= hi:                     # новая панель (свечи по 30.11): как s21, T ≤ последней свечи
                rows.append(r)
            if s in lv_old and v[0] <= t_arch:                      # прежняя панель: посты по 21.10 05:51, свечи по 18.10 23:45
                lo, hi = lv_old[s]
                if T - 900 >= lo + DAY and T <= hi:
                    old_rows.append(r)
    # 2) s172: события «займ ускорился», одно на перп за 24 ч
    last = {}
    for T, s, bor, in4, bor4 in old_rows:
        if in4 and bor >= 1.5 * bor4 and bor >= 50e3 and T - last.get(s, -1e18) >= DAY:
            last[s] = T
            for x in (T - 1, T - DAY - 1):
                base.setdefault(s, set()).add(day(x))
    n172 = sum(len(v) for v in base.values())
    # 3) s216: наблюдения сетки 4 ч
    for T, s, *_ in old_rows:
        if T % cfg.G4 == 0:
            for dt in (0, -DAY):
                base.setdefault(s, set()).add(day(T + dt))
    # 4) D: часовые наблюдения с 30.09.2026 (новая панель по 19.11)
    dset = {s: set(v) for s, v in base.items()}
    t30 = cfg.ts("2026-09-30")
    for T, s, *_ in rows:
        if T >= t30 and T < cfg.END + H:
            for dt in (0, -DAY, -DAY - 4 * H, -H, -DAY - H, -DAY - 5 * H):
                dset.setdefault(s, set()).add(day(T + dt))
    pickle.dump({"C": base, "D": dset, "top100": top}, open(f"{cfg.OUT}/old_cache.pkl", "wb"))
    print(f"строк панели {len(rows)}, из прежнего архива {len(old_rows)}; перпов в кэше: C {len(base)}, D {len(dset)}; "
          f"монето-суток: C {sum(len(v) for v in base.values())}, D {sum(len(v) for v in dset.values())}; "
          f"топ-100: {', '.join(top[:12])} …")
    # доля суток окна 30 сут, бывших в кэше, по наблюдениям сетки 4 ч отрезков C и D
    for name, cache, a, b in (("C", base, cfg.C0, cfg.D0), ("D", dset, cfg.D0, cfg.END)):
        sh = []
        for T, s, *_ in rows:
            if a <= T < b and T % cfg.G4 == 0:
                ds = {day(x) for x in range(T - H - 30 * DAY, T - H + 1, DAY)} | {day(T - H)}
                sh.append(len(ds & cache.get(s, set())) / len(ds))
        sh = np.array(sh)
        print(f"  {name}: наблюдений {len(sh)}; суток окна в кэше — среднее {sh.mean():.0%}, медиана {np.median(sh):.0%}, "
              f"полное окно у {np.mean(sh >= 0.999):.0%}, меньше половины у {np.mean(sh < 0.5):.0%}")


if __name__ == "__main__":
    main()
