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

**3.2** `figures/q3_province_vs_district.svg`: province map beside the district map, same classes and colours.

**3.3 What the province map hides (max 80 words)**

A province average hides how unevenly remittances are spread inside it. Punjab's 5.6% suggests one level, yet Gujrat reaches 29.1% while the lowest Punjab districts are under 1%. Khyber Pakhtunkhwa's 12.7% covers Hangu at 37.7% and Lakki Marwat at only 1.8%. In Sindh, 21 of 29 districts show exactly zero, so its 0.3% describes almost nowhere in particular. Gujrat, Hangu and Lakki Marwat are all misrepresented.

## Question 4. Focus district

k = ((80 - 1) mod 126) + 1 = 80, the 80th row of `pslm2019_district_codes.csv`: **Karachi West** (dist_code 311).

| Share | Households in file | Fisher-Jenks class |
|---|---|---|
| **0.0%** | **261** | **1** (lowest) |

**4.2 Does a zero mean no household receives money from abroad? (max 80 words)**

No. A zero only means that none of the 261 sampled households in Karachi West reported foreign remittances. Some households in the district may still receive money abroad and simply not be in the sample. With 261 households, the true share is probably below about 1%, so Karachi West likely has very little, but I cannot say none. Its class 1 (the lowest) is therefore a safe reading.

## Question 5. Critique and redesign

Weaknesses of the Fisher-Jenks map (Chapter 7 checklist):

1. **Classification.** One class mixes 71 districts, including the 43 zeros, while the top two classes hold only 11 districts driven by a few outliers. The breaks (2.746, 8.390, ...) are data-dependent and hard to explain or compare.
2. **Sample sizes.** Every district is drawn with the same certainty although some rest on 26 to 49 households; a zero from 26 households looks as solid as a zero from 261.
3. **Area against people and missing data.** Large, thinly populated Balochistan districts dominate the visual weight, and the big gray unsurveyed areas look like missing information rather than a survey gap.

Most serious: the second (uncertainty is invisible). Redesign: `figures/q5_redesign_intervals.svg`, a ranked interval plot with 95% Wilson intervals (Kish effective sample size), small samples in red.

**Explanation (max 150 words)**

The redesign is an interval plot: each district's share with a 95% interval, sorted within province, small samples in red. It shows what the map hides, which is uncertainty. 70 of 126 districts have an interval reaching below 1%, the median interval is 7.1 points wide, and 22 zero-share districts could plausibly be above 5%. Many class differences on the map are therefore not statistically meaningful, and Sherani (26 households) cannot be told apart from a district at 20%. It gives up geography: the clustering of high shares in the north, and neighbours' patterns, are no longer visible. It is also harder to read at 126 rows, and my intervals ignore PSU clustering, so they are too narrow.
