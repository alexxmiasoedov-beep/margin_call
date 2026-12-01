"""Проверка 8: изоляция сбоев в проходе. (а) исключение в правиле 🗳 — остальные части прохода идут; (б) исключение в
верхней части scan (здесь — в price_and_change одной монеты) — проход обрывается до virt_manage и записей данных."""
import os, sys, tempfile
os.environ["PYTHONDONTWRITEBYTECODE"] = "1"; sys.dont_write_bytecode = True
TMP = tempfile.mkdtemp(prefix="audit_iso_")
os.environ["STATE_FILE"] = os.path.join(TMP, "state.json"); os.environ.pop("TG_BOT_TOKEN", None)
sys.path.insert(0, "/home/user/margin_call/bot")
import scanner, trader
LOG = []; scanner.log = lambda *a: LOG.append(" ".join(map(str, a))); trader.log = scanner.log
scanner.time.sleep = lambda s: None
NOW = scanner.time.time()
post = {"id": 1, "ts": NOW - 60, "rows": {"AAA": ("1M", "100K", "10")}, "rows_all": {}, "ranked": []}
old = {"id": 0, "ts": NOW - 5 * 3600, "rows": {"AAA": ("1M", "100K", "10")}, "rows_all": {}, "ranked": []}
scanner.GAP_MIN = 600                               # серия AAA ≥ 4 ч по двум постам
scanner.fetch_posts = lambda *a, **k: [post, old]
scanner.http_json = lambda url, timeout=30: None
scanner.http = lambda *a, **k: (_ for _ in ()).throw(OSError("нет сети в тесте"))
trader._request = lambda *a, **k: {"code": -1, "msg": "нет сети в тесте"}
RULES = [n for n in dir(scanner) if n.endswith("_rule") or n in ("new_rules", "ann_poll")]
called = []
for n in RULES:
    setattr(scanner, n, (lambda nm: (lambda *a, **k: called.append(nm) or []))(n))
for n in ("funding_switch_watch", "upbit_flags_watch", "margin_rates_watch", "margin_pool_watch", "usdt_premium_watch", "kr_ticks_watch", "followups", "bf_record", "c4_record"):
    setattr(scanner, n, (lambda nm: (lambda *a, **k: called.append(nm) or []))(n))
trader.manage = lambda s: called.append("trader.manage") or []
trader.virt_manage = lambda s: called.append("trader.virt_manage") or []
scanner.funding = lambda sym: None
state = {"subscribers": [], "alerts": [], "update_offset": 0}

print("(а) исключение внутри c4_rule:")
scanner.price_and_change = lambda sym: None
scanner.c4_rule = lambda s: (_ for _ in ()).throw(RuntimeError("сбой 🗳"))
called.clear(); scanner.cycle(True, state)
print("   проход завершён; virt_manage вызван:", "trader.virt_manage" in called, "| записи данных вызваны:", "kr_ticks_watch" in called, "| журнал:", [l for l in LOG if "🗳" in l][-1:])

print("(б) исключение в price_and_change одной монеты (верх scan, без try):")
scanner.c4_rule = lambda s: called.append("c4_rule") or []
scanner.price_and_change = lambda sym: (_ for _ in ()).throw(ZeroDivisionError("странная свеча"))
called.clear()
try:
    scanner.cycle(True, state)
    print("   проход завершён")
except Exception as e:
    print("   cycle бросил", repr(e), "→ run_loop запишет «ошибка цикла»; вызвано до обрыва:", called, "| virt_manage вызван:", "trader.virt_manage" in called)
