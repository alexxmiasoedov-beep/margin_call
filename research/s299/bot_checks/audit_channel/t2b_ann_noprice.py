"""T2b: 📢 — список контрактов загружен, но запрос цены (premiumIndex) в этот проход не прошёл (таймаут/обрыв/пауза 429):
virt_open → None, в журнале «уже открыта», объявление израсходовано."""
from harness import *
T0 = CLOCK[0]
ART = {"code": "c1", "title": "Binance Futures Will Delist USDⓈ-M AAAUSDT Perpetual Contract (2027-01-10)", "releaseDate": int((T0 - 90) * 1000)}
scanner._ann_get = lambda url: {"catalogs": [{"articles": [ART]}]}
OK = [False]
def fake_request(method, path, params=None, signed=True, **kw):
    if path == "/fapi/v1/exchangeInfo":
        return exchange_info(["AAA", "BTC"], T0 - 400 * 86400)
    if path == "/fapi/v1/premiumIndex":
        return {"markPrice": "1.0", "lastFundingRate": "0.0001"} if OK[0] else {"code": -1, "msg": "TimeoutError()"}
    if path == "/fapi/v1/fundingInfo":
        return []
    raise AssertionError(path)
trader._request = fake_request
trader.contract("BTC")
state = {"ann_init": [48, 49, 161]}
print("pass 1:", scanner.announce_rule(state, scanner.ann_poll(state)), [l for l in LOG if "ОБЪЯВЛЕНИЕ" in l])
OK[0] = True; CLOCK[0] += 60
print("pass 2:", scanner.announce_rule(state, scanner.ann_poll(state)), "trades:", state.get("virtual_AN", {}).get("trades", []))
assert not state.get("virtual_AN", {}).get("trades")
print("CONFIRMED")
