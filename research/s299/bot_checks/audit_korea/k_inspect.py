import pickle, sys, time, re
import numpy as np
t0 = time.time()
K = pickle.load(open(sys.argv[1], "rb"))
print("loaded", round(time.time() - t0, 1), "s; symbols", len(K))
s0 = "BTC"
a = K[s0]
print(type(a), list(a.keys()) if isinstance(a, dict) else getattr(a, "dtype", None))
for k, v in a.items():
    print(k, v.dtype, v.shape, v[:3], v[-3:])
pre = [s for s in K if re.match(r"^(1000000|100000|10000|1000)", s)]
print("prefixed:", pre)
strip = lambda s: re.sub(r"^(1000000|100000|10000|1000)", "", s)
print("collisions (prefixed and bare both futures):", [(s, strip(s)) for s in pre if strip(s) in K])
print("other digit-leading:", [s for s in K if s[0].isdigit() and s not in pre])
