"""s301 — общее: пути, отрезки, свечи и фандинг по монетам (метод — ВЫВОДЫ.md, запись до расчёта).
Данные — /home/user/mc_data (ветка data и s299/audit), всё новое — /home/user/mc_data/s301."""
import datetime
import glob
import os
import pickle
import re

import numpy as np

D = "/home/user/mc_data"
OUT = f"{D}/s301"
BOT = os.environ.get("S301_BOT", "/tmp/claude-0/-home-user/73eaf1da-1cd7-57de-90aa-695a4f698551/scratchpad/c4_recalc/botcopy/bot")
UA = {"User-Agent": "research-script/1.0"}
UTC = datetime.timezone.utc
H, DAY, BAR, WEEK, G4 = 3600, 86400, 900, 7 * 86400, 4 * 3600
FEE, SLIP = 0.001, 0.002


def ts(d):
    return int(datetime.datetime.fromisoformat(d).replace(tzinfo=UTC).timestamp())


def iso(t, fmt="%Y-%m-%d %H:%M"):
    return datetime.datetime.fromtimestamp(int(t), UTC).strftime(fmt)


C0, D0, END = ts("2026-04-01"), ts("2026-10-22"), ts("2026-11-20")      # C: [C0, D0), D: [D0, END) — отметки входа
MID_CD, MID_C = ts("2026-07-26"), ts("2026-07-11")                       # границы половин (s228, s223)
KEND = 1792367100                                                         # последняя свеча ветки data: 18.10.2026 23:45
KL_END = ts("2026-12-01")                                                 # свечи и фандинг докачаны до 01.12 (для плацебо)
MONTH = 30.44 * DAY
NOTAIL = bool(os.environ.get("S301_NOTAIL"))                             # не читать хвосты s301/kl (пока они качаются)


def seg_of(T):
    T = np.asarray(T)
    return np.where(T < C0, "", np.where(T < D0, "C", np.where(T < END, "D", "")))


def months(a, b):
    return (b - a) / MONTH


# ---------------------------------------------------------------- свечи
_K = {}


def syms_all():
    a = {os.path.basename(f)[:-8] for f in glob.glob(f"{D}/audit/k15_p3/*USDT.npz")}
    b = set() if NOTAIL else {os.path.basename(f)[:-4] for f in glob.glob(f"{OUT}/kl/*.npz")}
    return sorted(a | b)


def k15(s):
    """15-мин свечи перпа от первой до последней свечи с оборотом: ветка data (по 18.10.2026) + хвост s301/kl.
    Внутри — сплошная сетка (пустые свечи остаются, как у API). None — свечей нет."""
    if s in _K:
        return _K[s]
    parts = []
    p = f"{D}/audit/k15_p3/{s}USDT.npz"
    if os.path.exists(p):
        z = np.load(p)
        if len(z["t"]):
            parts.append({x: np.asarray(z[x], np.float64) if x != "t" else np.asarray(z[x], np.int64)
                          for x in ("t", "o", "h", "l", "c", "qv", "tb")})
    p = f"{OUT}/kl/{s}.npz"
    if os.path.exists(p) and not NOTAIL:
        z = np.load(p)
        if len(z["t"]):
            x = {x: np.asarray(z[x], np.float64) if x != "t" else np.asarray(z[x], np.int64)
                 for x in ("t", "o", "h", "l", "c", "qv", "tb")}
            if parts:
                m = x["t"] > parts[0]["t"][-1]
                x = {k: v[m] for k, v in x.items()}
            parts.append(x)
    if not parts:
        _K[s] = None
        return None
    a = {x: np.concatenate([p[x] for p in parts]) for x in parts[0]}
    nz = np.flatnonzero(a["qv"] > 0)
    if not len(nz):
        _K[s] = None
        return None
    a = {x: v[nz[0]:nz[-1] + 1] for x, v in a.items()}
    _K[s] = a
    return a


def drop(s):
    _K.pop(s, None)


def live(s):
    """(первая, последняя) свеча с оборотом — время открытия; None — свечей нет."""
    a = k15(s)
    return (int(a["t"][0]), int(a["t"][-1])) if a is not None else None


# ---------------------------------------------------------------- фандинг
_FU = None
_F = {}


def fund(s):
    """(время с, ставка) начислений: ветка data (по 30.09.2026) + хвост s301/fund."""
    global _FU
    if s in _F:
        return _F[s]
    if _FU is None:
        _FU = pickle.load(open(f"{D}/s2/fund2y.pkl", "rb"))
    rows = np.zeros((0, 2))
    f = _FU.get(s)
    if f is not None and len(f):
        f = np.asarray(f)
        rows = np.c_[f[:, 0].astype(np.int64), f[:, 2].astype(float)]
    p = f"{OUT}/fund/{s}.npy"
    if os.path.exists(p):
        x = np.load(p)
        if len(x):
            last = rows[:, 0].max() if len(rows) else 0
            rows = np.r_[rows, x[x[:, 0] > last]]
    if len(rows):
        rows = rows[np.argsort(rows[:, 0], kind="stable")]
        _F[s] = (rows[:, 0].astype(np.int64), rows[:, 1].astype(float))
    else:
        _F[s] = (np.zeros(0, np.int64), np.zeros(0))
    return _F[s]


def base_mult(fs):
    """Монета и множитель фьючерса (как scanner._wd_base)."""
    m = re.match(r"^(1000000|100000|10000|1000|1M)(.+)$", fs)
    if m and not m.group(2)[0].isdigit():
        return m.group(2), 1e6 if m.group(1) in ("1M", "1000000") else float(m.group(1))
    return fs, 1.0


def rate_asset(fs):
    """Актив маржи для ставки займа — как в scanner.c4_rule."""
    return re.sub(r"^(1000000|1000|1M)", "", fs) if not re.match(r"^(1000000|1000|1M)\d", fs) else fs
