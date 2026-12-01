import sys
sys.path.insert(0, "/home/user/mc_audit/r_unlock")
import cmc_fetch as c
T = c.tokens()
for n, (cid, sym, fut) in enumerate(T):
    c.hist(cid)
    if n % 25 == 0:
        print("история", n, sym, flush=True)
print("готово", flush=True)
