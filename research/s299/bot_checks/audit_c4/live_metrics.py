"""Прямая проверка: НАСТОЯЩИЙ код scanner._c4_metrics и scanner.http_json на настоящих ответах Binance. Отличие от сервера
одно: хост fapi.binance.com (из облака 451) заменён на www.binance.com — тот же публичный API futures/data."""
import os, sys, tempfile, time, json, urllib.request
os.environ["PYTHONDONTWRITEBYTECODE"] = "1"; sys.dont_write_bytecode = True
os.environ["STATE_FILE"] = os.path.join(tempfile.mkdtemp(prefix="audit_live_"), "state.json")
os.environ.pop("TG_BOT_TOKEN", None)
sys.path.insert(0, "/home/user/margin_call/bot")
import scanner, trader
scanner.UA = "research-script/1.0"
_http = scanner.http
N = [0]
def http(url, data=None, timeout=30, ctype=None):
    N[0] += 1
    time.sleep(0.4)
    return _http(url.replace("https://fapi.binance.com", "https://www.binance.com"), data=data, timeout=timeout, ctype=ctype)
scanner.http = http
now = time.time(); T = int(now // scanner.C4_GRID * scanner.C4_GRID)
print("T =", time.strftime("%Y-%m-%d %H:%M", time.gmtime(T)), "UTC; сейчас T +", int(now - T), "с")
# молодой фьючерс (1–20 сут) — по exchangeInfo
ex = json.loads(_http("https://www.binance.com/fapi/v1/exchangeInfo"))
young = sorted(((int(x["onboardDate"]) // 1000, x["symbol"][:-4]) for x in ex["symbols"]
                if x.get("contractType") == "PERPETUAL" and x.get("status") == "TRADING" and x.get("quoteAsset") == "USDT"
                and now - 19 * 86400 < int(x["onboardDate"]) // 1000 < now - 3 * 86400), reverse=True)
print("фьючерсов USDT-M моложе 19 сут и старше 3 сут:", len(young), [(s, round((now - o) / 86400, 1)) for o, s in young[:5]])
for fs in ["BTC", "DOGE"] + [s for _, s in young[:1]]:
    N[0] = 0
    met, tkr = scanner._c4_metrics(fs, T, now)
    print(f"{fs}: _c4_metrics → met = {None if met is None else str(len(met)) + ' строк'}, tkr = {tkr}; запросов {N[0]}")
