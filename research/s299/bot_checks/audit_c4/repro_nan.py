"""Проверка 3: NaN в займе или отдаче поста (число не разобралось) → признак hold."""
import math
import harness as h
from harness import scanner, T0, H, D
import numpy as np
st = h.ready_panel(("AAA",), T0)
nan = float("nan")
st["rows"][str(T0)]["AAA"] = [T0 - 60, 1e6, nan, 1, 1]          # отдача не разобралась
F = scanner.c4_features(T0, "AAA", "AAA", st, None, None, None, None, None, [], None, None, 0)
print("бот: rep =", F["rep"], "| net7 =", F["net7"], "| hold =", F["hold"])
print("исследование: np.clip(net7 / np.maximum(rep, 1e3), -1000, 1000) =", float(np.clip(np.nan / np.maximum(np.nan, 1e3), -1000, 1000)))
rules = [r for r in scanner.C4_RULES if any(f == "hold" and op == "le" for f, op, _ in r)]
print("правил с условием «hold ≤ порог»:", len(rules), rules)
print("условие hold ≤ 14.23 в боте:", F["hold"] <= 14.229600779, "| в исследовании (NaN):", bool(np.nan <= 14.229600779))
