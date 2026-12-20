"""ATHAR live demo (about 5 seconds).

Run:  python demo.py

Shows the two stages of the agent on screen:
  Case 1 (normal):    three water readings go through the quality gate, then the
                      value-iteration policy picks an allocation for one normal state.
  Case 2 (difficult): the hardest pattern (pattern 6, seed 0) starting from an empty
                      tank; ATHAR is compared with the greedy baseline step by step.
All numbers match the report (Sections 5.2 and 5.3).
"""
import config as C
import mdp
import policies as POL
import quality_gate as G
import simulator as SIM


def line(title):
    print("\n" + "=" * 62 + "\n" + title + "\n" + "=" * 62)


# ---------------------------------------------------------------- Case 1: normal
line("CASE 1 (normal)  Stage 1: rule-based quality gate")
readings = {
    "clean batch":     {"ph": 7.2, "turbidity": 1.1, "ecoli": 0},
    "cloudy batch":    {"ph": 7.0, "turbidity": 3.4, "ecoli": 1},
    "off-spec batch":  {"ph": 7.1, "turbidity": 5.01, "ecoli": 2},
}
for name, r in readings.items():
    label, rule = G.classify(r)                 # same function the simulator uses
    reason = rule[rule.find("["):] if "[" in rule else "[all cooling limits met]"
    reason = reason.replace("URBAN.", "urban ").replace("COOLING.", "cooling ")
    print(f"{name:14s} -> {label:16s} {rule[:2]} {reason}")

line("CASE 1 (normal)  Stage 2: MDP solved by value iteration")
R, P = mdp.build_model()                        # 108 states, 56 actions
V, pi, log = mdp.value_iteration(R, P, gamma=C.GAMMA)
_, pi0, _ = mdp.value_iteration(R, P, gamma=0.0)  # myopic version of the same model
print(f"converged in {log['sweeps']} sweeps (max|dV| = {log['final_delta']:.1e}, "
      f"{log['seconds']:.2f} s)")
athar, myopic = POL.table_policy(pi), POL.table_policy(pi0)

s = (1, 1, 0, 2, "Day")   # cooling Low, urban Low, storage Low, supply Medium, Day
print(f"state {s}  (cooling, urban, storage, supply, period)")
print("action = (to cooling, to urban, to storage)")
print(f"  ATHAR  {athar(s)}  keeps 1 unit for later")
print(f"  Myopic {myopic(s)}")
print(f"  Greedy {POL.greedy(s)}")

# ------------------------------------------------------------- Case 2: difficult
line("CASE 2 (difficult)  hot, dry run, empty tank (pattern 6, seed 0)")
pattern = SIM.make_pattern(6)
cond = SIM.make_conditions(pattern, 6, 0, C.SEEDS[0])     # start index 0 = empty tank
runs = {}
for name, pol in [("ATHAR", athar), ("Greedy", POL.greedy)]:
    totals, steps = SIM.simulate(pol, cond, log=True)
    runs[name] = (totals, steps)

print(" t  period | ATHAR tank  unmet | Greedy tank  unmet   (m3)")
for t in range(17, 23):
    a, g = runs["ATHAR"][1][t], runs["Greedy"][1][t]
    print(f"{t:2d}  {a['period']:6s} |   {a['B_start']:5.1f}   {a['unmet_cooling']:5.1f} |"
          f"    {g['B_start']:5.1f}   {g['unmet_cooling']:5.1f}")
for name, (m, _) in runs.items():
    print(f"{name:6s} whole run: {m['unmet_cooling_m3']:.1f} m3 of cooling unmet "
          f"({m['unmet_cooling_pct']:.1f}%)")
print("\nFull results (250 runs, all tests): python run_all.py")
