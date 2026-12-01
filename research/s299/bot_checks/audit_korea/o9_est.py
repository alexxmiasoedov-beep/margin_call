"""Аудит ⏰: грубая оценка, как часто скачки одной монеты приходятся на соседние дни (и через день) и что с ними делает бот.
Только фьючерсы (доли Кореи в данных нет): события — рост за 00:00–01:00 UTC ≥ 5% у монет, которые сейчас торгуются к воне.
Это надмножество событий ⏰ (у ⏰ ещё доля Кореи ≥ 20%)."""
import pickle, sys, json, re, time
import numpy as np
K = pickle.load(open(sys.argv[1], "rb"))
kr = set()
for b in ("upbit", "bithumb"):
    kr |= {x["market"][4:] for x in json.load(open(f"{sys.argv[2]}/kr_{b}.json")) if x["market"].startswith("KRW-")}
strip = lambda s: re.sub(r"^(1000000|100000|10000|1000)", "", s)
DAY = 86400
rng = np.random.default_rng(1)
ev = {}
for s, a in K.items():
    if strip(s) not in kr:
        continue
    nz = np.flatnonzero(a["qv"] > 0)
    if len(nz) < 200:
        continue
    t = a["t"].astype(np.int64); c = a["c"].astype(np.float64); h = a["h"].astype(np.float64); l = a["l"].astype(np.float64)
    lo, hi = t[nz[0]], t[nz[-1]]
    j = np.flatnonzero((t + 900) % DAY == 3600)
    j = j[(j >= 4) & (t[j] + 900 >= lo + DAY) & (t[j] <= hi - 48 * 3600)]
    r1 = c[j] / c[j - 4] - 1
    for q in j[r1 >= 0.05]:
        e = c[q]; n = 192
        hh = h[q + 1:q + n + 1]; ll = l[q + 1:q + n + 1]
        ks = np.flatnonzero(hh >= e * 1.25); kt = np.flatnonzero(ll <= e * 0.9)
        k_s = ks[0] if len(ks) else n; k_t = kt[0] if len(kt) else n
        bars = (k_s + 1) if (k_s < n and k_s <= k_t) else ((k_t + 1) if k_t < n else n)
        ev.setdefault(s, []).append((int(t[q]) + 900, int(bars), "время" if bars == n and not (k_s < n or k_t < n) else "тейк/стоп"))
N = sum(len(v) for v in ev.values())
print("событий (только рост ≥ 5%, без доли Кореи):", N, "у", len(ev), "монет")
# бэктест: каждое событие — сделка. Бот: одна открытая сделка на монету, кулдаун 24 ч от времени входа, проверка раз в сутки
open_block = exact48 = jitter_cand = 0
for s, L in ev.items():
    L.sort()
    busy_until = None; last_entry = None; last_closed_before = None
    for T, bars, why in L:
        t_end = None
        if busy_until is not None and T < busy_until:
            open_block += 1; continue                      # сделка ещё открыта (это учтено в o9_fidelity: «23 события»)
        if busy_until is not None and T == busy_until and last_why == "время":
            exact48 += 1; continue                         # прошлая сделка выходит по времени ровно в T: open9_rule раньше virt_manage
        if last_entry is not None and T - last_entry == DAY:
            jitter_cand += 1                               # прошлая сделка закрыта тейком/стопом, вход ровно сутки назад: кулдаун 24 ч ± секунды
            if rng.random() < 0.5:
                continue
        last_entry = T; busy_until = T + bars * 900; last_why = why
print(f"сделка по монете ещё открыта (учтено в сверке): {open_block} ({open_block / N:.1%})")
print(f"прошлая сделка вышла по времени ровно в час проверки (48 ч): {exact48} ({exact48 / N:.1%}) — бот не входит всегда")
print(f"вход ровно сутки назад и сделка уже закрыта: {jitter_cand} ({jitter_cand / N:.1%}) — бот не входит примерно в половине случаев")
