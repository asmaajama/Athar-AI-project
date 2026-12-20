"""
ATHAR v2 urban extension.

Item 1  Urban-only water is now DELIVERED to urban demand (it was only counted before).
Item 2  A separate urban-grade tank (capacity 2 units = 20 m3) holds urban-only water.
        It never supplies cooling and never mixes with the cooling-grade tank.
Item 3  Expanded MDP: the urban tank level Ut in {0,1,2} is a state variable and the
        action gains y = urban-grade units sent to urban demand. Value iteration is kept.

Two ways to run the urban tank:
  mode="rule": Report 1 / Report 3 design. A fixed rule serves urban demand from the
               urban tank first; the 108-state MDP (or a baseline) then sees the
               residual urban demand.
  mode="mdp" : the 324-state MDP decides y itself, together with (xc, xu, xs).
"""
import itertools
import math
import time
from math import comb

import numpy as np

import config as C
import mdp as M
import quality_gate as G
import simulator as SIM

U = C.UNIT_M3
UT_LEVELS = [0, 1, 2]
UT_CAP = 2                                   # units (= C.URBAN_TANK_CAP_M3 / U)
assert UT_CAP * U == C.URBAN_TANK_CAP_M3
# expected urban-only inflow per step, in units: batches x P(urban-only) x mean volume
Q_ARRIVE = C.BATCHES_PER_STEP * C.OFFSPEC_PROB["Urban-reuse-only"] * 0.4   # = 0.192

STATES2 = list(itertools.product(C.COOLING_LEVELS, C.URBAN_LEVELS, C.STORAGE_LEVELS,
                                 C.SUPPLY_LEVELS, UT_LEVELS, C.PERIODS))
S2_INDEX = {s: i for i, s in enumerate(STATES2)}
ACTIONS2 = [a + (y,) for a in M.ACTIONS for y in range(UT_CAP + 1)]
assert len(STATES2) == 324 and len(ACTIONS2) == 168


def feasible2(s, a):
    c, u, st, sup, ut, _ = s
    xc, xu, xs, y = a
    return (xc + xu + xs <= st + sup and xc <= c and xu + y <= u and xs <= C.STORAGE_CAP
            and y <= ut)


FEASIBLE2 = {s: [a for a in ACTIONS2 if feasible2(s, a)] for s in STATES2}


def reward2(s, a, W=None):
    """Same reward as the 108-state model (same weights, same double count), with the
    urban-grade delivery y counted like any other delivered unit."""
    W = W or C.REWARD
    c, u, st, sup, ut, _ = s
    xc, xu, xs, y = a
    p = C.P_LOSS
    e = C.ENERGY_PER_UNIT
    kc, ku = C.SHORTAGE_RATIO
    met = xc + xu + y
    discharged = st + sup - (xc + xu + xs)
    losses = discharged + xs * p + (ut - y) * p          # urban tank also loses p per step
    energy = e["cooling"] * xc + e["urban"] * (xu + y) + e["storage"] * xs
    return (W["w_m"] * met + W["w_d"] * met + W["w_b"] * xs * (1 - p)
            - W["lam"] * (kc * (c - xc) + ku * (u - xu - y))
            - W["w_e"] * energy - W["w_l"] * losses)


def _binom(n, p_keep):
    return {k: comb(n, k) * p_keep ** k * (1 - p_keep) ** (n - k) for k in range(n + 1)}


def build_model2(W=None, p_loss=None):
    p_loss = C.P_LOSS if p_loss is None else p_loss
    nS, nA = len(STATES2), len(ACTIONS2)
    R = np.full((nS, nA), -np.inf)
    P = np.zeros((nS, nA, nS))
    for i, s in enumerate(STATES2):
        c, u, st, sup, ut, per = s
        nper = "Night" if per == "Day" else "Day"
        pc = M._chain("cooling", per, c, C.COOLING_LEVELS)
        pu = M._chain("urban", per, u, C.URBAN_LEVELS)
        ps = M._chain("supply", per, sup, C.SUPPLY_LEVELS)
        for a in FEASIBLE2[s]:
            j = ACTIONS2.index(a)
            R[i, j] = reward2(s, a, W)
            pst = _binom(a[2], 1 - p_loss)
            # urban tank: survivors of (ut - y), plus one arriving unit w.p. Q_ARRIVE
            put = {}
            for k, q in _binom(ut - a[3], 1 - p_loss).items():
                for arr, qa in ((0, 1 - Q_ARRIVE), (1, Q_ARRIVE)):
                    n = min(UT_CAP, k + arr)
                    put[n] = put.get(n, 0) + q * qa
            for ic, nc in enumerate(C.COOLING_LEVELS):
                for iu, nu in enumerate(C.URBAN_LEVELS):
                    for isp, nsup in enumerate(C.SUPPLY_LEVELS):
                        base = pc[ic] * pu[iu] * ps[isp]
                        if base == 0:
                            continue
                        for nst, q1 in pst.items():
                            for nut, q2 in put.items():
                                P[i, j, S2_INDEX[(nc, nu, nst, nsup, nut, nper)]] += base * q1 * q2
    assert np.allclose(P[np.isfinite(R)].sum(axis=1), 1.0)
    return R, P


def table_policy2(pi):
    return lambda s: ACTIONS2[pi[S2_INDEX[s]]]


# ---------------------------------------------------------------------------
# simulator with urban-only delivery and the urban-grade tank
# ---------------------------------------------------------------------------
def simulate2(policy, cond, mode, log=False):
    """mode='rule': policy is a 108-state policy (5-tuple state -> 3-tuple action);
       mode='mdp' : policy is a 324-state policy (6-tuple state -> 4-tuple action)."""
    T = C.HORIZON
    B = cond["B0"]                       # cooling-grade tank (m3)
    Bu = 0.0                             # urban-grade tank (m3), starts empty
    capU = C.URBAN_TANK_CAP_M3
    tot = dict(Dc=0, Du=0, unmet_c=0, unmet_u=0, del_c=0, del_u=0, del_uo=0, supply=0,
               discharged=0, st_loss=0, kwh=0, rejected=0, uo_in=0, uo_overflow=0,
               uo_loss=0, offspec_to_reuse=0, offspec_to_cooling=0)
    tot["supply"] = cond["B0"]
    steps = []
    k = C.KWH_PER_M3
    for t in range(T):
        # Stage 1: gate EVERY batch (shared with simulator.py)
        S, uo_new = SIM.gate_step(cond["batches"][t], tot)
        tot["uo_in"] += uo_new
        Dc, Du = cond["Dc"][t], cond["Du"][t]
        cl, sl = SIM.to_level(Dc, C.COOLING_LEVELS), SIM.to_level(S, C.SUPPLY_LEVELS)
        bl = SIM.to_level(B, C.STORAGE_LEVELS)
        if mode == "rule":
            uo, Bu, ovf = SIM.urban_rule(uo_new, Du, Bu, capU)   # fixed urban rule
            tot["uo_overflow"] += ovf
            Du_res = Du - uo
            s = (cl, SIM.to_level(Du_res, C.URBAN_LEVELS), bl, sl, cond["period"][t])
            a = policy(s)
            xc, xu, xs = a
        else:
            # urban-only water serves urban demand first, leftover to the urban tank;
            # the MDP then decides how much the tank releases (y)
            direct = min(uo_new, Du); left = uo_new - direct
            add = min(left, capU - Bu); Bu += add; tot["uo_overflow"] += left - add
            s = (cl, SIM.to_level(Du - direct, C.URBAN_LEVELS), bl, sl,
                 SIM.to_level(Bu, UT_LEVELS), cond["period"][t])
            a = policy(s)
            xc, xu, xs, y = a
            rel = min(y * U, Bu, Du - direct); Bu -= rel
            uo = direct + rel
            Du_res = Du - uo
        avail = B + S
        dc = min(xc * U, Dc, avail); avail -= dc
        du = min(xu * U, Du_res, avail); avail -= du
        store = min(xs * U, avail, C.STORAGE_CAP * U); avail -= store
        loss = store * cond["lossfrac"][t]
        uloss = Bu * cond["lossfrac"][t]               # same loss draw for both tanks
        tot["kwh"] += k["cooling"] * dc + k["urban"] * (du + uo) + k["storage"] * store
        tot["Dc"] += Dc; tot["Du"] += Du
        tot["del_c"] += dc; tot["del_u"] += du; tot["del_uo"] += uo
        tot["unmet_c"] += Dc - dc; tot["unmet_u"] += Du - du - uo
        tot["supply"] += S; tot["discharged"] += avail; tot["st_loss"] += loss
        tot["uo_loss"] += uloss
        if log:
            steps.append(dict(t=t, state=s, action=a, Dc=Dc, Du=Du, S=S, B=B, Bu=Bu + uo,
                              to_cooling=dc, to_urban_cg=du, to_urban_uo=uo, to_storage=store,
                              unmet_cooling=Dc - dc, unmet_urban=Du - du - uo))
        B = store - loss
        Bu -= uloss
    # water balance (m3): everything that entered = everything that left or is still stored
    bal = (tot["supply"] + tot["uo_in"]
           - (tot["del_c"] + tot["del_u"] + tot["del_uo"] + tot["discharged"] + tot["st_loss"]
              + tot["uo_loss"] + tot["uo_overflow"] + B + Bu))
    return {
        "balance_error_m3": bal,
        "unmet_cooling_pct": 100 * tot["unmet_c"] / tot["Dc"],
        "unmet_urban_pct": 100 * tot["unmet_u"] / tot["Du"],
        "unmet_cooling_m3": tot["unmet_c"],
        "unmet_urban_m3": tot["unmet_u"],
        "urban_from_cooling_grade_m3": tot["del_u"],
        "urban_from_urban_tank_m3": tot["del_uo"],
        "urban_only_in_m3": tot["uo_in"],
        "urban_only_used_pct": 100 * tot["del_uo"] / tot["uo_in"] if tot["uo_in"] else np.nan,
        "urban_tank_overflow_m3": tot["uo_overflow"],
        "urban_tank_loss_m3": tot["uo_loss"],
        "desal_displaced_m3": tot["del_c"] + tot["del_u"] + tot["del_uo"],
        "cooling_grade_utilization_pct": 100 * (tot["del_c"] + tot["del_u"]) / tot["supply"],
        "energy_kwh": tot["kwh"],
        "losses_m3": tot["discharged"] + tot["st_loss"] + tot["uo_loss"] + tot["uo_overflow"],
        "offspec_to_reuse": tot["offspec_to_reuse"],
        "offspec_to_cooling": tot["offspec_to_cooling"],
    }, steps
