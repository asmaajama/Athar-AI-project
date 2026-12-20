# ATHAR simulation (final, matches 1_Report.pdf)

Needs Python 3.10+ and: `pip install numpy pandas scipy matplotlib`

| Command | What it reproduces | Time |
|---|---|---|
| `python run_all.py` | Everything below in order, then `verify.py` and `report_numbers.py` (every number quoted in the report -> `report_numbers.md`) | ~50 s |
| `python verify.py` | Checks: every batch gated, MDP supply = gate output, no off-spec to reuse, water and demand balance close for every run | ~3 s |
| `python athar_sim.py` | Tests 1-5: gate test, value iteration, main 250-run benchmark with urban tank, 95% CIs + Wilcoxon, difficult case, sensitivity, figures -> `outputs/` | ~14 s |
| `python run_urban.py` | Urban tank inside the MDP (324 states) vs the fixed rule -> `outputs_v2/` | ~8 s |
| `python saudi.py` | Test 6: Saudi-based summer/winter seasons with the 24 h storage limit -> `outputs_saudi/` | ~8 s |
| `python extra_tests/extra_tests.py` | Reserve levels 0/1/2, w_d = 0, hot nights re-solved | ~10 s |
| `python extra_tests/storage_loss_test.py` | Storage loss 10/5/2/1% per step, re-solved | ~10 s |

Gate limits: urban pH 6.0-8.4 (MEWA greywater guideline), turbidity <= 5 NTU and E. coli <= 10/100 mL
(MEWA 2025 treated-wastewater standards, tertiary); cooling limits are assumed (pH 6.5-8.0, <= 2 NTU, <= 2.2 CFU/100 mL).
Design (Reports 1-3): every batch passes the quality gate; only cooling-eligible batches form the MDP supply;
urban-only water serves urban demand first and the leftover goes to the 20 m3 urban tank; rejected -> sewer.
Key numbers: unmet cooling VI 21.07% vs greedy 30.07% (29.9% cut, 250/250 runs, all 10 patterns);
summer 11.7%, winter 36.7% (saudi.py). Seeds are fixed, so results are identical on every machine.
