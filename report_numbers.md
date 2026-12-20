# Every number in the report, recomputed

| Section | Quantity | Value |
|---|---|---|
| Model | states / actions / feasible state-action pairs | 108 / 56 / 1520 |
| VI | sweeps, final max|dV| | 91, 9.8e-05 |
| VI | myopic sweeps | 2 |
| VI | states where VI differs from myopic / VI withholds urban water | 47 / 33 |
| VI | policy rows | 108 |
| Test 1 | agreement / off-spec routed | 200/200 / 0 |
| Test 1 | ground truth Rejected / Urban-only / Cooling | 50 / 52 / 98 |
| Table 4 | unmet_cooling_pct | ATHAR VI: 21.07 ± 5.01 / Myopic MDP: 27.02 ± 4.88 / Greedy: 30.07 ± 4.64 / Fixed-reserve: 28.75 ± 5.32 |
| Table 4 | unmet_urban_pct | ATHAR VI: 74.12 ± 6.58 / Myopic MDP: 64.70 ± 7.54 / Greedy: 60.82 ± 7.75 / Fixed-reserve: 66.51 ± 7.52 |
| Table 4 | urban_tank_delivered_m3 | ATHAR VI: 93 ± 19 / Myopic MDP: 93 ± 19 / Greedy: 93 ± 19 / Fixed-reserve: 93 ± 19 |
| Table 4 | desal_displaced_m3 | ATHAR VI: 911 ± 62 / Myopic MDP: 923 ± 70 / Greedy: 923 ± 70 / Fixed-reserve: 894 ± 74 |
| Table 4 | utilization_pct | ATHAR VI: 88.1 ± 2.2 / Myopic MDP: 89.3 ± 2.0 / Greedy: 89.4 ± 2.0 / Fixed-reserve: 86.2 ± 2.0 |
| Table 4 | gate_rejections | ATHAR VI: 15.2 ± 3.8 / Myopic MDP: 15.2 ± 3.8 / Greedy: 15.2 ± 3.8 / Fixed-reserve: 15.2 ± 3.8 |
| Table 4 | storage_reliability_pct | ATHAR VI: 12.1 ± 7.1 / Myopic MDP: 2.2 ± 2.9 / Greedy: 2.2 ± 2.9 / Fixed-reserve: 8.8 ± 5.4 |
| Table 4 | energy_kwh | ATHAR VI: 509 ± 49 / Myopic MDP: 450 ± 35 / Greedy: 448 ± 34 / Fixed-reserve: 535 ± 37 |
| Table 4 | losses_m3 | ATHAR VI: 107 ± 24 / Myopic MDP: 99 ± 21 / Greedy: 98 ± 21 / Fixed-reserve: 120 ± 19 |
| Table 4 | cut vs greedy (%) | ATHAR VI: 29.9 / Myopic MDP: 10.1 / Greedy: 0.0 / Fixed-reserve: 4.4 |
| Table 4 | 95% CI of mean unmet cooling, ATHAR VI | [20.45, 21.70] |
| Table 4 | paired diff vs greedy [95% CI], runs better, Wilcoxon p, ATHAR VI | 8.99 [8.67, 9.32], 250/250, 9.3e-43 |
| Table 4 | pattern level (10 pattern means): better, zero diffs, min diff, W, exact p, ATHAR VI | 10/10, 0, 6.10, 0, 0.00195 |
| Table 4 | 95% CI of mean unmet cooling, Myopic MDP | [26.41, 27.63] |
| Table 4 | paired diff vs greedy [95% CI], runs better, Wilcoxon p, Myopic MDP | 3.05 [2.79, 3.31], 236/250, 1.8e-40 |
| Table 4 | pattern level (10 pattern means): better, zero diffs, min diff, W, exact p, Myopic MDP | 10/10, 0, 0.92, 0, 0.00195 |
| Table 4 | 95% CI of mean unmet cooling, Greedy | [29.49, 30.64] |
| Table 4 | 95% CI of mean unmet cooling, Fixed-reserve | [28.08, 29.41] |
| Table 4 | paired diff vs greedy [95% CI], runs better, Wilcoxon p, Fixed-reserve | 1.32 [1.01, 1.62], 171/250, 7.3e-13 |
| Table 4 | pattern level (10 pattern means): better, zero diffs, min diff, W, exact p, Fixed-reserve | 8/10, 0, -0.81, 8, 0.04883 |
| Gate in benchmark | batches gated (total) / rejected (total) / errors | 48014 / 3810 / 0 |
| Main | cut range by starting level (%) | 29.7-30.3 |
| Main | cut range by pattern (%) / patterns where VI beats greedy | 20.3-53.8 / 10 of 10 |
| Trade-off | extra cooling served / less urban served per run (m3) | 83 / 95 |
| Trade-off | stored water lost, VI vs greedy (m3) | 29 vs 5 |
| Trade-off | desal displaced, VI below greedy (%) | 1.4 |
| Trade-off | weighted shortage 5c+u, VI better than greedy (%) | 17.4 |
| Trade-off | per step (units): cooling-grade + urban-only supply vs cooling + urban demand; coverage | 1.91 + 0.19 vs 1.92 + 1.48; 62.0% |
| Limits | cooling-grade water discharged unused per run, VI (m3, % of cooling-grade water) | 78, 8.4% |
| Trade-off | urban-only delivery lowers unmet urban (points), greedy / VI | 9.8 / 12.0 |
| 324-state MDP | VI unmet cooling / urban (%) | 21.07 / 74.20 |
| Limits | steps with < 5 m3 urban demand left after urban-only water (%) | 9.2 |
| Difficult case | whole-run totals | ATHAR VI: 277.1 m3 (26.7%); Myopic MDP: 331.5 m3 (32.0%); Greedy: 358.7 m3 (34.6%); Fixed-reserve: 341.8 m3 (33.0%) |
| Difficult case | VI shortage with no water at all (m3) | 234.8 |
| Limits | shortage split (full tank / above top level / physically short) | 3.0 / 5.5 / 80.1 |
| Extra tests | extra_tests.py | reserve=0: FR cool 27.02% urban 64.70%  greedy 30.07  VI 21.07  FR red vs greedy 10.1% |
| Extra tests | extra_tests.py | reserve=1: FR cool 28.75% urban 66.51%  greedy 30.07  VI 21.07  FR red vs greedy 4.4% |
| Extra tests | extra_tests.py | reserve=2: FR cool 34.03% urban 70.16%  greedy 30.07  VI 21.07  FR red vs greedy -13.2% |
| Extra tests | extra_tests.py | sweeps 96 states differing from nominal VI: 6 |
| Extra tests | extra_tests.py | VI(w_d=0) cool 20.43 urban 75.97 red vs greedy 32.1% |
| Extra tests | extra_tests.py | sweeps 93 states differing from nominal VI: 14 |
| Extra tests | extra_tests.py | VI(w_b=0) cool 22.66 urban 70.88 red vs greedy 24.6% |
| Extra tests | extra_tests.py | Myopic(w_b=0) cool 27.02 red vs greedy 10.1% |
| Extra tests | extra_tests.py | sweeps 98 states differing from nominal VI: 16 |
| Extra tests | extra_tests.py | re-solved VI red vs greedy 13.0%  myopic 2.2% |
| Extra tests | extra_tests.py | not re-solved VI 29.99 red 11.1% |
| Extra tests | storage_loss_test.py | p_loss 0.1: sweeps 91, VI cool 21.07 urban 74.12 stored loss 28.9 m3 / greedy 30.07 / cut 29.9% |
| Extra tests | storage_loss_test.py | p_loss 0.05: sweeps 89, VI cool 19.74 urban 75.12 stored loss 17.9 m3 / greedy 30.03 / cut 34.3% |
| Extra tests | storage_loss_test.py | p_loss 0.02: sweeps 89, VI cool 19.33 urban 74.85 stored loss 7.5 m3 / greedy 30.01 / cut 35.6% |
| Extra tests | storage_loss_test.py | p_loss 0.01: sweeps 89, VI cool 19.22 urban 74.74 stored loss 3.7 m3 / greedy 30.00 / cut 35.9% |
| Test 5 (Table 7) | Nominal (model = simulator) | VI 21.07 / greedy 30.07 / cut 29.9% / unmet urban VI 74.1, greedy 60.8 |
| Test 5 (Table 7) | No volume noise (sd = 0) | VI 15.52 / greedy 24.31 / cut 36.2% / unmet urban VI 73.8, greedy 59.1 |
| Test 5 (Table 7) | High volume noise (sd = 0.5 unit) | VI 23.53 / greedy 33.22 / cut 29.2% / unmet urban VI 74.3, greedy 60.3 |
| Test 5 (Table 7) | Higher storage loss (p_loss 0.10 -> 0.30) | VI 23.31 / greedy 30.41 / cut 23.3% / unmet urban VI 77.1, greedy 61.4 |
| Test 5 (Table 7) | Drier supply chains | VI 34.82 / greedy 43.61 / cut 20.2% / unmet urban VI 82.4, greedy 70.4 |
| Test 5 (Table 7) | Wetter supply chains | VI 8.28 / greedy 14.52 / cut 43.0% / unmet urban VI 57.8, greedy 45.0 |
| Test 5 (Table 7) | Hot nights (cooling stays high) | VI 29.99 / greedy 33.73 / cut 11.1% / unmet urban VI 82.1, greedy 75.1 |
| Test 5 (Table 7) | Urban demand x0.5 (assumed range) | VI 20.64 / greedy 26.22 / cut 21.3% / unmet urban VI 59.1, greedy 48.7 |
| Test 5 (Table 7) | Urban demand x1.5 (assumed range) | VI 21.33 / greedy 33.34 / cut 36.0% / unmet urban VI 81.4, greedy 69.0 |
| Saudi | saudi.py | Site: {'greywater_m3_per_day': 44.7, 'share_cooling_urban_rejected_pct': (85.6, 8.7, 5.7), 'residents': 325, 'dc_cooling_m3_per_day': 38.5, 'dc_site_MWh_per_day': 21.4, 'dc_MW': 0.89, 'urban_demand_m3_per_day': 29.6, 'supply_over_demand_pct': 62.0} |
| Saudi | saudi.py | === Nominal (annual): mean levels {'cooling': 1.94, 'urban': 1.5, 'supply': 1.94}; VI 91 sweeps, 0 of 108 states differ from the nominal policy |
| Saudi | saudi.py | VI (season-solved)           cooling  21.07% ±0.62  urban  74.12% ±0.82  expired   0.0 m3 / vs greedy  29.9%, paired diff 8.99 pp [8.67, 9.32], better 250/250, Wilcoxon p=9.3e-43 |
| Saudi | saudi.py | VI (nominal, not re-solved)  cooling  21.07% ±0.62  urban  74.12% ±0.82  expired   0.0 m3 / vs greedy  29.9%, paired diff 8.99 pp [8.67, 9.32], better 250/250, Wilcoxon p=9.3e-43 |
| Saudi | saudi.py | Myopic (season)              cooling  27.02% ±0.61  urban  64.70% ±0.94  expired   0.0 m3 / vs greedy  10.1%, paired diff 3.05 pp [2.79, 3.31], better 236/250, Wilcoxon p=1.8e-40 |
| Saudi | saudi.py | Greedy                       cooling  30.07% ±0.58  urban  60.82% ±0.97  expired   0.0 m3 |
| Saudi | saudi.py | Fixed-reserve                cooling  28.75% ±0.66  urban  66.51% ±0.94  expired   0.0 m3 / vs greedy   4.4%, paired diff 1.32 pp [1.01, 1.62], better 171/250, Wilcoxon p=7.3e-13 |
| Saudi | saudi.py | === Saudi summer (Jun-Aug): mean levels {'cooling': 2.63, 'urban': 1.79, 'supply': 1.94}; VI 102 sweeps, 16 of 108 states differ from the nominal policy |
| Saudi | saudi.py | VI (season-solved)           cooling  31.81% ±0.69  urban  87.16% ±0.38  expired   0.0 m3 / vs greedy  11.7%, paired diff 4.21 pp [3.97, 4.45], better 244/250, Wilcoxon p=8.9e-42 |
| Saudi | saudi.py | VI (nominal, not re-solved)  cooling  32.16% ±0.67  urban  86.36% ±0.42  expired   0.0 m3 / vs greedy  10.7%, paired diff 3.86 pp [3.63, 4.08], better 244/250, Wilcoxon p=8.9e-42 |
| Saudi | saudi.py | Myopic (season)              cooling  35.20% ±0.59  urban  81.16% ±0.53  expired   0.0 m3 / vs greedy   2.3%, paired diff 0.82 pp [0.71, 0.92], better 164/250, Wilcoxon p=1.2e-28 |
| Saudi | saudi.py | Greedy                       cooling  36.02% ±0.61  urban  79.96% ±0.58  expired   0.0 m3 |
| Saudi | saudi.py | Fixed-reserve                cooling  37.45% ±0.62  urban  82.04% ±0.52  expired   0.0 m3 / vs greedy  -4.0%, paired diff -1.43 pp [-1.59, -1.27], better 34/250, Wilcoxon p=6.1e-33 |
| Saudi | saudi.py | === Saudi winter (Dec-Feb): mean levels {'cooling': 1.36, 'urban': 1.23, 'supply': 1.94}; VI 96 sweeps, 31 of 108 states differ from the nominal policy |
| Saudi | saudi.py | VI (season-solved)           cooling  13.86% ±0.34  urban  44.09% ±1.21  expired   0.0 m3 / vs greedy  36.7%, paired diff 8.03 pp [7.62, 8.44], better 250/250, Wilcoxon p=9.3e-43 |
| Saudi | saudi.py | VI (nominal, not re-solved)  cooling  10.57% ±0.30  urban  52.32% ±1.24  expired   0.0 m3 / vs greedy  51.7%, paired diff 11.32 pp [10.86, 11.77], better 250/250, Wilcoxon p=9.3e-43 |
| Saudi | saudi.py | Myopic (season)              cooling  16.61% ±0.45  urban  40.64% ±1.14  expired   0.0 m3 / vs greedy  24.1%, paired diff 5.27 pp [4.97, 5.57], better 249/250, Wilcoxon p=1.3e-42 |
| Saudi | saudi.py | Greedy                       cooling  21.89% ±0.61  urban  34.79% ±0.95  expired   0.0 m3 |
| Saudi | saudi.py | Fixed-reserve                cooling  17.80% ±0.50  urban  43.53% ±1.14  expired   0.0 m3 / vs greedy  18.6%, paired diff 4.08 pp [3.71, 4.45], better 237/250, Wilcoxon p=7.2e-41 |
