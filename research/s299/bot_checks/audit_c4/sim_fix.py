"""Проверка предложенной правки F3 (только подмена в памяти, код бота не меняется): срок сделки 🗳 — до следующей отметки
сетки; перед голосованием закрываются истёкшие сделки. Тот же прогон, что sim_reentry.py."""
import random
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
scanner._c4_save = lambda: None
NWIN = 60
st = h.ready_panel(("AAA",), T0 + NWIN * 4 * H, days=33 + NWIN // 6 + 1)
rng = random.Random(5)
for variant in ("только срок до отметки сетки", "срок до отметки + закрытие истёкших перед голосованием"):
    state = {}
    vo = trader.virt_open
    def virt_open(state_, key, sym, rule, note, price=None, hold_h=None):
        if key == "virtual_C4":
            T = int(CLOCK[0] // scanner.C4_GRID * scanner.C4_GRID)
            hold_h = (T + scanner.C4_GRID - CLOCK[0]) / 3600
        return vo(state_, key, sym, rule, note, price=price, hold_h=hold_h)
    trader.virt_open = virt_open
    DUR = [0.0]; b0 = scanner._c4_alt_basket
    def basket():
        CLOCK[0] += DUR[0]; return b0()
    scanner._c4_alt_basket = basket
    t = T0 - 300 + rng.uniform(0, 60); end = T0 + NWIN * 4 * H + 1500
    entered = blocked = 0
    while t < end:
        Tw = int(t // (4 * H) * 4 * H)
        if 1500 < t - Tw < 4 * H - 260:
            t = Tw + 4 * H - 200 + rng.uniform(0, 60); continue
        start = t
        CLOCK[0] = start + rng.uniform(2, 10); DUR[0] = rng.uniform(5, 40)
        if variant.startswith("срок до отметки +"):
            trader.virt_manage(state)                # закрыть истёкшие перед правилом
        n0 = len(state.get("virtual_C4", {}).get("trades", [])); LOG.clear()
        scanner.c4_rule(state)
        entered += len(state.get("virtual_C4", {}).get("trades", [])) - n0
        blocked += sum("не открыт" in l for l in LOG)
        CLOCK[0] += rng.uniform(0.5, 5)
        trader.virt_manage(state)
        t = max(start + 60 + rng.uniform(0, 1.5), CLOCK[0] + 5)
    trader.virt_open = vo; scanner._c4_alt_basket = b0
    print(f"{variant}: окон {NWIN + 1}, входов {entered}, отказов «занято» {blocked}")
