"""Тест двойника ⏰²⁴ (virtual_O924: те же входы, что у ⏰, выход через сутки — 23 ч 45 мин, без тейка, стоп 10%) с подменой
Binance, Upbit и Bithumb. Запуск из корня репозитория: python3 research/s277/o924_test.py. Состояние — во временной папке,
сеть не нужна."""
import os
import sys
import tempfile
import time
from datetime import datetime, timezone

os.environ["STATE_FILE"] = os.path.join(tempfile.mkdtemp(), "state.json")
os.environ["POSITION_USDT"] = "1"
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "bot"))
import scanner, trader  # noqa: E402

DAY0 = 1_790_000_000 // 86400 * 86400                             # полночь UTC
CLOCK = [DAY0 + 300]
time.time = lambda: CLOCK[0]
trader.mark_price = lambda sym: 1.06 if sym == "AAA" else None    # AAA — как закрытие в 01:00; у остальных цена из price=
trader.funding_hourly = lambda sym: None
trader.funding_paid = lambda sym, a, b: 0.0
fails = []


def check(cond, what):
    print(("OK   " if cond else "FAIL ") + what)
    if not cond:
        fails.append(what)


UP_FX, BT_FX = 1400.0, 1350.0
MK = {}                                                           # фьючерс → (рост за час, оборот фьючерса $, Upbit $, Bithumb $)


def kline_rows(sym, T):
    rise, fut = MK[sym][0], MK[sym][1]
    rows = []
    for i in range(6, -1, -1):
        ot = T - i * 900
        close_t = ot + 900
        c = 1.0 if close_t <= T - 3600 else (1.0 + rise if close_t >= T else 1.0 + rise * (close_t - (T - 3600)) / 3600)
        qv = fut / 4 if T - 3600 < close_t <= T else 1e5
        rows.append([ot * 1000, c, c, c, c, 1.0, close_t * 1000 - 1, qv])
    return rows


def http_json(url, timeout=30):
    T = int(time.time() // 3600 * 3600)
    if "fapi.binance.com/fapi/v1/klines" in url:
        sym = url.split("symbol=")[1].split("USDT")[0]
        return kline_rows(sym, T) if sym in MK else None
    ex = "upbit" if "upbit" in url else "bithumb"
    coin = url.split("market=")[1].split("&")[0][4:]
    if coin == "USDT":
        return [{"trade_price": UP_FX if ex == "upbit" else BT_FX}]
    usd = MK[coin][2 if ex == "upbit" else 3]
    fx = UP_FX if ex == "upbit" else BT_FX
    return [{"candle_date_time_utc": datetime.fromtimestamp(T - 3600 + q * 900, timezone.utc).strftime("%Y-%m-%dT%H:%M:%S"),
             "candle_acc_trade_price": usd / 4 * fx} for q in range(4)]


scanner.http_json = http_json
scanner.ticker24 = lambda: [{"symbol": f"{s}USDT", "highPrice": "1.10", "lowPrice": "1.0"} for s in MK]
scanner._kr_list = lambda: {"upbit": set(MK), "bithumb": set(MK)}
trader.contract = lambda sym: {"symbol": sym, "onboard": 1_700_000_000}
state = {}


def at(day, hh, mm):
    CLOCK[0] = DAY0 + day * 86400 + hh * 3600 + mm * 60
    trader._contracts = {f"{s}USDT": {} for s in MK}
    return scanner.open9_rule(state)


def trades(key):
    return state.get(key, {}).get("trades", [])


# 1. настройки журнала
cfg = trader.VIRTUALS["virtual_O924"]
check(cfg["icon"] == "⏰²⁴" and cfg["params"](None) == (None, 10.0) and cfg.get("own"), "⏰²⁴: свои сигналы, без тейка, стоп 10%")
check(cfg.get("hold_h") == 23.75 and cfg.get("cooldown_h") == 20 and cfg.get("pause_h") == 0.0 and cfg.get("lev") == 1,
      "срок 23 ч 45 мин, кулдаун 20 ч, без паузы после стопа, плечо ×1")
check(cfg.get("twin") == "virtual_O9", "близнец ⏰")
keys = list(trader.VIRTUALS)
check(keys.index("virtual_O924") == keys.index("virtual_O9") + 1, "⏰²⁴ идёт сразу после ⏰ — закрытия склеиваются по порядку")

# 2. 01:05 UTC: скачок +6% при доле Кореи 30% → шорт ⏰ и ⏰²⁴ одной записью
MK.update(AAA=(0.06, 7e6, 2e6, 1e6))
msgs = at(0, 1, 5)
o9, o24 = trades("virtual_O9"), trades("virtual_O924")
check(len(o9) == 1 and len(o24) == 1 and o24[0]["sym"] == "AAA", "01:05 — шорт AAA и в ⏰, и в ⏰²⁴")
check(o24 and o24[0]["tp"] is None and abs(o24[0]["sl"] - 1.06 * 1.1) < 1e-9 and o24[0]["lev"] == 1
      and abs(o24[0]["opened"] + o24[0]["hold_h"] * 3600 - (DAY0 + 3600 + 23.75 * 3600)) < 60,
      "⏰²⁴: вход по закрытию в 01:00, без тейка, стоп +10%, срок — до 00:45 UTC следующих суток")
check(o9 and o9[0]["tp_pct"] == 10 and o9[0]["sl_pct"] == 25
      and abs(o9[0]["opened"] + o9[0]["hold_h"] * 3600 - (DAY0 + 3600 + 47.75 * 3600)) < 60,
      "⏰: тейк 10 / стоп 25, срок — до 00:45 UTC через двое суток")
check(len(msgs) == 1 and "⏰²⁴ тот же шорт" in msgs[0] and msgs[0].startswith("⏰"),
      "совместный вход — одна строка к сообщению ⏰, отдельного сообщения нет")

# 3. повторный проход в тот же час — без дублей
check(at(0, 1, 7) == [] and len(trades("virtual_O924")) == 1, "01:07 — повторного прохода нет")

# 4. через 23 ч 45 мин: ⏰²⁴ закрыт по времени, ⏰ держит
trader._virt_scan = lambda t: None
CLOCK[0] = DAY0 + 86400 + 50 * 60                                 # 00:50 следующих суток
for t in trades("virtual_O9") + trades("virtual_O924"):
    t["v_chk"] = 0
msgs = trader.virt_manage(state)
t24 = trades("virtual_O924")[0]
check(t24.get("closed") and str(t24.get("reason")).startswith("выход по времени (23."), f"⏰²⁴ закрыт по времени: {t24.get('reason')}")
check(not trades("virtual_O9")[0].get("closed"), "⏰ через сутки ещё открыт (48 ч)")
check(any(m.startswith("⏰²⁴") for m in msgs), "закрытие ⏰²⁴ — своим сообщением")

# 5. следующий день: AAA снова прыгнул → ⏰ занят (сделка открыта), ⏰²⁴ входит снова — как в бэктесте, где соседние дни —
#    отдельные сделки
msgs = at(1, 1, 3)
check(len(trades("virtual_O9")) == 1, "⏰: сделка ещё открыта — второй нет")
check(len(trades("virtual_O924")) == 2 and not trades("virtual_O924")[1].get("closed"), "⏰²⁴: новая сделка на второй день")
check(len(msgs) == 1 and msgs[0].startswith("⏰²⁴"), "вход только ⏰²⁴ — своим сообщением")

# 6. кулдаун: в 20 ч от входа новой сделки нет
st6 = {}
trader.virt_open(st6, "virtual_O924", "BBB", "O9", "тест", price=1.0)
st6["virtual_O924"]["trades"][0].update(closed=CLOCK[0], reason="стоп")
check(trader.virt_open(st6, "virtual_O924", "BBB", "O9", "повтор", price=1.0) is None, "в 20 ч от входа ⏰²⁴ не входит снова")
st6["virtual_O924"]["trades"][0]["opened"] -= 20 * 3600 + 60
check(trader.virt_open(st6, "virtual_O924", "BBB", "O9", "через 20 ч", price=1.0) is not None, "через 20 ч после входа — новая сделка")

# 7. стоп 10%: стоп у обоих в одном проходе → строка ⏰²⁴ к сообщению ⏰
st7 = {}
trader.virt_open(st7, "virtual_O9", "CCC", "O9", "тест", price=1.0)
trader.virt_open(st7, "virtual_O924", "CCC", "O9", "тест", price=1.0)
trader._virt_scan = lambda t: "стоп"
for t in st7["virtual_O9"]["trades"] + st7["virtual_O924"]["trades"]:
    t["v_chk"] = 0
msgs = trader.virt_manage(st7)
t24 = st7["virtual_O924"]["trades"][0]
check(t24.get("reason") == "стоп" and abs(t24["exit"] - 1.1) < 1e-9, "⏰²⁴: стоп по цене +10%")
check(len(msgs) == 1 and "⏰²⁴ стоп" in msgs[0], "оба закрылись в одном проходе — строка ⏰²⁴ в сообщении ⏰")

# 8. стоп только у ⏰²⁴ — отдельное сообщение, ⏰ открыт
st8 = {}
trader.virt_open(st8, "virtual_O9", "DDD", "O9", "тест", price=1.0)
trader.virt_open(st8, "virtual_O924", "DDD", "O9", "тест", price=1.0)
trader._virt_scan = lambda t: "стоп" if t.get("sl_pct") == 10.0 else None
for t in st8["virtual_O9"]["trades"] + st8["virtual_O924"]["trades"]:
    t["v_chk"] = 0
msgs = trader.virt_manage(st8)
check(st8["virtual_O924"]["trades"][0].get("reason") == "стоп" and not st8["virtual_O9"]["trades"][0].get("closed")
      and len(msgs) == 1 and msgs[0].startswith("⏰²⁴"), "стоп только у ⏰²⁴ — его сообщение, ⏰ держит")

# 9. выгрузка знает ⏰²⁴
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tools", "export_signals.py")).read()
check('("virtual_O924", "⏰²⁴")' in src, "tools/export_signals.py выгружает ⏰²⁴")

print("\nВсе проверки пройдены" if not fails else f"\nНЕ ПРОЙДЕНО: {len(fails)}")
sys.exit(1 if fails else 0)
