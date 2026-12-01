"""Проверка 9: margin_pool_watch и margin_rates_watch с подменой ответов (полный снимок, только изменения, пропавший актив,
смена суток, сбой)."""
import gzip, os, sys, tempfile
os.environ["PYTHONDONTWRITEBYTECODE"] = "1"; sys.dont_write_bytecode = True
TMP = tempfile.mkdtemp(prefix="audit_pool_")
os.environ["STATE_FILE"] = os.path.join(TMP, "state.json"); os.environ.pop("TG_BOT_TOKEN", None)
os.environ["BINANCE_API_KEY"] = "k"; os.environ["BINANCE_API_SECRET"] = "s"
sys.path.insert(0, "/home/user/margin_call/bot")
import scanner, trader
NOW = [1795132800.0 + 23 * 3600 + 3000]          # 23:50 UTC
scanner.time.time = lambda: NOW[0]
LOG = []; scanner.log = lambda *a: LOG.append(" ".join(map(str, a)))
INV = {f"A{i}": 100.0 + i for i in range(30)}
RESP = [None]
trader.sapi_get = lambda path, params=None: RESP[0] if RESP[0] is not None else {"assets": dict(INV), "updateTime": 1795200000000}
state = {}
def rows():
    out = []
    for dp, _, fs in os.walk(scanner.MP_DIR):
        for f in sorted(fs):
            out += [(f, r) for r in gzip.open(os.path.join(dp, f), "rt").read().splitlines()]
    return out
scanner.margin_pool_watch(state); n1 = len(rows())
NOW[0] += 300; scanner.margin_pool_watch(state); n2 = len(rows())                    # раньше 10 мин — ничего
NOW[0] += 300; INV["A3"] = 5.0; del INV["A7"]; scanner.margin_pool_watch(state); r3 = rows()[n2:]
NOW[0] += 600; RESP[0] = {"code": -2015, "msg": "Invalid API-key"}; scanner.margin_pool_watch(state); n4 = len(rows()); RESP[0] = None
NOW[0] += 600; scanner.margin_pool_watch(state); r5 = rows()[n4:]                    # 00:20 следующих суток и месяца? — полный снимок
print("1-й снимок (после запуска): строк", n1, "| через 5 мин:", n2 - n1, "новых | изменения:", [r for _, r in r3])
print("сбой ключа: строк не добавлено:", n4 == n2 + len(r3), "| журнал:", [l for l in LOG if "ПУЛ" in l][-1:])
print("после смены суток: строк", len(r5), "(полный снимок = активов", len(INV), ") | файлы:", sorted({f for f, _ in rows()}))
print("полей в строках:", {len(r.split(",")) for _, r in rows()}, "| пример:", rows()[0][1])
print("state:", {k: v for k, v in state.items()})
