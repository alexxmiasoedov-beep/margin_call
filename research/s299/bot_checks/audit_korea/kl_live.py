"""Аудит: _kl_first_trade бота на живых биржах — листание минутных свечей назад (формат to у Upbit и Bithumb)."""
import os, sys, tempfile, time
os.environ["STATE_FILE"] = os.path.join(tempfile.mkdtemp(), "state.json")
sys.path.insert(0, "/home/user/margin_call/bot")
import scanner, trader  # noqa: E402
scanner.UA = "research-script/1.0"
seen = []
_http = scanner.http
def http(url, data=None, timeout=30, ctype=None):
    time.sleep(0.4)
    body = _http(url, data, timeout, ctype)
    import json
    j = json.loads(body)
    seen.append((url.split("?")[1], len(j) if isinstance(j, list) else j,
                 (j[-1]["candle_date_time_utc"], j[0]["candle_date_time_utc"]) if isinstance(j, list) and j else None))
    return body
scanner.http = http
for ex in ("upbit", "bithumb"):
    seen.clear()
    ft = scanner._kl_first_trade(ex, "BTC")
    print(ex, "результат:", ft, "| страниц:", len(seen))
    for q in seen[:3] + seen[-1:]:
        print("   ", q)
    # страницы не должны пересекаться: самая ранняя свеча страницы n строго позже самой поздней страницы n+1
    ok = all(a[2][0] > b[2][1] for a, b in zip(seen, seen[1:]))
    print("    страницы идут назад без пересечений:", ok)
