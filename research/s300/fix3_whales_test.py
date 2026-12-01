"""s300 — тест исправлений семьи 🐋 по перепроверке s299, пакет 3 (подмена узлов Ethereum и Solana, CoinMarketCap, CoinGecko
и Binance; сеть не нужна). Что проверяется:
- Solana: «плохой» адрес монеты в списке не останавливает опрос остатков; сбой счёта одной монеты — тоже;
- Solana: сметание не теряется, если узел отстал (getTransaction вернул null, операции ещё нет в выдаче, операций на счёте
  больше одной страницы), и после перерыва в опросе остатков дольше 34 мин; отказ узла расшифровать операцию не
  останавливает опрос остатков; необъяснённый скачок — одна строка в журнал по сроку; запросов за проход — в пределах лимита;
- Solana: адрес горячего кошелька не меняется по одному голосу; после смены — сверка через час;
- Ethereum: decimals() — −1 только при откате или пустом ответе, прочие ошибки — повтор после своей паузы, строка о каждом
  −1, суточная перепроверка; один токен не держит очередь;
- один фьючерс не попадает в оба списка токенов; короткий новый список не заменяет прежний; список не обновлялся — строка;
- кусок блоков не считается просмотренным, пока у завода нет времени блока; отставание WD_CONF = 8 блоков;
- мелочи: третий узел после двух молчащих; фьючерс моложе суток — сразу своей строкой; текст сторожа меток; сбой после входа
  не теряет сообщение о входе.
Запуск из корня репозитория: python3 research/s300/fix3_whales_test.py"""
import json
import os
import socket
import sys
import tempfile
import urllib.error

TMP = tempfile.mkdtemp()
os.environ["STATE_FILE"] = os.path.join(TMP, "state.json")
os.environ["POSITION_USDT"] = "1"
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "bot"))
import scanner, trader  # noqa: E402

D, H = 86400, 3600
T0 = 1795000000.0 // 900 * 900 + 120
CLOCK = [T0]
scanner.time.time = lambda: CLOCK[0]
trader.time.time = lambda: CLOCK[0]
scanner.time.sleep = lambda s: None
LOG = []
scanner.log = lambda *a: LOG.append(" ".join(str(x) for x in a))
trader.log = lambda *a: LOG.append(" ".join(str(x) for x in a))
fails = []


def check(cond, what):
    print(("OK   " if cond else "FAIL ") + what)
    if not cond:
        fails.append(what)


def scenario(fn):
    """Сценарий целиком: исключение (на прежнем коде — обычное дело) — тоже «не пройдено», следующие сценарии идут дальше."""
    try:
        fn()
    except Exception as e:
        check(False, f"{fn.__doc__.strip().splitlines()[0]} — сценарий прерван: {type(e).__name__}: {e}")


# ---------------------------------------------------------------- подмена Ethereum
B1, USER = "0x" + "b1" * 20, "0x" + "11" * 20
LAB = os.path.join(TMP, "cex_labels.tsv")
with open(LAB, "w") as f:
    f.write(f"{B1}\tBinance\tBinance 14\n")
scanner.WD_LABELS = LAB
ETH = {"head": 20_000_000, "logs": [], "calls": [], "dec": {}, "no_ts": False, "block_fail": False, "slow": set(), "down": False}


def pad(a):
    return "0x" + "0" * 24 + a[2:]


def eth_log(block, tok, amount, ts, dec=18):
    ETH["logs"].append(dict(block=block, tok=tok, ts=int(ts), raw=int(round(amount * 10 ** dec))))


def ethereum(url, q, timeout):
    m, p = q["method"], q["params"]
    host = url.split("/")[2]
    ETH["calls"].append((m, host, p[0].get("to") if m == "eth_call" else None))
    if ETH["down"]:
        raise urllib.error.URLError("сеть недоступна")
    if host in ETH["slow"]:                                  # узел молчит до конца отведённого времени
        CLOCK[0] += timeout
        raise socket.timeout("timed out")
    if m == "eth_blockNumber":
        res = hex(ETH["head"])
    elif m == "eth_call":
        mode = ETH["dec"].get(p[0]["to"], "revert")
        if mode == "ratelimit":                              # первый узел молчит, второй — лимит запросов, остальные — 503
            if "tenderly" in host:
                raise urllib.error.URLError("timed out")
            if "mevblocker" in host:
                return json.dumps({"jsonrpc": "2.0", "id": 1, "error": {"code": -32005, "message": "rate limit exceeded"}})
            raise urllib.error.HTTPError(url, 503, "Service Unavailable", {}, None)
        if mode == "weird":
            return json.dumps({"jsonrpc": "2.0", "id": 1, "error": {"code": -32000, "message": "out of gas"}})
        if mode == "revert":
            return json.dumps({"jsonrpc": "2.0", "id": 1, "error": {"code": 3, "message": "execution reverted", "data": "0x"}})
        res = "0x" if mode == "empty" else "0x" + format(mode, "064x")
    elif m == "eth_getLogs":
        f = p[0]; lo, hi = int(f["fromBlock"], 16), int(f["toBlock"], 16)
        res = []
        for i, x in enumerate(ETH["logs"]):
            if lo <= x["block"] <= hi and x["tok"] in f["address"]:
                e = {"address": x["tok"], "blockNumber": hex(x["block"]), "logIndex": hex(i), "removed": False,
                     "transactionHash": "0x" + format(i, "064x"), "topics": [scanner.WD_TRANSFER, pad(USER), pad(B1)],
                     "data": hex(x["raw"])}
                if not ETH["no_ts"]:
                    e["blockTimestamp"] = hex(x["ts"])
                res.append(e)
    elif m == "eth_getBlockByNumber":
        if ETH["block_fail"]:
            raise urllib.error.URLError("timed out")
        b = int(p[0], 16)
        res = {"number": p[0], "timestamp": hex(next(x["ts"] for x in ETH["logs"] if x["block"] == b))}
    else:
        raise AssertionError(m)
    return json.dumps({"jsonrpc": "2.0", "id": 1, "result": res})


# ---------------------------------------------------------------- подмена Solana
PAYER, HOT, OTHER, STORE, DEP = scanner.WDS_PAYER, "Hot1" + "h" * 40, "Other" + "o" * 39, "Store" + "s" * 39, "Dep" + "d" * 41
SOL = {}
ACC_SIGS, TX, OWN, BAL, PAYER_SIGS = {}, {}, {}, {}, []


def sol_reset():
    SOL.clear()
    SOL.update(down=False, calls=[], null_tx=set(), hide_sig=set(), tx429=False, bad_mint=set(), acc429=set())
    ACC_SIGS.clear(); TX.clear(); OWN.clear(); BAL.clear(); PAYER_SIGS.clear()


def mk_tx(signer, mint, deltas, ts):
    keys = [{"pubkey": signer, "signer": True}] + [{"pubkey": f"acc_{o}", "signer": False} for o in deltas]
    pre, post = [], []
    for i, (o, (a, b)) in enumerate(deltas.items(), start=1):
        pre.append({"accountIndex": i, "mint": mint, "owner": o, "uiTokenAmount": {"uiAmountString": str(a)}})
        post.append({"accountIndex": i, "mint": mint, "owner": o, "uiTokenAmount": {"uiAmountString": str(b)}})
    return {"blockTime": int(ts), "meta": {"err": None, "preTokenBalances": pre, "postTokenBalances": post},
            "transaction": {"message": {"accountKeys": keys}}}


def sweep(sig, mint, acc, n, ts, signer=PAYER, hot=HOT, bal=True):
    """Сметание n монет на горячий кошелёк: операция, подпись на счёте (новые первыми), рост остатка."""
    TX[sig] = mk_tx(signer, mint, {DEP: (n, 0.0), hot: (0.0, n)}, ts)
    ACC_SIGS.setdefault(acc, []).insert(0, (sig, ts))
    if bal:
        BAL[acc] = BAL.get(acc, 0.0) + n


def solana(url, q):
    m, p = q["method"], q["params"]
    SOL["calls"].append(m if m != "getTokenAccountsByOwner" else m + ":" + p[1]["mint"])
    if SOL["down"]:
        raise urllib.error.URLError("сеть недоступна")
    if m == "getSignaturesForAddress":
        lst = PAYER_SIGS if p[0] == PAYER else [x for x in ACC_SIGS.get(p[0], []) if x[0] not in SOL["hide_sig"]]
        if p[1].get("before"):
            lst = lst[[s for s, _ in lst].index(p[1]["before"]) + 1:]
        res = [{"signature": s, "blockTime": int(t), "err": None, "slot": 1} for s, t in lst[:p[1].get("limit", 1000)]]
    elif m == "getTransaction":
        if SOL["tx429"]:
            raise urllib.error.HTTPError(url, 429, "Too Many Requests", {}, None)
        res = None if p[0] in SOL["null_tx"] else TX.get(p[0])
    elif m == "getTokenAccountsByOwner":
        if p[1]["mint"] in SOL["bad_mint"]:                  # ответ настоящего узла на адрес, который не является монетой
            return json.dumps({"jsonrpc": "2.0", "error": {"code": -32602, "message": "Invalid param: could not find mint"},
                               "id": 1})
        if p[1]["mint"] in SOL["acc429"]:
            raise urllib.error.HTTPError(url, 429, "Too Many Requests", {}, None)
        res = {"value": [{"pubkey": a, "account": {"data": {"parsed": {"info": {"tokenAmount": {"uiAmountString": str(b)}}}}}}
                         for a, b in OWN.get((p[0], p[1]["mint"]), [])]}
    elif m == "getMultipleAccounts":
        res = {"value": [{"data": {"parsed": {"info": {"tokenAmount": {"uiAmountString": str(BAL[a])}}}}} if a in BAL else None
                         for a in p[0]]}
    else:
        raise AssertionError(m)
    return json.dumps({"jsonrpc": "2.0", "id": 1, "result": res})


def fake_http(url, data=None, timeout=30, ctype=None):
    q = json.loads(data)
    return solana(url, q) if url in scanner.WDS_RPC else ethereum(url, q, timeout)


# ---------------------------------------------------------------- подмена Binance, CoinMarketCap, CoinGecko
PERP, ONBOARD, KL = {"BTC": 90000.0}, {}, {"none": set()}
CMC, CG, BNET, FEED = [], [], {}, {"cmc": 0}


def perp(sym, px=1.0, age_h=400 * 24):
    PERP[sym] = px; ONBOARD[sym] = T0 - age_h * H
    trader._contracts.clear()


def fake_http_json(url, timeout=30):
    if url.startswith("https://fapi.binance.com/fapi/v1/klines?"):
        q = dict(x.split("=") for x in url.split("?", 1)[1].split("&"))
        sym = q["symbol"][:-4]
        if sym in KL["none"]:
            return None
        cur = int(CLOCK[0] // 900 * 900)
        return [[(cur - k * 900) * 1000, PERP[sym], PERP[sym], PERP[sym], PERP[sym], 1, (cur - k * 900) * 1000 + 899999, 1e6]
                for k in range(int(q["limit"]) - 1, -1, -1)]
    if url.startswith("https://api.coinmarketcap.com/data-api/v3/cryptocurrency/listing"):
        FEED["cmc"] += 1
        return {"data": {"cryptoCurrencyList": CMC}}
    if url == scanner.WD_CG:
        return CG
    if url == scanner.WDS_BNET:
        return {"data": [{"coin": c, "networkList": [{"network": "SOL", "contractAddress": a}]} for c, a in BNET.items()]}
    if url == "https://fapi.binance.com/fapi/v1/ticker/price":
        return [{"symbol": f"{s}USDT", "price": str(p)} for s, p in PERP.items()]
    raise AssertionError(url)


def fake_request(method, path, params=None, signed=True, **kw):
    params = params or {}
    if path == "/fapi/v1/exchangeInfo":
        return {"symbols": [{"symbol": f"{s}USDT", "contractType": "PERPETUAL", "status": "TRADING", "quoteAsset": "USDT",
                             "onboardDate": int(ONBOARD.get(s, T0 - 400 * D) * 1000), "filters": []} for s in PERP]}
    if path == "/fapi/v1/premiumIndex":
        return {"markPrice": str(PERP[params["symbol"][:-4]]), "lastFundingRate": "0.0001",
                "nextFundingTime": int((CLOCK[0] + 3600) * 1000)}
    if path == "/fapi/v1/fundingInfo":
        return []
    if path == "/fapi/v1/fundingRate":
        return [{"fundingTime": int(params["startTime"]) + 1000, "fundingRate": "0.0001"}]
    if path in ("/fapi/v1/markPriceKlines", "/fapi/v1/klines"):
        return []
    raise AssertionError(path)


scanner.http = fake_http
scanner.http_json = fake_http_json
trader._request = fake_request


ALL = []                                                     # строки журнала за все проходы сценария


def run(state):
    LOG.clear()
    SOL["calls"] = []; ETH["calls"] = []
    try:
        return scanner.whale_deposit_rule(state)
    finally:
        ALL.extend(LOG)


def n_calls(method):
    return sum(1 for m in SOL["calls"] if m.split(":")[0] == method)


def e_calls(method, to=None):
    return sum(1 for m, _, a in ETH["calls"] if m == method and (to is None or a == to))


WDS_TX, WDS_TRIES, DEC_TRIES = (getattr(scanner, k, v) for k, v in (("WDS_TX", 6), ("WDS_TRIES", 5), ("WD_DEC_TRIES", 5)))
AAA = "0x" + "aa" * 20
perp("AAA"); perp("SAA"); perp("SBB"); perp("GOOD"); perp("BADC")
M = {c: c + "m" * (44 - len(c)) for c in ("SAA", "SBB", "GOOD", "BADC", "T429")}


def eth_state(tok=None, dec=None, **kw):
    """Состояние Ethereum-части как после нескольких дней работы: список токенов свежий, блоки просмотрены до последнего."""
    w = {"tok": tok or {AAA: ["AAA", "AAA", 1e9, 1]}, "dec": {AAA: 18} if dec is None else dec, "tok_t": CLOCK[0],
         "block": ETH["head"] - scanner.WD_CONF, "dec_t": CLOCK[0], "sol": {"tok_t": CLOCK[0]}}
    w.update(kw)
    return {"wd": w}


def sol_state(coins=("SAA",), fresh=False):
    """Состояние с частью Solana: кошелёк известен, счета и остатки собраны (fresh=True — счетов ещё нет)."""
    sol_reset()
    st = eth_state()
    s = st["wd"]["sol"]
    s.update(tok={M[c]: [c, c, 1e9, i] for i, c in enumerate(coins)}, hot=HOT, hot_t=CLOCK[0], acc_t=CLOCK[0])
    for c in coins:
        OWN[(HOT, M[c])] = [(f"ata_{c}", 1000.0)]
        BAL[f"ata_{c}"] = 1000.0
    if not fresh:
        s.update(acc={M[c]: f"ata_{c}" for c in coins}, bal={f"ata_{c}": 1000.0 for c in coins}, bal_t=CLOCK[0], poll_t=CLOCK[0])
    return st, s


# ================================================================ сценарии
def a1_bad_mint():
    """A1. «плохой» адрес монеты в списке Solana"""
    st, s = sol_state(("BADC", "GOOD"), fresh=True)          # плохой адрес стоит в списке первым
    SOL["bad_mint"] = {M["BADC"]}
    run(st)
    bad_calls = sum(1 for m in SOL["calls"] if m == "getTokenAccountsByOwner:" + M["BADC"])
    check(s.get("acc") == {M["BADC"]: "", M["GOOD"]: "ata_GOOD"} and any("BADC" in x and "не принял адрес" in x for x in LOG),
          "адрес-не-монета: счёта нет (пустая запись, строка в журнал), счёт следующей монеты собран")
    polls = 0
    for k in range(6):
        CLOCK[0] += 60
        if k == 3:
            sweep("sigG", M["GOOD"], "ata_GOOD", 12e6, CLOCK[0] - 20)
        run(st)
        polls += n_calls("getMultipleAccounts")
        bad_calls += sum(1 for m in SOL["calls"] if m == "getTokenAccountsByOwner:" + M["BADC"])
    check(polls == 3 and "GOOD" in s.get("pend", {}), f"остатки опрашиваются раз в 2 мин ({polls} опроса за 6 мин), сметание "
          "GOOD — событие")
    check(bad_calls == 2 and "rpc_next" not in s and "acc_next" not in s,
          f"плохой адрес спрошен один раз (у обоих узлов: {bad_calls} запроса), пауз нет — до перепроверки через сутки")


def a1_one_mint_429():
    """A1. узлы не отдают счёт одной монеты (429 только по ней)"""
    perp("T429")
    st, s = sol_state(("T429", "GOOD", "SAA"), fresh=True)
    s.update(acc={M["SAA"]: "ata_SAA"}, bal={"ata_SAA": 1000.0}, bal_t=CLOCK[0], poll_t=CLOCK[0])   # счёт SAA уже известен
    SOL["acc429"] = {M["T429"]}
    run(st)
    first = (dict(s.get("acc") or {}), s.get("rpc_next"), s.get("acc_next"))
    polls, said = 0, []
    for k in range(70):                                      # 70 мин: паузы сбора счетов 2 → 4 → 8 → 16 → 30 мин
        CLOCK[0] += 60
        if k == 1:
            sweep("sigS", M["SAA"], "ata_SAA", 12e6, CLOCK[0] - 20)
        run(st)
        polls += n_calls("getMultipleAccounts")
        said += [x for x in LOG if "T429" in x and "раз подряд" in x]
    check(first[1] is None and first[2] is not None and polls == 35 and "SAA" in s.get("last", {}),
          f"узлы не отдали счёт одной монеты — пауза только у сбора счетов, остатки опрашиваются дальше ({polls} опросов "
          "за 70 мин), сметание SAA — событие")
    check(s["acc"].get(M["GOOD"]) == "ata_GOOD" and M["GOOD"] not in first[0],
          "после паузы первой идёт монета без сбоев: счёт GOOD собран, хотя T429 по-прежнему не отдаётся")
    check(s["acc"].get(M["T429"]) == "" and len(said) == 1,
          f"после {WDS_TRIES} сбоев подряд при работающем опросе остатков монета ждёт суточной перепроверки (строка в журнал)")


def a2_null_tx():
    """A2. getTransaction вернул null"""
    st, s = sol_state()
    CLOCK[0] += 125
    sweep("sigBIG", M["SAA"], "ata_SAA", 12e6, CLOCK[0] - 5)   # сметание 1,2% обращения за 5 с до опроса
    SOL["null_tx"] = {"sigBIG"}                              # узел ещё не отдаёт операцию: {"result": null}
    run(st)
    kept = "ata_SAA" in s.get("cand", {}) and "sigBIG" not in s.get("seen", {})
    SOL["null_tx"] = set()
    CLOCK[0] += 60
    run(st)
    check(kept and "SAA" in s.get("pend", {}) and not s.get("cand"),
          "getTransaction вернул null — подпись не помечена разобранной, на следующем проходе сметание — событие")


def a2_sig_lag():
    """A2. операции ещё нет в выдаче узла"""
    st, s = sol_state()
    CLOCK[0] += 125
    sweep("sigBIG", M["SAA"], "ata_SAA", 12e6, CLOCK[0] - 3)
    SOL["hide_sig"] = {"sigBIG"}                             # остаток уже вырос, а узел с операциями отстаёт
    run(st)
    kept = "ata_SAA" in s.get("cand", {})
    quiet = not any("не объяснён" in x for x in LOG)
    SOL["hide_sig"] = set()
    CLOCK[0] += 60
    run(st)
    check(kept and quiet and "SAA" in s.get("pend", {}) and not s.get("cand"),
          "операции ещё нет в выдаче узла — скачок ждёт объяснения, на следующем проходе сметание — событие")


def a2_clock_skew():
    """A2. часы бота отстают от времени блоков"""
    st, s = sol_state()
    CLOCK[0] += 125
    sweep("sigBIG", M["SAA"], "ata_SAA", 12e6, CLOCK[0] + 40)    # по часам бота сметание «в будущем»: часы отстают на минуту
    for k in range(4):
        run(st)
        CLOCK[0] += 60
    check("SAA" in s.get("pend", {}) and not s.get("cand") and not any("не объяснён" in x for x in ALL[-40:]),
          "время блока сметания чуть позже часов бота — сметание разобрано после следующего опроса остатков, событие есть")


def a2_paging():
    """A2. операций на счёте больше одной страницы"""
    st, s = sol_state()
    s.update(bal_t=CLOCK[0] - 1200, poll_t=CLOCK[0] - 1200)  # остатки не опрашивались 20 мин
    sweep("sigBIG", M["SAA"], "ata_SAA", 12e6, CLOCK[0] - 900)   # сметание 15 мин назад...
    for i in range(130):                                     # ...и после него 130 мелких операций — больше страницы выдачи
        sweep(f"small{i}", M["SAA"], "ata_SAA", 1.0, CLOCK[0] - 840 + i * 6)
    run(st)
    check("SAA" in s.get("pend", {}) and n_calls("getSignaturesForAddress") == 2,
          f"сметание глубже первой страницы операций счёта найдено (страниц запрошено {n_calls('getSignaturesForAddress')})")
    worst = 0
    for k in range(40):                                      # остальные 130 мелких операций — по 6 расшифровок за проход
        CLOCK[0] += 60
        run(st)
        worst = max(worst, len(SOL["calls"]))
        if not s.get("cand"):
            break
    check(not s.get("cand") and 20 <= k < 30 and worst <= 1 + 2 * WDS_TX,
          f"кандидат снят, когда разобраны все операции окна ({k + 1} проходов); запросов к узлам Solana за проход — не больше "
          f"{1 + 2 * WDS_TX} (было до {worst})")


def a2_unexplained():
    """A2. скачок, который операции счёта так и не объяснили"""
    st, s = sol_state()
    CLOCK[0] += 125
    BAL["ata_SAA"] += 5e6                                    # остаток вырос, а операции узлы так и не показали
    said, worst, alive = [], 0, 0
    for k in range(40):
        run(st)
        worst = max(worst, len(SOL["calls"]))
        alive += bool(s.get("cand"))
        said += [x for x in LOG if "не объяснён" in x]
        CLOCK[0] += 60
    check(len(said) == 1 and not s.get("cand") and 33 <= alive <= 36 and worst <= 2,
          f"необъяснённый скачок: смотрим до срока ({alive} мин), потом одна строка в журнал; запросов за проход — до {worst}")
    st, s = sol_state()
    s["cand"] = {"ata_SAA": {"m": M["SAA"], "since": CLOCK[0] - 100}}   # кандидат, записанный прежней версией бота
    CLOCK[0] += 30
    run(st)
    check(not s.get("cand") and not any("не объяснён" in x for x in LOG),
          "кандидат прежней версии (без t и d) снимается после первого полного просмотра, как раньше")


def a3_gap():
    """A3. перерыв в опросе остатков дольше 34 мин"""
    st, s = sol_state()
    SOL["down"] = True
    t_start, n_fail = CLOCK[0], 0
    for _ in range(200):                                     # пять сбоев подряд: паузы 2, 4, 8, 16, 30 мин
        CLOCK[0] += 60
        was = s.get("rpc_wait")
        run(st)
        n_fail += s.get("rpc_wait") != was
        if n_fail >= 5:
            break
    SOL["down"] = False
    CLOCK[0] = s["rpc_next"] - 60
    sweep("sigBIG", M["SAA"], "ata_SAA", 12e6, CLOCK[0])     # сметание за минуту до конца паузы
    CLOCK[0] = s["rpc_next"] + 1
    gap = (CLOCK[0] - t_start) / 60
    run(st)
    check(gap > 60 and "SAA" in s.get("pend", {}) and s["pend"]["SAA"]["te"] > CLOCK[0],
          f"остатки не опрашивались {gap:.0f} мин — скачок после перерыва разобран, сметание минутной давности — событие "
          "(вход ещё впереди)")


def a3_tx_429():
    """A3. узлы не отдают расшифровку операций (429 на getTransaction)"""
    st, s = sol_state()
    CLOCK[0] += 125
    sweep("sigBIG", M["SAA"], "ata_SAA", 12e6, CLOCK[0] - 5)
    SOL["tx429"] = True                                      # узлы режут getTransaction (429), остальное отдают
    polls = 0
    for k in range(10):
        run(st)
        polls += n_calls("getMultipleAccounts")
        CLOCK[0] += 60
    paused = "rpc_next" not in s and s.get("cand_next", 0) > 0 and "ata_SAA" in s.get("cand", {})
    SOL["tx429"] = False
    CLOCK[0] = max(CLOCK[0], s.get("cand_next", 0)) + 1
    run(st)
    check(paused and polls == 5 and "SAA" in s.get("pend", {}),
          f"узлы не отдают расшифровку (429) — пауза только у расшифровки, остатки опрашиваются ({polls} опросов за 10 мин); "
          "после паузы сметание — событие")


def a4_hot():
    """A4. адрес горячего кошелька — не по одному голосу"""
    st, s = sol_state()
    for i in range(3):
        TX[f"p{i}"] = mk_tx(PAYER, M["SAA"], {DEP: (5.0, 0.0), (OTHER if i == 2 else HOT): (0.0, 5.0)}, CLOCK[0] - 10 - i)
        PAYER_SIGS.append((f"p{i}", CLOCK[0] - 10 - i))
    SOL["null_tx"] = {"p0", "p1"}                            # две операции из трёх узел не отдал, третья — на другой кошелёк
    s["hot_t"] = CLOCK[0] - D - 1
    run(st)
    check(s["hot"] == HOT and s["acc"] == {M["SAA"]: "ata_SAA"} and abs(s["hot_t"] - (CLOCK[0] - D + H)) < 1
          and any("одного голоса мало" in x for x in LOG),
          "один голос за другой кошелёк — адрес и счета прежние, строка в журнал, новая сверка через час")
    SOL["null_tx"] = set()
    for i in range(3):
        TX[f"p{i}"] = mk_tx(PAYER, M["SAA"], {DEP: (5.0, 0.0), OTHER: (0.0, 5.0)}, CLOCK[0] - 10 - i)
    OWN[(OTHER, M["SAA"])] = [("ata_other", 7.0)]; BAL["ata_other"] = 7.0
    CLOCK[0] += H + 1
    run(st)
    check(s["hot"] == OTHER and s["acc"] == {M["SAA"]: "ata_other"} and abs(s["hot_t"] - (CLOCK[0] - D + H)) < 1
          and any("сменился" in x for x in LOG), "три голоса — кошелёк сменён, счета собраны заново, новая сверка через час")
    CLOCK[0] += H + 1
    run(st)
    check(s["hot"] == OTHER and s["hot_t"] == CLOCK[0], "через час адрес подтверждён — следующая сверка через сутки")
    PAYER_SIGS[:] = [(sg, CLOCK[0] - 8 * H) for sg, _ in PAYER_SIGS]
    CLOCK[0] += D + 1
    run(st)
    check(any("плательщик" in x and "нет операций" in x for x in LOG), "плательщик сметаний молчит больше 6 ч — строка в журнал")


def a5_decimals():
    """A5. decimals(): −1 только при откате или пустом ответе"""
    TRL, REV, EMP, WRD, OLD = ("0x" + h * 20 for h in ("a1", "a2", "a3", "a4", "a5"))
    for sym in ("TRL", "REV", "EMP", "WRD", "OLD"):
        perp(sym)
    sol_reset()
    st = eth_state(tok={TRL: ["TRL", "TRL", 1e9, 1], REV: ["REV", "REV", 1e9, 2], EMP: ["EMP", "EMP", 1e9, 3],
                        WRD: ["WRD", "WRD", 1e9, 4], OLD: ["OLD", "OLD", 1e9, 5], AAA: ["AAA", "AAA", 1e9, 6]},
                   dec={OLD: -1, AAA: 18})                   # OLD получил −1 от прежней версии; контракт отвечает 18
    st["wd"].pop("dec_t")                                    # как сразу после выкладки
    w = st["wd"]
    ETH["dec"] = {TRL: "ratelimit", REV: "revert", EMP: "empty", WRD: "weird", OLD: 18, AAA: 18}
    ALL.clear()
    run(st)
    check(TRL not in w["dec"] and w.get("dec_next", 0) > CLOCK[0] and "rpc_next" not in w
          and any("TRL" in x and "decimals()" in x and "повтор" in x for x in LOG),
          "узел ответил на decimals() лимитом запросов, остальные молчат — не −1: повтор после паузы, строка в журнал")
    ETH["head"] += 10
    eth_log(ETH["head"] - scanner.WD_CONF, AAA, 2e7, CLOCK[0] + 30)
    CLOCK[0] += 120
    run(st)                                                  # decimals() снова не отвечает (пауза 4 мин), блоки опрошены
    check("AAA" in w.get("pend", {}) and w["block"] == ETH["head"] - scanner.WD_CONF and w.get("dec_wait") == 240,
          "сбой decimals() не ставит на паузу опрос блоков: завод AAA — событие")
    ETH["head"] += 10
    CLOCK[0] += 120
    run(st)
    check(e_calls("eth_call") == 0 and e_calls("eth_getLogs") == 1 and w["block"] == ETH["head"] - scanner.WD_CONF
          and w.get("dec_next", 0) > CLOCK[0],
          "удачный опрос блоков паузу decimals() не отменяет: до её конца decimals() не запрашивается")
    ETH["dec"][TRL] = 18                                     # узлы снова отвечают
    for k in range(130):                                     # паузы растут до 30 мин: пять «непонятных» ответов по WRD — ~1,5 ч
        CLOCK[0] += 60
        run(st)
    neg, back = [x for x in ALL if "без знаков после запятой" in x], [x for x in ALL if "снова в наблюдении" in x]
    d = w["dec"]
    check(d.get(TRL) == 18 and d.get(REV) == -1 and d.get(EMP) == -1,
          f"после паузы: TRL — 18 знаков; откат (REV) и пустой ответ (EMP) — −1 ({[d.get(a) for a in (TRL, REV, EMP)]})")
    check(d.get(OLD) == 18 and len(back) == 1 and "OLD" in back[0],
          "токен с −1 от прежней версии перепроверен: контракт отвечает — снова в наблюдении, строка в журнал")
    check(d.get(WRD) == -1 and sum("WRD" in x for x in neg) == 1 and sum("REV" in x for x in neg) == 1
          and sum("EMP" in x for x in neg) == 1 and len(neg) == 3,
          f"о каждом −1 — одна строка; токен с непонятной ошибкой узлов получает −1 после {DEC_TRIES} попыток и очередь "
          "не держит")
    ETH["head"] += 10
    eth_log(ETH["head"] - scanner.WD_CONF, TRL, 2e7, CLOCK[0] + 30)
    CLOCK[0] += 120
    run(st)
    check("TRL" in w.get("pend", {}), "завод токена, пережившего сбой decimals(), — событие")
    calls, said = [0, 0], []
    for k in range(3):                                       # следующая перепроверка токенов с −1 — через сутки
        CLOCK[0] += 8 * H + 60
        run(st)
        calls = [calls[0] + e_calls("eth_call", REV), calls[1] + e_calls("eth_call", EMP)]
        said += [x for x in LOG if "без знаков" in x]
    check(calls == [1, 1] and not said and d.get(REV) == -1, "токены с −1 перепроверяются раз в сутки (за сутки по одному "
          f"запросу на REV и EMP: {calls}), без повторных строк")


ETHX, MINTX, MINTY = "0x" + "ab" * 20, "MintX" + "x" * 39, "MintY" + "y" * 39


def feed(n_eth=0):
    """Ответы CoinMarketCap, CoinGecko и Binance: XXX — токен Ethereum, который Binance принимает и в сети Solana (адреса
    в Solana у CoinGecko нет); YYY — родной токен Solana; ещё n_eth токенов Ethereum E0…"""
    perp("XXX"); perp("YYY")
    q = [{"name": "USD", "price": 1.0, "marketCap": 1e9}]
    CMC[:] = [{"id": 1, "symbol": "XXX", "name": "Xxx", "slug": "xxx", "circulatingSupply": 1e9, "quotes": q,
               "platform": {"slug": "ethereum", "token_address": ETHX}},
              {"id": 2, "symbol": "YYY", "name": "Yyy", "slug": "yyy", "circulatingSupply": 1e9, "quotes": q,
               "platform": {"slug": "solana", "token_address": MINTY}}]
    CG[:] = [{"id": "xxx", "name": "Xxx", "platforms": {"ethereum": ETHX}},
             {"id": "yyy", "name": "Yyy", "platforms": {"solana": MINTY}}]
    BNET.clear(); BNET.update(XXX=MINTX, YYY=MINTY)
    for i in range(n_eth):
        perp(f"E{i}")
        CMC.append({"id": 100 + i, "symbol": f"E{i}", "name": f"E{i}", "slug": f"e{i}", "circulatingSupply": 1e9, "quotes": q,
                    "platform": {"slug": "ethereum", "token_address": "0x" + format(i + 1, "040x")}})


def refresh(st, passes=6):
    """Обновление списка токенов: по одному запросу за проход; строки журнала за эти проходы."""
    said = []
    for _ in range(passes):
        CLOCK[0] += 60
        run(st)
        said += LOG
    return said


def a6_maps():
    """A6. один фьючерс — в одном списке токенов"""
    sol_reset(); scanner._wd_tmp.clear()
    feed()
    ETH["dec"] = {}
    st = {"wd": {}}
    refresh(st)
    w = st["wd"]
    eth, sol = ({v[0] for v in x.values()} for x in (w.get("tok", {}), (w.get("sol") or {}).get("tok", {})))
    check(eth == {"XXX"} and sol == {"YYY"}, f"список токенов: XXX — только в Ethereum, YYY — только в Solana (в обоих: "
          f"{sorted(eth & sol)})")
    st, s = sol_state(("SAA", "SBB"))
    st["wd"]["tok"][ETHX] = ["SBB", "SBB", 1e9, 9]           # список, собранный до правки: SBB — в обоих
    run(st)
    check(set(s["tok"]) == {M["SAA"]} and any("убраны" in x and "SBB" in x for x in LOG),
          "прежний список Solana с монетой из списка Ethereum очищается на первом же проходе (строка в журнал)")


def a8_shrink():
    """A8. короткий новый список не заменяет прежний"""
    sol_reset(); scanner._wd_tmp.clear()
    feed(n_eth=9)
    st = {"wd": {}}
    refresh(st)
    w = st["wd"]
    n_full = len(w.get("tok", {}))
    feed(n_eth=1)                                            # CoinMarketCap отдал неполный список
    CLOCK[0] += D
    said = refresh(st)
    check(n_full == 10 and len(w["tok"]) == 10 and any("оставлен прежний" in x for x in said)
          and 2 * H < w.get("tok_next", 0) - CLOCK[0] <= 3 * H,
          f"в новом списке 2 токена вместо 10 — оставлен прежний список ({len(w['tok'])} токенов), строка в журнал, повтор "
          "через 3 ч")
    old_said = []
    for k in range(3):                                       # CoinMarketCap не отвечает трое суток
        CMC[:] = []
        CLOCK[0] += D
        old_said += [x for x in refresh(st, 2) if "не обновлялся" in x]
    check(len(w["tok"]) == 10 and len(old_said) == 3, f"список не обновлялся больше двух суток — строка раз в сутки "
          f"({len(old_said)} за трое суток, по два прохода в каждые)")
    feed(n_eth=8)                                            # список снова полный (9 токенов из прежних 10 — не «заметно короче»)
    CLOCK[0] += D
    said = refresh(st, 8)
    check(len(w["tok"]) == 9 and any("обновлён: 9" in x for x in said), "нормальный список (9 вместо 10) принят")


def a7_block_time():
    """A7. время блока завода; отставание от последнего блока"""
    sol_reset()
    st = eth_state()
    w = st["wd"]
    blk0 = w["block"]
    ETH["head"] += 20
    eth_log(ETH["head"] - scanner.WD_CONF - 5, AAA, 2e7, CLOCK[0] + 30)
    ETH.update(no_ts=True, block_fail=True)                  # в логе нет времени блока, и узлы его не отдают
    CLOCK[0] += 120
    try:
        run(st)
        check(w["block"] == blk0 and "AAA" not in w.get("pend", {}) and w.get("rpc_next", 0) > CLOCK[0]
              and any("время блока" in x for x in LOG),
              "узлы не отдали время блока с заводом — блоки не отмечены просмотренными, повтор после паузы")
        ETH["block_fail"] = False
        CLOCK[0] = w.get("rpc_next", CLOCK[0]) + 121
        run(st)
        check("AAA" in w.get("pend", {}) and w["block"] == ETH["head"] - scanner.WD_CONF
              and w.get("pend", {}).get("AAA", {}).get("t") == ETH["logs"][-1]["ts"],
              "на повторе время блока получено (eth_getBlockByNumber) — завод не потерян")
    finally:
        ETH.update(no_ts=False, block_fail=False)
    check(scanner.WD_CONF == 8 and w["block"] == ETH["head"] - 8, "опрос блоков отстаёт от последнего блока на 8 (было 3)")


def a10_minor():
    """A10. мелочи"""
    ETH["slow"] = {"gateway.tenderly.co", "rpc.mevblocker.io"}   # два первых узла молчат до конца отведённого времени
    t = CLOCK[0]
    try:
        r, err = scanner._wd_rpc("eth_getLogs", [{"fromBlock": "0x1", "toBlock": "0x1", "address": [AAA], "topics": []}], 20)
    finally:
        ETH["slow"] = set()
    check(r == [] and err is None and CLOCK[0] - t <= scanner.WD_RPC_S + 5,
          f"два узла промолчали — третий опрошен и ответил (на вызов ушло {CLOCK[0] - t:.0f} с)")

    perp("YNG")
    st = eth_state()
    te = int(CLOCK[0] // 900 * 900)
    ONBOARD["YNG"] = te - 12 * H; trader._contracts.clear(); trader.contract("BTC")
    KL["none"] = {"YNG"}                                     # свечей за сутки у молодого фьючерса нет
    st["wd"]["pend"] = {"YNG": {"t": te - 1000, "te": te, "share": 1.0, "n": 1e7, "what": "YNG: тестовый завод"}}
    try:
        run(st)
    finally:
        KL["none"] = set()
    check("YNG" not in st["wd"]["pend"] and any("YNG" in x and "моложе суток" in x for x in LOG)
          and not any("опоздал" in x for x in LOG),
          "фьючерс моложе суток — событие снято сразу своей строкой, а не через 30 мин как «вход опоздал»")

    msg = scanner._wd_watch({"cnt_prev": {"d": "2026-11-30", "n": 12, "blk": 7000}}, CLOCK[0])
    check(len(msg) == 1 and all(x in msg[0] for x in ("🐋ᵛ", "🐋⁸", "🐋⁺")),
          "сторож меток называет все журналы семьи: 🐋, 🐋ᵛ, 🐋⁸, 🐋⁺")

    st = eth_state()
    te = int(CLOCK[0] // 900 * 900)
    st["wd"]["pend"] = {"AAA": {"t": te - 1000, "te": te, "share": 1.0, "n": 1e7, "what": "AAA: тестовый завод"}}
    real_watch = scanner._wd_watch

    def boom(w, now):
        raise RuntimeError("сбой после входа")

    scanner._wd_watch = boom
    try:
        m = run(st)
    except RuntimeError:
        m = None
    finally:
        scanner._wd_watch = real_watch
    check(bool(m) and any("AAA" in x for x in m) and any(t["sym"] == "AAA" for t in st.get("virtual_WD", {}).get("trades", [])),
          "сбой шага после входа не теряет сообщение о входе 🐋")


for fn in (a1_bad_mint, a1_one_mint_429, a2_null_tx, a2_sig_lag, a2_clock_skew, a2_paging, a2_unexplained, a3_gap, a3_tx_429,
           a4_hot, a5_decimals, a6_maps, a8_shrink, a7_block_time, a10_minor):
    scenario(fn)

print("\nВсе проверки пройдены" if not fails else f"\nНЕ ПРОЙДЕНО: {len(fails)}")
sys.exit(1 if fails else 0)
