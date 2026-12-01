"""Аудит korea_rule / turkey_rule: свеча отмечается проверенной до получения свечей монет и при пустом списке контрактов."""
import os, sys, tempfile, time
os.environ["STATE_FILE"] = os.path.join(tempfile.mkdtemp(), "state.json")
os.environ["POSITION_USDT"] = "1"
sys.path.insert(0, "/home/user/margin_call/bot")
import scanner, trader  # noqa: E402

T = 1_790_000_000 // 900 * 900
CLOCK = [T + 20]
time.time = lambda: CLOCK[0]
LOG = []
scanner.log = lambda *a, **k: LOG.append(" ".join(str(x) for x in a))
trader.mark_price = lambda sym: 1.15
trader.funding_hourly = lambda sym: None
trader.funding_rates = lambda sym, since: []
FAILK = {"on": True}
CALLS = []

def klines(sym, n):
    """Спокойные свечи и памп +15% на последней закрытой."""
    rows = []
    for i in range(n, 0, -1):
        ot = T - i * 900
        c = 1.15 if i == 1 else 1.0
        rows.append([ot * 1000, "1", str(c), "1", str(c), "1", ot * 1000 + 899999, "100000", 10, "1", "50000"])
    return rows

def http_json(url, timeout=30):
    CALLS.append(url.split("?")[0].rsplit("/", 1)[-1] + ":" + (url.split("symbol=")[1].split("&")[0] if "symbol=" in url else ""))
    if "fapi.binance.com/fapi/v1/klines" in url:
        sym = url.split("symbol=")[1].split("USDT")[0]
        if sym == "AAA" and FAILK["on"]:
            return None
        return klines(sym, int(url.split("limit=")[1]))
    return None

scanner.http_json = http_json
scanner.ticker24 = lambda: [{"symbol": "AAAUSDT", "highPrice": "1.15", "lowPrice": "1.0"}]
scanner._kr_list = lambda: {"upbit": {"AAA"}, "bithumb": set()}
scanner._kr_volume = lambda ex, coin, T: 1e6
scanner.spot_json = lambda path, timeout=15: None

print("=== 1. Binance не отдал свечи AAA в первом проходе, во втором отдал")
trader._contracts = {"AAAUSDT": {}, "BTCUSDT": {}}
trader.contract = lambda sym: trader._contracts.get(f"{sym}USDT")
st = {}
m1 = scanner.korea_rule(st)
print("проход 1:", m1, "| kr_last_T отмечен:", st.get("kr_last_T") == T, "|", [x for x in LOG if "не проверены" in x])
FAILK["on"] = False; CLOCK[0] = T + 80; LOG.clear(); CALLS.clear()
m2 = scanner.korea_rule(st)
print("проход 2 (через минуту, свечи есть):", m2, "| запросов:", len(CALLS), "| сделок 🇰🇷:", len(st.get("virtual_KR", {}).get("trades", [])))

print("=== 2. список контрактов пуст (exchangeInfo не ответил), ticker/24hr ответил")
trader._contracts = {}
trader.contract = lambda sym: None
st = {}; LOG.clear(); CLOCK[0] = T + 20
m = scanner.korea_rule(st)
print("korea_rule:", m, "| kr_last_T отмечен:", st.get("kr_last_T") == T, "| строк в журнале:", LOG)
scanner.spot_json = lambda path, timeout=15: [{"symbol": "USDTTRY", "price": "40"}, {"symbol": "AAATRY", "price": "40"}] if "ticker/price" in path else None
st = {}; LOG.clear()
m = scanner.turkey_rule(st)
print("turkey_rule:", m, "| tr_last_T отмечен:", st.get("tr_last_T") == T, "| строк в журнале:", LOG)
st = {}; LOG.clear()
m = scanner.kr_top_rule(st) if False else None
