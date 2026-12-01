"""T5: 🏦ᵐ — капитализация свободного оборота у фьючерсов с множителем (1000X): монеты в обращении CMC × цена ФЬЮЧЕРСА
(за 1000 монет) = завышение в 1000 раз → мелкая монета не отсеивается."""
from harness import *
T0 = CLOCK[0]
MARK = {"1000XYZ": 1.0, "ABC": 0.001, "BTC": 90000.0}
def fake_request(method, path, params=None, signed=True, **kw):
    params = params or {}
    if path == "/fapi/v1/exchangeInfo":
        return exchange_info(list(MARK), T0 - 400 * 86400)
    if path == "/fapi/v1/premiumIndex":
        return {"markPrice": str(MARK[params["symbol"][:-4]]), "lastFundingRate": "0.0001"}
    if path == "/fapi/v1/fundingInfo":
        return []
    raise AssertionError(path)
trader._request = fake_request
# список разлоков CMC: XYZ и ABC — по 10 млрд монет в обращении, цена монеты 0,001 $ → капитализация 10 млн $ (< 30 млн)
def fake_http_json(url, timeout=30):
    assert "token-unlock/listing" in url, url
    page = int(url.split("start=")[1].split("&")[0])
    rows = [{"symbol": "XYZ", "cryptoId": 1, "circulatingSupply": 1e10, "quotes": [{"price": 0.001}]},
            {"symbol": "ABC", "cryptoId": 2, "circulatingSupply": 1e10, "quotes": [{"price": 0.001}]}] if page == 1 else []
    return {"data": {"tokenUnlockList": rows, "totalCount": 2}}
scanner.http_json = fake_http_json
state = {}
scanner.unlock_rule(state)                       # проход со списком CMC: заполняет state["ul"]["circ"]
print("circ:", state["ul"]["circ"])
for fs in ("ABC", "1000XYZ"):
    LOG.clear()
    scanner._bf_open(state, fs, "note", MARK[fs])
    print(fs, "→", [l.split("note")[1] for l in LOG if "ФАКТОР" in l], "| 🏦ᵐ trades:", [t["sym"] for t in state.get("virtual_BFM", {}).get("trades", [])])
assert [t["sym"] for t in state["virtual_BFM"]["trades"]] == ["1000XYZ"]
print("CONFIRMED: same coin economics (cap 10 M$) — ABC is filtered, 1000XYZ is not (cap shown as 10000 M$)")
