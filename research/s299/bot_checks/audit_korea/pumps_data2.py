"""Аудит: обнаружение пампа ботом (_pump_at на окне 480 свечей) против бэктестов (mm2/load2y.detect — вся история;
s15/kr_panel.pumps — фьючерс старше суток) на архиве 15-мин свечей s2/k2y.pkl. Только чтение данных."""
import pickle, sys, time
import numpy as np
from numpy.lib.stride_tricks import sliding_window_view as sw

K = pickle.load(open(sys.argv[1], "rb"))
W = 480
T0 = 1729296000 - 3 * 3600          # 19.10.2024 00:00 МСК, как в mm2/load2y.py
T1 = 1792357200 + 0                 # ~19.10.2026 00:00 МСК (конец архива 18.10.2026 23:45 UTC)

def cand_masks(c, h):
    """lmask[j] — битовая маска длин L (1..8), для которых база i=j−L спокойна и max(h[i+1..j]) ≥ 1.15·c[i] (i ≥ 8)."""
    n = len(c)
    calm = np.zeros(n, bool); calm[8:] = np.abs(c[8:] / c[:-8] - 1) <= 0.05
    lmask = np.zeros(n, np.int32)
    for L in range(1, 9):
        if n < L + 9: continue
        rm = np.full(n, -np.inf); rm[L - 1:] = sw(h, L).max(1)
        i = np.arange(n) - L; ic = np.clip(i, 0, n - 1)
        ok = (i >= 8) & calm[ic] & (rm >= c[ic] * 1.15)
        lmask[ok] |= (1 << L)
    return lmask

def chain(idx, gap=96):
    out, last = [], -10 ** 9
    for j in idx:
        if j - last >= gap:
            out.append(int(j)); last = j
    return out

def bot_accepts(j, cidx, lmask):
    """Как scanner._pump_at на окне из W закрытых свечей, последняя — j (индексы — от начала торгов фьючерса)."""
    ws = max(0, j - W + 1)
    lo = np.searchsorted(cidx, ws + 9); hi = np.searchsorted(cidx, j, side="right")
    last = -10 ** 9
    for q in cidx[lo:hi]:
        if q - last < 96:
            continue
        if q < ws + 16:                     # у края окна доступны не все базы: i ≥ ws + 8
            m = lmask[q]; ok = any((m >> L) & 1 and q - L >= ws + 8 for L in range(1, 9))
            if not ok:
                continue
        last = q
    return last == j

tot = dict(full=0, bot=0, both=0, only_full=0, only_bot=0, s15=0, bot_s15=0, bot_not_s15_young=0, bot_not_s15_chain=0,
           s15_not_bot=0, s15_drop48=0, s15_keep48=0, cands=0, short_k=0)
ex_only_bot, ex_only_full, young = [], [], []
t_start = time.time()
for s, a in K.items():
    nz = np.flatnonzero(a["qv"] > 0)
    if len(nz) < 200:
        continue
    a0, a1 = int(nz[0]), int(nz[-1])
    c = a["c"][a0:a1 + 1].astype(np.float64); h = a["h"][a0:a1 + 1].astype(np.float64)
    t = a["t"][a0:a1 + 1].astype(np.int64); qv = a["qv"][a0:a1 + 1]
    n = len(c)
    lmask = cand_masks(c, h)
    cidx = np.flatnonzero(lmask > 0)
    cidx = cidx[cidx >= 9]
    tot["cands"] += len(cidx)
    full = set(chain(cidx))                                             # mm2: вся история с начала торгов
    s15idx = cidx[(cidx >= 96) & (qv[cidx] > 0)]
    s15 = chain(s15idx); s15set = set(s15)                              # s15: фьючерс торгуется ≥ суток
    bot = set()
    for j in cidx:
        if j + 1 < 20:                                                  # korea_rule: len(k) < 20 — пропуск
            tot["short_k"] += 1; continue
        if bot_accepts(int(j), cidx, lmask):
            bot.add(int(j))
    inper = lambda j: T0 <= t[j] + 900 < T1 and j <= n - 2
    F = {j for j in full if inper(j)}; B = {j for j in bot if inper(j)}; S = {j for j in s15set if inper(j)}
    tot["full"] += len(F); tot["bot"] += len(B); tot["both"] += len(F & B)
    tot["only_full"] += len(F - B); tot["only_bot"] += len(B - F)
    tot["s15"] += len(S); tot["bot_s15"] += len(B & S); tot["s15_not_bot"] += len(S - B)
    for j in B - S:
        if j < 96:
            tot["bot_not_s15_young"] += 1; young.append((s, int(t[j]) + 900, j))
        else:
            tot["bot_not_s15_chain"] += 1
    for j in sorted(B - F)[:2]:
        ex_only_bot.append((s, time.strftime("%Y-%m-%d %H:%M", time.gmtime(int(t[j]) + 900))))
    tot.setdefault("only_full_first5h", 0); tot["only_full_first5h"] += sum(1 for j in F - B if j + 1 < 20)
    for j in sorted(F - B)[:2]:
        ex_only_full.append((s, time.strftime("%Y-%m-%d %H:%M", time.gmtime(int(t[j]) + 900))))
    last = -1e18                                                        # s49/spot_test.py: одна сделка на монету за 48 ч
    for j in s15:
        Tp = int(t[j]) + 900
        if Tp - last < 48 * 3600:
            if inper(j): tot["s15_drop48"] += 1
            continue
        if j + 192 >= n:                                                # trade() вернул бы None — сделки нет, last не двигается
            continue
        last = Tp
        if inper(j): tot["s15_keep48"] += 1
print("секунд", round(time.time() - t_start))
for k, v in tot.items():
    print(f"{k:22s} {v}")
print("примеры «только у бота» (окно 480):", ex_only_bot[:12])
print("примеры «только в полной истории»:", ex_only_full[:12])
young.sort(key=lambda x: x[1])
print("пампы бота в первые сутки фьючерса:", len(young), "| по годам:", {y: sum(1 for _, tt, _ in young if time.gmtime(tt).tm_year == y) for y in (2024, 2025, 2026)})
print("  примеры:", [(s, time.strftime("%Y-%m-%d %H:%M", time.gmtime(tt)), f"{j * 15 / 60:.1f} ч после запуска") for s, tt, j in young[-12:]])
pickle.dump(young, open(sys.argv[2], "wb"))
