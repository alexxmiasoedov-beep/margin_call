from harness import *
calls = []
scanner._ann_get = lambda url: calls.append(url) or {"body": "{\"node\":\"text\",\"text\":\": USDⓈ-M WUSDT Perpetual Contract\"}"}
for t in ("Binance Futures Will Delist USDⓈ-M WUSDT Perpetual Contract (2027-01-10)",
          "Binance Futures Will Delist USDⓈ-M SUSDT and AIAUSDT Perpetual Contracts (2027-01-10)",
          "Binance Announced the First Batch of Vote to Delist Results and Will Delist BADGER, BAL, BETA on 2025-04-16",
          "Binance Will Delist UTK and Support Rebranding and Airdrop Plan on Binance Alpha"):
    calls.clear()
    k = scanner._ann_kind(t)
    print(k, "|", t, "→", scanner._delist_coins({"title": t, "code": "x"}) if k else None, "| detail requests:", len(calls))
print()
for t in ("Binance Will List Alpha Quark (AQT) with Seed Tag Applied", "Binance Will List Tether Gold (XAUt) with Seed Tag Applied",
          "Binance Will List 币安人生 (币安人生) and zkPass (ZKP) with Seed Tag Applied",
          "Binance Will Add Sky (SKY) on Earn, Buy Crypto, Convert & Margin"):
    print(scanner._bl_family(t), "| _listing_coins:", scanner._listing_coins(t), "|", t)
