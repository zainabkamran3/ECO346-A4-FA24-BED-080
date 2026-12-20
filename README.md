# ECO346 Assignment 4 (Fall 2026): Foreign remittances across Pakistan's districts

Registration number **FA24-BED-080**, Section B. Language: **Python** (pandas, numpy, matplotlib, sqlite3).
All inputs are read directly from `https://raw.githubusercontent.com/rafi-amiruddin/DVTE/main/data/` (no local copies).

**Repository layout:** `code/a4_remittances.py` (whole analysis) · `figures/` (three SVG figures) · `output/` (`results.json`, `district_results.csv`).
Run with `python code/a4_remittances.py`.

**Definitions.** A household receives foreign remittances if `hh_inc_remit_for > 0`; 19 households with a missing value are left out of every share.
District share = sum of `hhweight` over receiving households / sum of `hhweight` over all households with a valid value, times 100.
"Households in the file" = rows in `pslm_hh_subset.csv` for that district (matches `n_households` in the district-codes file).
Projection on every map: Albers equal-area conic (standard parallels 25N and 37N, centre 69E, 30N).

## Question 1. District shares and the join

| Item | Value |
|---|---|
| Map units in the file | 133 |
| Map units receiving a value after joining on `dist_code` | **126** |
| Districts with fewer than 50 households | **7** (Sherani 26, Duki 37, Shaheed Sikandar Abad 37, Lasbela 43, Kohlu 44, Awaran 46, Gwadar 49) |
| Districts with a share of exactly zero | **43** |

The 7 map units without a value are Gilgit-Baltistan, Azad Jammu and Kashmir, and five unsurveyed Balochistan districts (Panjgur, Jhal Magsi, Chagai, Zhob, Musakhel).

## Question 2. When quantiles break down

**2.1 Five-class quantile breaks** (edges at the 0, 20, 40, 60, 80, 100th percentiles of the 126 district shares, in %):
0.0, **0.0**, 0.771, 3.619, 9.570, 37.683.

What goes wrong: 43 of 126 districts (34.1%) have a share of exactly zero, more than the 20% that one quantile class should hold. The 20th percentile therefore equals the minimum (0), so two break values are identical (pandas `qcut` refuses with "Bin edges must be unique"). Tied zeros cannot be split across classes, so the classes hold 43, 8, 25, 25, 25 districts instead of about 25 each, and the second class is nearly empty.

**2.2 Break values** (upper bound of each class, % of households; figure `figures/q2_district_maps.svg`)

| Class | My classification | Districts | Fisher-Jenks (5 classes) | Districts |
|---|---|---|---|---|
| 1 | exactly 0 | 43 | 0.0 to 2.746 | 71 |
| 2 | up to 2 | 21 | up to 8.390 | 28 |
| 3 | up to 5 | 17 | up to 15.844 | 16 |
| 4 | up to 10 | 20 | up to 25.892 | 6 |
| 5 | up to 37.683 | 25 | up to 37.683 | 5 |

Both maps use the same five-step palette, show the seven unsurveyed units in gray labeled "not surveyed", and hatch the seven districts with fewer than 50 households.

**2.3 Defence of my classification (max 80 words)**

My map gives the 43 districts with no reported remittances a class of their own, so zero is never blended with small positive shares. Its round breaks (2, 5 and 10 per cent) are easy to read and to compare with other maps, and every colour appears on a similar number of districts. Fisher-Jenks put 71 districts, zeros included, into one pale class, while five outlier districts got a class of their own.

## Question 3. Province against district

**3.1 Weighted provincial shares** (Islamabad grouped with Punjab):
Khyber Pakhtunkhwa **12.7%**, Punjab **5.6%**, Sindh **0.3%**, Balochistan **0.4%**.

**3.2**
