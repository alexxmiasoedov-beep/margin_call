"""T7: 🔑 — разовый сбой coins.llama.fi при суточном обновлении стирает уже стоящий в расписании разлок (old-ключи удалены до
проверки цены), вход ждёт следующего обновления через сутки → опоздание до 24 ч или пропуск."""
from harness import *
D = 86400; T0 = CLOCK[0]; T = T0 + 8 * D + 2 * 3600; SUP = 1e9
PROJ = {"aaa": {"name": "AAA", "gecko_id": None, "categories": {"noncirculating": []},
                "documentedData": {"data": [{"label": "Public", "data": [{"timestamp": T0 - 400 * D + k * D, "unlocked": SUP} for k in range(431)]}]},
                "metadata": {"token": "ethereum:0xaaa", "events": [{"description": "A cliff of {tokens[0]} tokens was unlocked from Team on {timestamp}",
                             "timestamp": str(T), "noOfTokens": [5e7], "category": "insiders", "unlockType": "cliff"}]}}}
PRICE_OK = [True]
scanner._http_gz = lambda url, timeout=30: sorted(PROJ) if url == scanner.IU_LIST else PROJ[url.rsplit("/", 1)[1]]
def fake_http_json(url, timeout=30):
    assert url.startswith("https://coins.llama.fi/prices/current/")
    return {"coins": {"ethereum:0xaaa": {"symbol": "AAA", "price": 1.0}}} if PRICE_OK[0] else None
scanner.http_json = fake_http_json
def fake_request(method, path, params=None, signed=True, **kw):
    params = params or {}
    if path == "/fapi/v1/exchangeInfo":
        return exchange_info(["AAA", "BTC"], T0 - 400 * D)
    if path == "/fapi/v1/premiumIndex":
        return {"markPrice": "1.0" if params["symbol"] == "AAAUSDT" else "90000", "lastFundingRate": "0.0001"}
    if path == "/fapi/v1/fundingInfo":
        return []
    raise AssertionError(path)
trader._request = fake_request
state = {}
def run(minutes):
    out = []
    for _ in range(minutes):
        out += scanner.insider_unlock_rule(state); CLOCK[0] += 60
    return out
run(3)
print("day 0: sched =", list(state["iu"]["sched"]))
CLOCK[0] = T0 + D + 60; PRICE_OK[0] = False            # суточное обновление за ~2 ч до срока входа, coins.llama.fi не ответил
run(3)
print("day 1 refresh with coins.llama.fi down: sched =", list(state["iu"]["sched"]), "|", [l for l in LOG if "coins.llama.fi" in l][-1:])
PRICE_OK[0] = True
t_in = T - 7 * D
CLOCK[0] = t_in + 60; m = run(3)
print("at entry time (T−7d): msgs =", m, "trades =", len(state.get("virtual_IU", {}).get("trades", [])))
CLOCK[0] = T0 + 2 * D + 120; m = run(4)
tr = state.get("virtual_IU", {}).get("trades", [])
print("after next daily refresh: trades =", [(t["sym"], round((t["opened"] - t_in) / 3600, 1), "h late, hold_h", t["hold_h"]) for t in tr])
assert tr and tr[0]["opened"] - t_in > 20 * 3600
print("CONFIRMED: transient price-API failure removed the pending entry; 🔑 and 🔑⁺ entered ~22 h late (lost entirely if >24 h)")
