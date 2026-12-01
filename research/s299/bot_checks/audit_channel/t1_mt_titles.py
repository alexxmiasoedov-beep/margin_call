"""T1: 📢 _delist_coins on real Monitoring Tag titles (from s10/ann.pkl) — coins after «Remove …» are returned as MT coins."""
import os, sys, tempfile
os.environ["STATE_FILE"] = os.path.join(tempfile.mkdtemp(), "state.json")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "repo", "bot"))
import scanner, trader
scanner.log = lambda *a: None; trader.log = lambda *a: None
TITLES = [
 "Binance Will Extend the Monitoring Tag to Include WAN, Remove the Monitoring Tag for GPS & MBL, and Remove the Seed Tag for BERA, BIO, ZK & ZRO on 2025-10-09",
 "Binance Will Extend the Monitoring Tag to Include COS, DEGO, FORTH, FUN, HOOK, LRC, MBOX, OXT & WIF, Remove the Monitoring Tag for FLOW, and Remove the Seed Tag for ONDO & VIRTUAL on 2026-03-06",
 "Binance Will Extend the Monitoring Tag to Include FARM, HIGH, MLN, RESOLV, SYS, TRU & VELODROME, Remove the Seed Tag for XAUT on 2026-04-14",
 "Binance Will Extend the Monitoring Tag to Include ARDR, BSW, FLM, LTO, NKN, PDA, PERP, VIB, VOXEL & WING, and Remove the Seed Tag for JUP, STRK & TON on 2025-04-03",
 "Binance Will Extend the Monitoring Tag to Include STMX & TROY, Remove the Monitoring Tag for CVX & SUN, and Remove the Seed Tag for ARKM, BLUR, JTO & TIA on 2025-01-02",
 "Binance Will Extend the Monitoring Tag to Include BICO & CVC on 2026-10-09",
 "Binance Will Remove the Monitoring Tag for ZEC and the Seed Tag for ENA, PYTH, TAO & W on 2025-07-09",
 "Binance Will Extend the Monitoring Tag to GPS on 2025-03-07",
]
for t in TITLES:
    kind = scanner._ann_kind(t)
    coins = scanner._delist_coins({"title": t, "code": "x"}) if kind else []
    print(kind, "|", t[:95], "...\n    coins:", coins)
