"""T16: 🟦 D* / 🟧 P* — базовый прогон с подменой; монета канала PEPE (фьючерс только 1000PEPE) молча не проверяется."""
from harness import *
T = int(CLOCK[0] // 900 * 900); CLOCK[0] = T + 15
def posts_for(coins):
    out = []; t = T - 60; i = 0
    while t > T - 5.6 * 3600:
        out.append({"id": 9000 - i, "ts": float(t), "rows": {c: ("2.0M", "50.0K", "40.0") for c in coins},
                    "rows_all": {c: ("2.0M", "50.0K", "40.0", "0") for c in coins}}); t -= 300; i += 1
    return out
def kl(n, drift12, base=1.0, qv=3e5):
    rows = []
    for i in range(n):
        o = T - (n - 1 - i) * 900                              # последняя открыта в T (формируется)
        back = (T - 900 - o) / 900                             # свечей назад от последней закрытой
        px = base * (1 + drift12) if back >= 48 else base      # 12 ч назад цена была другой
        rows.append([o * 1000, px, px, px, px, 0, 0, qv])
    return rows
def fake_http_json(url, timeout=30):
    if "symbol=BTCUSDT" in url and "startTime" in url: return [[0, 0, 0, 0, 100.0]]             # 30 сут назад BTC = 100
    if "symbol=BTCUSDT" in url: return kl(99, 0.0, base=90.0)                                    # BTC за сутки 0 → btc24 = 0, за 30 сут −10%
    if "symbol=AAAUSDT" in url: return kl(99, +0.05)                                             # за 12 ч −4,8%
    if "symbol=BBBUSDT" in url: return kl(99, -0.03)                                             # за 12 ч +3,1%
    if "symbol=PEPEUSDT" in url: return None                                                     # HTTP 400: такого фьючерса нет
    raise AssertionError(url)
scanner.http_json = fake_http_json
def fake_request(method, path, params=None, signed=True, **kw):
    if path == "/fapi/v1/exchangeInfo": return exchange_info(["AAA", "BBB", "1000PEPE", "BTC"], T - 400 * 86400)
    if path == "/fapi/v1/premiumIndex": return {"markPrice": "1.0", "lastFundingRate": "0.0001"}
    if path == "/fapi/v1/fundingInfo": return []
    raise AssertionError(path)
trader._request = fake_request
state = {}
m = scanner.new_rules(state, posts_for(["AAA", "BBB", "PEPE"]))
for x in m: print(x.split("\n")[0])
print([l for l in LOG if "НОВОЕ ПРАВИЛО" in l])
print("D trades:", [t["sym"] for t in state.get("virtual_D", {}).get("trades", [])], "P trades:", [t["sym"] for t in state.get("virtual_P", {}).get("trades", [])])
