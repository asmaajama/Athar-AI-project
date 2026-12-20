"""Allocation policies. All return an action from the same feasible set A(s)."""
import config as C
from mdp import ACTIONS, FEASIBLE, S_INDEX


def greedy(s):
    """Serve the larger demand first (ties -> cooling), then the other, store the rest."""
    c, u, st, sup, _ = s
    avail = st + sup
    if c >= u:
        xc = min(c, avail); xu = min(u, avail - xc)
    else:
        xu = min(u, avail); xc = min(c, avail - xu)
    xs = min(C.STORAGE_CAP, avail - xc - xu)
    return (xc, xu, xs)


def fixed_reserve(s, reserve=1):
    """Keep `reserve` unit(s) in the tank if possible, serve cooling then urban with
    the rest; any water still left is also stored (up to capacity), else discharged."""
    c, u, st, sup, _ = s
    avail = st + sup
    keep = min(reserve, avail)
    rest = avail - keep
    xc = min(c, rest); rest -= xc
    xu = min(u, rest); rest -= xu
    xs = min(C.STORAGE_CAP, keep + rest)
    return (xc, xu, xs)


def table_policy(pi):
    """Wrap a value-iteration policy (array of action indices) as s -> action."""
    def act(s):
        return ACTIONS[pi[S_INDEX[s]]]
    return act


def check_feasible(policy):
    for s in FEASIBLE:
        assert policy(s) in FEASIBLE[s], (s, policy(s))
