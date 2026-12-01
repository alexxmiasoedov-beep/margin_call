"""Настоящие margin_rates_watch, usdt_premium_watch, upbit_flags_watch на живых источниках (по одному проходу, файлы — во
временной папке)."""
import gzip, os, sys, tempfile, time, json
os.environ["PYTHONDONTWRITEBYTECODE"] = "1"; sys.dont_write_bytecode = True
TMP = tempfile.mkdtemp(prefix="audit_rec_")
os.environ["STATE_FILE"] = os.path.join(TMP, "state.json"); os.environ.pop("TG_BOT_TOKEN", None); os.environ.pop("BINANCE_API_KEY", None)
sys.path.insert(0, "/home/user/margin_call/bot")
import scanner, trader
scanner.UA = "research-script/1.0"; trader.BASE = "https://www.binance.com"
LOG = []; scanner.log = lambda *a: LOG.append(" ".join(map(str, a))); trader.log = scanner.log
_http = scanner.http
scanner.http = lambda url, data=None, timeout=30, ctype=None: _http(url.replace("https://fapi.binance.com", "https://www.binance.com"), data=data, timeout=timeout, ctype=ctype)
state = {}
t0 = time.time(); scanner.margin_rates_watch(state)
if time.time() % 3600 < 120:
    print("ставки: первые 2 мин часа — сборщик ждёт")
for dp, _, fs in os.walk(TMP):
    for f in fs:
        p = os.path.join(dp, f)
        if "margin_rates" in p:
            rows = gzip.open(p, "rt", encoding="utf-8").read().splitlines()
            print(f"ставки: {os.path.relpath(p, TMP)}: строк {len(rows)}; пример {rows[0]} | час строки = начало текущего часа: {int(rows[0].split(',')[0]) == int(t0 // 3600 * 3600)}; полей {set(len(r.split(',')) for r in rows)}")
t0 = time.time(); scanner.usdt_premium_watch(state); dt = time.time() - t0
for dp, _, fs in os.walk(TMP):
    for f in fs:
        p = os.path.join(dp, f)
        if "usdt_premium" in p:
            rows = open(p).read().splitlines()
            print(f"премии ({dt:.1f} с): {os.path.relpath(p, TMP)}:\n   {rows[0]}\n   {rows[1]}\n   полей в заголовке {len(rows[0].split(','))}, в строке {len(rows[1].split(','))}")
t0 = time.time(); scanner.upbit_flags_watch(state); dt = time.time() - t0
p = scanner.UPF_FILE
if os.path.exists(p):
    rows = open(p).read().splitlines()
    print(f"флаги Upbit ({dt:.1f} с): строк {len(rows) - 1}; заголовок {rows[0]}; примеры {rows[1:3]}; полей {set(len(r.split(',')) for r in rows)}")
print("state:", {k: (v if not isinstance(v, dict) else f"dict({len(v)})") for k, v in state.items()})
json.dumps(state)
print("журнал:", [l[:120] for l in LOG if "UPBIT" not in l][:5])
