"""Аудит ⏰: на событиях независимого бэктеста вызывающего (audit/o9_trades_P3.pkl, только чтение) — сколько событий бот
не возьмёт: (а) прошлая сделка монеты ещё открыта; (б) прошлая сделка выходит по времени ровно в час проверки (48 ч);
(в) прошлый вход ровно сутки назад, сделка уже закрыта — кулдаун 24 ч решает секундами."""
import sys
import numpy as np, pandas as pd
R = pd.read_pickle(sys.argv[1])
ev = R[(R.share >= 0.2) & R.J_10_25_48.notna()].sort_values("T")
print("событий ⏰ (доля ≥ 20%, сделка посчитана):", len(ev), "| колонки:", [c for c in R.columns][:12])
DAY = 86400
def sim(p_jitter, seed=0):
    rng = np.random.default_rng(seed)
    last = {}; a = b = c = c_lost = 0; kept = []
    for r in ev.itertuples():
        lo = last.get(r.s)
        if lo is not None:
            if r.T < lo[1]:
                a += 1; kept.append(False); continue
            if r.T == lo[1] and lo[2] == "время":
                b += 1; kept.append(False); continue
            if r.T - lo[0] == DAY:
                c += 1
                if rng.random() < p_jitter:
                    c_lost += 1; kept.append(False); continue
        kept.append(True); last[r.s] = (r.T, r.J_10_25_48_t1, r.J_10_25_48_why)
    return a, b, c, c_lost, np.array(kept)
a, b, c, cl, kept = sim(0.5)
print(f"(а) сделка ещё открыта: {a} | (б) выход по времени ровно в час проверки: {b} | (в) вход ровно сутки назад, сделка закрыта: {c}")
for nm, p in (("кулдаун не мешает (p=0)", 0.0), ("как сейчас (p=0,5), среднее по 200 прогонам", 0.5), ("всегда мешает (p=1)", 1.0)):
    res = [sim(p, s) for s in range(200 if p == 0.5 else 1)]
    n = np.mean([k[4].sum() for k in res]); m = np.mean([ev.J_10_25_48[k[4]].mean() for k in res])
    print(f"  {nm}: сделок {n:.1f}, на сделку {m:+.2%}")
x = ev.J_10_25_48
print(f"все события (как в бэктесте): {len(x)}, {x.mean():+.2%}")
print("причины выхода:", ev.J_10_25_48_why.value_counts(normalize=True).round(2).to_dict())
