"""Аудит: сквозной проход korea_rule с подменой — 🇰🇷 + 🇰🇷ᶠ (вето фандинга) + 🇰🇷⭐ + 🛒/🛒⁸ + 🟩, сообщения и отсутствие ошибок."""
import os, sys, tempfile, time
from datetime import datetime, timezone
os.environ["STATE_FILE"] = os.path.join(tempfile.mkdtemp(), "state.json")
os.environ["POSITION_USDT"] = "1"
sys.path.insert(0, "/home/user/margin_call/bot")
import scanner, trader  # noqa: E402

T = (1_790_000_000 // 86400 * 86400) + 13 * 3600 + 900       # 13:15 UTC
CLOCK = [T + 20]
time.time = lambda: CLOCK[0]
LOG = []
scanner.log = lambda *a, **k: LOG.append(" ".join(str(x) for x in a))
trader.mark_price = lambda sym: None                         # цены нет — вход по закрытию свечи (price=c)
trader.funding_hourly = lambda sym: None
FUND = {"AAA": -0.002, "1000PEPE": 0.0001, "CCC": 0.0001}
trader.funding_rates = lambda sym, since: [(T - 3600, FUND.get(sym, 0.0))]
SPOTV = {"AAAUSDT": 5e4, "PEPEUSDT": 4e5, "CCCUSDT": 2e4}   # оборот спота за 15 мин
KRV = {("upbit", "AAA"): 3e5, ("bithumb", "AAA"): 1e5, ("upbit", "PEPE"): 0.0}

def fut_klines(sym, n, end=None):
    rows = []
    for i in range(n, 0, -1):
        ot = T - i * 900
        c = 1.16 if i == 1 else 1.0
        rows.append([ot * 1000, "1", str(c), "1", str(c), "1", ot * 1000 + 899999, "250000", 10, "1", "120000"])
    return rows

def http_json(url, timeout=30):
    if "fapi.binance.com/fapi/v1/klines" in url:
        sym = url.split("symbol=")[1].split("USDT")[0]
        return fut_klines(sym, int(url.split("limit=")[1].split("&")[0]))
    raise AssertionError(url)

def spot_json(path, timeout=15):
    if "ticker/price" in path:
        return [{"symbol": s, "price": "1"} for s in list(SPOTV) + ["USDTTRY"]]
    sym = path.split("symbol=")[1].split("&")[0]; end = int(path.split("endTime=")[1].split("&")[0]) // 1000 + 1
    n = int(path.split("limit=")[1])
    return [[(end - 900 * i) * 1000, "1", "1", "1", "1", "1", 0, str(SPOTV[sym])] for i in range(n, 0, -1)]

scanner.http_json = http_json
scanner.spot_json = spot_json
scanner.ticker24 = lambda: [{"symbol": f"{s}USDT", "highPrice": "1.16", "lowPrice": "1.0"} for s in ("AAA", "1000PEPE", "CCC")]
scanner._kr_list = lambda: {"upbit": {"AAA", "PEPE"}, "bithumb": {"AAA"}}
scanner._kr_volume = lambda ex, coin, T: KRV.get((ex, coin))
trader._contracts = {"AAAUSDT": {}, "1000PEPEUSDT": {}, "CCCUSDT": {}, "BTCUSDT": {}}
trader.contract = lambda sym: trader._contracts.get(f"{sym}USDT")
st = {}
msgs = scanner.korea_rule(st)
for m in msgs:
    print("MSG:", m.replace("\n", " | ")[:330])
print("---")
for k in ("virtual_KR", "virtual_KRF", "virtual_KRS", "virtual_SP", "virtual_SP8", "virtual_L"):
    print(k, [(t["sym"], t["entry"], t.get("side", "short")) for t in st.get(k, {}).get("trades", [])])
print("---")
for ln in LOG:
    print("LOG:", ln[:260])
