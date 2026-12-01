"""Общее для перепроверки журналов канала (свой код): архив канала, соответствие монета → перп, статистика."""
import pickle
import sys
import time

import numpy as np

sys.path.insert(0, "/home/user/mc_audit")
import aud  # noqa: E402

D = "/home/user/mc_data"
DAY, H, BAR = 86400, 3600, 900
PREF_BOT = ("", "1000", "10000", "100000", "1000000")           # scanner._fut_sym
RW_STABLE = {"USDT", "USDC", "USDE", "USD1", "USDS", "DAI", "FDUSD", "TUSD", "USDP", "BUSD", "PYUSD", "RLUSD"}
CUT_S9 = 1764547200                                               # 01.12.2025 — граница половин прошлых отчётов (s9, s21)


def load_channel():
    M = pickle.load(open(f"{D}/s7/margin.pkl", "rb"))
    return M["G"], np.asarray(M["PT"], float)


def perp_of(coin, syms):
    for p in PREF_BOT:
        if p + coin in syms:
            return p + coin
    return None


def ts(x):
    return time.strftime("%d.%m.%y %H:%M", time.gmtime(x))


def stats(x, T, cut=None, label="", months=None):
    """Строка: n, среднее, t по неделям, t iid, половины (по cut или по медиане времени)."""
    x = np.asarray(x, float); T = np.asarray(T, float)
    r = aud.tstat(x, T)
    if cut is None:
        cut = np.median(T)
    a, b = x[T < cut], x[T >= cut]
    ra = aud.tstat(a, T[T < cut]); rb = aud.tstat(b, T[T >= cut])
    mo = f", {len(x) / months:.1f} в мес." if months else ""
    return (f"{label}: n={r['n']}{mo}, среднее {r['m'] * 100:+.2f}% (t нед. {r['t']:+.2f}, t iid {r['t_iid']:+.2f}), "
            f"в плюсе {(x > 0).mean():.0%}, медиана {np.median(x) * 100:+.2f}% | половины {a.mean() * 100:+.2f}% (n={len(a)}, t {ra['t']:+.1f}) / "
            f"{b.mean() * 100:+.2f}% (n={len(b)}, t {rb['t']:+.1f})")
