"""F4: decimals() — любой JSON-ответ с ошибкой (не только откат) при недоступных остальных узлах навсегда ставит токену −1."""
import json, os, sys, tempfile, urllib.error
sys.dont_write_bytecode = True
os.environ["STATE_FILE"] = os.path.join(tempfile.mkdtemp(), "state.json")
sys.path.insert(0, "/home/user/margin_call/bot")
import scanner
LOG = []
scanner.log = lambda *a: LOG.append(" ".join(str(x) for x in a))
AAA = "0x" + "aa" * 20
MODE = ["ratelimit"]
def fake_http(url, data=None, timeout=30, ctype=None):
    q = json.loads(data)
    if q["method"] == "eth_call":
        if MODE[0] == "ratelimit":
            if "tenderly" in url:
                raise urllib.error.URLError("timed out")                       # первый узел не ответил
            if "mevblocker" in url:                                            # второй — HTTP 200 с ошибкой перегрузки
                return json.dumps({"jsonrpc": "2.0", "id": 1, "error": {"code": -32005, "message": "rate limit exceeded"}})
            raise urllib.error.HTTPError(url, 503, "Service Unavailable", {}, None)
        return json.dumps({"jsonrpc": "2.0", "id": 1, "result": "0x" + format(18, "064x")})
    raise AssertionError(q["method"])
scanner.http = fake_http
w = {"tok": {AAA: ["AAA", "AAA", 1e9, 1]}}
scanner._wd_decimals(w)
print("после сбоя узлов:", w.get("dec"), "| rpc_next:", w.get("rpc_next"), "| строки:", LOG)
MODE[0] = "ok"
for _ in range(5):
    scanner._wd_decimals(w)
print("узлы снова работают, 5 проходов:", w.get("dec"), "→", "токен навсегда вне наблюдения" if w["dec"].get(AAA) == -1 else "исправилось")
# перевод 2% обращения на Binance после этого — не событие
lab = {"cex": {"0x" + "b1" * 20: ("Binance", "Binance 14")}, "bin": ["0x" + "b1" * 20]}
x = {"address": AAA, "topics": [scanner.WD_TRANSFER, "0x" + "0" * 24 + "11" * 20, "0x" + "0" * 24 + "b1" * 20],
     "data": hex(int(2e7 * 10 ** 18)), "blockNumber": hex(100), "logIndex": "0x1", "blockTimestamp": hex(1795000000), "transactionHash": "0xabc"}
scanner._wd_event(w, lab, w["tok"], w["dec"], x, {})
print("pend после перевода 2%:", w.get("pend"))
