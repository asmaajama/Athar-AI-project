"""Run ATHAR v2 (items 1-3) and compare with v1. python run_urban.py -> outputs_v2/"""
import os, time
import numpy as np, pandas as pd
from scipy import stats
import config as C, mdp as M, policies as POL, simulator as SIM, urban_ext as X

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "outputs_v2"); os.makedirs(OUT, exist_ok=True)
R, P = M.build_model(); V, pi, log = M.value_iteration(R, P); V0, pi0, _ = M.value_iteration(R, P, gamma=0.0)
t0 = time.perf_counter(); R2, P2 = X.build_model2(); b2 = time.perf_counter() - t0
V2, pi2, log2 = M.value_iteration(R2, P2); V20, pi20, log20 = M.value_iteration(R2, P2, gamma=0.0)
feas2 = sum(len(v) for v in X.FEASIBLE2.values())
print(f"108-state VI: {log['sweeps']} sweeps")
print(f"324-state MDP: |S|={len(X.STATES2)} |A|={len(X.ACTIONS2)} feasible pairs={feas2} build {b2:.2f}s")
print(f"324-state VI: {log2['sweeps']} sweeps, final max|dV|={log2['final_delta']:.2e}, {log2['seconds']:.2f}s; gamma=0 {log20['sweeps']} sweeps")
vi2, my2 = X.table_policy2(pi2), X.table_policy2(pi20)
for s in X.STATES2:
    assert vi2(s) in X.FEASIBLE2[s] and my2(s) in X.FEASIBLE2[s]
# policy facts
rows = []
for i, s in enumerate(X.STATES2):
    a = X.ACTIONS2[pi2[i]]; a0 = X.ACTIONS2[pi20[i]]
    rows.append(dict(zip(["cooling","urban","storage","supply","urban_tank","period"], s),
                     vi_xc=a[0], vi_xu=a[1], vi_xs=a[2], vi_y=a[3], myopic=str(a0), V_star=round(V2[i],4)))
pt = pd.DataFrame(rows); pt.to_csv(os.path.join(OUT, "policy_table_324.csv"), index=False)
hold_y = int((pt.vi_y < np.minimum(pt.urban_tank, pt.urban)).sum())
use_y = int(((pt.vi_y > 0)).sum())
print(f"VI uses urban tank (y>0) in {use_y} states; holds urban-grade it could use in {hold_y} states; differs from myopic in {(pt.myopic != pt.apply(lambda r: str((r.vi_xc,r.vi_xu,r.vi_xs,r.vi_y)),axis=1)).sum()} states")

patterns = [SIM.make_pattern(p) for p in range(C.N_PATTERNS)]
conds = [(p, k, sd, SIM.make_conditions(patterns[p], p, k, sd)) for p in range(C.N_PATTERNS)
         for k in range(len(C.START_STORAGE_PCT)) for sd in C.SEEDS]
runs = {
  "v1 ATHAR VI (urban-only not delivered)": ("v1", POL.table_policy(pi)),
  "v1 Greedy": ("v1", POL.greedy),
  "Rule + 108 VI (items 1-2)": ("rule", POL.table_policy(pi)),
  "Rule + 108 Myopic": ("rule", POL.table_policy(pi0)),
  "Rule + Greedy": ("rule", POL.greedy),
  "Rule + Fixed-reserve": ("rule", POL.fixed_reserve),
  "324 VI (items 1-3)": ("mdp", vi2),
  "324 Myopic": ("mdp", my2),
}
out = []
for name, (mode, pol) in runs.items():
    for p, k, sd, cond in conds:
        if mode == "v1":
            m, _ = SIM.simulate(pol, cond, urban_tank=False); m = {kk: m[kk] for kk in ["unmet_cooling_pct","unmet_urban_pct","unmet_cooling_m3","unmet_urban_m3","desal_displaced_m3","energy_kwh","losses_m3","offspec_to_reuse"]}
        else:
            m, _ = X.simulate2(pol, cond, mode)
        out.append({"policy": name, "pattern": p, "start": k, "seed": sd, **m})
df = pd.DataFrame(out); df.to_csv(os.path.join(OUT, "benchmark_runs_v2.csv"), index=False)
g = df.groupby("policy", sort=False)
cols = ["unmet_cooling_pct","unmet_urban_pct","urban_from_urban_tank_m3","urban_only_in_m3","urban_tank_overflow_m3","desal_displaced_m3","energy_kwh","losses_m3","offspec_to_reuse"]
def ci(x):
    x = x.dropna(); h = stats.t.ppf(0.975, len(x)-1) * x.std(ddof=1) / np.sqrt(len(x)); return x.mean(), x.std(ddof=1), h
lines = []
for name in runs:
    d = g.get_group(name); r = [name]
    for c in cols:
        if c in d and d[c].notna().any():
            mu, sdv, h = ci(d[c]); r.append(f"{mu:.2f}±{sdv:.2f} (CI ±{h:.2f})")
        else: r.append("-")
    lines.append(r)
tab = pd.DataFrame(lines, columns=["policy"] + cols); tab.to_csv(os.path.join(OUT, "summary_v2.csv"), index=False)
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 20)
print(tab[["policy","unmet_cooling_pct","unmet_urban_pct"]].to_string(index=False))
print(tab[["policy","urban_from_urban_tank_m3","urban_only_in_m3","urban_tank_overflow_m3"]].to_string(index=False))
print(tab[["policy","desal_displaced_m3","energy_kwh","losses_m3","offspec_to_reuse"]].to_string(index=False))
def cmp(a, b, base):
    x = g.get_group(a)["unmet_cooling_pct"].values; y = g.get_group(b)["unmet_cooling_pct"].values
    red = 100 * (y.mean() - x.mean()) / y.mean(); wins = int((x < y - 1e-9).sum()); ties = int((abs(x-y)<=1e-9).sum())
    w = stats.wilcoxon(x, y) if (x != y).any() else None
    dlt = y - x; h = stats.t.ppf(0.975, len(dlt)-1)*dlt.std(ddof=1)/np.sqrt(len(dlt))
    print(f"{a} vs {b}: reduction {red:.1f}%  paired diff {dlt.mean():.2f} pp (95% CI {dlt.mean()-h:.2f} to {dlt.mean()+h:.2f}), better in {wins}/250, ties {ties}, Wilcoxon p={w.pvalue:.1e}" if w else f"{a} vs {b}: identical")
print("\n== cooling shortage comparisons")
cmp("v1 ATHAR VI (urban-only not delivered)", "v1 Greedy", None)
for n in ["Rule + 108 VI (items 1-2)", "Rule + 108 Myopic", "Rule + Fixed-reserve", "324 VI (items 1-3)", "324 Myopic"]:
    cmp(n, "Rule + Greedy", None)
cmp("324 VI (items 1-3)", "Rule + 108 VI (items 1-2)", None)
cmp("Rule + 108 VI (items 1-2)", "v1 ATHAR VI (urban-only not delivered)", None)
x = g.get_group("324 VI (items 1-3)")["unmet_urban_pct"].values; y = g.get_group("Rule + 108 VI (items 1-2)")["unmet_urban_pct"].values
print(f"urban: 324 VI {x.mean():.2f}% vs rule 108 VI {y.mean():.2f}% (better in {(x<y-1e-9).sum()}/250)")
