"""Общая обвязка проверок аудита: модули бота из копии репозитория в scratch, сеть подменяется."""
import os, sys, tempfile
os.environ["STATE_FILE"] = os.path.join(tempfile.mkdtemp(), "state.json")
os.environ["POSITION_USDT"] = "1"
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "repo", "bot"))
import scanner, trader  # noqa: E402

CLOCK = [1795000000.0]
scanner.time.time = lambda: CLOCK[0]
trader.time.time = lambda: CLOCK[0]
scanner.time.sleep = lambda s: None
LOG = []
scanner.log = lambda *a: LOG.append(" ".join(str(x) for x in a))
trader.log = lambda *a: LOG.append(" ".join(str(x) for x in a))


def no_net(*a, **k):
    raise AssertionError(f"unexpected network call {a} {k}")


scanner.http = no_net
scanner.http_json = no_net
trader._request = no_net


def exchange_info(syms, onboard):
    return {"symbols": [{"symbol": f"{s}USDT", "contractType": "PERPETUAL", "status": "TRADING", "quoteAsset": "USDT",
                         "onboardDate": int(onboard * 1000), "filters": []} for s in syms]}
