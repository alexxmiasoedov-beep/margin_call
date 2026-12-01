"""Проверка 7: догрузка истории панели 🗳 через длинную серию постов без таблицы займов (канал уже слал посты с одной-двумя
строками и молчал сутками 30.10–02.11.2026; здесь — модель «постов без строк больше, чем страниц за проход»)."""
import os, sys, tempfile
os.environ["PYTHONDONTWRITEBYTECODE"] = "1"; sys.dont_write_bytecode = True
TMP = tempfile.mkdtemp(prefix="audit_bs_")
os.environ["STATE_FILE"] = os.path.join(TMP, "state.json"); os.environ.pop("TG_BOT_TOKEN", None)
sys.path.insert(0, "/home/user/margin_call/bot")
import scanner
NOW = [1795132800.0 + 4 * 3600 + 120]
scanner.time.time = lambda: NOW[0]; scanner.time.sleep = lambda s: None
LOG = []; scanner.log = lambda *a: LOG.append(" ".join(map(str, a)))
scanner.C4_FILE = os.path.join(TMP, "c4_panel.json")
HI = 100000
def text(pid):
    table = "SYM BOR REP B/R CHNG\n------\nAAA 1M 100K 10 0"
    empty = "Канал на обслуживании"                      # пост без таблицы займов
    return empty if HI - 1900 <= pid < HI - 1000 else table      # 900 постов подряд без таблицы = 45 страниц
REQ = [0]
def fake_http(url, data=None, timeout=30, ctype=None):
    REQ[0] += 1
    before = int(url.rsplit("=", 1)[1])
    out = []
    for pid in range(max(1, before - 20), before):
        ts = NOW[0] - (HI - pid) * 300
        iso = scanner.datetime.fromtimestamp(ts, scanner.timezone.utc).isoformat()
        out.append(f'<div class="tgme_widget_message_wrap"><div data-post="{scanner.CHANNEL}/{pid}"><time datetime="{iso}"></time>'
                   f'<div class="tgme_widget_message_text js-message_text">{text(pid).replace(chr(10), "<br/>")}</div></div></div>')
    return "".join(out)
scanner.http = fake_http
fresh = [{"id": HI - k, "ts": NOW[0] - k * 300, "ranked": scanner._c4_ranked(text(HI - k))} for k in range(60)]
for n in range(8):
    scanner.c4_record(fresh if n == 0 else [])
    st = scanner._c4
    print(f"проход {n + 1}: lo {st['lo']} (до начала серии без таблицы — №{HI - 1000}), back {st['back']}, запросов всего {REQ[0]}")
    NOW[0] += 60
print("за проход — до", scanner.C4_BACK_PAGES, "страниц (800 постов) и", scanner.C4_PAGE_S, "с; серия без таблицы здесь — 900 постов")
