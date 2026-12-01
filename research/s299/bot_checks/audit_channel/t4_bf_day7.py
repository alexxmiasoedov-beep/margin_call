"""T4: 🏦 — монета, остающаяся в отборе, на 7-й день не перезаходит: набор 01:00 UTC идёт раньше virt_manage, а сделка
недельной давности (168 ч от момента входа ~01:00:35) формально ещё открыта. В бэктесте journal_sim2.py перезаход есть
(open_until[s] = T + 7 сут; условие пропуска — open_until > T)."""
from harness import *
import datetime
day0 = int(datetime.datetime(2026, 11, 23, tzinfo=datetime.timezone.utc).timestamp())
MARK = {"AAA": 1.0, "BTC": 90000.0}
def fake_request(method, path, params=None, signed=True, **kw):
    params = params or {}
    if path == "/fapi/v1/exchangeInfo":
        return exchange_info(["AAA", "BTC"], day0 - 400 * 86400)
    if path == "/fapi/v1/premiumIndex":
        return {"markPrice": str(MARK[params["symbol"][:-4]]), "lastFundingRate": "0.0001"}
    if path == "/fapi/v1/fundingInfo":
        return []
    if path == "/fapi/v1/fundingRate":
        return []
    if path in ("/fapi/v1/markPriceKlines", "/fapi/v1/klines"):
        s = params["symbol"][:-4]; st = int(params["startTime"]); n = int(params["limit"]); p = MARK[s]
        return [[st + i * 60000, p, p, p, p, 0, st + i * 60000 + 59999] for i in range(n) if st + i * 60000 + 59999 < CLOCK[0] * 1000]
    raise AssertionError(path)
trader._request = fake_request
state = {}
# день 0: первый проход после 01:00 начался в 01:00:20, вход 🏦 в 01:00:35
CLOCK[0] = day0 + 3600 + 35
print("day 0:", scanner._bf_open(state, "AAA", "note", 1.0)[0].split("\n")[0])
# день 7: проходы раз в минуту; первый проход после 01:00 начался в 01:00:20, правило 🏦 дошло до входа в 01:00:33
CLOCK[0] = day0 + 7 * 86400 + 3600 + 33
LOG.clear()
out = scanner._bf_open(state, "AAA", "note", 1.0)
print("day 7, 01:00:33 (rule runs before virt_manage):", out, "|", [l for l in LOG if "ФАКТОР" in l])
CLOCK[0] += 10                                                     # тот же проход, virt_manage в конце
print("day 7, 01:00:43 virt_manage:", [m.split(",")[0] for m in trader.virt_manage(state)])
print("open 🏦 trades after the pass:", [t["sym"] for t in state["virtual_BF"]["trades"] if not t.get("closed")])
assert not out and not [t for t in state["virtual_BF"]["trades"] if not t.get("closed")]
print("CONFIRMED: coin still selected on day 7 gets no new 🏦/🏦³/🏦ᵐ trade that day (next chance — day 8)")
