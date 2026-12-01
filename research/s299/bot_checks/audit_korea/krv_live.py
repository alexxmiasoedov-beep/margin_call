import os, sys, tempfile, time, json
os.environ["STATE_FILE"] = os.path.join(tempfile.mkdtemp(), "state.json")
sys.path.insert(0, "/home/user/margin_call/bot")
import scanner  # noqa: E402
scanner.UA = "research-script/1.0"
T = 1796106600                                   # 01.12.2026 06:30 UTC — тот же час, что в ручной пробе curl
for ex, manual in (("upbit", (739937857.76107 + 886050208.19707 + 657662908.10332 + 664550640.77256) / 1341.0),
                   ("bithumb", (407696835.82225 + 310252942.90222 + 273084549.61421 + 409865661.24595) / 1341.0)):
    v = scanner._kr_volume(ex, "BTC", T); time.sleep(0.5)
    print(ex, "бот:", round(v, 2), "| вручную по 4 свечам 05:30–06:30 UTC:", round(manual, 2), "| совпало:", abs(v - manual) < 1)
print("несуществующий рынок:", scanner._kr_volume("upbit", "ZZZZQ", T), scanner._kr_volume("bithumb", "ZZZZQ", T))
