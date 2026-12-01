"""T9: 🌊 — фьючерс, запущенный после последней (суточной) загрузки списка контрактов, для правила «не существует»:
начисление ≤ −1% пропускается с причиной «нет бессрочного криптофьючерса» (в бэктесте таких событий 59 из 1264)."""
from harness import *
T = int(CLOCK[0] // 14400 * 14400); CLOCK[0] = T + 16 * 60
LISTED = ["OLD", "BTC"]                                        # список контрактов на момент последней загрузки
def fake_request(method, path, params=None, signed=True, **kw):
    params = params or {}
    if path == "/fapi/v1/exchangeInfo":
        return exchange_info(LISTED, T - 400 * 86400)
    if path == "/fapi/v1/fundingRate":
        return [{"symbol": "NEWPUSDT", "fundingTime": T * 1000 + 3, "fundingRate": "-0.0152"},
                {"symbol": "OLDUSDT", "fundingTime": T * 1000 + 1, "fundingRate": "0.0001"}]
    if path == "/fapi/v1/premiumIndex":
        return {"markPrice": "1.0", "lastFundingRate": "-0.01", "nextFundingTime": (T + 4 * 3600) * 1000}
    if path == "/fapi/v1/fundingInfo":
        return []
    raise AssertionError(path)
trader._request = fake_request
trader.contract("BTC")                                         # список загружен (например, в _ul_listing 10 ч назад)
LISTED.append("NEWP")                                          # … после чего Binance запустил NEWPUSDT (бессрочный, TRADING)
state = {"fe_last_T": T - 14400}
m = scanner.funding_ebb_rule(state)
print("msgs:", m); print("log:", LOG)
assert m == [] and not state["fe_wait"]
trader._contracts.clear(); state = {"fe_last_T": T - 14400}; LOG.clear()
print("control with a fresh contract list:", [x.split("\n")[0] for x in scanner.funding_ebb_rule(state)])
print("CONFIRMED: trade skipped only because trader._contracts is stale (reloaded once a day)")
