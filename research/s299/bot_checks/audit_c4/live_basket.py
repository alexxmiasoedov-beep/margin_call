"""Настоящие _c4_alt_basket и trader.alt_prices на живых ответах (хост fapi → www.binance.com)."""
import os, sys, tempfile, time
os.environ["PYTHONDONTWRITEBYTECODE"] = "1"; sys.dont_write_bytecode = True
os.environ["STATE_FILE"] = os.path.join(tempfile.mkdtemp(prefix="audit_live_"), "state.json")
os.environ.pop("TG_BOT_TOKEN", None); os.environ.pop("BINANCE_API_KEY", None)
sys.path.insert(0, "/home/user/margin_call/bot")
import scanner, trader
scanner.UA = "research-script/1.0"
trader.BASE = "https://www.binance.com"
_http = scanner.http
scanner.http = lambda url, data=None, timeout=30, ctype=None: _http(url.replace("https://fapi.binance.com", "https://www.binance.com"), data=data, timeout=timeout, ctype=ctype)
b = scanner._c4_alt_basket()
print("корзина:", len(b), "фьючерсов; BTCUSDT в корзине:", "BTCUSDT" in b, "| не-USDT:", [s for s in b if not s.endswith("USDT")][:5],
      "| индексы и стейблкоины в корзине:", [s for s in b if s in ("BTCDOMUSDT", "DEFIUSDT", "USDCUSDT", "FDUSDUSDT", "ETHBTC")])
print("контрактов USDT PERPETUAL:", len(trader._contracts))
time.sleep(2)
cur = trader.alt_prices()
rs = [max(-0.5, min(0.5, cur[s] / p - 1)) for s, p in b.items() if s in cur and p > 0]
print("цен на выходе:", len(cur), "| совпало с корзиной:", len(rs), "| средний ход за ~2 с:", f"{sum(rs) / len(rs):+.5%}")
