"""T11: исключение в price_and_change/funding (верх scan(), вне try) обрывает весь проход: ни одно правило и virt_manage
не выполняются, пока монета висит в канале ≥ 4 ч. Пример триггера — свеча с low = 0 у запасного источника цен."""
from harness import *
T0 = CLOCK[0]
posts = [{"id": 1000 - i, "ts": T0 - 60 - i * 300, "rows": {"ZZZ": ("1.0M", "100.0K", "10.0")},
          "rows_all": {"ZZZ": ("1.0M", "100.0K", "10.0", "0")}, "ranked": []} for i in range(70)]
scanner.fetch_posts = lambda lookback_h, max_pages=40: list(posts)
scanner.bf_record = lambda p: None; scanner.c4_record = lambda p: None
def kl(n, zero_low):
    out = []
    for i in range(n):
        out.append([i, "1", "1.01", "0" if (zero_low and i == 40) else "0.99", "1", "0", 0, "0"])
    return out
def fake_http_json(url, timeout=30):
    if "fapi.binance.com/fapi/v1/klines" in url: return None                # у монеты нет фьючерса Binance
    if "api.binance.com/api/v3/klines" in url: return None
    if "api.mexc.com" in url: return kl(97, True)                            # запасной источник отдал свечу с low = 0
    if "premiumIndex" in url or "contract.mexc.com" in url or "gateio" in url or "bitget" in url: return None
    raise AssertionError(url)
scanner.http_json = fake_http_json
try:
    print("price_and_change:", scanner.price_and_change("ZZZ"))
except Exception as e:
    print("price_and_change raised:", repr(e))
called = []
orig = trader.virt_manage
trader.virt_manage = lambda state: called.append(1) or []
trader.manage = lambda state: []
state = scanner.load_state()
try:
    scanner.cycle(True, state)
    print("cycle finished")
except Exception as e:
    print("cycle raised:", repr(e), "| virt_manage called:", bool(called))
