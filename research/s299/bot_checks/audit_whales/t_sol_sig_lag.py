"""F2a: остаток уже вырос (getMultipleAccounts), а узел, отдавший подписи, сметания ещё не показывает — кандидат удаляется.
F2b: после сметания на счёте больше 25 операций (limit 25) — сметание не попадает в выдачу."""
from sol_harness import *
import sol_harness as Hh
# --- F2a
s = new_state()
CLOCK[0] += 125
sweep("sigBIG", 12e6, CLOCK[0] - 3)
SOL["hide_sig"] = {"sigBIG"}                   # узел с подписями отстаёт на несколько секунд
r = solana_pass(s)
print("F2a проход 1:", r, "| cand:", s.get("cand"), "| pend:", s.get("pend"), "| строки:", LOG)
SOL["hide_sig"] = set()
for k in range(40):
    CLOCK[0] += 60; solana_pass(s)
print("F2a после 40 проходов: pend:", s.get("pend"), "→", "потеряно молча" if not s.get("pend") else "найдено")

# --- F2b: бурный счёт — 5 операций в минуту до и после сметания; разбор 6 за проход
ACC_SIGS.clear(); TX.clear(); BAL[ACC] = 1000.0; SOL["calls"].clear()
s = new_state()
t_prev = CLOCK[0]
CLOCK[0] += 125
k = 0
def small(ts):
    global k
    k += 1; sweep(f"small{k}", 10.0, ts)
for i in range(25):                            # 5 мин до прошлого опроса: 5 операций в минуту (окно since − 300)
    small(t_prev - 300 + i * 12)
sweep("sigBIG", 12e6, t_prev + 5)              # сметание сразу после прошлого опроса
for i in range(10):                            # ещё 10 мелких за 2 мин после сметания
    small(t_prev + 10 + i * 11)
out = []
for p in range(45):
    r = solana_pass(s)
    out.append((p, r, len(s.get("cand") or {}), bool(s.get("pend"))))
    if LOG: print("  проход", p, LOG)
    CLOCK[0] += 60
    for i in range(5):                         # поток продолжается: 5 операций в минуту
        small(CLOCK[0] - 60 + i * 12)
    if not s.get("cand") and p > 3: break
print("F2b:", out[:8], "…")
print("F2b итог: pend:", s.get("pend"), "| расшифровано сметание:", "sigBIG" in s.get("seen", {}), "→",
      "потеряно молча" if not s.get("pend") else "найдено")
