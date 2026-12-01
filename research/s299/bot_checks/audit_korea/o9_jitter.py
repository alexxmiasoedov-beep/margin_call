"""Аудит: ⏰ (virtual_O9, cooldown_h 24, hold 48 ч) при проверке раз в сутки. Подмена сети — как в research/s277/o924_test.py."""
import os, sys, tempfile, time
from datetime import datetime, timezone
os.environ["STATE_FILE"] = os.path.join(tempfile.mkdtemp(), "state.json")
os.environ["POSITION_USDT"] = "1"
sys.path.insert(0, "/home/user/margin_call/bot")
import scanner, trader  # noqa: E402

DAY0 = 1_790_000_000 // 86400 * 86400
CLOCK = [DAY0 + 300]
time.time = lambda: CLOCK[0]
trader.mark_price = lambda sym: 1.06
trader.funding_hourly = lambda sym: None
trader.funding_paid = lambda sym, a, b=None: 0.0
scanner.log = lambda *a, **k: None
UP_FX, BT_FX = 1400.0, 1350.0
MK = {"AAA": (0.06, 7e6, 2e6, 1e6)}

def kline_rows(sym, T):
    rise, fut = MK[sym][0], MK[sym][1]; rows = []
    for i in range(6, -1, -1):
        ot = T - i * 900; close_t = ot + 900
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
    usd = MK[coin][2 if ex == "upbit" else 3]; fx = UP_FX if ex == "upbit" else BT_FX
    return [{"candle_date_time_utc": datetime.fromtimestamp(T - 3600 + q * 900, timezone.utc).strftime("%Y-%m-%dT%H:%M:%S"),
             "candle_acc_trade_price": usd / 4 * fx} for q in range(4)]

scanner.http_json = http_json
scanner.ticker24 = lambda: [{"symbol": f"{s}USDT", "highPrice": "1.10", "lowPrice": "1.0"} for s in MK]
scanner._kr_list = lambda: {"upbit": set(MK), "bithumb": set(MK)}
trader.contract = lambda sym: {"symbol": sym, "onboard": 1_700_000_000}

def at(state, day, hh, mm, ss=0):
    CLOCK[0] = DAY0 + day * 86400 + hh * 3600 + mm * 60 + ss
    trader._contracts = {f"{s}USDT": {} for s in MK}
    return scanner.open9_rule(state)

def manage(state, day, hh, mm, ss=0, scan=None):
    CLOCK[0] = DAY0 + day * 86400 + hh * 3600 + mm * 60 + ss
    trader._virt_scan = scan or (lambda t: None)
    for k in ("virtual_O9", "virtual_O924"):
        for t in state.get(k, {}).get("trades", []):
            t["v_chk"] = 0
    return trader.virt_manage(state)

def n(state, key): return len(state.get(key, {}).get("trades", []))
def last(state, key): return state[key]["trades"][-1]

print("=== Сценарий 1: день 1 вход в 01:05, ⏰ закрыт тейком в 05:00; день 2 проход в 01:03 (раньше по минутам)")
st = {}
at(st, 0, 1, 5)
print("день 1: ⏰", n(st, "virtual_O9"), "⏰²⁴", n(st, "virtual_O924"))
manage(st, 0, 5, 0, scan=lambda t: "тейк" if t.get("tp") else None)
print("05:00: ⏰ закрыт:", last(st, "virtual_O9").get("reason"), "| ⏰²⁴ открыт:", not last(st, "virtual_O924").get("closed"))
manage(st, 1, 0, 51)
print("00:51 дня 2: ⏰²⁴ закрыт:", last(st, "virtual_O924").get("reason"))
msgs = at(st, 1, 1, 3)
print("день 2, 01:03: сделок ⏰", n(st, "virtual_O9"), "(ожидалось 2 — прошлая закрыта, это новый день), ⏰²⁴", n(st, "virtual_O924"))
print("   сообщений:", [m.split(":")[0] for m in msgs], "| o9_last_T отмечен:", st.get("o9_last_T") == DAY0 + 86400 + 3600)

print("=== Сценарий 1б: то же, но день 2 проход в 01:06 (позже по минутам)")
st = {}
at(st, 0, 1, 5)
manage(st, 0, 5, 0, scan=lambda t: "тейк" if t.get("tp") else None)
manage(st, 1, 0, 51)
at(st, 1, 1, 6)
print("день 2, 01:06: сделок ⏰", n(st, "virtual_O9"), ", ⏰²⁴", n(st, "virtual_O924"))

print("=== Сценарий 2: день 1 вход в 01:01, ⏰ без тейка и стопа (48 ч); день 3 проход в 01:02 — срок вышел минуту назад,")
print("    но open9_rule идёт раньше virt_manage того же прохода")
st = {}
at(st, 0, 1, 1)
manage(st, 1, 0, 51)        # ⏰²⁴ закрыт по времени
manage(st, 1, 1, 30)        # обычные проходы
manage(st, 2, 0, 59)        # последний проход перед 01:00 дня 3: 48 ч ещё не прошли
print("перед днём 3: ⏰ открыт:", not last(st, "virtual_O9").get("closed"))
at(st, 2, 1, 2)             # scan(): open9_rule
m2 = manage(st, 2, 1, 2, 5)  # затем virt_manage того же прохода
print("день 3, 01:02: сделок ⏰", n(st, "virtual_O9"), "(в бэктесте — отдельная сделка: прошлая вышла по времени в 01:00)")
print("   после virt_manage того же прохода ⏰ закрыт:", st["virtual_O9"]["trades"][0].get("reason"))

print("=== Сценарий 3: ⏰²⁴ — вход дня 1 опоздал (повтор до 01:09 + долгий проход → 01:14:30); день 2 проход в 01:00:20,")
print("    предыдущий проход (virt_manage) был в 00:59:20")
st = {}
at(st, 0, 1, 9)             # правило стартовало в 01:09
for k in ("virtual_O9", "virtual_O924"):
    last(st, k)["opened"] = DAY0 + 3600 + 14 * 60 + 30     # вход записан позже: долгие запросы внутри прохода
manage(st, 1, 0, 59, 20)
print("00:59:20 дня 2: ⏰²⁴ закрыт:", bool(last(st, "virtual_O924").get("closed")), "(срок до", time.strftime("%H:%M:%S", time.gmtime(last(st, "virtual_O924")["opened"] + 23.75 * 3600)), ")")
at(st, 1, 1, 0, 20)
print("день 2, 01:00:20: сделок ⏰²⁴", n(st, "virtual_O924"), "(ожидалось 2)")
