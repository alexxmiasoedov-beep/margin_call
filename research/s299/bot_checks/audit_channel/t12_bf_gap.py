"""T12: 🏦 — пауза самого канала > 2 ч где-то за 7 суток (в архиве так в 28 из 294 дней 2026 г.): правило 4 раза подряд
(01:00, 01:05, 01:10, 01:15) догружает все 7 суток канала (≈100 страниц t.me каждый раз) и входит только с 4-й попытки."""
from harness import *
import datetime
day0 = int(datetime.datetime(2026, 11, 23, tzinfo=datetime.timezone.utc).timestamp()); lo = day0 - 7 * 86400
# журнал постов: пост каждые 5 мин, но 3 сут назад канал молчал 3 ч
log7 = {}; i = 0; t = lo
while t < day0 + 3600:
    if not (day0 - 3 * 86400 <= t < day0 - 3 * 86400 + 3 * 3600):
        log7[i] = [int(t), "AAA BBB"]
    t += 300; i += 1
scanner._bf_log = dict(log7)
scanner.BF_FILE = scanner.os.path.join(scanner.os.path.dirname(scanner.STATE_FILE), "margin_posts.json")
deep = []
def fake_fetch(lookback_h, max_pages=40):
    deep.append((round(lookback_h, 1), max_pages)); return []       # канал отдаёт те же посты — дыра в самом канале
scanner.fetch_posts = fake_fetch
def kl_rows(T):
    return [[(T - (673 - k) * 900) * 1000, 1, 1, 1, 1 + 0.01 * (k % 7), 0, 0, 5e5] for k in range(673)]
def fake_http_json(url, timeout=30):
    if "fapi/v1/klines" in url:
        T = (int(url.split("endTime=")[1].split("&")[0]) + 1) // 1000
        return kl_rows(T)
    raise AssertionError(url)
scanner.http_json = fake_http_json
def fake_request(method, path, params=None, signed=True, **kw):
    if path == "/fapi/v1/exchangeInfo": return exchange_info(["AAA", "BBB", "BTC"], day0 - 400 * 86400)
    if path == "/fapi/v1/premiumIndex": return {"markPrice": "1.0", "lastFundingRate": "0.0001"}
    if path == "/fapi/v1/fundingInfo": return []
    raise AssertionError(path)
trader._request = fake_request
state = {}
for sec in (10, 70, 130, 310, 370, 620, 680, 930, 990):            # проходы после 01:00 UTC
    CLOCK[0] = day0 + 3600 + sec
    m = scanner.borrow_factor_rule(state)
    print(f"01:{sec // 60:02d}:{sec % 60:02d} deep fetches so far {len(deep)}; msgs {len(m)}")
print("deep fetch args (hours back, max_pages):", deep)
print([l for l in LOG if "пауза" in l][:1])
op = state.get("virtual_BF", {}).get("trades", [])
print("🏦 entries at:", [datetime.datetime.utcfromtimestamp(t["opened"]).strftime("%H:%M:%S") for t in op])
assert len(deep) == 4 and op and op[0]["opened"] >= day0 + 3600 + 900
print("CONFIRMED: 4 full 7-day channel downloads, entry delayed to ≥ 01:15 UTC")
