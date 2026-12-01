"""T2: 📢 — объявление, впервые увиденное во время паузы/сбоя Binance fapi, расходуется навсегда (нет повтора)."""
from harness import *
T0 = CLOCK[0]
ART = {"code": "c1", "title": "Binance Will Delist AAA, BBB on 2027-01-10", "releaseDate": int((T0 - 120) * 1000)}
def fake_ann_get(url):
    if "list/query" in url:
        return {"catalogs": [{"articles": [ART]}]}
    raise AssertionError(url)
scanner._ann_get = fake_ann_get
BINANCE_OK = [False]
def fake_request(method, path, params=None, signed=True, **kw):
    if not BINANCE_OK[0]:
        return {"code": -1003, "msg": "пауза после ответа Binance 418/429"}
    if path == "/fapi/v1/exchangeInfo":
        return exchange_info(["AAA", "BBB", "BTC"], T0 - 400 * 86400)
    if path == "/fapi/v1/premiumIndex":
        return {"markPrice": "1.0", "lastFundingRate": "0.0001"}
    if path == "/fapi/v1/fundingInfo":
        return []
    raise AssertionError(path)
trader._request = fake_request
state = {"ann_init": [48, 49, 161]}          # разделы уже просмотрены раньше (обычная работа бота)
# проход 1: Binance fapi на паузе (418/429) — CMS www.binance.com отвечает
new = scanner.ann_poll(state)
msgs = scanner.announce_rule(state, new)
print("pass 1 (fapi paused): new anns", len(new), "msgs", msgs)
print("   log:", [l for l in LOG if "ОБЪЯВЛЕНИЕ" in l])
# проход 2 через минуту: Binance снова отвечает
BINANCE_OK[0] = True; CLOCK[0] += 60; LOG.clear()
new = scanner.ann_poll(state)
msgs = scanner.announce_rule(state, new)
print("pass 2 (fapi ok, announcement is 3 min old): new anns", len(new), "msgs", msgs)
print("   trades in virtual_AN:", [t["sym"] for t in state.get("virtual_AN", {}).get("trades", [])])
assert not state.get("virtual_AN", {}).get("trades"), "ожидалось: сделок нет (событие потеряно)"
print("CONFIRMED: announcement consumed during the fapi pause, never retried although only 3 min old (limit 60 min)")
