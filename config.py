"""
ATHAR configuration: every tunable or assumed parameter lives here.

Labels used below
  [MEWA]    taken from the MEWA Guidelines for Greywater Reuse (2nd ed., 1429 AH).
  [REPORT3] fixed by the design in Report 3 (Sections 3-4).
  [ASSUMED] our own assumption for the simulation; NOT from a standard or from data.
"""

# ---------------------------------------------------------------------------
# Stage 1: quality-gate thresholds
# ---------------------------------------------------------------------------
# The MEWA greywater guideline gives pH 6.0-8.4 for treated greywater. Turbidity
# and E. coli come from MEWA's updated Standards and Specifications for Treated
# Wastewater (2025, Table 8, tertiary class: turbidity <= 5, E. coli <= 10 in 90%
# of samples; Umm Al-Qura no. 5140, 2026). Legionella (<= 1,000/L) is NOT tested.
# (The greywater guideline itself uses TSS <= 10 mg/L, BOD5 <= 10 mg/L, etc.)
URBAN_LIMITS = {
    "ph_min": 6.0,          # [MEWA] pH 6.0-8.4
    "ph_max": 8.4,          # [MEWA]
    "turbidity_max": 5.0,   # [MEWA 2025] NTU, tertiary treated water
    "ecoli_max": 10.0,      # [MEWA 2025] per 100 mL, tertiary (90% of samples)
}
COOLING_LIMITS = {          # [ASSUMED] stricter limits for cooling make-up water
    "ph_min": 6.5,
    "ph_max": 8.0,
    "turbidity_max": 2.0,   # NTU
    "ecoli_max": 2.2,       # CFU/100 mL (stricter than urban)
}

# ---------------------------------------------------------------------------
# Stage 2: MDP structure                                            [REPORT3]
# ---------------------------------------------------------------------------
COOLING_LEVELS = [1, 2, 3]      # Low / Medium / High (units)
URBAN_LEVELS = [1, 2]           # Low / High (units)
STORAGE_LEVELS = [0, 1, 2]      # Low / Medium / High (units), capacity 2
SUPPLY_LEVELS = [1, 2, 3]       # Low / Medium / High (units)
PERIODS = ["Day", "Night"]
STORAGE_CAP = 2
MAX_ACTION_TOTAL = 5            # |A| = 56 triples with total <= 5

GAMMA = 0.9                     # [REPORT3]
EPSILON = 1e-4                  # [REPORT3] stop when max |dV| < epsilon
MAX_ITER = 200                  # [REPORT3]

# ---------------------------------------------------------------------------
# Period-dependent Markov chains                                     [ASSUMED]
# CHAIN[var][period] is the matrix used for the step that LEAVES `period`
# (row = current level index, column = next level index).
# Story: days are hot (cooling demand rises) and greywater inflow is lower;
# nights are cooler and evening showers/laundry raise inflow.
# ---------------------------------------------------------------------------
CHAINS = {
    "cooling": {
        "Day":   [[0.80, 0.20, 0.00],   # Day -> Night: cooling falls
                  [0.50, 0.40, 0.10],
                  [0.20, 0.50, 0.30]],
        "Night": [[0.30, 0.50, 0.20],   # Night -> Day: cooling rises
                  [0.10, 0.50, 0.40],
                  [0.05, 0.25, 0.70]],
    },
    "urban": {
        "Day":   [[0.80, 0.20],
                  [0.60, 0.40]],
        "Night": [[0.40, 0.60],
                  [0.20, 0.80]],
    },
    "supply": {
        "Day":   [[0.30, 0.50, 0.20],   # Day -> Night: inflow rises
                  [0.20, 0.50, 0.30],
                  [0.10, 0.40, 0.50]],
        "Night": [[0.60, 0.30, 0.10],   # Night -> Day: inflow falls
                  [0.40, 0.40, 0.20],
                  [0.30, 0.40, 0.30]],
    },
}
P_LOSS = 0.10                   # [ASSUMED] each stored unit lost w.p. p_loss per step

# ---------------------------------------------------------------------------
# Reward weights. Only the 5:1 cooling:urban shortage ratio is fixed. [REPORT3]
# Everything else is                                                 [ASSUMED]
# ---------------------------------------------------------------------------
REWARD = {
    "w_m": 1.0,     # per unit of demand met
    "w_d": 0.5,     # per unit of desalinated freshwater displaced
    "w_b": 0.2,     # per unit of reserve kept (expected after losses)
    "lam": 1.0,     # shortage weight lambda
    "w_e": 0.1,     # per unit of pumping energy
    "w_l": 0.3,     # per unit lost (stored loss + discharged unused)
}
SHORTAGE_RATIO = (5.0, 1.0)     # [REPORT3] fixed: 5*unmet_cooling + 1*unmet_urban
ENERGY_PER_UNIT = {"cooling": 1.0, "urban": 0.8, "storage": 0.5}   # [ASSUMED] relative

# ---------------------------------------------------------------------------
# Simulator (cubic metres)                                          [ASSUMED]
# ---------------------------------------------------------------------------
UNIT_M3 = 10.0                  # 1 water unit = 10 m3
KWH_PER_M3 = {"cooling": 0.50, "urban": 0.40, "storage": 0.25}
HORIZON = 48                    # steps per scenario (24 days x Day/Night)
NOISE_SD_UNITS = 0.25           # sd of m3 noise around a level, in units
N_PATTERNS = 10                 # [REPORT3]
START_STORAGE_PCT = [0, 25, 50, 75, 100]   # [REPORT3]
SEEDS = [0, 1, 2, 3, 4]         # [REPORT3] 5 seeds
PATTERN_SEED_BASE = 1000
URBAN_TANK_CAP_M3 = 20.0        # urban-grade compartment (outside the MDP)

# Incoming batch mix (each step 4 batches arrive; EVERY batch is gated) [ASSUMED]
# Cooling-eligible volume per step keeps the model average; urban-only and
# rejected batches arrive on top (nafisa, 2026-12-20).
BATCHES_PER_STEP = 4
OFFSPEC_PROB = {"Cooling-eligible": 0.80, "Urban-reuse-only": 0.12, "Rejected": 0.08}

# Quality-gate unit test                                            [REPORT3]
GATE_TEST_N = 200
GATE_TEST_OFFSPEC = 50
GATE_TEST_SEED = 2026

# Target                                                            [REPORT3]
TARGET_REDUCTION_PCT = 15.0
