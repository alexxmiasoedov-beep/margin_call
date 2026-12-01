"""Проверка 2: повторный вход в ту же монету в следующем окне (T + 4 ч). В бэктесте (s223/committee.honest) сделка окна T
кончается в T + 4 ч и наблюдение T + 4 ч берётся (T >= busy). В боте порядок прохода — правила (c4_rule), потом virt_manage."""
import harness as h
from harness import scanner, trader, T0, H, D, CLOCK, LOG

h.REAL_API[0] = False                       # обход ошибки _c4_metrics: здесь проверяется только порядок входа и выхода


def satisfying(nv):
    f = {}
    for rule in scanner.C4_RULES:
        g = dict(f); ok = True
        for name, op, q in rule:
            v = q + (1e-3 + abs(q) * 1e-3) * (1 if op == "ge" else -1)
            if name in g and not (g[name] >= q if op == "ge" else g[name] <= q):
                ok = False; break
            g.setdefault(name, v)
        if ok:
            f = g
        if scanner.c4_votes(f) >= nv:
            return f
    return f


good = dict(satisfying(3), bor=1e6)
scanner.c4_features = lambda T_, coin, fs, st_, *a: good       # голосов ≥ 3 в каждом окне — «устойчивый» сигнал
T = T0
st = h.ready_panel(("AAA",), T + 12 * H, days=33)
state = {}


def run_pass(now):
    """Один проход бота, порядок как в scanner.cycle: scan (…c4_rule) → … → trader.virt_manage."""
    CLOCK[0] = now
    a = scanner.c4_rule(state)
    b = trader.virt_manage(state)
    return a, b


events = []
for w in range(4):                           # окна T, T+4ч, T+8ч, T+12ч
    Tw = T + w * 4 * H
    for k in range(-1, 6):                   # проходы раз в минуту: Tw+10, Tw+70, Tw+130, …
        now = Tw + 70 + 60 * k
        a, b = run_pass(now)
        for m in a:
            events.append((now - T, "ВХОД " + m.split("\n")[1][:60]))
        for m in b:
            events.append((now - T, "ВЫХОД " + m.split("\n")[1][:70]))
        for ln in LOG:
            if "КОМИТЕТ" in ln and "голосов" in ln:
                events.append((now - T, "журнал: " + ln))
        LOG.clear()
for t, e in events:
    print(f"T{t / 3600:+7.3f} ч  {e}")
tr = state["virtual_C4"]["trades"]
print("\nсделок бота за 4 окна:", len(tr), "| входы (ч от T):", [round((t["opened"] - T) / 3600, 2) for t in tr])
print("бэктест (honest: вход в каждом окне, выход T + 4 ч): 4 сделки — окна 0, 4, 8, 12 ч")
