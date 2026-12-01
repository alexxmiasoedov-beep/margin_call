"""Несовпадение бэктеста 🐋⁸ (s284 берёт события s202.events, вид «single») и бота (_wd_event): правило «первый за 48 ч»."""
import os, sys, tempfile, importlib.util
sys.dont_write_bytecode = True
import numpy as np, pandas as pd
spec = importlib.util.spec_from_file_location("s202run", "/home/user/mc_research/research/s202/run.py")
S = importlib.util.module_from_spec(spec); spec.loader.exec_module(S)
H = 3600
T0 = 1795000000
times = [0, 40 * H, 50 * H]                       # три завода по 1% обращения: в 0 ч, 40 ч и 50 ч
X = pd.DataFrame({"perp": "AAA", "t": [T0 + t for t in times], "frm": ["a", "b", "c"], "frac": 0.01, "block": [1, 2, 3], "li": 0})
E = S.events(X)
print("s202.events (бэктест s284, 🐋⁸):", [(int((r.tb - T0) / H), r.kind) for r in E.itertuples()])
# s213.events (бэктест 🐋ᵛ) — «с последнего события ≥ 48 ч»
last, keep = -10 ** 12, []
for t in X.t:
    if t - last >= 48 * H: keep.append(int((t - T0) / H)); last = t
print("s213.events / live_variant (бэктест 🐋ᵛ и «бот» в s167):", keep)
os.environ["STATE_FILE"] = os.path.join(tempfile.mkdtemp(), "state.json")
sys.path.insert(0, "/home/user/margin_call/bot")
import scanner
scanner.log = lambda *a: None
AAA, B1 = "0x" + "aa" * 20, "0x" + "b1" * 20
lab = {"cex": {B1: ("Binance", "Binance 14")}, "bin": [B1]}
tok, dec, w, ev = {AAA: ["AAA", "AAA", 1e9, 1]}, {AAA: 18}, {}, []
for i, t in enumerate(times):
    x = {"address": AAA, "topics": [scanner.WD_TRANSFER, "0x" + "0" * 24 + format(i + 1, "040x"), "0x" + "0" * 24 + B1[2:]],
         "data": hex(int(1e7 * 10 ** 18)), "blockNumber": hex(100 + i), "logIndex": "0x0", "blockTimestamp": hex(T0 + t), "transactionHash": "0x0"}
    w["pend"] = {}
    scanner._wd_event(w, lab, tok, dec, x, {})
    if w["pend"]: ev.append(int(t / H))
print("бот scanner._wd_event (общий вход 🐋, 🐋ᵛ, 🐋⁺, 🐋⁸):", ev)
