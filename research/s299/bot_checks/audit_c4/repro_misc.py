"""Проверки 5–6: (а) c4_rule при балансе журнала меньше маржи и пустом журнале; (б) load_state на повреждённом state.json."""
import json, os
import harness as h
from harness import scanner, trader, T0, H, D, CLOCK, LOG
h.REAL_API[0] = False
good = {}
for rule in scanner.C4_RULES:
    g = dict(good); ok = True
    for name, op, q in rule:
        v = q + (1e-3 + abs(q) * 1e-3) * (1 if op == "ge" else -1)
        if name in g and not (g[name] >= q if op == "ge" else g[name] <= q):
            ok = False; break
        g.setdefault(name, v)
    if ok:
        good = g
    if scanner.c4_votes(good) >= 3:
        break
good["bor"] = 1e6
scanner.c4_features = lambda T_, coin, fs, st_, *a: good
st = h.ready_panel(("AAA", "BBB"), T0)
trader.MARGIN_USDT = 50.0                      # POSITION_USDT по умолчанию в коде — 50, стартовый баланс журнала — 20
state = {}
print("(а) маржа 50 > баланса журнала 20, сделок в журнале нет:")
for k in range(3):
    CLOCK[0] = T0 + 120 + 60 * k
    try:
        r = scanner.c4_rule(state)
        print(f"   проход {k + 1}: c4_rule → {len(r)} сообщ.; seen {state['c4']['seen']}, done {state['c4']['done']}")
    except Exception as e:
        print(f"   проход {k + 1}: исключение {e!r} (scan запишет «ошибка комитета 🗳», сообщения прохода пропадут); seen {state['c4']['seen']}, done {state['c4']['done']}")

print("(б) повреждённый state.json:")
p = scanner.STATE_FILE
open(p, "w").write('{"subscribers": [111], "virtual_C4": {"trades": [{"sym": "AAA"')      # оборванный файл
s = scanner.load_state()
print("   load_state →", s, "| строк журнала об ошибке:", sum("state" in l.lower() for l in LOG))
scanner.save_state(s)
print("   после первого save_state в файле:", open(p).read())
