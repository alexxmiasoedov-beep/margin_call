"""Проверка 2б: как часто бот может повторить вход в соседнем окне при случайной фазе проходов и разной длительности расчёта.
Порядок прохода как в scanner.cycle: scan (… c4_rule последним из правил) → записи данных → virt_manage. Проход — раз в
POLL_SEC = 60 с от начала прошлого (как run_loop: длинный опрос Telegram добавляет до ~1,5 с), не раньше конца + 5 с."""
import random
import harness as h
from harness import scanner, trader, T0, H, D, CLOCK, LOG

h.REAL_API[0] = False
good = {}
for rule in scanner.C4_RULES:                       # признаки, при которых голосов ≥ 3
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
NWIN = 60
st = h.ready_panel(("AAA",), T0 + NWIN * 4 * H, days=33 + NWIN // 6 + 1)
scanner._c4_save = lambda: None
rng = random.Random(5)
for dmin, dmax in ((2, 5), (5, 20), (20, 60)):
    state = {}
    DUR = [0.0]
    basket0 = scanner._c4_alt_basket
    def basket():                                   # расчёт признаков занял DUR с — вход позже начала c4_rule
        CLOCK[0] += DUR[0]
        return basket0()
    scanner._c4_alt_basket = basket
    t = T0 - 300 + rng.uniform(0, 60); end = T0 + NWIN * 4 * H + 1500
    blocked = entered = 0
    while t < end:
        Tw = int(t // (4 * H) * 4 * H)
        if 1500 < t - Tw < 4 * H - 260:             # вне окон — сразу к следующей отметке (ускорение прогона): проходы
            t = Tw + 4 * H - 200 + rng.uniform(0, 60)   # за 2–3 мин до отметки идут как обычно
            continue
        start = t
        CLOCK[0] = start + rng.uniform(2, 10)       # правила до 🗳
        DUR[0] = rng.uniform(dmin, dmax)
        n0 = len(state.get("virtual_C4", {}).get("trades", []))
        LOG.clear()
        scanner.c4_rule(state)
        n1 = len(state.get("virtual_C4", {}).get("trades", []))
        entered += n1 - n0
        blocked += sum("не открыт" in l for l in LOG)
        CLOCK[0] += rng.uniform(0.5, 5)             # записи данных перед virt_manage
        trader.virt_manage(state)
        t = max(start + 60 + rng.uniform(0, 1.5), CLOCK[0] + 5)
    scanner._c4_alt_basket = basket0
    print(f"расчёт признаков {dmin}–{dmax} с: окон {NWIN + 1}, сигнал в каждом; входов бота {entered}, отказов «занято» {blocked} "
          f"→ бот взял {entered / (NWIN + 1):.0%} окон (бэктест — 100%)")
