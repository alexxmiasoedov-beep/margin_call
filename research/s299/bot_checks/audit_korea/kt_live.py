"""Аудит: _kr_list + _kt_fetch бота на живых Upbit и Bithumb (11 лёгких запросов) — принимают ли биржи запросы тикеров
в том виде, как их строит бот (по 100 рынков), и сходятся ли поля."""
import os, sys, tempfile, time
os.environ["STATE_FILE"] = os.path.join(tempfile.mkdtemp(), "state.json")
sys.path.insert(0, "/home/user/margin_call/bot")
import scanner, trader  # noqa: E402
scanner.UA = "research-script/1.0"
n = [0]
_http = scanner.http
def http(url, data=None, timeout=30, ctype=None):
    n[0] += 1; time.sleep(0.3)
    assert "binance" not in url
    return _http(url, data, timeout, ctype)
scanner.http = http
kr = scanner._kr_list()
print("рынков к воне: Upbit", len(kr["upbit"]), "Bithumb", len(kr["bithumb"]))
per, why = scanner._kt_fetch()
print("запросов:", n[0], "| причина сбоя:", repr(why))
if per:
    for ex in ("upbit", "bithumb"):
        v = per[ex]; top = sorted(v.items(), key=lambda kv: -kv[1])[:8]
        print(ex, "монет с оборотом:", len(v), "из", len(kr[ex]), "| топ:", ", ".join(f"{c} {x / 1e6:.0f}" for c, x in top))
        print("   нет оборота у:", sorted(set(kr[ex]) - set(v))[:15])
    vol, _ = scanner._kt_volumes()
    rows = sorted(((v, c) for c, v in vol.items() if c not in scanner.KT_MAJORS and c not in scanner.KL_STABLE), reverse=True)[:8]
    print("сумма бирж без лидеров и стейблкоинов (до фильтра «есть фьючерс»):", ", ".join(f"{c} {v / 1e6:.0f}" for v, c in rows))
