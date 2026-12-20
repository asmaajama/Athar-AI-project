"""Stage 2: the finite 108-state MDP and value iteration."""
import itertools
import time
from math import comb

import numpy as np

import config as C

# ----- state and action spaces --------------------------------------------
STATES = list(itertools.product(C.COOLING_LEVELS, C.URBAN_LEVELS, C.STORAGE_LEVELS,
                                C.SUPPLY_LEVELS, C.PERIODS))
S_INDEX = {s: i for i, s in enumerate(STATES)}
ACTIONS = [a for a in itertools.product(range(C.MAX_ACTION_TOTAL + 1), repeat=3)
           if sum(a) <= C.MAX_ACTION_TOTAL]
assert len(STATES) == 108 and len(ACTIONS) == 56


def feasible(s, a):
    c, u, st, sup, _ = s
    xc, xu, xs = a
    return (xc + xu + xs <= st + sup and xc <= c and xu <= u and xs <= C.STORAGE_CAP)


FEASIBLE = {s: [a for a in ACTIONS if feasible(s, a)] for s in STATES}


# ----- reward --------------------------------------------------------------
def reward_terms(s, a):
    """All quantities in water units (expected values given s, a)."""
    c, u, st, sup, _ = s
    xc, xu, xs = a
    p = C.P_LOSS
    discharged = st + sup - (xc + xu + xs)
    e = C.ENERGY_PER_UNIT
    return {
        "demand_met": xc + xu,
        "desal_displaced": xc + xu,          # each reused unit replaces one desalinated unit
        "reserve_kept": xs * (1 - p),
        "unmet_cooling": c - xc,
        "unmet_urban": u - xu,
        "energy": e["cooling"] * xc + e["urban"] * xu + e["storage"] * xs,
        "losses": discharged + xs * p,
    }


def reward(s, a, W=None):
    W = W or C.REWARD
    t = reward_terms(s, a)
    kc, ku = C.SHORTAGE_RATIO
    return (W["w_m"] * t["demand_met"] + W["w_d"] * t["desal_displaced"]
            + W["w_b"] * t["reserve_kept"]
            - W["lam"] * (kc * t["unmet_cooling"] + ku * t["unmet_urban"])
            - W["w_e"] * t["energy"] - W["w_l"] * t["losses"])


# ----- transitions ----------------------------------------------------------
def _chain(var, period, level, levels):
    return np.array(C.CHAINS[var][period][levels.index(level)])


def next_distribution(s, a, p_loss=None):
    """Return list of (next_state_index, prob). Product of the 4 independent parts."""
    p_loss = C.P_LOSS if p_loss is None else p_loss
    c, u, st, sup, per = s
    nper = "Night" if per == "Day" else "Day"                       # (i) deterministic
    pc = _chain("cooling", per, c, C.COOLING_LEVELS)                 # (ii) Markov chains
    pu = _chain("urban", per, u, C.URBAN_LEVELS)
    ps = _chain("supply", per, sup, C.SUPPLY_LEVELS)
    xs = a[2]                                                        # (iii) binomial losses
    pst = {k: comb(xs, k) * (1 - p_loss) ** k * p_loss ** (xs - k) for k in range(xs + 1)}
    out = []
    for i, nc in enumerate(C.COOLING_LEVELS):
        for j, nu in enumerate(C.URBAN_LEVELS):
            for k, nsup in enumerate(C.SUPPLY_LEVELS):
                base = pc[i] * pu[j] * ps[k]
                if base == 0:
                    continue
                for nst, q in pst.items():                           # (iv) product
                    out.append((S_INDEX[(nc, nu, nst, nsup, nper)], base * q))
    return out


def build_model(W=None, p_loss=None):
    """Dense arrays: R[s, a] and P[s, a, s'] (infeasible actions get -inf)."""
    nS, nA = len(STATES), len(ACTIONS)
    R = np.full((nS, nA), -np.inf)
    P = np.zeros((nS, nA, nS))
    for i, s in enumerate(STATES):
        for a in FEASIBLE[s]:
            j = ACTIONS.index(a)
            R[i, j] = reward(s, a, W)
            for ns, q in next_distribution(s, a, p_loss):
                P[i, j, ns] += q
    assert np.allclose(P[np.isfinite(R)].sum(axis=1), 1.0)
    return R, P


def value_iteration(R, P, gamma=C.GAMMA, eps=C.EPSILON, max_iter=C.MAX_ITER):
    """Bellman updates from V0 = 0. Returns V, greedy policy (action idx), log."""
    t0 = time.perf_counter()
    V = np.zeros(R.shape[0])
    deltas = []
    for _ in range(max_iter):
        Q = R + gamma * P @ V              # (nS, nA)
        V_new = Q.max(axis=1)
        delta = float(np.max(np.abs(V_new - V)))
        V = V_new
        deltas.append(delta)
        if delta < eps:
            break
    Q = R + gamma * P @ V
    pi = Q.argmax(axis=1)                  # ties -> lowest action index (deterministic)
    log = {"sweeps": len(deltas), "final_delta": deltas[-1], "converged": deltas[-1] < eps,
           "deltas": deltas, "seconds": time.perf_counter() - t0}
    return V, pi, log
