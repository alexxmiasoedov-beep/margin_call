"""Перепроверка: свой движок сделок и статистика (не использует код прошлых исследований).
Сделка: вход по закрытию 15-мин свечи i; дальше свечи i+1…i+n по порядку. Шорт: стоп, если максимум ≥ уровня стопа
(исполнение по худшей из цены стопа и открытия свечи, +0,2%); тейк, если минимум ≤ уровня тейка (по цене тейка);
стоп и тейк в одной свече — стоп. Иначе выход по закрытию свечи i+n. Комиссия 0,1% за круг. Фандинг: начисления
с временем в (вход, выход] — шорт получает ставку (плюс — получает, минус — платит)."""
import glob
import os
import pickle

import numpy as np
import pandas as pd

D = "/home/user/mc_data"
DAY, H, BAR, WEEK = 86400, 3600, 900, 7 * 86400
FEE, SLIP = 0.001, 0.002


class Store:
    """Свечи и фандинг перпов периода. Свечи — от первой до последней свечи с объёмом (пустые внутри остаются)."""

    def __init__(self, per):
        self.per = per
        self._k = {}
        self._f = {}
        self.K = None
        self.dir = f"{D}/audit/k15_p3" if per == "P3" else f"{D}/audit/k15"    # P3 — свечи ветки data, по файлу на перп
        self.F = pickle.load(open(f"{D}/s2/fund2y.pkl", "rb")) if per == "P3" else None

    def syms(self):
        return sorted(os.path.basename(f)[:-8] for f in glob.glob(f"{self.dir}/*USDT.npz"))

    def drop(self, s):
        self._k.pop(s, None)

    def k(self, s):
        if s not in self._k:
            if True:
                p = f"{self.dir}/{s}USDT.npz"
                z = dict(np.load(p)) if os.path.exists(p) else None
                if z is not None and len(z["t"]) and "tb" not in z:
                    z["tb"] = np.zeros(len(z["t"]))
            if z is None or not len(z["t"]):
                self._k[s] = None
            else:
                nz = np.flatnonzero(np.asarray(z["qv"]) > 0)
                if not len(nz):
                    self._k[s] = None
                else:
                    a0, a1 = nz[0], nz[-1] + 1
                    self._k[s] = {x: np.asarray(z[x][a0:a1], np.float64) if x != "t" else np.asarray(z[x][a0:a1], np.int64)
                                  for x in ("t", "o", "h", "l", "c", "qv", "tb")}
        return self._k[s]

    def fund(self, s):
        """Массивы (время с, ставка) начислений фандинга."""
        if s not in self._f:
            rows = np.zeros((0, 2))
            if self.F is not None:
                f = self.F.get(s)
                if f is not None and len(f):
                    rows = np.c_[np.asarray(f)[:, 0].astype(np.int64), np.asarray(f)[:, 2].astype(float)]
                p = f"{D}/audit/fund_late/{s}.npy"                       # 10.2026 — из архива (fund_late.py)
                if os.path.exists(p):
                    x = np.load(p)
                    if len(x):
                        last = rows[:, 0].max() if len(rows) else 0
                        rows = np.r_[rows, x[x[:, 0] > last]]
            else:
                p = f"{D}/audit/fund/{s}USDT.npy"
                if os.path.exists(p):
                    rows = np.load(p)
            rows = rows[np.argsort(rows[:, 0], kind="stable")] if len(rows) else rows
            self._f[s] = (rows[:, 0].astype(np.int64), rows[:, 1].astype(float)) if len(rows) else (np.zeros(0, np.int64), np.zeros(0))
        return self._f[s]


def idx_close_at(k, T):
    """Индекс свечи, закрывающейся в момент T (открытие T − 900), или −1."""
    t = k["t"]
    i = int(np.searchsorted(t, T - BAR))
    return i if i < len(t) and t[i] == T - BAR else -1


def trade(st, s, i, side=-1, tp=None, sl=None, bars=96):
    """Одна сделка простым циклом. None — свечей на весь срок нет (разрыв сетки или конец истории)."""
    k = st.k(s)
    t, o, h, l, c = k["t"], k["o"], k["h"], k["l"], k["c"]
    if i < 0 or i + bars >= len(t) or t[i + bars] != t[i] + bars * BAR:
        return None
    p0 = c[i]
    px, x, why = None, None, None
    for j in range(i + 1, i + bars + 1):
        if side < 0:
            if sl is not None and h[j] >= p0 * (1 + sl):
                px, x, why = max(p0 * (1 + sl), o[j]) * (1 + SLIP), j, "стоп"; break
            if tp is not None and l[j] <= p0 * (1 - tp):
                px, x, why = p0 * (1 - tp), j, "тейк"; break
        else:
            if sl is not None and l[j] <= p0 * (1 - sl):
                px, x, why = min(p0 * (1 - sl), o[j]) * (1 - SLIP), j, "стоп"; break
            if tp is not None and h[j] >= p0 * (1 + tp):
                px, x, why = p0 * (1 + tp), j, "тейк"; break
    if px is None:
        px, x, why = c[i + bars], i + bars, "время"
    t0, t1 = t[i] + BAR, t[x] + BAR
    ft, fr = st.fund(s)
    f = float(fr[(ft > t0) & (ft <= t1)].sum())
    price = side * (px / p0 - 1)
    return dict(net=price - side * f - FEE, price=price, fund=-side * f, why=why, t0=int(t0), t1=int(t1), p0=p0, px=px)


def tstat(x, T):
    """Среднее, t с кластерами по неделям, число, ошибка; дополнительно обычный t."""
    x = np.asarray(x, float); T = np.asarray(T, np.int64)
    ok = np.isfinite(x)
    x, T = x[ok], T[ok]
    n = len(x)
    if n < 5:
        return dict(m=np.nan, t=np.nan, n=n, se=np.nan, t_iid=np.nan)
    m = x.mean()
    g = pd.Series(x - m).groupby(T // WEEK).sum().values
    se = np.sqrt((g ** 2).sum()) / n
    return dict(m=m, t=m / se if se > 0 else np.nan, n=n, se=se, t_iid=m / (x.std(ddof=1) / np.sqrt(n)))


def combine(ms, ses):
    w = 1 / np.asarray(ses, float) ** 2
    m = float((w * np.asarray(ms)).sum() / w.sum())
    return m, m * float(np.sqrt(w.sum()))
