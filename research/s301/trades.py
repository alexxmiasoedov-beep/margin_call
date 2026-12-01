"""s301 — сделки, хедж и плацебо для всех наблюдений комитета (метод — ВЫВОДЫ.md, запись до расчёта).

Сделка (как s187/fastbt.trades): шорт по закрытию 15-мин свечи, закрывающейся в T; стоп +10% — максимум свечи ≥ цены стопа,
выход по худшей из цены стопа и открытия свечи, +0,2%; иначе выход по закрытию свечи в T + 4 ч; комиссия 0,1% за круг;
фандинг — начисления во (вход, выход], шорт получает ставку. Вариант «как бот» (суффикс _d): вход по закрытию свечи
T + 15 мин, выход в T + 4 ч. Хедж: (а) hed_a — ход индекса альтов grid.IA от входа до фактического выхода; (б) hed_b —
корзина бота: перпы типа PERPETUAL, кроме BTC, с оборотом за 24 ч до входа ≥ 5 млн $, среднее изменение цен (каждое ±50%)
минус 0,1%. Плацебо — та же монета в T ± 7, ± 14, ± 21 сут (фьючерс запущен ≥ суток назад, свечи есть): среднее.
Итог — s301/trades.pkl по ключу (s, T). Запуск: python3 -I trades.py"""
import os
import sys
import time

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cfg  # noqa: E402
import panel  # noqa: E402

DAY = cfg.DAY
SL, HOLD = 0.10, 16
SHIFTS = (-21, -14, -7, 7, 14, 21)


def trade(a, ft, fr, i, bars, sl=SL):
    """→ (net, price, fund, stop, t_in, t_out) или None."""
    t, o, h, c = a["t"], a["o"], a["h"], a["c"]
    if i < 0 or i + bars >= len(t) or t[i + bars] != t[i] + bars * 900:
        return None
    p0 = c[i]
    k = np.flatnonzero(h[i + 1:i + bars + 1] >= p0 * (1 + sl))
    if len(k):
        j = i + 1 + int(k[0]); px = max(p0 * (1 + sl), o[j]) * (1 + cfg.SLIP); stop = True
    else:
        j = i + bars; px = c[j]; stop = False
    t0, t1 = int(t[i]) + 900, int(t[j]) + 900
    f = float(fr[(ft > t0) & (ft <= t1)].sum())
    price = 1 - px / p0
    return price + f - cfg.FEE, price, f, stop, t0, t1


class Hedge:
    def __init__(self):
        z = np.load(f"{cfg.OUT}/grid.npz")
        self.T0 = int(z["T"][0]); self.n = len(z["T"])
        self.IA = z["IA"]; self.IC = z["IC"]; self.C = z["C"]
        Q = np.nan_to_num(z["Q"], nan=0.0)
        cs = np.cumsum(Q, axis=1, dtype=np.float64)
        self.cs = np.concatenate([np.zeros((cs.shape[0], 1)), cs], axis=1)      # cs[:, k] — сумма оборота свечей < k
        syms = [str(s) for s in z["syms"]]
        self.use = z["perp"] & np.array([s != "BTC" for s in syms])
        self.cache = {}

    def k(self, t):
        """Номер свечи, закрывающейся в t."""
        return (t - 900 - self.T0) // 900

    def a(self, t_in, t_out):
        i, j = self.k(t_in), self.k(t_out)
        return self.IA[j] / self.IA[i] - 1 if 0 <= i <= j < self.n else np.nan

    def c(self, t_in, t_out):
        """Для отчёта: индекс как (а), но только криптоперпы (без перпов на акции и сырьё)."""
        i, j = self.k(t_in), self.k(t_out)
        return self.IC[j] / self.IC[i] - 1 if 0 <= i <= j < self.n else np.nan

    def b(self, t_in, t_out):
        key = (t_in, t_out)
        if key not in self.cache:
            i, j = self.k(t_in), self.k(t_out)
            if not (96 <= i <= j < self.n):
                self.cache[key] = (np.nan, 0)
            else:
                v24 = self.cs[:, i + 1] - self.cs[:, i - 95]             # оборот 96 свечей, последняя закрывается во входе
                p0, p1 = self.C[:, i], self.C[:, j]
                m = self.use & (v24 >= 5e6) & np.isfinite(p0) & np.isfinite(p1) & (p0 > 0)
                r = np.clip(p1[m] / p0[m] - 1, -0.5, 0.5)
                self.cache[key] = (float(r.mean()) - cfg.FEE, int(m.sum())) if m.any() else (np.nan, 0)
        return self.cache[key]


def main():
    t00 = time.time()
    keys = set()
    for mode in ("live", "old"):
        p = f"{cfg.OUT}/obs_{mode}.pkl"
        if os.path.exists(p):
            R = pd.read_pickle(p)
            keys |= set(zip(R.s, R["T"].astype(np.int64)))
    CT = panel.Contracts()
    HG = Hedge()
    by = {}
    for s, T in keys:
        by.setdefault(s, []).append(int(T))
    rows = []
    for n, s in enumerate(sorted(by)):
        a = cfg.k15(s)
        if a is None:
            continue
        t = a["t"]; ft, fr = cfg.fund(s); onb = CT.onb[s]

        def one(T, with_age):
            """Сделки основного варианта и «как бот» в отметке T → dict или None."""
            if with_age and not (T - 900 >= onb + DAY):
                return None
            i = int(np.searchsorted(t, T - 900))
            if i >= len(t) or t[i] != T - 900:
                return None
            out = {}
            for suf, ii, bars in (("", i, HOLD), ("_d", i + 1, HOLD - 1)):
                x = trade(a, ft, fr, ii, bars)
                if x is None:
                    out.update({f"net{suf}": np.nan}); continue
                net, price, f, stop, t0, t1 = x
                hb, nb = HG.b(t0, t1)
                out.update({f"net{suf}": net, f"price{suf}": price, f"fund{suf}": f, f"stop{suf}": stop, f"t_out{suf}": t1,
                            f"alt_a{suf}": HG.a(t0, t1), f"alt_b{suf}": hb, f"nb{suf}": nb, f"alt_c{suf}": HG.c(t0, t1)})
            return out
        for T in sorted(by[s]):
            r = dict(s=s, T=T)
            x = one(T, False)
            if x:
                r.update(x)
            pl = [y for y in (one(T + d * DAY, True) for d in SHIFTS) if y]
            for suf in ("", "_d"):
                v = [(y[f"net{suf}"], y.get(f"alt_a{suf}", np.nan), y.get(f"alt_b{suf}", np.nan)) for y in pl
                     if np.isfinite(y.get(f"net{suf}", np.nan))]
                r[f"n_pl{suf}"] = len(v)
                if v:
                    v = np.array(v, float)
                    r[f"pl_net{suf}"] = v[:, 0].mean()
                    r[f"pl_a{suf}"] = np.nanmean(v[:, 0] + v[:, 1]) if np.isfinite(v[:, 1]).any() else np.nan
                    r[f"pl_b{suf}"] = np.nanmean(v[:, 0] + v[:, 2]) if np.isfinite(v[:, 2]).any() else np.nan
            rows.append(r)
        cfg.drop(s)
        if n % 100 == 0:
            print(f"  {n}/{len(by)} перпов, {time.time() - t00:.0f} с", flush=True)
    X = pd.DataFrame(rows)
    for suf in ("", "_d"):
        X[f"hed_a{suf}"] = X[f"net{suf}"] + X[f"alt_a{suf}"]
        X[f"hed_b{suf}"] = X[f"net{suf}"] + X[f"alt_b{suf}"]
        X[f"hed_c{suf}"] = X[f"net{suf}"] + X[f"alt_c{suf}"]
    X.to_pickle(f"{cfg.OUT}/trades.pkl")
    print(f"готово: ключей {len(keys)}, строк {len(X)}, со сделкой {int(X.net.notna().sum())}, с плацебо {int((X.n_pl > 0).sum())}; "
          f"{time.time() - t00:.0f} с", flush=True)


if __name__ == "__main__":
    main()
