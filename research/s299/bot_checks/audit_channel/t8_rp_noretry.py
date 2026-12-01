"""T8: ↩️ — свеча отмечается проверенной ДО запроса свечей фьючерса: разовый сбой Binance на сигнале = сигнал потерян
(у 💸 для этого есть повтор до 8 мин, у ↩️ — нет)."""
from harness import *
T = int(CLOCK[0] // 900 * 900); CLOCK[0] = T + 20           # проход через 20 с после закрытия свечи
def mk_posts(T):
    posts = []; t = T - 60                                   # последний пост за минуту до закрытия свечи
    i = 0
    while t > T - 10.2 * 3600:
        rep = "100.0K" if i == 0 else "40.0K"                # отдача ×2,5 и +60 тыс. $ в последнем посте
        posts.append({"id": 100000 - i, "ts": float(t), "rows": {"AAA": ("2.0M", rep, "20.0")},
                      "rows_all": {"AAA": ("2.0M", rep, "20.0", "0")}})
        t -= 300; i += 1
    return posts
KL_OK = [False]
def klines(T, n=98):
    out = []
    for i in range(n):
        o = T - (n - 1 - i) * 900                            # последняя свеча открыта в T (формируется)
        px = 1.0 if o >= T - 900 else 0.8                    # за сутки +25%
        out.append([o * 1000, px, px, px, px, 0, 0, 1e6])
    return out
def fake_http_json(url, timeout=30):
    if "fapi/v1/klines" in url and "AAAUSDT" in url:
        return klines(T) if KL_OK[0] else None
    raise AssertionError(url)
scanner.http_json = fake_http_json
def fake_request(method, path, params=None, signed=True, **kw):
    params = params or {}
    if path == "/fapi/v1/exchangeInfo":
        return exchange_info(["AAA", "BTC"], T - 400 * 86400)
    if path == "/fapi/v1/premiumIndex":
        return {"markPrice": "1.0", "lastFundingRate": "0.0001"}
    if path == "/fapi/v1/fundingInfo":
        return []
    raise AssertionError(path)
trader._request = fake_request
state = {}
m1 = scanner.repay_rule(state, mk_posts(T))
print("pass 1 (klines request failed):", m1, "| rp_last_T set:", state.get("rp_last_T") == T, "|", [l for l in LOG if "ОТДАЧА" in l])
KL_OK[0] = True; CLOCK[0] += 60
print("repay_due on next pass:", scanner.repay_due(state))
m2 = scanner.repay_rule(state, mk_posts(T))
print("pass 2 (klines ok, 80 s after candle close):", m2)
assert m1 == [] and m2 == []
# контроль: при работающих свечах сигнал есть
state2 = {}; CLOCK[0] = T + 20
m3 = scanner.repay_rule(state2, mk_posts(T))
print("control (klines ok on the first pass):", [x.split("\n")[0] for x in m3])
assert m3
print("CONFIRMED: ↩️/↩️⁷ signal lost after one failed klines request; logged as «нет фьючерса Binance или свечей за сутки»")
