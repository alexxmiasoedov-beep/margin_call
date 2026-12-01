"""Аудит 🔝 (kr_top_rule) и 👀 (retail_top_rule): пропуск часов / простой и сбой цены на входе. Подмена — как в research/s65/kt_test.py."""
import os, sys, tempfile, time
os.environ["STATE_FILE"] = os.path.join(tempfile.mkdtemp(), "state.json")
os.environ["POSITION_USDT"] = "1"
sys.path.insert(0, "/home/user/margin_call/bot")
import scanner, trader  # noqa: E402

H0 = 1_790_000_000 // 3600
CLOCK = [H0 * 3600 + 120]
time.time = lambda: CLOCK[0]
PX = {"ok": True}
trader.mark_price = lambda sym: 1.0 if PX["ok"] else None
trader.funding_hourly = lambda sym: None
scanner.log = lambda *a, **k: None
MAJ = ("BTC", "ETH", "XRP", "DOGE", "SOL", "SUI", "ONDO", "ADA", "WLD", "SHIB")
COINS = ["AAA", "BBB", "CCC", "DDD", "EEE", "FFF", "GGG", "HHH", "III", "JJJ", "NEW"]
trader._contracts = {f"{c}USDT": {} for c in COINS}
trader.contract = lambda sym: {"symbol": sym, "onboard": 1_700_000_000}
VOL = {}
scanner._kt_volumes = lambda: (dict(VOL), "")
scanner._kt_fetch = lambda: ({"upbit": dict(VOL), "bithumb": {}}, "")
scanner._rt_try_volumes = lambda: ({}, "")

def setv(**kw):
    VOL.clear(); VOL.update(kw)

def hour(state, h, rt=False):
    CLOCK[0] = (H0 + h) * 3600 + 120
    m = scanner.kr_top_rule(state)
    if rt:
        m += scanner.retail_top_rule(state)
    return m

def syms(state, key="virtual_KT"):
    return [t["sym"] for t in state.get(key, {}).get("trades", [])]

TOP = dict(AAA=60e6, BBB=50e6, CCC=40e6, DDD=30e6, EEE=20e6, FFF=1e6)

print("=== 1. простой 8 суток: пятёрка все это время та же")
st = {}
setv(**TOP)
for h in range(0, 24 * 9):            # 9 суток работы: разогрев прошёл, сделок нет (пятёрка не менялась)
    hour(st, h)
print("до простоя: сделок 🔝", len(syms(st)))
h = 24 * 9 + 24 * 8                   # бот стоял 8 суток (HALT, сбой сервера); пятёрка в Корее не менялась
m = hour(st, h)
print("первый час после простоя: сделки 🔝", syms(st), "| сообщений", len(m))

print("=== 2. простой 30 ч: за это время NEW вошла в пятёрку (26 ч назад) и до сих пор в ней")
st = {}
setv(**TOP)
for h in range(0, 24 * 9):
    hour(st, h)
setv(**dict(TOP, NEW=45e6))
m = hour(st, 24 * 9 + 30)
print("первый час после простоя: сделки 🔝", syms(st), "— вход на 26 ч позже события (бэктест: вход в час события)")

print("=== 3. Binance не отдал цену в час события: история пятёрки уже записана, повтора нет")
st = {}
setv(**TOP)
for h in range(0, 24 * 9):
    hour(st, h)
setv(**dict(TOP, NEW=45e6))
PX["ok"] = False
m = hour(st, 24 * 9)
print("час события, цены нет: сделки", syms(st), "| kt_last_T отмечен:", st["kt_last_T"] == (H0 + 24 * 9) * 3600, "| hist[NEW] записан:", "NEW" in st["kt"]["hist"])
PX["ok"] = True
for k in range(1, 6):
    hour(st, 24 * 9 + k)
print("следующие 5 часов, цена есть: сделки", syms(st), "(событие потеряно: NEW «была в пятёрке за 7 суток»)")

print("=== 4. 👀: то же при простое 8 суток (список Upbit)")
st = {}
setv(**TOP)
for h in range(0, 24 * 9):
    hour(st, h, rt=True)
print("до простоя: сделок 👀", len(syms(st, "virtual_RT")), "🔝", len(syms(st)))
# после простоя 🔝 откроет свои; чтобы показать 👀 отдельно — у 🔝 кулдаун не мешает, но 👀 пропускает монеты со входом 🔝 за 7 сут
m = hour(st, 24 * 9 + 24 * 8, rt=True)
print("первый час после простоя: 🔝", syms(st), "| 👀", syms(st, "virtual_RT"))
