from harness import *
page = open("../chan_page.html", encoding="utf-8").read()
calls = []
def fake_http(url, data=None, timeout=30, ctype=None):
    calls.append(url)
    return page if len(calls) == 1 else "<html></html>"
scanner.http = fake_http
import datetime
CLOCK[0] = datetime.datetime(2026, 12, 1, 6, 33, tzinfo=datetime.timezone.utc).timestamp()
posts = scanner.fetch_posts(5.5)
print("posts:", len(posts), "calls:", calls)
p = posts[0]
print(p["id"], datetime.datetime.utcfromtimestamp(p["ts"]), "rows:", p["rows"], "\nrows_all:", p["rows_all"])
runs = scanner.channel_runs(posts)
print({s: (round(r["run_h"], 2), r["capped"]) for s, r in runs.items()})
print("in rows_all but not rows (latest post):", sorted(set(p["rows_all"]) - set(p["rows"])))
print("chng_recent FOGO:", scanner.chng_recent("FOGO", posts, CLOCK[0]))
