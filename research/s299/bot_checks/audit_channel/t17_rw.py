"""T17: 💸 — базовый прогон; и случай «список контрактов пуст в момент проверки часа» (сбой exchangeInfo): монета уходит
в «нет фьючерса», час отмечается проверенным — повтора нет (в отличие от сбоя свечей)."""
from harness import *
T = int(CLOCK[0] // 3600 * 3600); CLOCK[0] = T + 20
def mk_posts():
    out = []; t = T - 120; i = 0
    while t > T - 5.7 * 3600:
        rep = "90.0K" if t > T - 3.9 * 3600 else "40.0K"          # отдача 4 ч назад 40 тыс. → сейчас 90 тыс.
        out.append({"id": 5000 - i, "ts": float(t), "rows": {}, "rows_all": {"AAA": ("2.0M", rep, "20.0", "0")}}); t -= 300; i += 1
    return out
def klines(n=98):
    rows = []
    for i in range(n):
        o = T - (n - 1 - i) * 900
        px = 1.0 if o >= T - 900 else 0.9                         # за 4 ч +11%
        rows.append([o * 1000, px, px, px, px, 0, 0, 1e6])
    return rows
scanner.http_json = lambda url, timeout=30: klines() if "AAAUSDT" in url else None
EI_OK = [True]
def fake_request(method, path, params=None, signed=True, **kw):
    if path == "/fapi/v1/exchangeInfo": return exchange_info(["AAA", "BTC"], T - 400 * 86400) if EI_OK[0] else {"code": -1, "msg": "timeout"}
    if path == "/fapi/v1/premiumIndex": return {"markPrice": "1.0", "lastFundingRate": "0.0001"}
    if path == "/fapi/v1/fundingInfo": return []
    raise AssertionError(path)
trader._request = fake_request
s1 = {}; m = scanner.repay_wide_rule(s1, mk_posts())
print("normal:", [x.split("\n")[0] for x in m])
trader._contracts.clear(); EI_OK[0] = False; LOG.clear()
s2 = {}; m = scanner.repay_wide_rule(s2, mk_posts())
print("contract list unavailable:", m, "| hour marked done:", s2.get("rw_last_T") == T, "|", [l for l in LOG if "ОТДАЧА 4Ч" in l])
EI_OK[0] = True; CLOCK[0] += 60
print("next pass:", scanner.repay_wide_rule(s2, mk_posts()), "wide_due:", scanner.wide_due(s2))
