# ATHAR Saudi-inspired scenarios (point 6)

Run: `python saudi.py` (about 8 s) -> `outputs_saudi/saudi_output.txt`, `saudi_runs.csv`.
Uses items 1-2 (urban tank + fixed rule) and the 108-state MDP solved by value iteration.

## Saudi parameters and sources
| Parameter | Value used | Source |
|---|---|---|
| Household water use | 250 L/person/day design value (report); 102 L/person/day 2023 (news report of GASTAT, checking only) | MEWA greywater guideline; Saudi Gazette https://saudigazette.com.sa/article/648375 |
| Greywater share | 55% of daily use | MEWA, Guidelines for Greywater Reuse: https://www.mewa.gov.sa/en/InformationCenter/DocsCenter/RulesLibrary/Docs/Guidelines%20for%20Greywater%20Reuse.pdf |
| Storage limit | treated greywater not stored > 24 h (= 2 steps) | same MEWA guideline |
| DC cooling water | 1.8 L per kWh site energy | Shehabi et al., US Data Center Energy Usage Report, LBNL-1005775, 2016: https://escholarship.org/uc/item/84p772fc |
| Arabian climate (for report) | summer daily min 30-35 C in July (east), Jan max 15-25 C, min 2-5 C | Patlakas et al., Atmosphere 10(4) 220, 2019, doi:10.3390/atmos10040220 |
| Summer nights warming (for report) | warm nights rise most in boreal summer | Almazroui, Adv. Meteorol. 2020, 8828421, doi:10.1155/2020/8828421 |
| Riyadh climate (checking only, not to cite) | day/night Jan 20/8 C, Jul-Aug 43/27 C | weather2travel (CRU, Met Office); JMA normals station 40438 |
| Irrigation need | ET0 about 7.4 mm/day annual mean, peak Jun-Aug | Alazba et al., Water 17(15) 2272, 2025, doi:10.3390/w17152272 |

Site implied by the SIMULATED nominal volumes (computed in `saudi.py`, `site_sizing()`; every batch gated):
44.7 m3/day of greywater (85.6% cooling-eligible, 8.7% urban-only, 5.7% rejected by volume) = about 325 residents at
MEWA's 250 L/day x 55% greywater; 38.5 m3/day of cooling water = 21.4 MWh/day of site energy (~0.9 MW) at 1.8 L/kWh;
29.6 m3/day of urban demand is an ASSUMED value (the model's Low/High urban levels), not derived from ET0. It is not converted to a landscape area, because reference ET0 is not actual irrigation demand. Test 5 runs urban demand at 0.5x and 1.5x (14.8-44.4 m3/day) to show how the results depend on it.

## Assumed (not from a source)
The exact numbers in the summer/winter Markov chains (only their direction comes from the sources:
summer nights stay hot, winter allows free cooling, irrigation follows ET0). Greywater supply is kept
the same in all seasons.

| Urban E. coli / turbidity | E. coli <= 10 per 100 mL (90% of samples), turbidity <= 5; Legionella <= 1,000/L not tested | MEWA, Standards and Specifications for Treated Wastewater (2025), Table 8, tertiary class; Umm Al-Qura no. 5140, 16 Jan 2026 |
