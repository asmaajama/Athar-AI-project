"""Recompute every number quoted in the report (1_Report.pdf) and write report_numbers.md.

Run after the other scripts (or just: python run_all.py). Values that the main scripts already
save are read from their output files; the rest are computed here from the same deterministic
runs, so every number in the report can be traced to code.
"""
import os, re
import numpy as np, pandas as pd

import config as C
import mdp as M
import policies as POL
import simulator as SIM
import athar_sim as A

HERE = os.path.dirname(os.path.abspath(__file__))
out = []
def put(section, label, value):
    out.append((section, label, value))

# ---------------------------------------------------------------- model size, VI
pols, vi, _ = A.solve()
put("Model", "states / actions / feasible state-action pairs",
    f"{len(M.STATES)} / {len(M.ACTIONS)} / {sum(len(v) for v in M.FEASIBLE.values())}")
put("VI", "sweeps, final max|dV|", f"{vi['vi']['sweeps']}, {vi['vi']['final_delta']:.1e}")
put("VI", "myopic sweeps", vi["myopic"]["sweeps"])
put("VI", "states where VI differs from myopic / VI withholds urban water", f"{vi['diff_myopic']} / {vi['withheld']}")
pt = pd.read_csv(os.path.join(HERE, "outputs", "policy_table.csv"))
put("VI", "policy rows", len(pt))

# ---------------------------------------------------------------- gate test
g = A.test_gate()
put("Test 1", "agreement / off-spec routed", f"{g['agree']}/{g['n']} / {g['off_to_reuse']}")
put("Test 1", "ground truth Rejected / Urban-only / Cooling",
    f"{g['Rejected']} / {g['Urban-reuse-only']} / {g['Cooling-eligible']}")

# ---------------------------------------------------------------- main benchmark
df = pd.read_csv(os.path.join(HERE, "outputs", "benchmark_runs_main.csv"))
st = pd.read_csv(os.path.join(HERE, "outputs", "stats_tests.csv"))
by = df.groupby("policy")
mean, sd = by.mean(numeric_only=True), by.std(numeric_only=True)
P = ["ATHAR VI", "Myopic MDP", "Greedy", "Fixed-reserve"]
for col, nd in [("unmet_cooling_pct", 2), ("unmet_urban_pct", 2), ("urban_tank_delivered_m3", 0),
                ("desal_displaced_m3", 0), ("utilization_pct", 1), ("gate_rejections", 1),
                ("storage_reliability_pct", 1), ("energy_kwh", 0), ("losses_m3", 0)]:
    put("Table 4", col, " | ".join(f"{p}: {mean.loc[p, col]:.{nd}f} ± {sd.loc[p, col]:.{nd}f}" for p in P))
gm = mean.loc["Greedy", "unmet_cooling_pct"]
put("Table 4", "cut vs greedy (%)", " | ".join(f"{p}: {100*(gm-mean.loc[p,'unmet_cooling_pct'])/gm:.1f}" for p in P))
for _, r in st.iterrows():
    m_, h_ = r.unmet_cooling_pct_mean, r.unmet_cooling_pct_ci95
    put("Table 4", f"95% CI of mean unmet cooling, {r['policy']}", f"[{m_-h_:.2f}, {m_+h_:.2f}]")
    if r["policy"] != "Greedy":
        d_, hd = r.unmet_cooling_pct_diff_vs_greedy, r.unmet_cooling_pct_diff_ci95
        put("Table 4", f"paired diff vs greedy [95% CI], runs better, Wilcoxon p, {r['policy']}",
            f"{d_:.2f} [{d_-hd:.2f}, {d_+hd:.2f}], {int(r.unmet_cooling_pct_better_runs)}/250, "
            f"{r.unmet_cooling_pct_wilcoxon_p:.1e}")
        put("Table 4", f"pattern level (10 pattern means): better, zero diffs, min diff, W, exact p, {r['policy']}",
            f"{int(r.pattern_better)}/10, {int(r.pattern_zero_diffs)}, {r.pattern_min_diff:.2f}, "
            f"{r.pattern_W:.0f}, {r.pattern_exact_p:.5f}")
put("Gate in benchmark", "batches gated (total) / rejected (total) / errors",
    f"{int(df[df.policy=='Greedy'].batches_gated.sum())} / {int(df[df.policy=='Greedy'].gate_rejections.sum())} / "
    f"{int(df.gate_mismatch.sum())}")
bp = pd.read_csv(os.path.join(HERE, "outputs", "by_pattern.csv"))
bs = pd.read_csv(os.path.join(HERE, "outputs", "by_start_storage.csv"))
put("Main", "cut range by starting level (%)", f"{bs.iloc[:, -1].min():.1f}-{bs.iloc[:, -1].max():.1f}")
put("Main", "cut range by pattern (%) / patterns where VI beats greedy",
    f"{bp.iloc[:, -1].min():.1f}-{bp.iloc[:, -1].max():.1f} / {(bp.iloc[:, 1] < bp.iloc[:, 3]).sum()} of {len(bp)}")

# ---------------------------------------------------------------- trade-off (computed here)
v, gr = mean.loc["ATHAR VI"], mean.loc["Greedy"]
put("Trade-off", "extra cooling served / less urban served per run (m3)",
    f"{gr.unmet_cooling_m3 - v.unmet_cooling_m3:.0f} / {v.unmet_urban_m3 - gr.unmet_urban_m3:.0f}")
put("Trade-off", "stored water lost, VI vs greedy (m3)", f"{v.storage_loss_m3:.0f} vs {gr.storage_loss_m3:.0f}")
put("Trade-off", "desal displaced, VI below greedy (%)", f"{100*(gr.desal_displaced_m3-v.desal_displaced_m3)/gr.desal_displaced_m3:.1f}")
w = lambda r: 5 * r.unmet_cooling_m3 + r.unmet_urban_m3
put("Trade-off", "weighted shortage 5c+u, VI better than greedy (%)", f"{100*(w(gr)-w(v))/w(gr):.1f}")
n = len(df[df.policy == "Greedy"]) * C.HORIZON
cg, uo = gr.cooling_grade_in_m3 * 250 / n / C.UNIT_M3, gr.urban_only_in_m3 * 250 / n / C.UNIT_M3
dc, du = gr.cooling_demand_m3 * 250 / n / C.UNIT_M3, gr.urban_demand_m3 * 250 / n / C.UNIT_M3
put("Trade-off", "per step (units): cooling-grade + urban-only supply vs cooling + urban demand; coverage",
    f"{cg:.2f} + {uo:.2f} vs {dc:.2f} + {du:.2f}; {100*(cg+uo)/(dc+du):.1f}%")
put("Limits", "cooling-grade water discharged unused per run, VI (m3, % of cooling-grade water)",
    f"{v.discharged_m3:.0f}, {100*v.discharged_m3/(v.cooling_grade_in_m3+v.start_storage_m3):.1f}%")
v2 = pd.read_csv(os.path.join(HERE, "outputs_v2", "summary_v2.csv"))
num = lambda s_: float(str(s_).split("±")[0])
uu = dict(zip(v2.policy, v2.unmet_urban_pct.map(num)))
put("Trade-off", "urban-only delivery lowers unmet urban (points), greedy / VI",
    f"{uu['v1 Greedy']-uu['Rule + Greedy']:.1f} / {uu['v1 ATHAR VI (urban-only not delivered)']-uu['Rule + 108 VI (items 1-2)']:.1f}")
put("324-state MDP", "VI unmet cooling / urban (%)",
    f"{num(v2.set_index('policy').loc['324 VI (items 1-3)','unmet_cooling_pct']):.2f} / {uu['324 VI (items 1-3)']:.2f}")

# residual urban demand below half a unit (computed here)
_, pi, _ = M.value_iteration(*M.build_model())
pol = POL.table_policy(pi)
pats = [SIM.make_pattern(p) for p in range(C.N_PATTERNS)]
low = tot = 0
for p in range(C.N_PATTERNS):
    for k in range(len(C.START_STORAGE_PCT)):
        for s_ in C.SEEDS:
            _, steps = SIM.simulate(pol, SIM.make_conditions(pats[p], p, k, s_), log=True)
            for x in steps:
                tot += 1; low += (x["Du"] - x["from_urban_tank"]) < C.UNIT_M3 / 2
put("Limits", "steps with < 5 m3 urban demand left after urban-only water (%)", f"{100*low/tot:.1f}")

# ---------------------------------------------------------------- copied from script outputs
def grab(path, pattern):
    txt = open(os.path.join(HERE, path)).read()
    return re.findall(pattern, txt)
put("Difficult case", "whole-run totals", "; ".join(f"{a}: {b}" for a, b in grab(
    "outputs/run_output.txt", r"(ATHAR VI|Myopic MDP|Greedy|Fixed-reserve)\s+unmet cooling\s+([\d.]+ m3 \([\d.]+%\))")))
put("Difficult case", "VI shortage with no water at all (m3)", grab("outputs/run_output.txt", r"ATHAR VI\s+unmet cooling.*unavoidable \(no water at all\) ([\d.]+)")[0])
put("Limits", "shortage split (full tank / above top level / physically short)",
    " / ".join(grab("outputs/run_output.txt", r"shortage: ([\d.]+)% occurs.*?; ([\d.]+)% is demand.*?; ([\d.]+)% occurs")[0]))
for line in open(os.path.join(HERE, "extra_tests", "extra_tests_output.txt")):
    if "red" in line or "differing" in line:
        put("Extra tests", "extra_tests.py", line.strip())
for line in open(os.path.join(HERE, "extra_tests", "storage_loss_output.txt")):
    put("Extra tests", "storage_loss_test.py", line.strip())
sens = pd.read_csv(os.path.join(HERE, "outputs", "sensitivity.csv"))
for _, r in sens.iterrows():
    put("Test 5 (Table 7)", r["case"], f"VI {r['ATHAR VI cool%']:.2f} / greedy {r['Greedy cool%']:.2f} / cut {r['VI red. vs Greedy %']:.1f}% / unmet urban VI {r['VI urban%']:.1f}, greedy {r['Greedy urban%']:.1f}")
for line in open(os.path.join(HERE, "outputs_saudi", "saudi_output.txt")):
    if line.startswith(("Site", "===", "VI (", "Greedy", "Myopic", "Fixed")):
        put("Saudi", "saudi.py", line.strip())

with open(os.path.join(HERE, "report_numbers.md"), "w") as f:
    f.write("# Every number in the report, recomputed\n\n| Section | Quantity | Value |\n|---|---|---|\n")
    for a, b, c in out:
        f.write(f"| {a} | {b} | {str(c).replace('|', '/')} |\n")
for a, b, c in out:
    print(f"[{a}] {b}: {c}")
