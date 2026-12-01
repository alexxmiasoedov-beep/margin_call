"""F5: в логе нет blockTimestamp, а eth_getBlockByNumber не ответил — событие теряется, блоки помечены просмотренными.
F6: номер блока от одного узла, логи — от отставшего узла (пустой ответ) — диапазон помечен просмотренным."""
import json, os, sys, tempfile, urllib.error
sys.dont_write_bytecode = True
os.environ["STATE_FILE"] = os.path.join(tempfile.mkdtemp(), "state.json")
sys.path.insert(0, "/home/user/margin_call/bot")
import scanner
LOG = []
scanner.log = lambda *a: LOG.append(" ".join(str(x) for x in a))
NOW = [1795000000.0]
scanner.time.time = lambda: NOW[0]
AAA, B1, USER = "0x" + "aa" * 20, "0x" + "b1" * 20, "0x" + "11" * 20
lab = {"cex": {B1: ("Binance", "Binance 14")}, "bin": [B1]}
HEAD = 20_000_000
MODE = ["f5"]
def pad(a): return "0x" + "0" * 24 + a[2:]
def fake_http(url, data=None, timeout=30, ctype=None):
    q = json.loads(data); m = q["method"]
    if m == "eth_blockNumber":
        return json.dumps({"jsonrpc": "2.0", "id": 1, "result": hex(HEAD)})
    if m == "eth_getLogs":
        f = q["params"][0]
        if MODE[0] == "f6":
            if "tenderly" in url:
                raise urllib.error.URLError("timed out")       # первый узел на getLogs не ответил
            return json.dumps({"jsonrpc": "2.0", "id": 1, "result": []})   # второй узел отстал: блоков у него ещё нет — пусто
        x = {"address": AAA, "topics": [scanner.WD_TRANSFER, pad(USER), pad(B1)], "data": hex(int(2e7 * 10 ** 18)),
             "blockNumber": hex(HEAD - 5), "logIndex": "0x1", "transactionHash": "0xabc", "removed": False}   # без blockTimestamp
        return json.dumps({"jsonrpc": "2.0", "id": 1, "result": [x]})
    if m == "eth_getBlockByNumber":
        raise urllib.error.URLError("timed out")
    raise AssertionError(m)
scanner.http = fake_http
w = {"tok": {AAA: ["AAA", "AAA", 1e9, 1]}, "dec": {AAA: 18}, "block": HEAD - 20}
scanner._wd_poll(w, lab, w["tok"], NOW[0])
print("F5: pend:", w.get("pend"), "| last:", w.get("last"), "| block:", w["block"], "(head−3 =", HEAD - 3, ") | строки:", LOG)
LOG.clear(); MODE[0] = "f6"
w = {"tok": {AAA: ["AAA", "AAA", 1e9, 1]}, "dec": {AAA: 18}, "block": HEAD - 20}
scanner._wd_poll(w, lab, w["tok"], NOW[0])
print("F6: pend:", w.get("pend"), "| block:", w["block"], "| rpc_next:", w.get("rpc_next"), "| строки:", LOG)
