"""ATHAR verification: checks that the code does what Reports 1 and 3 describe.

Run: python verify.py   (about 20 s). Every check prints PASS or FAIL.
  V1  every incoming batch passes the quality gate (classify is called once per batch)
  V2  the MDP supply each step is exactly the volume the gate labelled cooling-eligible
  V3  no rejected or urban-only water ever reaches cooling; no rejected water reaches any use
  V4  water balance closes for every run (cooling-grade, urban-only, rejected, total inflow)
  V5  demand balance: demand = delivered + unmet, for cooling and urban
  V6  the same balance closes in the 324-state and Saudi simulators
"""
import numpy as np

import config as C
import mdp as M
import policies as POL
import quality_gate as G
import simulator as SIM

TOL = 1e-6
ok_all = True


def check(name, ok, detail=""):
    global ok_all
    ok_all &= bool(ok)
    print(f"{'PASS' if ok else 'FAIL'}  {name}  {detail}")


R, P = M.build_model()
_, pi, _ = M.value_iteration(R, P)
_, pi0, _ = M.value_iteration(R, P, gamma=0.0)
pols = {"ATHAR VI": POL.table_policy(pi), "Myopic MDP": POL.table_policy(pi0),
        "Greedy": POL.greedy, "Fixed-reserve": POL.fixed_reserve}
patterns = [SIM.make_pattern(p) for p in range(C.N_PATTERNS)]
conds = [SIM.make_conditions(patterns[p], p, k, sd) for p in range(C.N_PATTERNS)
         for k in range(len(C.START_STORAGE_PCT)) for sd in C.SEEDS]

# count calls to the gate
calls = {"n": 0}
_orig = G.classify
def counting_classify(r):
    calls["n"] += 1
    return _orig(r)
SIM.G.classify = counting_classify

n_batches = sum(len(step) for c in conds for step in c["batches"])
worst = dict(cg=0, uo=0, tot=0, dc=0, du=0, sup=0)
off_cool = off_reuse = mism = 0
for name, pol in pols.items():
    calls["n"] = 0
    for c in conds:
        m, steps = SIM.simulate(pol, c, log=True)
        # V2: supply seen by the policy = cooling-labelled batch volume, step by step
        for t, st in enumerate(steps):
            s_gate = sum(v for r, tr, v in c["batches"][t] if _orig(r)[0] == "Cooling-eligible")
            worst["sup"] = max(worst["sup"], abs(st["S"] - s_gate))
        off_cool += m["offspec_to_cooling"]; off_reuse += m["offspec_to_reuse"]; mism += m["gate_mismatch"]
        # V4 balances
        cg = (m["start_storage_m3"] + m["cooling_grade_in_m3"]
              - (m["delivered_cooling_m3"] + m["delivered_urban_cg_m3"] + m["discharged_m3"]
                 + m["storage_loss_m3"] + m["final_storage_m3"]))
        uo = (m["urban_only_in_m3"] - (m["urban_tank_delivered_m3"] + m["urban_only_overflow_m3"]
                                       + m["urban_tank_loss_m3"] + m["final_urban_tank_m3"]))
        tot = m["inflow_m3"] - (m["cooling_grade_in_m3"] + m["urban_only_in_m3"] + m["rejected_m3"])
        dc = m["cooling_demand_m3"] - (m["delivered_cooling_m3"] + m["unmet_cooling_m3"])
        du = m["urban_demand_m3"] - (m["delivered_urban_cg_m3"] + m["urban_tank_delivered_m3"]
                                     + m["unmet_urban_m3"])
        for k, v in dict(cg=cg, uo=uo, tot=tot, dc=dc, du=du).items():
            worst[k] = max(worst[k], abs(v))
    check(f"V1 every batch gated ({name})", calls["n"] == n_batches,
          f"gate calls {calls['n']} = batches {n_batches}")
SIM.G.classify = _orig

check("V2 MDP supply = gate's cooling-eligible volume", worst["sup"] < TOL, f"max error {worst['sup']:.1e} m3")
check("V3 off-spec to cooling = 0, rejected to reuse = 0, gate errors = 0",
      off_cool == 0 and off_reuse == 0 and mism == 0, f"({off_cool}, {off_reuse}, {mism})")
check("V4 cooling-grade balance", worst["cg"] < TOL, f"max error {worst['cg']:.1e} m3")
check("V4 urban-only balance", worst["uo"] < TOL, f"max error {worst['uo']:.1e} m3")
check("V4 total inflow = cooling-grade + urban-only + rejected", worst["tot"] < TOL, f"max error {worst['tot']:.1e} m3")
check("V5 cooling demand = delivered + unmet", worst["dc"] < TOL, f"max error {worst['dc']:.1e} m3")
check("V5 urban demand = delivered + unmet", worst["du"] < TOL, f"max error {worst['du']:.1e} m3")

# V6 other simulators
import urban_ext as X
import saudi as SA
b2 = max(abs(X.simulate2(pols["ATHAR VI"], c, "rule")[0]["balance_error_m3"]) for c in conds)
check("V6 balance, urban-tank simulator", b2 < TOL, f"max error {b2:.1e} m3")
bs = max(abs(SA.simulate_sa(pols["ATHAR VI"], c)["balance_error_m3"]) for c in conds)
check("V6 balance, Saudi simulator (24 h limit)", bs < TOL, f"max error {bs:.1e} m3")

print("\nALL CHECKS PASSED" if ok_all else "\nSOME CHECKS FAILED")
