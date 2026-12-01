"""T6: 📘ᶜ открывается по сигналу канала на монете без фьючерса «МОНЕТАUSDT» (PEPE → только 1000PEPE; или фьючерса нет вовсе),
хотя 📘 и остальные журналы канала такой сигнал пропускают (virt_on_signal: contract(sym) is None → None)."""
from harness import *
T0 = CLOCK[0]
def fake_request(method, path, params=None, signed=True, **kw):
    params = params or {}
    if path == "/fapi/v1/exchangeInfo":
        return exchange_info(["1000PEPE", "BTC"], T0 - 400 * 86400)
    if path in ("/fapi/v1/premiumIndex", "/fapi/v1/markPriceKlines", "/fapi/v1/klines"):
        if params.get("symbol") == "PEPEUSDT":
            return {"code": -1121, "msg": "Invalid symbol."}
        return {"markPrice": "1.0", "lastFundingRate": "0.0001"}
    if path == "/fapi/v1/fundingInfo":
        return []
    raise AssertionError(path)
trader._request = fake_request
posts = [{"id": 1, "ts": T0 - 3600, "rows": {"PEPE": ("1.0M", "100.0K", "10.0")}, "rows_all": {"PEPE": ("1.0M", "100.0K", "10.0", "2.5")}}]
state = {}
v = trader.virt_on_signal(state, "PEPE", 1.2e-5, "pump")            # цена — со спота (klines_15m: фолбэк на спот)
c = scanner.chng_confirm(state, "PEPE", 1.2e-5, "pump", posts, T0)
print("virt_on_signal (📓📗📘📕📙):", v)
print("chng_confirm (📘ᶜ):", c)
print("open 📘 trades:", len(state.get("virtual_1525", {}).get("trades", [])), "| open 📘ᶜ trades:", [(t["sym"], t["entry"]) for t in state["virtual_1525C"]["trades"]])
CLOCK[0] += 48 * 3600 + 60
print("after 48 h virt_manage:", trader.virt_manage(state))
print("📘ᶜ trades left:", state["virtual_1525C"]["trades"])
