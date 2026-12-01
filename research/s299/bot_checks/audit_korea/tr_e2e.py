"""Аудит turkey_rule с подменой: окна запросов (час доли, 168 часов нормы), пороги, вход."""
import os, sys, tempfile, time
os.environ["STATE_FILE"] = os.path.join(tempfile.mkdtemp(), "state.json")
os.environ["POSITION_USDT"] = "1"
sys.path.insert(0, "/home/user/margin_call/bot")
import scanner, trader  # noqa: E402
T = (1_790_000_000 // 86400 * 86400) + 13 * 3600 + 900       # 13:15 UTC
H = T // 3600 * 3600
CLOCK = [T + 20]; time.time = lambda: CLOCK[0]
LOG = []; scanner.log = lambda *a, **k: LOG.append(" ".join(str(x) for x in a))
trader.mark_price = lambda sym: None; trader.funding_hourly = lambda sym: None
REQ = []
USDTRY = 40.0
def http_json(url, timeout=30):
    REQ.append(url.split("fapi/v1/")[1] if "fapi" in url else url)
    q = dict(x.split("=") for x in url.split("?")[1].split("&"))
    if q["interval"] == "15m":
        n = int(q["limit"]); rows = []
        for i in range(n, 0, -1):
            ot = T - i * 900 + (900 if n == 18 else 0)     # как Binance: последняя — ещё открытая свеча
            c = 1.12 if ot >= T - 900 else 1.0
            rows.append([ot * 1000, "1", str(c), "1", str(c), "1", 0, "100000"])   # фьючерс 100 тыс. $ за 15 мин
        return rows
    end = int(q["endTime"]) // 1000 + 1                      # 1h: последние limit часов с открытием ≤ endTime
    last_open = (end - 1) // 3600 * 3600
    return [[(last_open - 3600 * i) * 1000, "1", "1", "1", "1", "1", 0, "400000"] for i in range(int(q["limit"]) - 1, -1, -1)]
def spot_json(path, timeout=15):
    REQ.append(path)
    if "ticker/price" in path:
        return [{"symbol": "USDTTRY", "price": str(USDTRY)}, {"symbol": "AAATRY", "price": "40"}]
    q = dict(x.split("=") for x in path.split("?")[1].split("&"))
    if q["interval"] == "15m":
        end = int(q["endTime"]) // 1000 + 1
        return [[(end - 900 * i) * 1000, 0, 0, 0, 0, 0, 0, str(25000 * USDTRY)] for i in range(4, 0, -1)]   # 25 тыс. $ за 15 мин → доля 20%
    end = int(q["endTime"]) // 1000 + 1; last_open = (end - 1) // 3600 * 3600
    return [[(last_open - 3600 * i) * 1000, 0, 0, 0, 0, 0, 0, str(20000 * USDTRY)] for i in range(int(q["limit"]) - 1, -1, -1)]  # норма 20/(20+400)=4,8%
scanner.http_json = http_json; scanner.spot_json = spot_json
scanner.ticker24 = lambda: [{"symbol": "AAAUSDT", "highPrice": "1.12", "lowPrice": "1.0"}]
trader._contracts = {"AAAUSDT": {}, "BTCUSDT": {}}; trader.contract = lambda sym: trader._contracts.get(f"{sym}USDT")
st = {}
m = scanner.turkey_rule(st)
print("сообщения:", [x.replace("\n", " | ")[:260] for x in m])
print("журнал:", LOG)
for r in REQ:
    if "interval=1h" in r:
        end = int(r.split("endTime=")[1].split("&")[0])
        print("запрос часов:", r.split("?")[0][-12:], "endTime −", (H * 1000 - end) / 3600000, "ч от начала текущего часа; limit", r.split("limit=")[1])
