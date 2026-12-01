"""F3: остатки не опрашивались > 34 мин (пауза после сбоев узлов 2→4→8→16→30 мин, простой бота) — первый же скачок
отбрасывается как «не разобран вовремя», хотя сметание было минуту назад и вход ещё впереди."""
from sol_harness import *
s = new_state()
# узлы Solana не отвечают: паузы растут
SOL["down"] = True
t_start = CLOCK[0]
fails = 0
while fails < 5:
    CLOCK[0] += 60
    r = solana_pass(s)
    if r == "poll-fail":
        fails += 1; print(f"  сбой {fails}: +{(CLOCK[0] - t_start) / 60:.0f} мин, пауза {s['rpc_wait'] // 60} мин")
SOL["down"] = False
CLOCK[0] = s["rpc_next"] - 60                 # за минуту до конца паузы — сметание 1,2% обращения
sweep("sigBIG", 12e6, CLOCK[0])
ts = CLOCK[0]
CLOCK[0] = s["rpc_next"] + 1
r = solana_pass(s)
te = int(-(-(ts + 900) // 900) * 900)
print(f"первый опрос после паузы (+{(CLOCK[0] - t_start) / 60:.0f} мин от прошлого удачного): {r}")
print("  строки:", LOG)
print(f"  сметание было {CLOCK[0] - ts:.0f} с назад; вход был бы в te = +{(te - CLOCK[0]) / 60:.0f} мин; pend: {s.get('pend')}; cand: {s.get('cand')}; last: {s.get('last')}")
print("  запросов getSignaturesForAddress:", SOL["calls"].count("getSignaturesForAddress"))
