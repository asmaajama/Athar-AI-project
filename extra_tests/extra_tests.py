import sys, copy
import os; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import config as C, mdp, policies as POL, athar_sim as A
import numpy as np
def red(df):
    m = df.groupby("policy")["unmet_cooling_pct"].mean(); u = df.groupby("policy")["unmet_urban_pct"].mean()
    return m, u
R, P = mdp.build_model()
V, pi, log = mdp.value_iteration(R, P)
V0, pi0, _ = mdp.value_iteration(R, P, gamma=0.0)
base = {"ATHAR VI": POL.table_policy(pi), "Myopic MDP": POL.table_policy(pi0), "Greedy": POL.greedy}
# 1) reserve levels
print("== reserve levels")
for r in [0, 1, 2]:
    pols = dict(base); pols["Fixed-reserve"] = (lambda rr: (lambda s: POL.fixed_reserve(s, rr)))(r)
    df, _, _ = A.benchmark(pols, tag="x", verbose=False)
    m, u = red(df)
    print(f"reserve={r}: FR cool {m['Fixed-reserve']:.2f}% urban {u['Fixed-reserve']:.2f}%  greedy {m['Greedy']:.2f}  VI {m['ATHAR VI']:.2f}  FR red vs greedy {100*(m['Greedy']-m['Fixed-reserve'])/m['Greedy']:.1f}%")
    # weighted shortage 5c+u in m3
    g = df.groupby("policy")[["unmet_cooling_m3","unmet_urban_m3"]].mean()
    w = 5*g.unmet_cooling_m3 + g.unmet_urban_m3
    print("   weighted 5c+u m3:", {k: round(v,1) for k,v in w.items()})
# 2) weights: w_d = 0
print("== w_d = 0")
W = dict(C.REWARD); W["w_d"] = 0.0
R2, P2 = mdp.build_model(W=W); V2, pi2, log2 = mdp.value_iteration(R2, P2)
print("sweeps", log2["sweeps"], "states differing from nominal VI:", int((pi2 != pi).sum()))
pols = dict(base); pols["Fixed-reserve"] = POL.fixed_reserve; pols["ATHAR VI"] = POL.table_policy(pi2)
df, _, _ = A.benchmark(pols, tag="x", verbose=False); m, u = red(df)
print(f"VI(w_d=0) cool {m['ATHAR VI']:.2f} urban {u['ATHAR VI']:.2f} red vs greedy {100*(m['Greedy']-m['ATHAR VI'])/m['Greedy']:.1f}%")
# 2b) weights: w_b = 0 (no reserve bonus); myopic re-solved with the same weights
print("== w_b = 0")
W = dict(C.REWARD); W["w_b"] = 0.0
R3, P3 = mdp.build_model(W=W); V3, pi3, log3 = mdp.value_iteration(R3, P3)
_, pi3m, _ = mdp.value_iteration(R3, P3, gamma=0.0)
print("sweeps", log3["sweeps"], "states differing from nominal VI:", int((pi3 != pi).sum()))
pols = dict(base); pols["Fixed-reserve"] = POL.fixed_reserve
pols["ATHAR VI"] = POL.table_policy(pi3); pols["Myopic MDP"] = POL.table_policy(pi3m)
df, _, _ = A.benchmark(pols, tag="x", verbose=False); m, u = red(df)
print(f"VI(w_b=0) cool {m['ATHAR VI']:.2f} urban {u['ATHAR VI']:.2f} red vs greedy {100*(m['Greedy']-m['ATHAR VI'])/m['Greedy']:.1f}%")
print(f"Myopic(w_b=0) cool {m['Myopic MDP']:.2f} red vs greedy {100*(m['Greedy']-m['Myopic MDP'])/m['Greedy']:.1f}%")
# 3) hot nights re-solved
print("== hot nights re-solved")
hot = copy.deepcopy(C.CHAINS)
hot["cooling"]["Day"] = [[0.30, 0.50, 0.20], [0.10, 0.50, 0.40], [0.05, 0.25, 0.70]]
orig = C.CHAINS; C.CHAINS = hot
Rh, Ph = mdp.build_model(); Vh, pih, logh = mdp.value_iteration(Rh, Ph); Vh0, pih0, _ = mdp.value_iteration(Rh, Ph, gamma=0.0)
C.CHAINS = orig
print("sweeps", logh["sweeps"], "states differing from nominal VI:", int((pih != pi).sum()))
pols = {"ATHAR VI": POL.table_policy(pih), "Myopic MDP": POL.table_policy(pih0), "Greedy": POL.greedy, "Fixed-reserve": POL.fixed_reserve}
df, _, _ = A.benchmark(pols, chains=hot, tag="x", verbose=False); m, u = red(df)
print({k: round(v,2) for k,v in m.items()}, "urban", {k: round(v,2) for k,v in u.items()})
print(f"re-solved VI red vs greedy {100*(m['Greedy']-m['ATHAR VI'])/m['Greedy']:.1f}%  myopic {100*(m['Greedy']-m['Myopic MDP'])/m['Greedy']:.1f}%")
pols["ATHAR VI"] = POL.table_policy(pi)
df, _, _ = A.benchmark(pols, chains=hot, tag="x", verbose=False); m2, _ = red(df)
print(f"not re-solved VI {m2['ATHAR VI']:.2f} red {100*(m2['Greedy']-m2['ATHAR VI'])/m2['Greedy']:.1f}%")
