"""
ATHAR simulation: quality gate + 108-state MDP (value iteration) vs baselines.

Run:   python athar_sim.py            (writes everything to ./outputs)
Needs: numpy, pandas, matplotlib. Deterministic: all seeds are fixed in config.py.
"""
import copy
import os
import sys
import time

import numpy as np
import pandas as pd

import config as C
import mdp
import policies as POL
import quality_gate as G
import simulator as SIM

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "outputs")
os.makedirs(OUT, exist_ok=True)
POLICY_ORDER = ["ATHAR VI", "Myopic MDP", "Greedy", "Fixed-reserve"]


def banner(t):
    print("\n" + "=" * 78 + f"\n{t}\n" + "=" * 78)


# ---------------------------------------------------------------------------
# 1. Quality gate test
# ---------------------------------------------------------------------------
def test_gate():
    banner("TEST 1  Quality gate: 200 simulated readings, 50 off-spec")
    rows, agree, off_to_reuse, counts = G.run_gate_test()
    pd.DataFrame(rows).to_csv(os.path.join(OUT, "gate_test_readings.csv"), index=False)
    n = len(rows)
    print(f"ground truth counts: {counts}")
    print(f"agreement with thresholds: {agree}/{n} = {100*agree/n:.1f}%")
    print(f"off-spec batches routed to any reuse: {off_to_reuse}")
    print("example rule traces:")
    for lab in G.LABELS:
        r = next(r for r in rows if r["label"] == lab)
        print(f"  [{lab}] {r['rule']}")
    assert agree == n, "gate disagrees with its thresholds"
    assert off_to_reuse == 0, "off-spec water reached reuse"
    print("PASS")
    return {"n": n, "agree": agree, "off_to_reuse": off_to_reuse, **counts}


# ---------------------------------------------------------------------------
# 2. Solve the MDP
# ---------------------------------------------------------------------------
def solve():
    banner("STAGE 2  Value iteration on the 108-state MDP")
    t0 = time.perf_counter()
    R, P = mdp.build_model()
    build_s = time.perf_counter() - t0
    feas = sum(len(v) for v in mdp.FEASIBLE.values())
    print(f"|S| = {len(mdp.STATES)}, |A| = {len(mdp.ACTIONS)}, feasible (s,a) pairs = {feas}, "
          f"model build {build_s:.3f}s")
    V, pi, log = mdp.value_iteration(R, P, gamma=C.GAMMA)
    print(f"gamma=0.9: sweeps={log['sweeps']}, final max|dV|={log['final_delta']:.2e}, "
          f"epsilon reached={log['converged']}, {log['seconds']:.3f}s")
    V0, pi0, log0 = mdp.value_iteration(R, P, gamma=0.0)
    print(f"gamma=0  : sweeps={log0['sweeps']}, final max|dV|={log0['final_delta']:.2e}, "
          f"epsilon reached={log0['converged']}")
    pols = {"ATHAR VI": POL.table_policy(pi), "Myopic MDP": POL.table_policy(pi0),
            "Greedy": POL.greedy, "Fixed-reserve": POL.fixed_reserve}
    for p in pols.values():
        POL.check_feasible(p)
    # policy table
    rows = []
    for i, s in enumerate(mdp.STATES):
        a = mdp.ACTIONS[pi[i]]
        rows.append({"state_id": i, "cooling_demand": s[0], "urban_demand": s[1],
                     "storage": s[2], "incoming_supply": s[3], "period": s[4],
                     "vi_to_cooling": a[0], "vi_to_urban": a[1], "vi_to_storage": a[2],
                     "vi_discharged": s[2] + s[3] - sum(a), "V_star": round(V[i], 4),
                     "myopic_action": str(mdp.ACTIONS[pi0[i]]),
                     "greedy_action": str(POL.greedy(s)),
                     "fixed_reserve_action": str(POL.fixed_reserve(s)),
                     "n_feasible": len(mdp.FEASIBLE[s])})
    pt = pd.DataFrame(rows)
    pt.to_csv(os.path.join(OUT, "policy_table.csv"), index=False)
    pd.DataFrame({"sweep": range(1, len(log["deltas"]) + 1), "max_abs_dV": log["deltas"]}
                 ).to_csv(os.path.join(OUT, "vi_convergence.csv"), index=False)
    diff = sum(pt["myopic_action"] != pt.apply(
        lambda r: str((r.vi_to_cooling, r.vi_to_urban, r.vi_to_storage)), axis=1))
    withheld = int(((pt.vi_to_urban < pt.urban_demand) &
                    (pt.storage + pt.incoming_supply >= pt.cooling_demand + pt.urban_demand)).sum())
    print(f"policy_table.csv written (108 rows). VI differs from myopic in {diff} states; "
          f"VI withholds urban water it could serve in {withheld} states")
    return pols, {"vi": log, "myopic": log0, "build_s": build_s, "diff_myopic": diff,
                  "withheld": withheld, "feasible_pairs": feas}, pt


# ---------------------------------------------------------------------------
# 3. Benchmark
# ---------------------------------------------------------------------------
def benchmark(pols, chains=None, p_loss=None, noise_sd=None, tag="main", verbose=True, urban_scale=1.0):
    patterns = [SIM.make_pattern(p, chains) for p in range(C.N_PATTERNS)]
    conds = [(p, k, sd, SIM.make_conditions(patterns[p], p, k, sd, p_loss, noise_sd, urban_scale))
             for p in range(C.N_PATTERNS) for k in range(len(C.START_STORAGE_PCT))
             for sd in C.SEEDS]
    rows, runtime = [], {}
    for name in POLICY_ORDER:
        t0 = time.perf_counter()
        for p, k, sd, cond in conds:
            m, _ = SIM.simulate(pols[name], cond)
            rows.append({"policy": name, "pattern": p, "start_pct": C.START_STORAGE_PCT[k],
                         "seed": sd, **m})
        runtime[name] = time.perf_counter() - t0
    df = pd.DataFrame(rows)
    df.to_csv(os.path.join(OUT, f"benchmark_runs_{tag}.csv"), index=False)
    if verbose:
        print(f"{len(conds)} runs per policy ({C.N_PATTERNS} patterns x "
              f"{len(C.START_STORAGE_PCT)} starts x {len(C.SEEDS)} seeds), horizon {C.HORIZON}")
    return df, runtime, patterns


METRICS = [  # column, label, decimals
    ("unmet_cooling_pct", "Unmet cooling (%)", 2),
    ("unmet_urban_pct", "Unmet urban (%)", 2),
    ("urban_tank_delivered_m3", "Urban-only water delivered (m3)", 0),
    ("desal_displaced_m3", "Desal. displaced (m3)", 0),
    ("utilization_pct", "Utilization (%)", 1),
    ("gate_rejections", "Gate rejections", 1),
    ("storage_reliability_pct", "Storage reliability (%)", 1),
    ("energy_kwh", "Pumping energy (kWh)", 0),
    ("losses_m3", "Losses (m3)", 0),
]


def summary_table(df, runtime, vi_seconds):
    g = df.groupby("policy")
    rows = []
    gm = g["unmet_cooling_pct"].mean()["Greedy"]
    for name in POLICY_ORDER:
        d = g.get_group(name)
        r = {"policy": name}
        for col, lab, _ in METRICS:
            r[col + "_mean"] = d[col].mean(); r[col + "_std"] = d[col].std(ddof=1)
        r["reduction_vs_greedy_pct"] = 100 * (gm - d["unmet_cooling_pct"].mean()) / gm
        r["runtime_s"] = runtime[name] + (vi_seconds.get(name, 0.0))
        rows.append(r)
    return pd.DataFrame(rows)


def fmt_tables(sm, tag):
    # Markdown
    head = "| Metric | " + " | ".join(POLICY_ORDER) + " |"
    md = [head, "|" + "---|" * (len(POLICY_ORDER) + 1)]
    for col, lab, d in METRICS:
        cells = [f"{r[col+'_mean']:.{d}f} ± {r[col+'_std']:.{d}f}" for _, r in sm.iterrows()]
        md.append(f"| {lab} | " + " | ".join(cells) + " |")
    md.append("| Cooling shortage reduction vs. Greedy (%) | " +
              " | ".join(f"{v:.1f}" for v in sm.reduction_vs_greedy_pct) + " |")
    md.append("| Runtime, 250 runs (s) | " + " | ".join(f"{v:.2f}" for v in sm.runtime_s) + " |")
    md = "\n".join(md)
    # LaTeX (booktabs)
    tex = [r"\begin{tabular}{lcccc}", r"\toprule",
           "Metric & " + " & ".join(p.replace("ATHAR VI", r"\textbf{ATHAR (VI)}")
                                     for p in POLICY_ORDER) + r" \\", r"\midrule"]
    for col, lab, d in METRICS:
        lab_t = lab.replace("%", r"\%").replace("m3", r"m$^3$")
        cells = [f"{r[col+'_mean']:.{d}f} $\\pm$ {r[col+'_std']:.{d}f}" for _, r in sm.iterrows()]
        tex.append(f"{lab_t} & " + " & ".join(cells) + r" \\")
    tex.append(r"\midrule")
    tex.append(r"Reduction vs.\ Greedy (\%) & " + " & ".join(
        f"{v:.1f}" for v in sm.reduction_vs_greedy_pct) + r" \\")
    tex.append(r"Runtime, 250 runs (s) & " + " & ".join(f"{v:.2f}" for v in sm.runtime_s) + r" \\")
    tex += [r"\bottomrule", r"\end{tabular}"]
    tex = "\n".join(tex)
    open(os.path.join(OUT, f"table_{tag}.md"), "w").write(md + "\n")
    open(os.path.join(OUT, f"table_{tag}.tex"), "w").write(tex + "\n")
    return md, tex


# ---------------------------------------------------------------------------
# 4. Difficult case
# ---------------------------------------------------------------------------
def longest_run(pat):
    best, cur, best_end = 0, 0, -1
    for t, (c, s) in enumerate(zip(pat["cooling"], pat["supply"])):
        cur = cur + 1 if (c == 3 and s == 1) else 0
        if cur > best:
            best, best_end = cur, t
    return best, best_end


def difficult_case(pols, patterns):
    banner("TEST 4  Difficult case: longest run of high cooling + low supply, empty tank")
    runs = [longest_run(p) for p in patterns]
    for i, (L, e) in enumerate(runs):
        print(f"  pattern {i}: longest run = {L} step(s) ending at t={e}; "
              f"high-cooling steps = {sum(c == 3 for c in patterns[i]['cooling'])}")
    hp = max(range(len(runs)), key=lambda i: (runs[i][0],
             sum(c == 3 for c in patterns[i]["cooling"])))
    L, end = runs[hp]
    cond = SIM.make_conditions(patterns[hp], hp, 0, C.SEEDS[0])
    logs, totals = {}, {}
    for name in POLICY_ORDER:
        m, steps = SIM.simulate(pols[name], cond, log=True)
        logs[name] = pd.DataFrame(steps); totals[name] = m
        logs[name].assign(policy=name).to_csv(
            os.path.join(OUT, f"difficult_case_{name.replace(' ', '_')}.csv"), index=False)
    print(f"hardest pattern = {hp} (run of {L} steps ending t={end}), start 0%, seed 0")
    lo, hi = max(0, end - L - 3), min(C.HORIZON, end + 3)
    print(f"step-by-step, t={lo}..{hi-1} (state = c,u,storage,supply,period; action in units):")
    for t in range(lo, hi):
        line = [f"t={t:2d} {logs['Greedy'].period[t][0]}"]
        for name in POLICY_ORDER:
            r = logs[name].iloc[t]
            line.append(f"{name.split()[0][:6]:6s} s={r.state[:4]} a={r.action} "
                        f"Bst={r.B_start:4.1f} uc={r.unmet_cooling:4.1f}")
        print("  " + " | ".join(line))
    print("whole-run totals on this case:")
    for name in POLICY_ORDER:
        m = totals[name]
        print(f"  {name:14s} unmet cooling {m['unmet_cooling_m3']:6.1f} m3 "
              f"({m['unmet_cooling_pct']:.1f}%), unmet urban {m['unmet_urban_m3']:6.1f} m3, "
              f"unavoidable (no water at all) {m['short_now_m3']:.1f} m3")
    return {"pattern": hp, "run": L, "end": end, "window": (lo, hi), "logs": logs,
            "totals": totals}


# ---------------------------------------------------------------------------
# 5. Failure / limitation analysis
# ---------------------------------------------------------------------------
def failure_analysis(pols, df):
    banner("TEST 5  Where ATHAR fails or underperforms")
    out = {}
    piv = df.pivot_table(index=["pattern", "start_pct", "seed"], columns="policy",
                         values="unmet_cooling_m3")
    d = piv["ATHAR VI"] - piv["Greedy"]
    out["vi_worse_runs"] = int((d > 1e-6).sum()); out["vi_better_runs"] = int((d < -1e-6).sum())
    out["vi_tie_runs"] = int((d.abs() <= 1e-6).sum())
    print(f"paired runs, unmet cooling VI vs Greedy: better {out['vi_better_runs']}, "
          f"tie {out['vi_tie_runs']}, worse {out['vi_worse_runs']} (of {len(d)})")
    # by start level
    bs = df.groupby(["start_pct", "policy"])["unmet_cooling_pct"].mean().unstack()[POLICY_ORDER]
    bs["VI_red_vs_greedy_%"] = 100 * (bs["Greedy"] - bs["ATHAR VI"]) / bs["Greedy"]
    bs.to_csv(os.path.join(OUT, "by_start_storage.csv"))
    print("mean unmet cooling (%) by starting storage:\n" + bs.round(2).to_string())
    out["by_start"] = bs
    # by pattern
    bp = df.groupby(["pattern", "policy"])["unmet_cooling_pct"].mean().unstack()[POLICY_ORDER]
    bp["VI_red_vs_greedy_%"] = 100 * (bp["Greedy"] - bp["ATHAR VI"]) / bp["Greedy"]
    bp.to_csv(os.path.join(OUT, "by_pattern.csv"))
    print("mean unmet cooling (%) by pattern:\n" + bp.round(2).to_string())
    out["by_pattern"] = bp
    # decomposition of VI's remaining shortage
    v = df[df.policy == "ATHAR VI"]
    tot = v.unmet_cooling_m3.sum()
    out["share_fulltank"] = 100 * v.short_fulltank_m3.sum() / tot
    out["share_cap"] = 100 * v.cap_loss_m3.sum() / tot
    out["share_now"] = 100 * v.short_now_m3.sum() / tot
    print(f"ATHAR VI remaining cooling shortage: {out['share_fulltank']:.1f}% occurs where demand "
          f"exceeds supply + a FULL tank (unavoidable for any policy); {out['share_cap']:.1f}% is "
          f"demand above the top level (3 units), which no action can serve; "
          f"{out['share_now']:.1f}% occurs where supply + current tank was physically short")
    return out


def stats_tests(df):
    """95% confidence intervals (t) and paired Wilcoxon signed-rank tests vs Greedy."""
    from scipy import stats
    banner("STATISTICS  95% CIs and paired tests (same 250 runs for every policy)")
    rows = []
    piv = {m: df.pivot_table(index=["pattern", "start_pct", "seed"], columns="policy", values=m)
           for m in ("unmet_cooling_pct", "unmet_urban_pct")}
    for name in POLICY_ORDER:
        r = {"policy": name}
        for m, pv in piv.items():
            x = pv[name].values; n = len(x)
            h = stats.t.ppf(0.975, n - 1) * x.std(ddof=1) / np.sqrt(n)
            r[m + "_mean"], r[m + "_ci95"] = x.mean(), h
            if name != "Greedy":
                d = pv["Greedy"].values - x
                hd = stats.t.ppf(0.975, n - 1) * d.std(ddof=1) / np.sqrt(n)
                r[m + "_diff_vs_greedy"], r[m + "_diff_ci95"] = d.mean(), hd
                r[m + "_better_runs"] = int((d > 1e-9).sum())
                r[m + "_wilcoxon_p"] = stats.wilcoxon(x, pv["Greedy"].values).pvalue
        rows.append(r)
    # pattern-level test: the 250 runs share 10 patterns, so also test the 10 paired
    # pattern means (each over 25 runs) with the EXACT signed-rank distribution
    pm = df.groupby(["pattern", "policy"])["unmet_cooling_pct"].mean().unstack()
    for r in rows:
        name = r["policy"]
        if name == "Greedy":
            continue
        d = pm["Greedy"] - pm[name]
        w = stats.wilcoxon(pm[name], pm["Greedy"], method="exact")
        r["pattern_better"] = int((d > 0).sum()); r["pattern_zero_diffs"] = int((d == 0).sum())
        r["pattern_min_diff"] = float(d.min()); r["pattern_W"] = float(w.statistic)
        r["pattern_exact_p"] = float(w.pvalue)
    st = pd.DataFrame(rows); st.to_csv(os.path.join(OUT, "stats_tests.csv"), index=False)
    with pd.option_context("display.width", 200, "display.max_columns", 30):
        print(st.round(4).to_string(index=False))
    return st


def sensitivity(pols):
    banner("TEST 5b  Model-mismatch and discretization sensitivity (policy NOT re-solved)")
    dry = copy.deepcopy(C.CHAINS)
    dry["supply"]["Night"] = [[0.80, 0.20, 0.00], [0.60, 0.30, 0.10], [0.50, 0.30, 0.20]]
    dry["supply"]["Day"] = [[0.60, 0.30, 0.10], [0.50, 0.40, 0.10], [0.40, 0.40, 0.20]]
    wet = copy.deepcopy(C.CHAINS)
    wet["supply"]["Night"] = [[0.20, 0.50, 0.30], [0.10, 0.40, 0.50], [0.05, 0.35, 0.60]]
    wet["supply"]["Day"] = [[0.10, 0.40, 0.50], [0.05, 0.35, 0.60], [0.05, 0.25, 0.70]]
    hot = copy.deepcopy(C.CHAINS)
    hot["cooling"]["Day"] = [[0.30, 0.50, 0.20], [0.10, 0.50, 0.40], [0.05, 0.25, 0.70]]
    cases = [
        ("Nominal (model = simulator)", {}),
        ("No volume noise (sd = 0)", {"noise_sd": 0.0}),
        ("High volume noise (sd = 0.5 unit)", {"noise_sd": 0.5}),
        ("Higher storage loss (p_loss 0.10 -> 0.30)", {"p_loss": 0.30}),
        ("Drier supply chains", {"chains": dry}),
        ("Wetter supply chains", {"chains": wet}),
        ("Hot nights (cooling stays high)", {"chains": hot}),
        ("Urban demand x0.5 (assumed range)", {"urban_scale": 0.5}),
        ("Urban demand x1.5 (assumed range)", {"urban_scale": 1.5}),
    ]
    rows = []
    for name, kw in cases:
        df, _, _ = benchmark(pols, tag="sens", verbose=False, **kw)
        m = df.groupby("policy")["unmet_cooling_pct"].mean()
        u = df.groupby("policy")["unmet_urban_pct"].mean()
        rows.append({"case": name, **{f"{p} cool%": m[p] for p in POLICY_ORDER},
                     "VI urban%": u["ATHAR VI"], "Greedy urban%": u["Greedy"],
                     "VI red. vs Greedy %": 100 * (m["Greedy"] - m["ATHAR VI"]) / m["Greedy"],
                     "Myopic red. vs Greedy %": 100 * (m["Greedy"] - m["Myopic MDP"]) / m["Greedy"]})
    os.remove(os.path.join(OUT, "benchmark_runs_sens.csv"))
    sens = pd.DataFrame(rows)
    sens.to_csv(os.path.join(OUT, "sensitivity.csv"), index=False)
    print(sens.round(2).to_string(index=False))
    tex = [r"\begin{tabular}{lccc}", r"\toprule",
           r"Simulator condition & VI & Greedy & Red.\ (\%) \\", r"\midrule"]
    for r in rows:
        tex.append(f"{r['case']} & {r['ATHAR VI cool%']:.2f} & {r['Greedy cool%']:.2f} & "
                   f"{r['VI red. vs Greedy %']:.1f} \\\\")
    tex += [r"\bottomrule", r"\end{tabular}"]
    open(os.path.join(OUT, "table_sensitivity.tex"), "w").write("\n".join(tex) + "\n")
    return sens


# ---------------------------------------------------------------------------
# 6. Figure
# ---------------------------------------------------------------------------
def make_figure(sm, dc):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    colors = {"ATHAR VI": "#257de0", "Myopic MDP": "#f47230", "Greedy": "#00b894",
              "Fixed-reserve": "#f2a600"}
    hatches = {"ATHAR VI": "", "Myopic MDP": "//", "Greedy": "..", "Fixed-reserve": "xx"}
    plt.rcParams.update({"font.size": 8, "font.family": "serif", "axes.spines.top": False,
                         "axes.spines.right": False, "axes.edgecolor": "#666666",
                         "axes.labelcolor": "#191919", "xtick.color": "#666666",
                         "ytick.color": "#666666", "hatch.linewidth": 0.6})
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(7.0, 2.6),
                                   gridspec_kw={"width_ratios": [1, 1.45]})
    # (a) bars
    groups = [("unmet_cooling_pct", "Cooling"), ("unmet_urban_pct", "Urban")]
    w = 0.19
    for i, name in enumerate(POLICY_ORDER):
        r = sm[sm.policy == name].iloc[0]
        xs = np.arange(len(groups)) + (i - 1.5) * (w + 0.015)
        ax1.bar(xs, [r[g + "_mean"] for g, _ in groups], w, yerr=[r[g + "_std"] for g, _ in groups],
                color=colors[name], hatch=hatches[name], edgecolor="white", linewidth=0.6,
                error_kw={"elinewidth": 0.7, "capsize": 1.5, "ecolor": "#444444"}, label=name)
    ax1.set_xticks(range(len(groups)), [g for _, g in groups])
    ax1.set_ylabel("Unmet demand (% of demand)")
    ax1.set_title("(a) 250 runs, mean ± SD", fontsize=8, loc="left")
    ax1.grid(axis="y", color="#e6e6e6", linewidth=0.6); ax1.set_axisbelow(True)
    ax1.set_ylim(0, 100)
    # (b) difficult case: cumulative unmet cooling + storage
    lo, hi = dc["window"]
    styles = {"ATHAR VI": "-", "Myopic MDP": "--", "Greedy": "-.", "Fixed-reserve": ":"}
    for name in POLICY_ORDER:
        L = dc["logs"][name]
        ax2.plot(L.t, L.unmet_cooling.cumsum(), styles[name], color=colors[name], lw=1.6,
                 label=name)
    ax2.axvspan(dc["end"] - dc["run"] + 0.5, dc["end"] + 0.5, color="#efefef", zorder=0)
    ax2.text(dc["end"] - dc["run"] / 2 + 0.5, ax2.get_ylim()[1] * 0.97, "high cooling\n+ low supply",
             ha="center", va="top", fontsize=6.5, color="#666666")
    ax2.set_xlabel("Step (12 h each; starts at an empty tank)")
    ax2.set_ylabel("Cumulative unmet cooling (m$^3$)")
    ax2.set_title(f"(b) Difficult case: pattern {dc['pattern']}, seed 0", fontsize=8, loc="left")
    ax2.grid(color="#e6e6e6", linewidth=0.6); ax2.set_axisbelow(True)
    ends = sorted(((dc["logs"][n].unmet_cooling.cumsum().iloc[-1], n) for n in POLICY_ORDER))
    placed = []
    for y, name in ends:  # direct value labels at line ends, nudged apart
        yl = y if not placed else max(y, placed[-1] + 0.05 * ax2.get_ylim()[1])
        placed.append(yl)
        ax2.annotate(f"{y:.0f}", (C.HORIZON - 1, y), xytext=(C.HORIZON + 0.5, yl),
                     textcoords="data", fontsize=6.5, va="center", color="#191919")
    ax2.set_xlim(0, C.HORIZON + 4)
    h, l = ax1.get_legend_handles_labels()
    from matplotlib.lines import Line2D
    h = [(hb, Line2D([], [], ls=styles[n], color=colors[n], lw=1.6)) for hb, n in zip(h, l)]
    from matplotlib.legend_handler import HandlerTuple
    fig.legend(h, l, ncol=4, frameon=False, fontsize=7, loc="upper center",
               bbox_to_anchor=(0.5, 1.07), handler_map={tuple: HandlerTuple(ndivide=None)})
    fig.tight_layout()
    for ext in ("png", "pdf"):
        fig.savefig(os.path.join(OUT, f"fig_results.{ext}"), dpi=300, bbox_inches="tight")
    # storage trajectory as a supplementary figure
    fig2, ax = plt.subplots(figsize=(3.4, 2.2))
    for name in POLICY_ORDER:
        L = dc["logs"][name]
        ax.step(L.t, L.B_start, styles[name], where="post", color=colors[name], lw=1.4, label=name)
    ax.axvspan(dc["end"] - dc["run"] + 0.5, dc["end"] + 0.5, color="#efefef", zorder=0)
    ax.set_xlabel("Step"); ax.set_ylabel("Cooling-grade storage (m$^3$)")
    ax.grid(color="#e6e6e6", linewidth=0.6); ax.set_axisbelow(True)
    ax.legend(frameon=False, fontsize=6, ncol=2, loc="upper center", bbox_to_anchor=(0.5, 1.22))
    fig2.tight_layout()
    for ext in ("png", "pdf"):
        fig2.savefig(os.path.join(OUT, f"fig_difficult_storage.{ext}"), dpi=300, bbox_inches="tight")
    print("figures written: fig_results.png/.pdf, fig_difficult_storage.png/.pdf")


# ---------------------------------------------------------------------------
def main():
    t_all = time.perf_counter()
    gate = test_gate()
    pols, vi_info, pt = solve()
    banner("TEST 2-3  Allocation benchmark")
    df, runtime, patterns = benchmark(pols)
    vi_s = {"ATHAR VI": vi_info["vi"]["seconds"], "Myopic MDP": vi_info["myopic"]["seconds"]}
    sm = summary_table(df, runtime, vi_s)
    sm.to_csv(os.path.join(OUT, "summary_main.csv"), index=False)
    assert df.offspec_to_reuse.sum() == 0 and df.offspec_to_cooling.sum() == 0
    assert df.gate_mismatch.sum() == 0
    print(f"gate inside the benchmark: {int(df[df.policy=='Greedy'].gate_rejections.sum())} "
          f"batches rejected over 250 runs; off-spec routed to reuse = 0; mismatches = 0")
    md, tex = fmt_tables(sm, "main")
    print("\nMarkdown table:\n" + md)
    print("\nLaTeX table body (table_main.tex):\n" + tex)
    red = sm.set_index("policy").reduction_vs_greedy_pct["ATHAR VI"]
    print(f"\nATHAR VI cooling-shortage reduction vs Greedy = {red:.1f}% "
          f"(target >= {C.TARGET_REDUCTION_PCT:.0f}%): "
          f"{'MET' if red >= C.TARGET_REDUCTION_PCT else 'NOT MET'}")
    stats_tests(df)
    dc = difficult_case(pols, patterns)
    fa = failure_analysis(pols, df)
    sens = sensitivity(pols)
    make_figure(sm, dc)
    print(f"\nTotal wall time {time.perf_counter() - t_all:.1f}s. Outputs in {OUT}")
    return gate, vi_info, sm, dc, fa, sens


if __name__ == "__main__":
    sys.exit(0 if main() else 1)
