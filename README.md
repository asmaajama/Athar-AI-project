# ATHAR: Quality-Gated AI Water Allocation for Data Centres and Sustainable Urban Reuse

CS3081 Artificial Intelligence, Effat College of Engineering, Fall 2026
Instructor: Dr Naila Marir
Section: 2

## Links

- GitHub: https://github.com/asmaajama/Athar-AI-project
- Video (5 minutes maximum): [paste link]

## About the project

Treated greywater often goes unused while data centres need reliable cooling water, and an operator must decide which water is safe for which use and how to share it over time. ATHAR uses two classical AI methods: a rule-based quality gate (pH, turbidity, E. coli) labels every batch, then a 108-state Markov Decision Process solved by value iteration splits the cooling-eligible water between data-centre cooling, urban reuse and storage. In 250 simulated runs it leaves 29.9% less cooling demand unmet than a greedy rule, at a cost in urban water.

## How to install

```bash
pip install -r requirements.txt
```

Python 3.10 or newer.

## How to run the demo

```bash
python demo.py
```

You should see (in about 5 seconds):

- **Case 1 (normal):** three water readings labelled by the quality gate (Cooling-eligible, Urban-reuse-only, Rejected), each with the rule that fired; value iteration converging in 91 sweeps; and, for the state (cooling Low, urban Low, storage Low, supply Medium, Day), ATHAR choosing (1, 0, 1) while the myopic and greedy policies choose (1, 1, 0).
- **Case 2 (difficult):** the hot, dry run from an empty tank (pattern 6, seed 0), steps 17 to 22, with tank level and unmet cooling for ATHAR and greedy, ending with 277.1 m³ (26.7%) of cooling unmet for ATHAR against 358.7 m³ (34.6%) for greedy.

To reproduce every number in the report (about 1 minute):

```bash
python run_all.py
```

This runs all tests, writes the results to `outputs/`, `outputs_v2/` and `outputs_saudi/`, runs the checks in `verify.py`, and lists every number quoted in the report in `report_numbers.md`. Seeds are fixed, so the results are the same on every machine. See `REPRODUCE.md` for what each script does.

## Libraries

numpy, pandas, scipy, matplotlib (all listed in `requirements.txt`).

## Team

| Name | Student ID | What she did |
|---|---|---|
| Nafisa Al Hasan | S24109378 | Problem statement and literature review (report Sections 1 and 2) |
| Asmaa Jama | S24109128 | Agent architecture and environment design (report Section 3) |
| Basma Elfaki | S24109310 | Methodology (report Section 4) |
| Walae Darif | S24109318 | Experimental results and discussion (report Section 5) |
