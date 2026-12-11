"""s307 — позиции и OI мажоров (архив metrics Binance, шаг 5 мин) и DVOL Deribit на сетке 15-мин свечей s303/mj.py.
Без заглядывания: на закрытии свечи j берётся последняя строка с отметкой ≤ закрытие − 5 мин (отметка архива может
означать начало 5-мин окна), DVOL — последний закрытый час."""
import numpy as np
import sys
sys.path.insert(0, "/home/user/mc_research/research/s303")
import mj

D = "/home/user/mc_data/s307"
FIELDS = ["sum_open_interest", "sum_open_interest_value", "count_toptrader_long_short_ratio",
          "sum_toptrader_long_short_ratio", "count_long_short_ratio", "sum_taker_long_short_vol_ratio"]


def on_grid(t, v, lag):
    """Значение на закрытии каждой свечи сетки: последняя отметка t ≤ закрытие − lag; NaN, если её нет или она
    старше 6 ч."""
    end = mj.G0 + (np.arange(mj.N) + 1) * mj.BAR - lag
    k = np.searchsorted(t, end, "right") - 1
    out = np.full(mj.N, np.nan)
    ok = (k >= 0)
    kk = k[ok]
    fresh = (end[ok] - t[kk]) <= 6 * 3600
    idx = np.where(ok)[0][fresh]
    out[idx] = v[kk[fresh]]
    return out


def metrics(coin):
    """{поле: массив на сетке} для монеты."""
    z = np.load(f"{D}/met_{coin}.npz")
    t = z["t"].astype(np.int64)
    o = np.argsort(t)
    return {f: on_grid(t[o], z[f][o].astype(float), 300) for f in FIELDS}


def dvol(coin):
    """DVOL на сетке (закрытие часа t + 3600 ≤ закрытие свечи)."""
    z = np.load(f"{D}/dvol_{coin}.npz")
    t = z["t"].astype(np.int64)
    o = np.argsort(t)
    return on_grid(t[o] + 3600, z["c"][o].astype(float), 0)
