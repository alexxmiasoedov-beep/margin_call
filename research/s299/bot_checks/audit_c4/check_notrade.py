"""Проверка NO_TRADE: TRADE_MODE=live в окружении, ключи «заданы» — ни одного POST/DELETE к Binance быть не должно."""
import os, sys, tempfile
os.environ["PYTHONDONTWRITEBYTECODE"] = "1"; sys.dont_write_bytecode = True
os.environ["STATE_FILE"] = os.path.join(tempfile.mkdtemp(prefix="audit_nt_"), "state.json")
os.environ["TRADE_MODE"] = "live"; os.environ["BINANCE_API_KEY"] = "k"; os.environ["BINANCE_API_SECRET"] = "s"
os.environ.pop("TG_BOT_TOKEN", None)
sys.path.insert(0, "/home/user/margin_call/bot")
import trader, scanner
CALLS = []
def fake_request(method, path, params=None, signed=True, **kw):
    CALLS.append((method, path, signed))
    if path == "/fapi/v1/exchangeInfo":
        return {"symbols": [{"symbol": "AAAUSDT", "contractType": "PERPETUAL", "status": "TRADING", "quoteAsset": "USDT", "onboardDate": 1, "filters": []}]}
    if path == "/fapi/v1/premiumIndex":
        return {"markPrice": "1.0", "lastFundingRate": "0.0001"}
    if path == "/fapi/v2/positionRisk":
        return [{"symbol": "AAAUSDT", "positionAmt": "-10", "entryPrice": "1.0", "leverage": "2", "notional": "-10", "updateTime": 0, "positionSide": "BOTH"}]
    return []
trader._request = fake_request
print("NO_TRADE =", repr(trader.NO_TRADE), "| TRADE_MODE в окружении = live | trader.MODE =", trader.MODE)
state = {"subscribers": [], "alerts": [], "trades": [{"sym": "AAA", "opened": 1.0, "entry": 1.0, "mode": "live", "margin": 5, "lev": 2, "sl": 1.2, "tp": 0.9, "qty": 10}],
         "params": {"MODE": "live", "mode": "live", "margin": 5}}
trader.configure(state)
print("после configure с params {'MODE': 'live', 'mode': 'live'}: MODE =", trader.MODE)
print("set_param('mode', 1) →", trader.set_param(state, "mode", "1")[:40], "| MODE =", trader.MODE)
print("on_signal →", trader.on_signal(state, "AAA", 1.0, lsr=0.5, rule="pump"))
print("manage →", trader.manage(state))
print("startup_check →", trader.startup_check())
print("summary →", trader.summary(state).splitlines()[0])
trader.positions_text()
bad = [c for c in CALLS if c[0] != "GET"]
print("запросов к Binance:", len(CALLS), "| не-GET (ордера, отмены, плечо):", bad or "нет")
import re
src = open("/home/user/margin_call/bot/scanner.py").read()
print("в scanner.py POST/DELETE к Binance:", re.findall(r'_request\("(?:POST|DELETE|PUT)"', src) or "нет",
      "| присваиваний trader.MODE:", re.findall(r"trader\.MODE\s*=[^=]", src) or "нет")
