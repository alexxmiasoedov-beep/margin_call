"""T15 (trader.py, попутно): досрочный выход 🆕 «фандинг ≤ −0,5%/8 ч два раза подряд» считает ВСЮ историю начислений сделки по
ТЕКУЩЕМУ интервалу (funding_rates делит на funding_interval_h сейчас). Перевод монеты на часовой фандинг умножает прошлые
4-часовые ставки на 4: два начисления по −0,07% за 4 ч (−0,14%/8 ч) превращаются в «−0,56%/8 ч» → ложный выход."""
from harness import *
T0 = CLOCK[0]
IV = [4]
def fake_request(method, path, params=None, signed=True, **kw):
    params = params or {}
    if path == "/fapi/v1/exchangeInfo": return exchange_info(["NEWC", "BTC"], T0 - 30 * 86400)
    if path == "/fapi/v1/premiumIndex": return {"markPrice": "1.0" if params["symbol"] == "NEWCUSDT" else "90000", "lastFundingRate": "0.0001"}
    if path == "/fapi/v1/fundingInfo": return [{"symbol": "NEWCUSDT", "fundingIntervalHours": IV[0]}]
    if path == "/fapi/v1/fundingRate":
        st = int(params["startTime"])
        hist = [(T0 + 4 * 3600, -0.0007), (T0 + 8 * 3600, -0.0007), (T0 + 12 * 3600, 0.0001)]     # 4-часовые начисления
        return [{"symbol": "NEWCUSDT", "fundingTime": int(t * 1000), "fundingRate": str(r)} for t, r in hist if st <= t * 1000 <= CLOCK[0] * 1000]
    if path in ("/fapi/v1/markPriceKlines", "/fapi/v1/klines"):
        st = int(params["startTime"]); n = int(params["limit"])
        return [[st + i * 60000, 1, 1, 1, 1, 0, st + i * 60000 + 59999] for i in range(n) if st + i * 60000 + 59999 < CLOCK[0] * 1000]
    raise AssertionError(path)
trader._request = fake_request
state = {}
print(trader.virt_open(state, "virtual_NT", "NEWC", "NT", "note").split("\n")[0])
CLOCK[0] = T0 + 13 * 3600
print("13 h later, interval still 4 h:", [m.split(",")[0] for m in trader.virt_manage(state)])
IV[0] = 1; trader._fund_iv["ts"] = 0                                 # Binance перевёл монету на часовой фандинг (например, ставка упёрлась в ПОТОЛОК)
CLOCK[0] = T0 + 13.6 * 3600
out = trader.virt_manage(state)
print("after the switch to 1 h funding:", [m.split(" → ")[0][:140] for m in out])
assert out and "фандинг" in out[0]
print("CONFIRMED: false «фандинг ≤ −0,5%/8 ч два раза подряд» exit (true values were −0,14%/8 ч)")
