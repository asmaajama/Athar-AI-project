"""Volume-based (m3) simulator. Policies see discretized states; actions are applied
as volumes, so rounding and noise create model mismatch on purpose."""
import math

import numpy as np

import config as C
import quality_gate as G

U = C.UNIT_M3


def to_level(x_m3, levels):
    """Nearest discrete level; a value exactly halfway rounds DOWN."""
    lvl = math.ceil(x_m3 / U - 0.5)
    return int(min(max(lvl, levels[0]), levels[-1]))


# ----- scenario generation -------------------------------------------------
def make_pattern(p, chains=None):
    """Level sequences for pattern p, sampled from the period-dependent chains."""
    chains = chains or C.CHAINS
    rng = np.random.default_rng(C.PATTERN_SEED_BASE + p)
    per = "Day"
    c = int(rng.choice(C.COOLING_LEVELS)); u = int(rng.choice(C.URBAN_LEVELS))
    s = int(rng.choice(C.SUPPLY_LEVELS))
    out = {"cooling": [], "urban": [], "supply": [], "period": []}
    for _ in range(C.HORIZON):
        out["cooling"].append(c); out["urban"].append(u)
        out["supply"].append(s); out["period"].append(per)
        c = C.COOLING_LEVELS[rng.choice(3, p=chains["cooling"][per][C.COOLING_LEVELS.index(c)])]
        u = C.URBAN_LEVELS[rng.choice(2, p=chains["urban"][per][C.URBAN_LEVELS.index(u)])]
        s = C.SUPPLY_LEVELS[rng.choice(3, p=chains["supply"][per][C.SUPPLY_LEVELS.index(s)])]
        per = "Night" if per == "Day" else "Day"
    return out


def make_conditions(pattern, p, start_idx, seed, p_loss=None, noise_sd=None, urban_scale=1.0):
    """Everything random in one run, drawn ONCE so every policy faces the same world."""
    p_loss = C.P_LOSS if p_loss is None else p_loss
    sd = C.NOISE_SD_UNITS if noise_sd is None else noise_sd
    rng = np.random.default_rng([p, start_idx, seed])
    T = C.HORIZON

    def vol(levels, lo, hi):
        x = (np.array(levels, float) + rng.normal(0, sd, T)) * U
        return np.clip(x, lo * U, hi * U)

    cond = {
        "period": pattern["period"],
        "Dc": vol(pattern["cooling"], 0.6, 3.6),
        # urban_scale: sensitivity test only (Test 5); 1.0 = nominal assumed urban demand
        "Du": vol(pattern["urban"], 0.6, 2.6) * urban_scale,
        "S": vol(pattern["supply"], 0.6, 3.6),
        # stored water lost each step: binomial-like fraction with mean p_loss
        "lossfrac": rng.binomial(20, p_loss, T) / 20.0,
        "B0": C.START_STORAGE_PCT[start_idx] / 100.0 * C.STORAGE_CAP * U,
    }
    # ALL incoming water arrives as batches and every batch passes the gate (Reports 1, 3).
    # Each step BATCHES_PER_STEP batches arrive; their true class follows OFFSPEC_PROB.
    # The cooling-eligible volume of the step, S[t], is split evenly over the step's
    # cooling-eligible batches (one batch if none was drawn), so its average stays as in
    # the model; urban-only and rejected batches arrive on top (nafisa, 2026-12-20).
    batches = []
    probs = C.OFFSPEC_PROB
    for t in range(T):
        step = []
        truths = [rng.choice(list(probs), p=list(probs.values()))
                  for _ in range(C.BATCHES_PER_STEP)]
        n_cool = max(1, sum(tr == "Cooling-eligible" for tr in truths))
        if "Cooling-eligible" not in truths:
            truths.append("Cooling-eligible")
        for truth in truths:
            r = G.sample_reading(rng, truth)
            if truth == "Cooling-eligible":
                v = float(cond["S"][t]) / n_cool
            else:
                v = float(rng.uniform(0.2, 0.6) * U)
            step.append((r, truth, v))
        batches.append(step)
    cond["batches"] = batches
    return cond


# ----- shared Stage 1 and urban rule ------------------------------------------
def gate_step(batches_t, tot):
    """Stage 1: gate EVERY batch of the step and route it by its label only.
    Returns (cooling-eligible volume -> MDP supply, urban-only volume)."""
    S = 0.0; uo_new = 0.0
    for r, truth, v in batches_t:
        label, _ = G.classify(r)
        tot["gated"] = tot.get("gated", 0) + 1
        tot["gate_mismatch"] = tot.get("gate_mismatch", 0) + (label != truth)
        tot["inflow_m3"] = tot.get("inflow_m3", 0) + v
        if label == "Rejected":
            tot["rejected"] = tot.get("rejected", 0) + 1          # -> sewer
            tot["rejected_m3"] = tot.get("rejected_m3", 0) + v
        elif label == "Urban-reuse-only":
            uo_new += v                                            # -> urban, never cooling
        else:
            S += v                                                 # -> Stage 2 supply
        if truth != "Cooling-eligible" and label == "Cooling-eligible":
            tot["offspec_to_cooling"] = tot.get("offspec_to_cooling", 0) + 1
        if truth == "Rejected" and label != "Rejected":
            tot["offspec_to_reuse"] = tot.get("offspec_to_reuse", 0) + 1
    return S, uo_new


def urban_rule(uo_new, Du, Bu, cap=None):
    """Fixed urban rule (Report 3, Sec. 3.1; nafisa 2026-12-20): urban-only water serves
    urban demand first, the leftover is stored in the urban-grade tank (overflow is
    discharged), and the tank then serves any urban demand still unmet.
    Returns (delivered, new Bu, overflow)."""
    cap = C.URBAN_TANK_CAP_M3 if cap is None else cap
    direct = min(uo_new, Du)
    left = uo_new - direct
    add = min(left, cap - Bu); Bu += add
    from_tank = min(Bu, Du - direct); Bu -= from_tank
    return direct + from_tank, Bu, left - add


# ----- one run ---------------------------------------------------------------
def simulate(policy, cond, log=False, urban_tank=True):
    """urban_tank=True (design, Report 3 Sec. 3.1): urban-only water serves urban demand
    first, the leftover goes to a separate urban-grade tank (20 m3) that serves later urban
    demand; the MDP sees the urban demand still unmet. urban_tank=False: urban-only water
    is counted but not delivered (v1, kept only for comparison)."""
    T = C.HORIZON
    B = cond["B0"]
    Bu = 0.0
    tot = dict(Dc=0, Du=0, unmet_c=0, unmet_u=0, del_c=0, del_u=0, supply=0, discharged=0,
               st_loss=0, kwh=0, rejected=0, urban_only_m3=0, offspec_to_reuse=0,
               offspec_to_cooling=0, gate_mismatch=0, deficit_steps=0, deficit_covered=0,
               short_now=0, short_fulltank=0, cap_loss=0,
               uo_in=0, uo_del=0, uo_overflow=0, uo_loss=0, gated=0,
               inflow_m3=0, rejected_m3=0, cg_in=0, stored=0)
    tot["supply"] = cond["B0"]  # initial stored water counts as available water
    steps = []
    for t in range(T):
        # Stage 1: gate EVERY batch; route by label only
        S, uo_new = gate_step(cond["batches"][t], tot)
        tot["cg_in"] += S
        tot["urban_only_m3"] += uo_new; tot["uo_in"] += uo_new
        Dc, Du = cond["Dc"][t], cond["Du"][t]
        if urban_tank:                                     # fixed urban rule
            uo, Bu, ovf = urban_rule(uo_new, Du, Bu); tot["uo_overflow"] += ovf
        else:
            uo = 0.0
        Du_res = Du - uo
        # Stage 2: observe discrete state, choose action, apply as volumes
        s = (to_level(Dc, C.COOLING_LEVELS), to_level(Du_res, C.URBAN_LEVELS),
             to_level(B, C.STORAGE_LEVELS), to_level(S, C.SUPPLY_LEVELS), cond["period"][t])
        a = policy(s)
        avail = B + S
        dc = min(a[0] * U, Dc, avail); avail -= dc
        du = min(a[1] * U, Du_res, avail); avail -= du
        store = min(a[2] * U, avail, C.STORAGE_CAP * U); avail -= store
        loss = store * cond["lossfrac"][t]
        k = C.KWH_PER_M3
        uloss = Bu * cond["lossfrac"][t]
        tot["kwh"] += k["cooling"] * dc + k["urban"] * (du + uo) + k["storage"] * store
        tot["Dc"] += Dc; tot["Du"] += Du; tot["del_c"] += dc; tot["del_u"] += du
        tot["unmet_c"] += Dc - dc; tot["unmet_u"] += Du - du - uo
        tot["uo_del"] += uo; tot["uo_loss"] += uloss
        tot["supply"] += S; tot["discharged"] += avail; tot["st_loss"] += loss
        tot["short_now"] += max(0.0, Dc - (B + S))          # no water at all this step
        tot["short_fulltank"] += max(0.0, Dc - (C.STORAGE_CAP * U + S))  # even a full tank fails
        tot["cap_loss"] += max(0.0, Dc - C.COOLING_LEVELS[-1] * U)   # above top level (3 units)
        if Dc > S + 1e-9:                                  # supply alone short for cooling
            tot["deficit_steps"] += 1
            tot["deficit_covered"] += (Dc - dc) < 1e-9
        if log:
            steps.append(dict(t=t, period=s[4], state=s, action=a, Dc=Dc, Du=Du, S=S,
                              B_start=B, to_cooling=dc, to_urban=du, to_storage=store,
                              discharged=avail, unmet_cooling=Dc - dc, unmet_urban=Du - du - uo,
                              urban_tank=Bu + uo, from_urban_tank=uo))
        tot["stored"] += store
        B = store - loss
        Bu -= uloss
    tot["final_B"], tot["final_Bu"] = B, Bu
    return summarize(tot), steps


def summarize(t):
    return {
        "unmet_cooling_pct": 100 * t["unmet_c"] / t["Dc"],
        "unmet_urban_pct": 100 * t["unmet_u"] / t["Du"],
        "unmet_cooling_m3": t["unmet_c"],
        "unmet_urban_m3": t["unmet_u"],
        "desal_displaced_m3": t["del_c"] + t["del_u"] + t["uo_del"],
        "urban_tank_delivered_m3": t["uo_del"], "urban_only_in_m3": t["uo_in"],
        "urban_tank_overflow_m3": t["uo_overflow"],
        "utilization_pct": 100 * (t["del_c"] + t["del_u"]) / t["supply"],
        "gate_rejections": t["rejected"],
        "storage_reliability_pct": (100 * t["deficit_covered"] / t["deficit_steps"]
                                    if t["deficit_steps"] else np.nan),
        "energy_kwh": t["kwh"],
        "losses_m3": t["discharged"] + t["st_loss"] + t["uo_loss"] + t["uo_overflow"],
        "discharged_m3": t["discharged"],
        "storage_loss_m3": t["st_loss"],
        "offspec_to_reuse": t["offspec_to_reuse"],
        "offspec_to_cooling": t["offspec_to_cooling"],
        "gate_mismatch": t["gate_mismatch"],
        "batches_gated": t["gated"],
        "short_now_m3": t["short_now"],
        "short_fulltank_m3": t["short_fulltank"],
        "cap_loss_m3": t["cap_loss"],
        "cooling_demand_m3": t["Dc"],
        "urban_demand_m3": t["Du"],
        # water-balance terms (m3), checked in verify.py
        "inflow_m3": t["inflow_m3"], "rejected_m3": t["rejected_m3"],
        "cooling_grade_in_m3": t["cg_in"], "start_storage_m3": t["supply"] - t["cg_in"],
        "delivered_cooling_m3": t["del_c"], "delivered_urban_cg_m3": t["del_u"],
        "urban_only_overflow_m3": t["uo_overflow"], "urban_tank_loss_m3": t["uo_loss"],
        "stored_m3": t["stored"], "final_storage_m3": t["final_B"], "final_urban_tank_m3": t["final_Bu"],
    }
