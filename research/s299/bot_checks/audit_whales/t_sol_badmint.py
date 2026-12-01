"""Один «плохой» адрес монеты в списке Solana (узел отвечает −32602 «could not find mint», как настоящий узел на адрес,
который не является монетой) — _wds_accounts каждый раз останавливается на нём: остатки не опрашиваются вообще."""
import json, os, sys, tempfile, urllib.error
sys.dont_write_bytecode = True
os.environ["STATE_FILE"] = os.path.join(tempfile.mkdtemp(), "state.json")
os.environ["POSITION_USDT"] = "1"
sys.path.insert(0, "/home/user/margin_call/bot")
import scanner, trader
LOG = []
scanner.log = lambda *a: LOG.append(" ".join(str(x) for x in a))
CLOCK = [1795000000.0 // 900 * 900 + 120]
scanner.time.time = lambda: CLOCK[0]
trader.time.time = lambda: CLOCK[0]
HOT, PAYER = scanner.WDS_HOT0, scanner.WDS_PAYER
BAD, GOOD = "Bad" + "b" * 41, "Good" + "g" * 40
CALLS = []
BAL = {"ata_good": 1000.0}
def fake_http(url, data=None, timeout=30, ctype=None):
    q = json.loads(data); m, p = q["method"], q["params"]
    CALLS.append((m, p[1].get("mint") if m == "getTokenAccountsByOwner" else None))
    if m == "getTokenAccountsByOwner":
        if p[1]["mint"] == BAD:                    # ответ настоящего узла на адрес-не-монету (проверено пробой)
            return json.dumps({"jsonrpc": "2.0", "error": {"code": -32602, "message": "Invalid param: could not find mint"}, "id": 1})
        return json.dumps({"jsonrpc": "2.0", "id": 1, "result": {"value": [{"pubkey": "ata_good", "account": {"data": {"parsed": {"info": {"tokenAmount": {"uiAmountString": str(BAL["ata_good"])}}}}}}]}})
    if m == "getMultipleAccounts":
        return json.dumps({"jsonrpc": "2.0", "id": 1, "result": {"value": [{"data": {"parsed": {"info": {"tokenAmount": {"uiAmountString": str(BAL[a])}}}}} for a in p[0]]}})
    raise AssertionError(m)
scanner.http = fake_http
# список Solana: плохой адрес стоит первым (порядок словаря — порядок фьючерсов в ответе Binance)
s = {"tok": {BAD: ["BADC", "BADC", 1e9, 1], GOOD: ["GOOD", "GOOD", 1e9, 2]}, "tok_t": CLOCK[0], "hot": HOT, "hot_t": CLOCK[0], "acc_t": CLOCK[0]}
w = {"sol": s}
polls = 0
for k in range(24 * 60):                           # сутки проходов раз в минуту
    scanner._wds_rule({}, w, CLOCK[0])
    CLOCK[0] += 60
print("за сутки: запросов счёта по плохой монете:", sum(1 for m, x in CALLS if x == BAD),
      "| по хорошей:", sum(1 for m, x in CALLS if x == GOOD),
      "| опросов остатков getMultipleAccounts:", sum(1 for m, x in CALLS if m == "getMultipleAccounts"))
print("acc:", s.get("acc"), "| пауза сейчас:", s.get("rpc_wait"), "с")
print("строк в журнале:", len(LOG), "| пример:", LOG[0] if LOG else None)
