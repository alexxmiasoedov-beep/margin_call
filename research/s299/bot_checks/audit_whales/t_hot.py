"""Смена горячего кошелька по одному голосу: из трёх операций плательщика две узел не отдал (429 / null), третья — операция,
где остаток вырос у другого владельца → кошелёк «сменился» на сутки, счета и остатки сброшены."""
import json, os, sys, tempfile, urllib.error
sys.dont_write_bytecode = True
os.environ["STATE_FILE"] = os.path.join(tempfile.mkdtemp(), "state.json")
sys.path.insert(0, "/home/user/margin_call/bot")
import scanner
LOG = []
scanner.log = lambda *a: LOG.append(" ".join(str(x) for x in a))
NOW = [1795000000.0]
scanner.time.time = lambda: NOW[0]
PAYER, HOT, OTHER = scanner.WDS_PAYER, scanner.WDS_HOT0, "Other" + "o" * 39
def mk_tx(signer, owner_gain):
    keys = [{"pubkey": signer, "signer": True}]
    pre = [{"accountIndex": 1, "mint": "M", "owner": "Dep", "uiTokenAmount": {"uiAmountString": "5"}},
           {"accountIndex": 2, "mint": "M", "owner": owner_gain, "uiTokenAmount": {"uiAmountString": "0"}}]
    post = [{"accountIndex": 1, "mint": "M", "owner": "Dep", "uiTokenAmount": {"uiAmountString": "0"}},
            {"accountIndex": 2, "mint": "M", "owner": owner_gain, "uiTokenAmount": {"uiAmountString": "5"}}]
    return {"blockTime": int(NOW[0]) - 5, "meta": {"err": None, "preTokenBalances": pre, "postTokenBalances": post},
            "transaction": {"message": {"accountKeys": keys}}}
TX = {"s1": None, "s2": None, "s3": mk_tx(PAYER, OTHER)}    # s1, s2 — узел вернул null; s3 — приток не на горячий кошелёк
def fake_http(url, data=None, timeout=30, ctype=None):
    q = json.loads(data); m, p = q["method"], q["params"]
    if m == "getSignaturesForAddress":
        return json.dumps({"result": [{"signature": k, "blockTime": int(NOW[0]) - 5, "err": None} for k in TX]})
    if m == "getTransaction":
        return json.dumps({"result": TX[p[0]]})
    raise AssertionError(m)
scanner.http = fake_http
s = {"hot": HOT, "hot_t": NOW[0] - 86400 - 1, "acc": {"M": "ata"}, "bal": {"ata": 1.0}, "cand": {}}
ok = scanner._wds_hot(s, NOW[0])
print("итог:", ok, "| hot:", s["hot"][:8], "| acc:", s["acc"], "| bal:", s["bal"], "| следующая сверка через", (s["hot_t"] + 86400 - NOW[0]) / 3600, "ч")
print("строки:", LOG)
