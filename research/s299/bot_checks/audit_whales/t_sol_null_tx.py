"""F1: getTransaction вернул null (операция ещё не видна узлу) — подпись помечается разобранной, кандидат удаляется."""
from sol_harness import *
s = new_state()
CLOCK[0] += 125
sweep("sigBIG", 12e6, CLOCK[0] - 5)            # сметание 1,2% обращения за 5 с до опроса
SOL["null_tx"] = {"sigBIG"}                    # узел ещё не отдаёт операцию: {"result": null}
r = solana_pass(s)
print("проход 1:", r, "| pend:", s.get("pend"), "| cand:", s.get("cand"), "| seen:", list(s.get("seen", {})), "| строки:", LOG)
SOL["null_tx"] = set()                         # через минуту узел операцию уже отдаёт
for k in range(40):
    CLOCK[0] += 60
    solana_pass(s)
print("после 40 проходов: pend:", s.get("pend"), "| cand:", s.get("cand"), "| last:", s.get("last"))
print("ИТОГ:", "событие потеряно молча (ни строки в журнале, ни повтора)" if not s.get("pend") else "событие найдено")
