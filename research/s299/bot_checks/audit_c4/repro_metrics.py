"""Проверка 1: scanner._c4_metrics на ответах futures/data, как у настоящего Binance."""
import harness as h
from harness import scanner, trader, T0, H, D, CLOCK, LOG, CALLS

T = T0; CLOCK[0] = T + 120
print("== 1. Монета с полной историей (фьючерсу 400 сут), API как у настоящего Binance")
CALLS.clear(); LOG.clear()
met, tkr = scanner._c4_metrics("AAA", T, CLOCK[0])
print("   _c4_metrics →", (None if met is None else f"{len(met)} строк"), "| tkr =", tkr)
for c in CALLS:
    print("   запрос:", c[:140])
print("   журнал:", LOG[-1] if LOG else "—")

print("== 2. Молодой фьючерс (15 сут): строк < 500")
h.ONBOARD["YNG"] = T - 15 * D
CALLS.clear(); LOG.clear()
met, tkr = scanner._c4_metrics("YNG", T, CLOCK[0])
print("   _c4_metrics →", (None if met is None else f"{len(met)} строк, {min(met) - (T - H)} … {max(met) - (T - H)} с от T−1ч"), "| tkr =", tkr)

print("== 3. Та же монета, подмена как в research/s225/c4_test.py (первые limit строк от startTime)")
h.REAL_API[0] = False
met, tkr = scanner._c4_metrics("AAA", T, CLOCK[0])
print("   _c4_metrics →", (None if met is None else f"{len(met)} строк"), "| tkr =", tkr)
h.REAL_API[0] = True

print("== 4. c4_rule целиком: окно T, монеты AAA (400 сут) и YNG (15 сут) в канале")
st = h.ready_panel(("AAA", "YNG"), T)
state = {}
LOG.clear()
for i in range(7):
    CLOCK[0] = T + 120 + 60 * i
    msgs = scanner.c4_rule(state)
c = state["c4"]
print("   попыток", c["tries"], "| done", c["done"], "| проверено (seen):", c["seen"], "| сделок:", [t["sym"] for t in state.get("virtual_C4", {}).get("trades", [])])
for ln in LOG:
    if "КОМИТЕТ" in ln:
        print("   журнал:", ln[:200])
print("   строк «http_json fail … HTTP Error 400» за окно:", sum("HTTP Error 400" in ln for ln in LOG))
