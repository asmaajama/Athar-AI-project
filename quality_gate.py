"""Stage 1: rule-based (knowledge-based) quality gate with traceable rules."""
import numpy as np

import config as C

LABELS = ("Rejected", "Urban-reuse-only", "Cooling-eligible")
ROUTE = {  # where each label may go; Rejected never reaches any reuse
    "Rejected": "sewer/discharge",
    "Urban-reuse-only": "urban demand, surplus to urban-grade compartment",
    "Cooling-eligible": "Stage-2 MDP (cooling / urban / cooling-grade storage)",
}


def _violations(r, lim, tag):
    v = []
    if r["ph"] < lim["ph_min"]:
        v.append(f"pH {r['ph']:.2f} < {tag}.ph_min {lim['ph_min']}")
    if r["ph"] > lim["ph_max"]:
        v.append(f"pH {r['ph']:.2f} > {tag}.ph_max {lim['ph_max']}")
    if r["turbidity"] > lim["turbidity_max"]:
        v.append(f"turbidity {r['turbidity']:.2f} NTU > {tag}.turbidity_max {lim['turbidity_max']}")
    if r["ecoli"] > lim["ecoli_max"]:
        v.append(f"E.coli {r['ecoli']:.0f} > {tag}.ecoli_max {lim['ecoli_max']}")
    return v


def classify(r):
    """Return (label, rule_string) for one reading dict {turbidity, ph, ecoli}."""
    v = _violations(r, C.URBAN_LIMITS, "URBAN")
    if v:
        return "Rejected", "R1: IF any urban limit violated THEN Rejected [" + "; ".join(v) + "]"
    v = _violations(r, C.COOLING_LIMITS, "COOLING")
    if v:
        return "Urban-reuse-only", ("R2: IF all urban limits met AND a cooling limit violated "
                                    "THEN Urban-reuse-only [" + "; ".join(v) + "]")
    return "Cooling-eligible", "R3: IF all cooling limits met THEN Cooling-eligible"


def sample_reading(rng, label):
    """Draw a simulated reading that truly belongs to `label` (ground truth)."""
    U, K = C.URBAN_LIMITS, C.COOLING_LIMITS
    if label == "Cooling-eligible":
        return {"turbidity": rng.uniform(0.1, K["turbidity_max"]),
                "ph": rng.uniform(K["ph_min"], K["ph_max"]),
                "ecoli": float(rng.integers(0, int(K["ecoli_max"]) + 1))}
    if label == "Urban-reuse-only":
        r = {"turbidity": rng.uniform(0.1, K["turbidity_max"]),
             "ph": rng.uniform(K["ph_min"], K["ph_max"]),
             "ecoli": float(rng.integers(0, int(K["ecoli_max"]) + 1))}
        which = rng.integers(0, 3)  # break exactly one cooling limit, stay urban-legal
        if which == 0:
            r["turbidity"] = rng.uniform(K["turbidity_max"] + 0.01, U["turbidity_max"])
        elif which == 1:
            r["ph"] = (rng.uniform(U["ph_min"], K["ph_min"] - 0.01) if rng.random() < 0.5
                       else rng.uniform(K["ph_max"] + 0.01, U["ph_max"]))
        else:
            r["ecoli"] = float(rng.integers(int(K["ecoli_max"]) + 1, int(U["ecoli_max"]) + 1))
        return r
    # Rejected (off-spec): break one or more urban limits
    r = sample_reading(rng, "Cooling-eligible")
    for which in rng.permutation(3)[: rng.integers(1, 4)]:
        if which == 0:
            r["turbidity"] = rng.uniform(U["turbidity_max"] + 0.01, 30.0)
        elif which == 1:
            r["ph"] = (rng.uniform(4.0, U["ph_min"] - 0.01) if rng.random() < 0.5
                       else rng.uniform(U["ph_max"] + 0.01, 10.5))
        else:
            r["ecoli"] = float(rng.integers(int(U["ecoli_max"]) + 1, 5000))
    return r


def boundary_readings():
    """Readings exactly on each threshold (inclusive limits are legal)."""
    U, K = C.URBAN_LIMITS, C.COOLING_LIMITS
    base = {"turbidity": 1.0, "ph": 7.0, "ecoli": 0.0}
    return [
        (dict(base, turbidity=K["turbidity_max"]), "Cooling-eligible"),
        (dict(base, ph=K["ph_min"]), "Cooling-eligible"),
        (dict(base, ph=K["ph_max"]), "Cooling-eligible"),
        (dict(base, ecoli=K["ecoli_max"]), "Cooling-eligible"),
        (dict(base, turbidity=U["turbidity_max"]), "Urban-reuse-only"),
        (dict(base, ph=U["ph_min"]), "Urban-reuse-only"),
        (dict(base, ph=U["ph_max"]), "Urban-reuse-only"),
        (dict(base, ecoli=U["ecoli_max"]), "Urban-reuse-only"),
        (dict(base, turbidity=U["turbidity_max"] + 0.01), "Rejected"),
        (dict(base, ph=U["ph_max"] + 0.01), "Rejected"),
    ]


def run_gate_test():
    """200 readings, exactly 50 off-spec (Rejected ground truth)."""
    rng = np.random.default_rng(C.GATE_TEST_SEED)
    n, n_off = C.GATE_TEST_N, C.GATE_TEST_OFFSPEC
    cases = boundary_readings()                      # 8 in-spec + 2 off-spec
    n_off_left = n_off - sum(1 for _, t in cases if t == "Rejected")
    n_in_left = n - n_off - sum(1 for _, t in cases if t != "Rejected")
    for _ in range(n_off_left):
        cases.append((sample_reading(rng, "Rejected"), "Rejected"))
    for i in range(n_in_left):  # split in-spec between the two reuse grades
        t = "Cooling-eligible" if i % 3 else "Urban-reuse-only"
        cases.append((sample_reading(rng, t), t))
    rows = []
    for k, (r, truth) in enumerate(cases):
        label, rule = classify(r)
        rows.append({"id": k, **r, "truth": truth, "label": label,
                     "route": ROUTE[label], "rule": rule})
    agree = sum(r["truth"] == r["label"] for r in rows)
    offspec_to_reuse = sum(r["truth"] == "Rejected" and r["label"] != "Rejected" for r in rows)
    counts = {lab: sum(r["truth"] == lab for r in rows) for lab in LABELS}
    assert len(rows) == n and counts["Rejected"] == n_off
    return rows, agree, offspec_to_reuse, counts
