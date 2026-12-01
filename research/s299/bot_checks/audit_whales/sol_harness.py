"""Мок-стенд для проверок Solana-части 🐋⁺ (только чтение репозитория; состояние — во временной папке)."""
import json, os, sys, tempfile, urllib.error
sys.dont_write_bytecode = True
TMP = tempfile.mkdtemp()
os.environ["STATE_FILE"] = os.path.join(TMP, "state.json")
os.environ["POSITION_USDT"] = "1"
sys.path.insert(0, "/home/user/margin_call/bot")
import scanner, trader  # noqa: E402

D, H = 86400, 3600
T0 = 1795000000.0 // 900 * 900 + 120
CLOCK = [T0]
scanner.time.time = lambda: CLOCK[0]
trader.time.time = lambda: CLOCK[0]
LOG = []
scanner.log = lambda *a: LOG.append(" ".join(str(x) for x in a))
trader.log = lambda *a: LOG.append(" ".join(str(x) for x in a))
PAYER, HOT, DEP = scanner.WDS_PAYER, "Hot1" + "h" * 40, "Dep" + "d" * 41
MINT = {"SAA": "SAA" + "a" * 41}
ACC = "ata_Hot1_SAA"
SOL = {"calls": [], "null_tx": set(), "hide_sig": set(), "down": False}
ACC_SIGS = {}                                  # счёт → [(подпись, время)] от новых к старым
TX, BAL = {}, {ACC: 1000.0}


def mk_tx(signer, mint, deltas, ts):
    keys = [{"pubkey": signer, "signer": True}] + [{"pubkey": f"acc_{o}", "signer": False} for o in deltas]
    pre, post = [], []
    for i, (o, (a, b)) in enumerate(deltas.items(), start=1):
        pre.append({"accountIndex": i, "mint": mint, "owner": o, "uiTokenAmount": {"uiAmountString": str(a)}})
        post.append({"accountIndex": i, "mint": mint, "owner": o, "uiTokenAmount": {"uiAmountString": str(b)}})
    return {"blockTime": int(ts), "meta": {"err": None, "preTokenBalances": pre, "postTokenBalances": post},
            "transaction": {"message": {"accountKeys": keys}}}


def sweep(sig, n, ts, signer=PAYER, dep=DEP):
    TX[sig] = mk_tx(signer, MINT["SAA"], {dep: (n, 0.0), HOT: (0.0, n)}, ts)
    ACC_SIGS.setdefault(ACC, []).insert(0, (sig, ts))
    BAL[ACC] = BAL.get(ACC, 0.0) + n


def fake_http(url, data=None, timeout=30, ctype=None):
    q = json.loads(data); m, p = q["method"], q["params"]
    SOL["calls"].append(m)
    if SOL["down"]:
        raise urllib.error.URLError("сеть недоступна")
    if m == "getSignaturesForAddress":
        lst = [(s, t) for s, t in ACC_SIGS.get(p[0], []) if s not in SOL["hide_sig"]]
        res = [{"signature": s, "blockTime": int(t), "err": None, "slot": 1} for s, t in lst[:p[1].get("limit", 1000)]]
    elif m == "getTransaction":
        res = None if p[0] in SOL["null_tx"] else TX.get(p[0])
    elif m == "getMultipleAccounts":
        res = {"value": [{"data": {"parsed": {"info": {"tokenAmount": {"uiAmountString": str(BAL[a])}}}}} if a in BAL else None
                         for a in p[0]]}
    else:
        raise AssertionError(m)
    return json.dumps({"jsonrpc": "2.0", "id": 1, "result": res})


scanner.http = fake_http


def new_state():
    """Состояние Solana как после нескольких дней работы: кошелёк, счёт, остаток, только что опрошен."""
    return {"tok": {MINT["SAA"]: ["SAA", "SAA", 1e9, 1]}, "tok_t": CLOCK[0], "hot": HOT, "hot_t": CLOCK[0],
            "acc": {MINT["SAA"]: ACC}, "acc_t": CLOCK[0], "bal": {ACC: BAL[ACC]}, "bal_t": CLOCK[0], "poll_t": CLOCK[0]}


def solana_pass(s):
    """Одна Solana-часть прохода (как в _wds_rule, без входов): опрос остатков раз в WDS_EVERY и разбор кандидатов."""
    LOG.clear()
    now = CLOCK[0]
    if now < s.get("rpc_next", 0):
        return "pause"
    if now - s.get("poll_t", 0) >= scanner.WDS_EVERY:
        s["poll_t"] = now
        if not scanner._wds_poll(s, now):
            return "poll-fail"
    if s.get("cand") and not scanner._wds_cands(s, now, now):
        return "cands-fail"
    s.pop("rpc_wait", None); s.pop("rpc_next", None)
    return "ok"
