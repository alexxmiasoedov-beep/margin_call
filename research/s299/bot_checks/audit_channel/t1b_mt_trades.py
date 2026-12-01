"""T1b: 📢 на реальном заголовке 09.10.2025 — шорты открываются по монетам, с которых метку СНИМАЮТ (BIO, ZK, ZRO)."""
from harness import *
T0 = CLOCK[0]
TITLE = ("Binance Will Extend the Monitoring Tag to Include WAN, Remove the Monitoring Tag for GPS & MBL, and Remove the Seed Tag "
         "for BERA, BIO, ZK & ZRO on 2025-10-09")
def fake_request(method, path, params=None, signed=True, **kw):
    if path == "/fapi/v1/exchangeInfo": return exchange_info(["GPS", "BERA", "BIO", "ZK", "ZRO", "BTC"], T0 - 400 * 86400)   # у WAN и MBL фьючерса нет
    if path == "/fapi/v1/premiumIndex": return {"markPrice": "1.0", "lastFundingRate": "0.0001"}
    if path == "/fapi/v1/fundingInfo": return []
    raise AssertionError(path)
trader._request = fake_request
state = {}
m = scanner.announce_rule(state, [{"code": "x", "title": TITLE, "ts": T0 - 120, "cat": 49}])
print("shorts opened:", [t["sym"] for t in state["virtual_AN"]["trades"]])
print([l for l in LOG if "ОБЪЯВЛЕНИЕ" in l][0][-170:])
assert [t["sym"] for t in state["virtual_AN"]["trades"]] == ["BIO", "ZK", "ZRO"]
