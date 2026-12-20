"""ATHAR Saudi-inspired scenarios (point 6). Builds on urban_ext (items 1-2, rule mode).

Sources (see README_saudi.md):
  Riyadh climate: day max / night min Jan 20/8 C, Jul-Aug 43/27 C (weather2travel, CRU/Met Office normals);
                  monthly mean 14.6 C (Jan) to 37.0 C (Aug) (JMA normals, station 40438).
  Household water: 250 L/person/day design value (MEWA Guidelines for Greywater Reuse).
  Greywater share: 55% of daily consumption (MEWA Guidelines for Greywater Reuse).
  Storage limit:  treated greywater must not be stored for more than 24 h (MEWA guideline).
  DC cooling:     1.8 L on-site water per kWh of site energy (Shehabi et al., LBNL-1005775, 2016).
  Irrigation:     Riyadh ET0 about 7.4 mm/day annual mean, highest in Jun-Aug (Alazba et al., Water 2025).
"""
import copy, os
import numpy as np, pandas as pd
from scipy import stats
import config as C, mdp as M, policies as POL, simulator as SIM, quality_gate as G, urban_ext as X

U = C.UNIT_M3
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "outputs_saudi"); os.makedirs(OUT, exist_ok=True)
MAX_AGE = 2   # MEWA 24 h limit = 2 steps of 12 h

# ---- site sizing: computed from the SIMULATED nominal volumes (all batches gated) ---------
# Per 12 h step: total greywater inflow (cooling-eligible + urban-only + rejected), cooling demand
# and urban demand, averaged over the 250 nominal runs. Then
#   residents   = greywater per day / (250 L/person/day x 55% greywater)        [MEWA]
#   DC energy   = cooling water per day / 1.8 m3 per MWh                        [Shehabi et al.]
#   urban demand per day is the model's ASSUMED urban level scale (Reports 1, 3); it is NOT derived
#   from ET0 and is not converted to a landscape area (ET0 is not actual irrigation demand).
#   Test 5 checks urban demand at 0.5x and 1.5x of this value.
def site_sizing():
    pats = [SIM.make_pattern(p) for p in range(C.N_PATTERNS)]
    conds = [SIM.make_conditions(pats[p], p, k, sd) for p in range(C.N_PATTERNS)
             for k in range(len(C.START_STORAGE_PCT)) for sd in C.SEEDS]
    ms = [SIM.simulate(POL.greedy, c)[0] for c in conds]          # volumes do not depend on the policy
    n = len(conds) * C.HORIZON
    avg = lambda k: float(sum(m[k] for m in ms) / n)               # m3 per 12 h step
    inflow, cg = avg("inflow_m3"), avg("cooling_grade_in_m3")
    uo, rj = avg("urban_only_in_m3"), avg("rejected_m3")
    dc, du = avg("cooling_demand_m3"), avg("urban_demand_m3")
    return {
        "greywater_m3_per_day": round(2 * inflow, 1),
        "share_cooling_urban_rejected_pct": (round(100 * cg / inflow, 1), round(100 * uo / inflow, 1),
                                             round(100 * rj / inflow, 1)),
        "residents": round(2 * inflow * 1000 / (250 * 0.55)),
        "dc_cooling_m3_per_day": round(2 * dc, 1),
        "dc_site_MWh_per_day": round(2 * dc / 1.8, 1),
        "dc_MW": round(2 * dc / 1.8 / 24, 2),
        "urban_demand_m3_per_day": round(2 * du, 1),
        "supply_over_demand_pct": round(100 * (cg + uo) / (dc + du), 1),
    }


# ---- seasonal chains [ASSUMED shapes, directions from the sources above] -----------------
SUMMER = copy.deepcopy(C.CHAINS)
SUMMER["cooling"]["Day"] = [[0.30, 0.50, 0.20], [0.10, 0.50, 0.40], [0.05, 0.25, 0.70]]  # nights stay hot: July daily minimum 30-35 C in eastern Arabia (Patlakas et al. 2019, cited in report); Riyadh ~27 C (check only)
SUMMER["cooling"]["Night"] = [[0.10, 0.40, 0.50], [0.05, 0.30, 0.65], [0.00, 0.20, 0.80]]  # days 43 C
SUMMER["urban"]["Day"] = [[0.40, 0.60], [0.20, 0.80]]       # high ET0 all day
SUMMER["urban"]["Night"] = [[0.30, 0.70], [0.15, 0.85]]
WINTER = copy.deepcopy(C.CHAINS)
WINTER["cooling"]["Day"] = [[0.90, 0.10, 0.00], [0.70, 0.30, 0.00], [0.40, 0.50, 0.10]]  # nights 8 C: free cooling
WINTER["cooling"]["Night"] = [[0.60, 0.35, 0.05], [0.40, 0.50, 0.10], [0.30, 0.50, 0.20]]  # days 20 C
WINTER["urban"]["Day"] = [[0.90, 0.10], [0.80, 0.20]]       # low ET0
WINTER["urban"]["Night"] = [[0.70, 0.30], [0.50, 0.50]]
SEASONS = {"Nominal (annual)": C.CHAINS, "Saudi summer (Jun-Aug)": SUMMER, "Saudi winter (Dec-Feb)": WINTER}


def means(ch):
    out = {}
    for var, lv in [("cooling", [1, 2, 3]), ("urban", [1, 2]), ("supply", [1, 2, 3])]:
        D, N = np.array(ch[var]["Day"]), np.array(ch[var]["Night"])
        w, v = np.linalg.eig((D @ N).T); p = np.real(v[:, np.argmax(np.real(w))]); p /= p.sum()
        out[var] = round(float((p @ lv + (p @ D) @ lv) / 2), 2)
    return out


def solve(ch):
    orig = C.CHAINS; C.CHAINS = ch
    try:
        R, P = M.build_model(); V, pi, log = M.value_iteration(R, P); _, pi0, _ = M.value_iteration(R, P, gamma=0.0)
    finally:
        C.CHAINS = orig
    return pi, pi0, log


# ---- simulator: rule mode (items 1-2) + MEWA 24 h storage limit (FIFO ages) -------------
def _take(pieces, amount):
    """Withdraw `amount` oldest-first from [[vol, age], ...]; returns amount taken."""
    got = 0.0
    for p in sorted(pieces, key=lambda q: -q[1]):
        d = min(p[0], amount - got); p[0] -= d; got += d
        if got >= amount - 1e-12: break
    pieces[:] = [p for p in pieces if p[0] > 1e-12]
    return got


def simulate_sa(policy, cond, age_limit=True):
    T = C.HORIZON
    tank = [[cond["B0"], 1]] if cond["B0"] > 0 else []          # cooling-grade pieces [vol, age]
    utank = []                                                  # urban-grade pieces
    capU = C.URBAN_TANK_CAP_M3
    t_ = dict(Dc=0, Du=0, uc=0, uu=0, dc=0, du=0, uo=0, expired=0, disc=0, loss=0, kwh=0, uo_in=0, off=0, s_in=0)
    k = C.KWH_PER_M3
    for t in range(T):
        g = {}
        S, uo_new = SIM.gate_step(cond["batches"][t], g)          # gate EVERY batch
        t_["off"] += g.get("offspec_to_reuse", 0); t_["uo_in"] += uo_new; t_["s_in"] += S
        Dc, Du = cond["Dc"][t], cond["Du"][t]
        # fixed urban rule: urban-only water serves urban demand first, leftover stored
        direct = min(uo_new, Du); left = uo_new - direct
        add = min(left, capU - sum(p[0] for p in utank)); t_["disc"] += left - add
        if add > 0: utank.append([add, 0])
        uo = direct + _take(utank, min(sum(p[0] for p in utank), Du - direct))
        B = sum(p[0] for p in tank)
        s = (SIM.to_level(Dc, C.COOLING_LEVELS), SIM.to_level(Du - uo, C.URBAN_LEVELS),
             SIM.to_level(B, C.STORAGE_LEVELS), SIM.to_level(S, C.SUPPLY_LEVELS), cond["period"][t])
        xc, xu, xs = policy(s)
        pieces = tank + [[S, 0]]
        avail = B + S
        dc = _take(pieces, min(xc * U, Dc, avail)); avail -= dc
        du = _take(pieces, min(xu * U, Du - uo, avail)); avail -= du
        # store newest water first; water already 24 h old cannot be stored again
        room = min(xs * U, C.STORAGE_CAP * U); new = []
        for p in sorted(pieces, key=lambda q: q[1]):
            if age_limit and p[1] >= MAX_AGE:
                t_["expired"] += p[0]; continue
            d = min(p[0], room); room -= d
            if d > 0: new.append([d, p[1] + 1])
            t_["disc"] += p[0] - d
        lf = cond["lossfrac"][t]
        stored = sum(p[0] for p in new)
        t_["loss"] += stored * lf + sum(p[0] for p in utank) * lf
        tank = [[p[0] * (1 - lf), p[1]] for p in new]
        nu = []
        for p in utank:
            if age_limit and p[1] + 1 > MAX_AGE: t_["expired"] += p[0] * (1 - lf)
            else: nu.append([p[0] * (1 - lf), p[1] + 1])
        utank = nu
        t_["kwh"] += k["cooling"] * dc + k["urban"] * (du + uo) + k["storage"] * stored
        t_["Dc"] += Dc; t_["Du"] += Du; t_["dc"] += dc; t_["du"] += du; t_["uo"] += uo
        t_["uc"] += Dc - dc; t_["uu"] += Du - du - uo
    final = sum(p[0] for p in tank) + sum(p[0] for p in utank)
    bal = (cond["B0"] + t_["s_in"] + t_["uo_in"]
           - (t_["dc"] + t_["du"] + t_["uo"] + t_["disc"] + t_["loss"] + t_["expired"] + final))
    return {"balance_error_m3": bal, "unmet_cooling_pct": 100 * t_["uc"] / t_["Dc"], "unmet_urban_pct": 100 * t_["uu"] / t_["Du"],
            "unmet_cooling_m3": t_["uc"], "unmet_urban_m3": t_["uu"], "expired_24h_m3": t_["expired"], "urban_tank_used_m3": t_["uo"],
            "urban_only_in_m3": t_["uo_in"], "losses_m3": t_["disc"] + t_["loss"] + t_["expired"],
            "energy_kwh": t_["kwh"], "offspec_to_reuse": t_["off"]}


def ci(x):
    h = stats.t.ppf(0.975, len(x) - 1) * x.std(ddof=1) / np.sqrt(len(x)); return x.mean(), h


def main():
    SITE = site_sizing()
    print("Site implied by the nominal annual averages:", SITE)
    pi_nom, pi0_nom, _ = solve(C.CHAINS)
    rows, lines = [], []
    for sname, ch in SEASONS.items():
        pi, pi0, log = solve(ch)
        lines.append(f"\n=== {sname}: mean levels {means(ch)}; VI {log['sweeps']} sweeps, "
                     f"{int((pi != pi_nom).sum())} of 108 states differ from the nominal policy")
        pols = {"VI (season-solved)": POL.table_policy(pi), "VI (nominal, not re-solved)": POL.table_policy(pi_nom),
                "Myopic (season)": POL.table_policy(pi0), "Greedy": POL.greedy, "Fixed-reserve": POL.fixed_reserve}
        pats = [SIM.make_pattern(p, ch) for p in range(C.N_PATTERNS)]
        conds = [SIM.make_conditions(pats[p], p, k, sd) for p in range(C.N_PATTERNS)
                 for k in range(len(C.START_STORAGE_PCT)) for sd in C.SEEDS]
        res = {}
        for pn, pol in pols.items():
            ms = [simulate_sa(pol, c) for c in conds]
            res[pn] = pd.DataFrame(ms)
            for i, m in enumerate(ms): rows.append({"season": sname, "policy": pn, "run": i, **m})
        res["VI, no 24 h limit"] = pd.DataFrame([simulate_sa(POL.table_policy(pi), c, age_limit=False) for c in conds])
        g = res["Greedy"]["unmet_cooling_pct"].values
        for pn, d in res.items():
            x = d["unmet_cooling_pct"].values; mu, h = ci(x); mu_u, hu = ci(d["unmet_urban_pct"].values)
            red = 100 * (g.mean() - x.mean()) / g.mean()
            extra = ""
            if pn != "Greedy":
                diff = g - x; md, hd = ci(diff); w = stats.wilcoxon(x, g) if (x != g).any() else None
                extra = (f" | vs greedy {red:5.1f}%, paired diff {md:.2f} pp [{md-hd:.2f}, {md+hd:.2f}], "
                         f"better {int((x < g - 1e-9).sum())}/250, Wilcoxon p={w.pvalue:.1e}" if w else "")
            lines.append(f"{pn:28s} cooling {mu:6.2f}% ±{h:.2f}  urban {mu_u:6.2f}% ±{hu:.2f}  "
                         f"expired {d['expired_24h_m3'].mean():5.1f} m3{extra}")
    txt = "\n".join(lines); print(txt)
    pd.DataFrame(rows).to_csv(os.path.join(OUT, "saudi_runs.csv"), index=False)
    open(os.path.join(OUT, "saudi_output.txt"), "w").write(f"Site: {SITE}\n{txt}\n")


if __name__ == "__main__":
    main()
