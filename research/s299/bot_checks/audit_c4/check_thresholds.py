"""Пороги C4_RULES против квинтилей признаков на отрезке A (до 01.10.2025), пересчитанных независимо кодом исследования
(без метрик позиций и bmc). Точного совпадения ждать не обязательно: в s225 квинтили — по наблюдениям с исходом."""
import os, sys, tempfile
os.environ["PYTHONDONTWRITEBYTECODE"] = "1"; sys.dont_write_bytecode = True
os.environ["STATE_FILE"] = os.path.join(tempfile.mkdtemp(), "state.json")
import numpy as np, pandas as pd
sys.path.insert(0, "/home/user/margin_call/bot")
import scanner
F = pd.read_pickle("out225_all.pkl")
TA = pd.Timestamp("2025-10-01", tz="UTC").timestamp()
A = F[F["T"] < TA]
MET = {"doi4", "doi24", "lsr_top", "lsr_acc", "dlsr24", "oiq", "zoi4", "zoi24", "zlsr", "zlsrt", "tkr", "bmc"}
conds = sorted({(f, q) for r in scanner.C4_RULES for f, _, q in r if f not in MET})
print("наблюдений A:", len(A), "| разных порогов без метрик позиций:", len(conds))
exact = close = 0; far = []
for f, q in conds:
    x = A[f].to_numpy(float); x = x[np.isfinite(x)]
    qs = np.round(np.quantile(x, [0.2, 0.4, 0.6, 0.8]), 10)
    j = int(np.argmin(np.abs(qs - q)))
    rel = abs(qs[j] - q) / max(abs(q), 1e-12)
    pct = float(np.mean(x <= q))                     # какому квантилю порог соответствует на моих данных
    if rel < 1e-9: exact += 1
    elif abs(pct - (j + 1) * 0.2) < 0.01: close += 1
    else: far.append((f, q, float(qs[j]), round(pct, 3)))
print(f"порог = квинтиль точно: {exact}; порог в пределах 1 п. п. от квинтиля: {close}; иначе: {len(far)}")
for x in far[:12]:
    print("   ", x)
