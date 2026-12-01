"""Общая подмена сети для проверок аудита 🗳: бот импортируется из основного чекаута (только чтение), STATE_FILE — во временной
папке. API futures/data подменён ТАК, КАК ОТВЕЧАЕТ НАСТОЯЩИЙ Binance (проверено пробами 01.12.2026 через www.binance.com):
- openInterestHist / *LongShort*Ratio: при startTime и endTime возвращаются ПОСЛЕДНИЕ limit строк с timestamp в [start, end];
  startTime > endTime → HTTP 400 (-1130) → http_json вернёт None;
- takerlongshortRatio: строка с timestamp t отдаётся, если конец её окна t + период попадает в [start, end]."""
import os, sys, tempfile
os.environ.setdefault("PYTHONDONTWRITEBYTECODE", "1")
sys.dont_write_bytecode = True
TMP = tempfile.mkdtemp(prefix="audit_c4_")
os.environ["STATE_FILE"] = os.path.join(TMP, "state.json")
os.environ["POSITION_USDT"] = "1"
os.environ.pop("TG_BOT_TOKEN", None)
sys.path.insert(0, "/home/user/margin_call/bot")
import scanner, trader  # noqa: E402

D, H = 86400, 3600
T0 = 1795132800 + 4 * H
CLOCK = [T0 + 120.0]
scanner.time.time = lambda: CLOCK[0]
trader.time.time = lambda: CLOCK[0]
scanner.time.sleep = lambda s: None
LOG = []
scanner.log = lambda *a: LOG.append(" ".join(str(x) for x in a))
trader.log = lambda *a: LOG.append(" ".join(str(x) for x in a))
scanner.C4_FILE = os.path.join(TMP, "c4_panel.json")

PERP = {"AAA": 1.0, "1000CCC": 0.02, "YNG": 2.0, "BBB": 5.0, "BTC": 90000.0, "ETH": 3000.0, "SOL": 150.0}
ONBOARD = {s: T0 - 400 * D for s in PERP}
MOVE = {}
REAL_API = [True]            # True — futures/data как у настоящего Binance; False — как в подмене c4_test.py
CALLS = []


def kl(sym, interval, n, end_ms):
    step = 900 if interval == "15m" else H
    last_open = (end_ms + 1) // 1000 - step
    out = []
    for k in range(n - 1, -1, -1):
        o = last_open - k * step
        if o < ONBOARD.get(sym, 0):
            continue
        c = PERP[sym]
        out.append([o * 1000, c, c, c, c, 1, (o + step) * 1000 - 1, 1e6, 10, 0.5, 5e5, 0])
    return out


def fake_http_json(url, timeout=30):
    path, _, q = url.partition("?")
    p = dict(x.split("=", 1) for x in q.split("&")) if q else {}
    CALLS.append(path.rsplit("/", 1)[1] + ("?" + q if "futures/data" in path else ""))
    if path == "https://fapi.binance.com/fapi/v1/klines":
        return kl(p["symbol"][:-4], p["interval"], int(p["limit"]), int(p["endTime"]))
    if path == "https://fapi.binance.com/fapi/v1/fundingRate":
        st = int(p["startTime"]) // 1000
        return [{"fundingTime": (st // 28800 + k) * 28800 * 1000 + 1, "fundingRate": "0.0001"} for k in range(1, 94)]
    if path.startswith("https://fapi.binance.com/futures/data/"):
        name = path.rsplit("/", 1)[1]
        s = p["symbol"][:-4]
        a, b = int(p["startTime"]) // 1000, int(p["endTime"]) // 1000
        step = 300 if p["period"] == "5m" else H
        lim = int(p["limit"])
        if REAL_API[0]:
            if a > b:
                scanner.log("http_json fail", path, "HTTP Error 400: Bad Request")   # как scanner.http_json
                return None
            if name == "takerlongshortRatio":                 # фильтр — по концу окна строки
                hrs = [h for h in range((a - step) // step * step, b + 1, step) if a <= h + step <= b and h >= ONBOARD.get(s, 0)]
            else:
                hrs = [h for h in range(a // step * step + (step if a % step else 0), b + 1, step) if h >= ONBOARD.get(s, 0)]
            hrs = hrs[-lim:]                                   # ПОСЛЕДНИЕ limit строк
        else:
            hrs = list(range(a // step * step + (step if a % step else 0), b + 1, step))[:lim]
        if name == "openInterestHist":
            return [{"timestamp": h * 1000, "sumOpenInterest": "1000", "sumOpenInterestValue": "1000"} for h in hrs]
        if name == "takerlongshortRatio":
            return [{"timestamp": h * 1000, "buySellRatio": "1.1"} for h in hrs]
        return [{"timestamp": h * 1000, "longShortRatio": "1.5"} for h in hrs]
    if path == scanner.C4_RATES:
        a = int(p["startTime"]) // 1000
        return {"success": True, "data": [{"timestamp": (a // H + k) * H * 1000, "dailyInterestRate": "0.0002"}
                                          for k in range(0, 31 * 24)]}
    if path.startswith("https://api.coinmarketcap.com/data-api/v3/cryptocurrency/listing"):
        return {"data": {"cryptoCurrencyList": [{"symbol": "AAA", "quotes": [{"name": "USD", "price": 1.0, "marketCap": 5e8}]}]}}
    if path == "https://fapi.binance.com/fapi/v1/ticker/24hr":
        return [{"symbol": f"{s}USDT", "quoteVolume": "1e8", "lastPrice": str(PERP[s])} for s in PERP]
    raise AssertionError(url)


def fake_request(method, path, params=None, signed=True, **kw):
    params = params or {}
    if path == "/fapi/v1/exchangeInfo":
        return {"symbols": [{"symbol": f"{s}USDT", "contractType": "PERPETUAL", "status": "TRADING", "quoteAsset": "USDT",
                             "onboardDate": int(ONBOARD[s] * 1000), "filters": []} for s in PERP]}
    if path == "/fapi/v1/premiumIndex":
        s = params["symbol"][:-4]
        return {"markPrice": str(PERP[s] * MOVE.get(s, 1.0)), "lastFundingRate": "0.0001", "nextFundingTime": int((CLOCK[0] + H) * 1000)}
    if path == "/fapi/v1/ticker/price":
        return [{"symbol": f"{s}USDT", "price": str(PERP[s] * MOVE.get(s, 1.0))} for s in PERP]
    if path in ("/fapi/v1/fundingInfo", "/fapi/v1/fundingRate"):
        return []
    if path in ("/fapi/v1/markPriceKlines", "/fapi/v1/klines"):
        s = params["symbol"][:-4]; st = int(params["startTime"]); n = int(params["limit"]); pr = PERP[s] * MOVE.get(s, 1.0)
        return [[st + i * 60000, pr, pr, pr, pr, 0, st + i * 60000 + 59999] for i in range(n) if st + i * 60000 + 59999 < CLOCK[0] * 1000]
    raise AssertionError(path)


scanner.http_json = fake_http_json
trader._request = fake_request


def ready_panel(coins=("AAA",), T=None, days=32):
    """Готовая панель: монеты в канале каждый час за days суток до T включительно."""
    T = T or T0
    st = scanner._c4_load()
    st.update(back=True, gaps=[], lo=1, hi=2)
    for h in range(T - days * D, T + 1, H):
        for n, c in enumerate(coins):
            st["rows"].setdefault(str(h), {})[c] = [h - 60, 1e6, 1e5, n + 1, 1]
            st["hours"].setdefault(c, set()).add((h - 60) // H)
    return st
