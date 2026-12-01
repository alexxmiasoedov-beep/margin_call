"""T10: 🔑/🔑⁺ — два разлока монеты с шагом ровно 7 сут (или 7–8 сут). Бэктест unlock_test.py: вторая сделка берётся
(te2 ≥ te1 + 7 сут; сделки перекрываются на сутки). Бот: первая сделка ещё открыта (до T1 + 1 сут = te1 + 8 сут) → пропуск."""
from harness import *
D = 86400; T0 = CLOCK[0]; T1 = T0 + 7 * D + 600; T2 = T1 + 7 * D; SUP = 1e9
ev = lambda t: {"description": "A cliff of {tokens[0]} tokens was unlocked from Team on {timestamp}", "timestamp": str(t),
                "noOfTokens": [5e7], "category": "insiders", "unlockType": "cliff"}
PROJ = {"aaa": {"name": "AAA", "gecko_id": None, "categories": {"noncirculating": []},
                "documentedData": {"data": [{"label": "Public", "data": [{"timestamp": T0 - 400 * D + k * D, "unlocked": SUP} for k in range(440)]}]},
                "metadata": {"token": "ethereum:0xaaa", "events": [ev(T1), ev(T2)]}}}
scanner._http_gz = lambda url, timeout=30: sorted(PROJ) if url == scanner.IU_LIST else PROJ[url.rsplit("/", 1)[1]]
scanner.http_json = lambda url, timeout=30: {"coins": {"ethereum:0xaaa": {"symbol": "AAA", "price": 1.0}}}
def fake_request(method, path, params=None, signed=True, **kw):
    params = params or {}
    if path == "/fapi/v1/exchangeInfo":
        return exchange_info(["AAA", "BTC"], T0 - 400 * D)
    if path == "/fapi/v1/premiumIndex":
        return {"markPrice": "1.0" if params["symbol"] == "AAAUSDT" else "90000", "lastFundingRate": "0.0001"}
    if path in ("/fapi/v1/fundingInfo", "/fapi/v1/fundingRate"):
        return []
    if path in ("/fapi/v1/markPriceKlines", "/fapi/v1/klines"):
        st = int(params["startTime"]); n = int(params["limit"])
        return [[st + i * 60000, 1, 1, 1, 1, 0, st + i * 60000 + 59999] for i in range(n) if st + i * 60000 + 59999 < CLOCK[0] * 1000]
    raise AssertionError(path)
trader._request = fake_request
state = {}
t = T0
while t < T2 + 2 * D:                       # проход раз в 10 мин, 16 сут
    CLOCK[0] = t
    scanner.insider_unlock_rule(state); trader.virt_manage(state)
    t += 600
tr = state["virtual_IU"]["trades"]
print("🔑 trades:", [(round((x["opened"] - T0) / D, 2), x["hold_h"]) for x in tr])
print([l for l in LOG if "пропуск" in l and "🔑 " in l][:2])
assert len(tr) == 1
print("CONFIRMED: second unlock (7 d after the first) is skipped by the bot; the backtest trades both")
