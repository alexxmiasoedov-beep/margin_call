import os, sys, tempfile, time, re, html, math
os.environ["PYTHONDONTWRITEBYTECODE"] = "1"; sys.dont_write_bytecode = True
os.environ["STATE_FILE"] = os.path.join(tempfile.mkdtemp(prefix="audit_live_"), "state.json")
os.environ.pop("TG_BOT_TOKEN", None)
sys.path.insert(0, "/home/user/margin_call/bot")
import scanner
scanner.UA = "research-script/1.0"
got = scanner._c4_page(10**9)            # последняя страница веб-версии канала (до «бесконечного» номера)
if not got:
    print("страница не получена"); raise SystemExit
print("постов на странице:", len(got), "| номера", got[0][0], "…", got[-1][0])
ts = [x[1] for x in got]
print("времена (UTC):", [time.strftime("%H:%M:%S", time.gmtime(t)) for t in ts][-6:], "| сейчас", time.strftime("%H:%M:%S", time.gmtime()))
print("интервалы, с:", [int(b - a) for a, b in zip(ts, ts[1:])][-8:])
ranked = [x for x in got if x[2]]
print("постов займов (ranked):", len(ranked), "из", len(got))
pid, t, rk = ranked[-1]
print("последний пост:", pid, time.strftime("%H:%M:%S", time.gmtime(t)), "| строк", len(rk), "| первые:", rk[:4])
nan = [(pid, r) for pid, _, rk in ranked for r in rk if any(isinstance(v, float) and (v != v or abs(v) == float("inf")) for v in r[1:3])]
print("строк с NaN/inf в займе или отдаче:", len(nan), nan[:3])
coins = sorted({r[0] for _, _, rk in ranked for r in rk})
print("монет на странице:", len(coins), coins[:40])
# сырой текст одного поста — формат
page = scanner.http(f"https://t.me/s/{scanner.CHANNEL}")
b = re.split(r'(?=<div class="tgme_widget_message_wrap)', page)[-1]
body = re.search(r'<div class="tgme_widget_message_text[^"]*"[^>]*>(.*?)</div>', b, re.S)
text = html.unescape(re.sub(r"<[^>]+>", "", re.sub(r"<br\s*/?>", "\n", body.group(1))))
print("--- текст последнего поста:\n" + "\n".join(text.split("\n")[:8]))
