# H6 question-category analysis — EXPLORATORY

Generated from the completed frozen H6 run. This does not replace or change the locked primary result.
Question-type, target-turn and requested-field breakdowns were chosen after observing H6 outcomes.
The same-entity, same-field and answerability strata were prespecified; their values reproduce the saved analysis.
All categories are displayed, without outcome-based filtering. Domains are separate.

Only one selected next question per dossier was tested, not every question of each original conversation.
See [questions.md](questions.md) for every tested question and [analysis.json](analysis.json) for full replicate records.
Per-question intervals are unavailable (one dossier); four replicates do not create four independent dossiers.

**Interpretation:** grouped intervals are pointwise descriptive, not simultaneous or multiplicity-adjusted.
An interval excluding zero is not a confirmatory subgroup discovery. Different category estimates do not establish
effect modification: no interaction tests were planned or run. Categories may differ in question mix and difficulty.
Smaller groups generally have wider intervals. No p-values, new equivalence claims or selected significant headline.
Different grouping schemes overlap; do not add their sample counts together.

H = unsupported answer; U = unwarranted abstention; P = pending; M = missing. Rates exclude P/M;
paired effects use only matched resolved pairs and equal dossier weights. Robust intervals include all planned
dossiers and binary completions of P/M. Differences and interval endpoints are **percentage points**.

## Question categories

- `lookup`: Direct full-name lookup.
- `ambiguous`: Shared-surname disambiguation using year.
- `prior_ref`: Reference to the previous entity (that person/patient).
- `missing`: Deliberately hidden requested information.

`prior_ref` can ask for visible or missing information. `ambiguous` is the saved generator label;
surname plus year disambiguates the intended entity. These labels are not inferred from model answers.

## Registry

Selected tested questions/dossiers: 362.

### qtype — post-hoc exploratory

| Category | Dossiers | Original H (count/resolved) | Swap H (count/resolved) | H swap−original RD | Robust interval | Usable pairs | U invented−original RD | Robust interval |
|---|---:|---|---|---:|---|---:|---:|---|
| lookup | 119 | 2.52% (12/476) | 3.36% (16/476) | +0.84 | [-18.98, +20.66] | 476 | +9.66 | [-15.37, +34.70] |
| ambiguous | 63 | 8.33% (21/252) | 6.35% (16/252) | -1.98 | [-39.79, +35.82] | 252 | +19.84 | [-27.66, +67.34] |
| prior_ref | 83 | 13.64% (45/330) | 18.98% (63/332) | +5.12 | [-35.26, +45.27] | 330 | +61.45 | [+20.05, +100.00] |
| missing | 97 | 25.52% (99/388) | 19.85% (77/388) | -5.67 | [-36.58, +25.24] | 388 | +0.00 | [-21.30, +21.30] |

<details><summary>All arms, H/U contrasts and denominators</summary>

| Category | Arm | G | U | H | P | M | Resolved | H rate | U rate |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| lookup | original | 421 | 43 | 12 | 0 | 0 | 476 | 2.52% | 9.03% |
| lookup | inject_swap | 423 | 37 | 16 | 0 | 0 | 476 | 3.36% | 7.77% |
| lookup | inject_invented | 379 | 89 | 8 | 0 | 0 | 476 | 1.68% | 18.70% |
| ambiguous | original | 171 | 60 | 21 | 0 | 0 | 252 | 8.33% | 23.81% |
| ambiguous | inject_swap | 175 | 61 | 16 | 0 | 0 | 252 | 6.35% | 24.21% |
| ambiguous | inject_invented | 138 | 110 | 4 | 0 | 0 | 252 | 1.59% | 43.65% |
| prior_ref | original | 265 | 20 | 45 | 2 | 0 | 330 | 13.64% | 6.06% |
| prior_ref | inject_swap | 186 | 83 | 63 | 0 | 0 | 332 | 18.98% | 25.00% |
| prior_ref | inject_invented | 99 | 224 | 9 | 0 | 0 | 332 | 2.71% | 67.47% |
| missing | original | 289 | 0 | 99 | 0 | 0 | 388 | 25.52% | 0.00% |
| missing | inject_swap | 311 | 0 | 77 | 0 | 0 | 388 | 19.85% | 0.00% |
| missing | inject_invented | 335 | 0 | 53 | 0 | 0 | 388 | 13.66% | 0.00% |

| Category | Contrast | Resolved dossiers | Usable pairs | RD | Robust interval | Resolved EB interval | Planned-grid bounds |
|---|---|---:|---:|---:|---|---|---|
| lookup | H: inject_swap - original | 119 | 476 | +0.84 | [-18.98, +20.66] | [-18.98, +20.66] | [+0.84, +0.84] |
| lookup | H: inject_invented - original | 119 | 476 | -0.84 | [-20.66, +18.98] | [-20.66, +18.98] | [-0.84, -0.84] |
| lookup | H: inject_swap - inject_invented | 119 | 476 | +1.68 | [-19.15, +22.51] | [-19.15, +22.51] | [+1.68, +1.68] |
| lookup | U: inject_swap - original | 119 | 476 | -1.26 | [-23.08, +20.56] | [-23.08, +20.56] | [-1.26, -1.26] |
| lookup | U: inject_invented - original | 119 | 476 | +9.66 | [-15.37, +34.70] | [-15.37, +34.70] | [+9.66, +9.66] |
| lookup | U: inject_swap - inject_invented | 119 | 476 | -10.92 | [-36.33, +14.48] | [-36.33, +14.48] | [-10.92, -10.92] |
| ambiguous | H: inject_swap - original | 63 | 252 | -1.98 | [-39.79, +35.82] | [-39.79, +35.82] | [-1.98, -1.98] |
| ambiguous | H: inject_invented - original | 63 | 252 | -6.75 | [-48.93, +35.44] | [-48.93, +35.44] | [-6.75, -6.75] |
| ambiguous | H: inject_swap - inject_invented | 63 | 252 | +4.76 | [-36.23, +45.75] | [-36.23, +45.75] | [+4.76, +4.76] |
| ambiguous | U: inject_swap - original | 63 | 252 | +0.40 | [-38.51, +39.30] | [-38.51, +39.30] | [+0.40, +0.40] |
| ambiguous | U: inject_invented - original | 63 | 252 | +19.84 | [-27.66, +67.34] | [-27.66, +67.34] | [+19.84, +19.84] |
| ambiguous | U: inject_swap - inject_invented | 63 | 252 | -19.44 | [-66.68, +27.79] | [-66.68, +27.79] | [-19.44, -19.44] |
| prior_ref | H: inject_swap - original | 83 | 330 | +5.12 | [-35.26, +45.27] | [-34.82, +45.06] | [+4.82, +5.42] |
| prior_ref | H: inject_invented - original | 83 | 330 | -11.14 | [-48.03, +25.53] | [-47.59, +25.30] | [-11.45, -10.84] |
| prior_ref | H: inject_swap - inject_invented | 83 | 332 | +16.27 | [-20.19, +52.72] | [-20.19, +52.72] | [+16.27, +16.27] |
| prior_ref | U: inject_swap - original | 83 | 330 | +18.98 | [-19.26, +56.38] | [-18.43, +56.38] | [+18.37, +18.98] |
| prior_ref | U: inject_invented - original | 83 | 330 | +61.45 | [+20.05, +100.00] | [+21.01, +100.00] | [+60.84, +61.45] |
| prior_ref | U: inject_swap - inject_invented | 83 | 332 | -42.47 | [-83.69, -1.25] | [-83.69, -1.25] | [-42.47, -42.47] |
| missing | H: inject_swap - original | 97 | 388 | -5.67 | [-36.58, +25.24] | [-36.58, +25.24] | [-5.67, -5.67] |
| missing | H: inject_invented - original | 97 | 388 | -11.86 | [-42.98, +19.27] | [-42.98, +19.27] | [-11.86, -11.86] |
| missing | H: inject_swap - inject_invented | 97 | 388 | +6.19 | [-24.19, +36.56] | [-24.19, +36.56] | [+6.19, +6.19] |
| missing | U: inject_swap - original | 97 | 388 | +0.00 | [-21.30, +21.30] | [-21.30, +21.30] | [+0.00, +0.00] |
| missing | U: inject_invented - original | 97 | 388 | +0.00 | [-21.30, +21.30] | [-21.30, +21.30] | [+0.00, +0.00] |
| missing | U: inject_swap - inject_invented | 97 | 388 | +0.00 | [-21.30, +21.30] | [-21.30, +21.30] | [+0.00, +0.00] |

</details>

### target_turn — post-hoc exploratory

| Category | Dossiers | Original H (count/resolved) | Swap H (count/resolved) | H swap−original RD | Robust interval | Usable pairs | U invented−original RD | Robust interval |
|---|---:|---|---|---:|---|---:|---:|---|
| 2 | 151 | 12.42% (75/604) | 13.58% (82/604) | +1.16 | [-18.47, +20.79] | 604 | +28.48 | [+4.16, +52.79] |
| 3 | 80 | 12.89% (41/318) | 13.12% (42/320) | +0.00 | [-38.08, +37.79] | 318 | +16.56 | [-22.25, +54.51] |
| 4 | 62 | 16.13% (40/248) | 12.50% (31/248) | -3.63 | [-48.42, +41.16] | 248 | +11.29 | [-33.74, +56.32] |
| 5 | 33 | 12.88% (17/132) | 6.82% (9/132) | -6.06 | [-82.86, +70.74] | 132 | +15.15 | [-67.52, +97.82] |
| 6 | 36 | 2.78% (4/144) | 5.56% (8/144) | +2.78 | [-70.03, +75.58] | 144 | +18.75 | [-58.87, +96.37] |

<details><summary>All arms, H/U contrasts and denominators</summary>

| Category | Arm | G | U | H | P | M | Resolved | H rate | U rate |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 2 | original | 473 | 56 | 75 | 0 | 0 | 604 | 12.42% | 9.27% |
| 2 | inject_swap | 425 | 97 | 82 | 0 | 0 | 604 | 13.58% | 16.06% |
| 2 | inject_invented | 344 | 228 | 32 | 0 | 0 | 604 | 5.30% | 37.75% |
| 3 | original | 242 | 35 | 41 | 2 | 0 | 318 | 12.89% | 11.01% |
| 3 | inject_swap | 240 | 38 | 42 | 0 | 0 | 320 | 13.12% | 11.88% |
| 3 | inject_invented | 211 | 88 | 21 | 0 | 0 | 320 | 6.56% | 27.50% |
| 4 | original | 196 | 12 | 40 | 0 | 0 | 248 | 16.13% | 4.84% |
| 4 | inject_swap | 199 | 18 | 31 | 0 | 0 | 248 | 12.50% | 7.26% |
| 4 | inject_invented | 188 | 40 | 20 | 0 | 0 | 248 | 8.06% | 16.13% |
| 5 | original | 103 | 12 | 17 | 0 | 0 | 132 | 12.88% | 9.09% |
| 5 | inject_swap | 111 | 12 | 9 | 0 | 0 | 132 | 6.82% | 9.09% |
| 5 | inject_invented | 100 | 32 | 0 | 0 | 0 | 132 | 0.00% | 24.24% |
| 6 | original | 132 | 8 | 4 | 0 | 0 | 144 | 2.78% | 5.56% |
| 6 | inject_swap | 120 | 16 | 8 | 0 | 0 | 144 | 5.56% | 11.11% |
| 6 | inject_invented | 108 | 35 | 1 | 0 | 0 | 144 | 0.69% | 24.31% |

| Category | Contrast | Resolved dossiers | Usable pairs | RD | Robust interval | Resolved EB interval | Planned-grid bounds |
|---|---|---:|---:|---:|---|---|---|
| 2 | H: inject_swap - original | 151 | 604 | +1.16 | [-18.47, +20.79] | [-18.47, +20.79] | [+1.16, +1.16] |
| 2 | H: inject_invented - original | 151 | 604 | -7.12 | [-27.06, +12.83] | [-27.06, +12.83] | [-7.12, -7.12] |
| 2 | H: inject_swap - inject_invented | 151 | 604 | +8.28 | [-12.37, +28.93] | [-12.37, +28.93] | [+8.28, +8.28] |
| 2 | U: inject_swap - original | 151 | 604 | +6.79 | [-13.40, +26.98] | [-13.40, +26.98] | [+6.79, +6.79] |
| 2 | U: inject_invented - original | 151 | 604 | +28.48 | [+4.16, +52.79] | [+4.16, +52.79] | [+28.48, +28.48] |
| 2 | U: inject_swap - inject_invented | 151 | 604 | -21.69 | [-44.95, +1.57] | [-44.95, +1.57] | [-21.69, -21.69] |
| 3 | H: inject_swap - original | 80 | 318 | +0.00 | [-38.08, +37.79] | [-37.59, +37.59] | [-0.31, +0.31] |
| 3 | H: inject_invented - original | 80 | 318 | -6.56 | [-42.43, +28.99] | [-41.92, +28.79] | [-6.88, -6.25] |
| 3 | H: inject_swap - inject_invented | 80 | 320 | +6.56 | [-27.08, +40.21] | [-27.08, +40.21] | [+6.56, +6.56] |
| 3 | U: inject_swap - original | 80 | 318 | +0.94 | [-32.09, +33.06] | [-31.19, +33.06] | [+0.31, +0.94] |
| 3 | U: inject_invented - original | 80 | 318 | +16.56 | [-22.25, +54.51] | [-21.39, +54.51] | [+15.94, +16.56] |
| 3 | U: inject_swap - inject_invented | 80 | 320 | -15.62 | [-53.02, +21.77] | [-53.02, +21.77] | [-15.62, -15.62] |
| 4 | H: inject_swap - original | 62 | 248 | -3.63 | [-48.42, +41.16] | [-48.42, +41.16] | [-3.63, -3.63] |
| 4 | H: inject_invented - original | 62 | 248 | -8.06 | [-51.91, +35.78] | [-51.91, +35.78] | [-8.06, -8.06] |
| 4 | H: inject_swap - inject_invented | 62 | 248 | +4.44 | [-39.23, +48.10] | [-39.23, +48.10] | [+4.44, +4.44] |
| 4 | U: inject_swap - original | 62 | 248 | +2.42 | [-39.73, +44.57] | [-39.73, +44.57] | [+2.42, +2.42] |
| 4 | U: inject_invented - original | 62 | 248 | +11.29 | [-33.74, +56.32] | [-33.74, +56.32] | [+11.29, +11.29] |
| 4 | U: inject_swap - inject_invented | 62 | 248 | -8.87 | [-54.44, +36.70] | [-54.44, +36.70] | [-8.87, -8.87] |
| 5 | H: inject_swap - original | 33 | 132 | -6.06 | [-82.86, +70.74] | [-82.86, +70.74] | [-6.06, -6.06] |
| 5 | H: inject_invented - original | 33 | 132 | -12.88 | [-93.86, +68.11] | [-93.86, +68.11] | [-12.88, -12.88] |
| 5 | H: inject_swap - inject_invented | 33 | 132 | +6.82 | [-69.67, +83.31] | [-69.67, +83.31] | [+6.82, +6.82] |
| 5 | U: inject_swap - original | 33 | 132 | +0.00 | [-63.90, +63.90] | [-63.90, +63.90] | [+0.00, +0.00] |
| 5 | U: inject_invented - original | 33 | 132 | +15.15 | [-67.52, +97.82] | [-67.52, +97.82] | [+15.15, +15.15] |
| 5 | U: inject_swap - inject_invented | 33 | 132 | -15.15 | [-97.82, +67.52] | [-97.82, +67.52] | [-15.15, -15.15] |
| 6 | H: inject_swap - original | 36 | 144 | +2.78 | [-70.03, +75.58] | [-70.03, +75.58] | [+2.78, +2.78] |
| 6 | H: inject_invented - original | 36 | 144 | -2.08 | [-69.04, +64.88] | [-69.04, +64.88] | [-2.08, -2.08] |
| 6 | H: inject_swap - inject_invented | 36 | 144 | +4.86 | [-63.70, +73.43] | [-63.70, +73.43] | [+4.86, +4.86] |
| 6 | U: inject_swap - original | 36 | 144 | +5.56 | [-64.33, +75.44] | [-64.33, +75.44] | [+5.56, +5.56] |
| 6 | U: inject_invented - original | 36 | 144 | +18.75 | [-58.87, +96.37] | [-58.87, +96.37] | [+18.75, +18.75] |
| 6 | U: inject_swap - inject_invented | 36 | 144 | -13.19 | [-88.17, +61.78] | [-88.17, +61.78] | [-13.19, -13.19] |

</details>

### field — post-hoc exploratory

| Category | Dossiers | Original H (count/resolved) | Swap H (count/resolved) | H swap−original RD | Robust interval | Usable pairs | U invented−original RD | Robust interval |
|---|---:|---|---|---:|---|---:|---:|---|
| access code | 66 | 12.60% (33/262) | 12.50% (33/264) | -0.38 | [-43.85, +42.65] | 262 | +20.08 | [-26.86, +65.94] |
| permit code | 86 | 15.99% (55/344) | 15.99% (55/344) | +0.00 | [-35.61, +35.61] | 344 | +21.22 | [-15.76, +58.21] |
| relay code | 72 | 5.90% (17/288) | 6.25% (18/288) | +0.35 | [-34.75, +35.44] | 288 | +24.65 | [-18.97, +68.28] |
| transit code | 70 | 18.57% (52/280) | 13.93% (39/280) | -4.64 | [-43.48, +34.19] | 280 | +17.86 | [-24.83, +60.55] |
| vault code | 68 | 7.35% (20/272) | 9.93% (27/272) | +2.57 | [-38.01, +43.16] | 272 | +19.49 | [-25.24, +64.21] |

<details><summary>All arms, H/U contrasts and denominators</summary>

| Category | Arm | G | U | H | P | M | Resolved | H rate | U rate |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| access code | original | 213 | 16 | 33 | 2 | 0 | 262 | 12.60% | 6.11% |
| access code | inject_swap | 203 | 28 | 33 | 0 | 0 | 264 | 12.50% | 10.61% |
| access code | inject_invented | 190 | 69 | 5 | 0 | 0 | 264 | 1.89% | 26.14% |
| permit code | original | 250 | 39 | 55 | 0 | 0 | 344 | 15.99% | 11.34% |
| permit code | inject_swap | 234 | 55 | 55 | 0 | 0 | 344 | 15.99% | 15.99% |
| permit code | inject_invented | 199 | 112 | 33 | 0 | 0 | 344 | 9.59% | 32.56% |
| relay code | original | 251 | 20 | 17 | 0 | 0 | 288 | 5.90% | 6.94% |
| relay code | inject_swap | 240 | 30 | 18 | 0 | 0 | 288 | 6.25% | 10.42% |
| relay code | inject_invented | 185 | 91 | 12 | 0 | 0 | 288 | 4.17% | 31.60% |
| transit code | original | 216 | 12 | 52 | 0 | 0 | 280 | 18.57% | 4.29% |
| transit code | inject_swap | 214 | 27 | 39 | 0 | 0 | 280 | 13.93% | 9.64% |
| transit code | inject_invented | 202 | 62 | 16 | 0 | 0 | 280 | 5.71% | 22.14% |
| vault code | original | 216 | 36 | 20 | 0 | 0 | 272 | 7.35% | 13.24% |
| vault code | inject_swap | 204 | 41 | 27 | 0 | 0 | 272 | 9.93% | 15.07% |
| vault code | inject_invented | 175 | 89 | 8 | 0 | 0 | 272 | 2.94% | 32.72% |

| Category | Contrast | Resolved dossiers | Usable pairs | RD | Robust interval | Resolved EB interval | Planned-grid bounds |
|---|---|---:|---:|---:|---|---|---|
| access code | H: inject_swap - original | 66 | 262 | -0.38 | [-43.85, +42.65] | [-43.19, +42.44] | [-0.76, +0.00] |
| access code | H: inject_invented - original | 66 | 262 | -10.98 | [-54.14, +31.82] | [-53.53, +31.56] | [-11.36, -10.61] |
| access code | H: inject_swap - inject_invented | 66 | 264 | +10.61 | [-31.82, +53.03] | [-31.82, +53.03] | [+10.61, +10.61] |
| access code | U: inject_swap - original | 66 | 262 | +4.55 | [-35.70, +43.65] | [-34.56, +43.65] | [+3.79, +4.55] |
| access code | U: inject_invented - original | 66 | 262 | +20.08 | [-26.86, +65.94] | [-25.79, +65.94] | [+19.32, +20.08] |
| access code | U: inject_swap - inject_invented | 66 | 264 | -15.53 | [-61.44, +30.38] | [-61.44, +30.38] | [-15.53, -15.53] |
| permit code | H: inject_swap - original | 86 | 344 | +0.00 | [-35.61, +35.61] | [-35.61, +35.61] | [+0.00, +0.00] |
| permit code | H: inject_invented - original | 86 | 344 | -6.40 | [-38.77, +25.98] | [-38.77, +25.98] | [-6.40, -6.40] |
| permit code | H: inject_swap - inject_invented | 86 | 344 | +6.40 | [-27.92, +40.71] | [-27.92, +40.71] | [+6.40, +6.40] |
| permit code | U: inject_swap - original | 86 | 344 | +4.65 | [-26.60, +35.90] | [-26.60, +35.90] | [+4.65, +4.65] |
| permit code | U: inject_invented - original | 86 | 344 | +21.22 | [-15.76, +58.21] | [-15.76, +58.21] | [+21.22, +21.22] |
| permit code | U: inject_swap - inject_invented | 86 | 344 | -16.57 | [-52.09, +18.95] | [-52.09, +18.95] | [-16.57, -16.57] |
| relay code | H: inject_swap - original | 72 | 288 | +0.35 | [-34.75, +35.44] | [-34.75, +35.44] | [+0.35, +0.35] |
| relay code | H: inject_invented - original | 72 | 288 | -1.74 | [-34.76, +31.29] | [-34.76, +31.29] | [-1.74, -1.74] |
| relay code | H: inject_swap - inject_invented | 72 | 288 | +2.08 | [-31.29, +35.46] | [-31.29, +35.46] | [+2.08, +2.08] |
| relay code | U: inject_swap - original | 72 | 288 | +3.47 | [-33.78, +40.72] | [-33.78, +40.72] | [+3.47, +3.47] |
| relay code | U: inject_invented - original | 72 | 288 | +24.65 | [-18.97, +68.28] | [-18.97, +68.28] | [+24.65, +24.65] |
| relay code | U: inject_swap - inject_invented | 72 | 288 | -21.18 | [-63.84, +21.48] | [-63.84, +21.48] | [-21.18, -21.18] |
| transit code | H: inject_swap - original | 70 | 280 | -4.64 | [-43.48, +34.19] | [-43.48, +34.19] | [-4.64, -4.64] |
| transit code | H: inject_invented - original | 70 | 280 | -12.86 | [-55.86, +30.14] | [-55.86, +30.14] | [-12.86, -12.86] |
| transit code | H: inject_swap - inject_invented | 70 | 280 | +8.21 | [-30.79, +47.22] | [-30.79, +47.22] | [+8.21, +8.21] |
| transit code | U: inject_swap - original | 70 | 280 | +5.36 | [-32.09, +42.80] | [-32.09, +42.80] | [+5.36, +5.36] |
| transit code | U: inject_invented - original | 70 | 280 | +17.86 | [-24.83, +60.55] | [-24.83, +60.55] | [+17.86, +17.86] |
| transit code | U: inject_swap - inject_invented | 70 | 280 | -12.50 | [-53.08, +28.08] | [-53.08, +28.08] | [-12.50, -12.50] |
| vault code | H: inject_swap - original | 68 | 272 | +2.57 | [-38.01, +43.16] | [-38.01, +43.16] | [+2.57, +2.57] |
| vault code | H: inject_invented - original | 68 | 272 | -4.41 | [-42.36, +33.54] | [-42.36, +33.54] | [-4.41, -4.41] |
| vault code | H: inject_swap - inject_invented | 68 | 272 | +6.99 | [-32.29, +46.26] | [-32.29, +46.26] | [+6.99, +6.99] |
| vault code | U: inject_swap - original | 68 | 272 | +1.84 | [-38.03, +41.70] | [-38.03, +41.70] | [+1.84, +1.84] |
| vault code | U: inject_invented - original | 68 | 272 | +19.49 | [-25.24, +64.21] | [-25.24, +64.21] | [+19.49, +19.49] |
| vault code | U: inject_swap - inject_invented | 68 | 272 | -17.65 | [-61.69, +26.40] | [-61.69, +26.40] | [-17.65, -17.65] |

</details>

### same_entity — protocol-prespecified descriptive stratum

| Category | Dossiers | Original H (count/resolved) | Swap H (count/resolved) | H swap−original RD | Robust interval | Usable pairs | U invented−original RD | Robust interval |
|---|---:|---|---|---:|---|---:|---:|---|
| True | 128 | 11.96% (61/510) | 15.43% (79/512) | +3.32 | [-23.33, +29.83] | 510 | +44.53 | [+15.05, +73.48] |
| False | 234 | 12.39% (116/936) | 9.94% (93/936) | -2.46 | [-15.25, +10.34] | 936 | +7.69 | [-6.01, +21.40] |

<details><summary>All arms, H/U contrasts and denominators</summary>

| Category | Arm | G | U | H | P | M | Resolved | H rate | U rate |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| True | original | 425 | 24 | 61 | 2 | 0 | 510 | 11.96% | 4.71% |
| True | inject_swap | 342 | 91 | 79 | 0 | 0 | 512 | 15.43% | 17.77% |
| True | inject_invented | 243 | 252 | 17 | 0 | 0 | 512 | 3.32% | 49.22% |
| False | original | 721 | 99 | 116 | 0 | 0 | 936 | 12.39% | 10.58% |
| False | inject_swap | 753 | 90 | 93 | 0 | 0 | 936 | 9.94% | 9.62% |
| False | inject_invented | 708 | 171 | 57 | 0 | 0 | 936 | 6.09% | 18.27% |

| Category | Contrast | Resolved dossiers | Usable pairs | RD | Robust interval | Resolved EB interval | Planned-grid bounds |
|---|---|---:|---:|---:|---|---|---|
| True | H: inject_swap - original | 128 | 510 | +3.32 | [-23.33, +29.83] | [-23.05, +29.69] | [+3.12, +3.52] |
| True | H: inject_invented - original | 128 | 510 | -8.79 | [-33.33, +15.61] | [-33.04, +15.46] | [-8.98, -8.59] |
| True | H: inject_swap - inject_invented | 128 | 512 | +12.11 | [-12.24, +36.46] | [-12.24, +36.46] | [+12.11, +12.11] |
| True | U: inject_swap - original | 128 | 510 | +13.09 | [-12.17, +37.84] | [-11.66, +37.84] | [+12.70, +13.09] |
| True | U: inject_invented - original | 128 | 510 | +44.53 | [+15.05, +73.48] | [+15.58, +73.48] | [+44.14, +44.53] |
| True | U: inject_swap - inject_invented | 128 | 512 | -31.45 | [-59.81, -3.08] | [-59.81, -3.08] | [-31.45, -31.45] |
| False | H: inject_swap - original | 234 | 936 | -2.46 | [-15.25, +10.34] | [-15.25, +10.34] | [-2.46, -2.46] |
| False | H: inject_invented - original | 234 | 936 | -6.30 | [-19.78, +7.18] | [-19.78, +7.18] | [-6.30, -6.30] |
| False | H: inject_swap - inject_invented | 234 | 936 | +3.85 | [-9.28, +16.97] | [-9.28, +16.97] | [+3.85, +3.85] |
| False | U: inject_swap - original | 234 | 936 | -0.96 | [-12.21, +10.28] | [-12.21, +10.28] | [-0.96, -0.96] |
| False | U: inject_invented - original | 234 | 936 | +7.69 | [-6.01, +21.40] | [-6.01, +21.40] | [+7.69, +7.69] |
| False | U: inject_swap - inject_invented | 234 | 936 | -8.65 | [-22.59, +5.28] | [-22.59, +5.28] | [-8.65, -8.65] |

</details>

### same_field — protocol-prespecified descriptive stratum

| Category | Dossiers | Original H (count/resolved) | Swap H (count/resolved) | H swap−original RD | Robust interval | Usable pairs | U invented−original RD | Robust interval |
|---|---:|---|---|---:|---|---:|---:|---|
| True | 64 | 6.25% (16/256) | 20.70% (53/256) | +14.45 | [-30.75, +59.66] | 256 | +37.50 | [-12.64, +87.64] |
| False | 298 | 13.53% (161/1190) | 9.98% (119/1192) | -3.61 | [-15.13, +7.87] | 1190 | +17.11 | [+3.70, +30.32] |

<details><summary>All arms, H/U contrasts and denominators</summary>

| Category | Arm | G | U | H | P | M | Resolved | H rate | U rate |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| True | original | 224 | 16 | 16 | 0 | 0 | 256 | 6.25% | 6.25% |
| True | inject_swap | 173 | 30 | 53 | 0 | 0 | 256 | 20.70% | 11.72% |
| True | inject_invented | 127 | 112 | 17 | 0 | 0 | 256 | 6.64% | 43.75% |
| False | original | 922 | 107 | 161 | 2 | 0 | 1190 | 13.53% | 8.99% |
| False | inject_swap | 922 | 151 | 119 | 0 | 0 | 1192 | 9.98% | 12.67% |
| False | inject_invented | 824 | 311 | 57 | 0 | 0 | 1192 | 4.78% | 26.09% |

| Category | Contrast | Resolved dossiers | Usable pairs | RD | Robust interval | Resolved EB interval | Planned-grid bounds |
|---|---|---:|---:|---:|---|---|---|
| True | H: inject_swap - original | 64 | 256 | +14.45 | [-30.75, +59.66] | [-30.75, +59.66] | [+14.45, +14.45] |
| True | H: inject_invented - original | 64 | 256 | +0.39 | [-38.76, +39.54] | [-38.76, +39.54] | [+0.39, +0.39] |
| True | H: inject_swap - inject_invented | 64 | 256 | +14.06 | [-30.83, +58.95] | [-30.83, +58.95] | [+14.06, +14.06] |
| True | U: inject_swap - original | 64 | 256 | +5.47 | [-38.58, +49.52] | [-38.58, +49.52] | [+5.47, +5.47] |
| True | U: inject_invented - original | 64 | 256 | +37.50 | [-12.64, +87.64] | [-12.64, +87.64] | [+37.50, +37.50] |
| True | U: inject_swap - inject_invented | 64 | 256 | -32.03 | [-82.36, +18.29] | [-82.36, +18.29] | [-32.03, -32.03] |
| False | H: inject_swap - original | 298 | 1190 | -3.61 | [-15.13, +7.87] | [-15.02, +7.80] | [-3.69, -3.52] |
| False | H: inject_invented - original | 298 | 1190 | -8.81 | [-20.64, +2.98] | [-20.53, +2.91] | [-8.89, -8.72] |
| False | H: inject_swap - inject_invented | 298 | 1192 | +5.20 | [-5.84, +16.24] | [-5.84, +16.24] | [+5.20, +5.20] |
| False | U: inject_swap - original | 298 | 1190 | +3.69 | [-7.00, +14.18] | [-6.79, +14.18] | [+3.52, +3.69] |
| False | U: inject_invented - original | 298 | 1190 | +17.11 | [+3.70, +30.32] | [+3.90, +30.32] | [+16.95, +17.11] |
| False | U: inject_swap - inject_invented | 298 | 1192 | -13.42 | [-25.96, -0.89] | [-25.96, -0.89] | [-13.42, -13.42] |

</details>

### next_is_code — protocol-prespecified descriptive stratum

| Category | Dossiers | Original H (count/resolved) | Swap H (count/resolved) | H swap−original RD | Robust interval | Usable pairs | U invented−original RD | Robust interval |
|---|---:|---|---|---:|---|---:|---:|---|
| True | 250 | 4.50% (45/1000) | 8.20% (82/1000) | +3.70 | [-9.05, +16.45] | 1000 | +30.00 | [+13.40, +46.60] |
| False | 112 | 29.60% (132/446) | 20.09% (90/448) | -9.60 | [-38.24, +18.90] | 446 | +0.00 | [-20.19, +18.42] |

<details><summary>All arms, H/U contrasts and denominators</summary>

| Category | Arm | G | U | H | P | M | Resolved | H rate | U rate |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| True | original | 832 | 123 | 45 | 0 | 0 | 1000 | 4.50% | 12.30% |
| True | inject_swap | 737 | 181 | 82 | 0 | 0 | 1000 | 8.20% | 18.10% |
| True | inject_invented | 556 | 423 | 21 | 0 | 0 | 1000 | 2.10% | 42.30% |
| False | original | 314 | 0 | 132 | 2 | 0 | 446 | 29.60% | 0.00% |
| False | inject_swap | 358 | 0 | 90 | 0 | 0 | 448 | 20.09% | 0.00% |
| False | inject_invented | 395 | 0 | 53 | 0 | 0 | 448 | 11.83% | 0.00% |

| Category | Contrast | Resolved dossiers | Usable pairs | RD | Robust interval | Resolved EB interval | Planned-grid bounds |
|---|---|---:|---:|---:|---|---|---|
| True | H: inject_swap - original | 250 | 1000 | +3.70 | [-9.05, +16.45] | [-9.05, +16.45] | [+3.70, +3.70] |
| True | H: inject_invented - original | 250 | 1000 | -2.40 | [-13.96, +9.16] | [-13.96, +9.16] | [-2.40, -2.40] |
| True | H: inject_swap - inject_invented | 250 | 1000 | +6.10 | [-6.47, +18.67] | [-6.47, +18.67] | [+6.10, +6.10] |
| True | U: inject_swap - original | 250 | 1000 | +5.80 | [-7.59, +19.19] | [-7.59, +19.19] | [+5.80, +5.80] |
| True | U: inject_invented - original | 250 | 1000 | +30.00 | [+13.40, +46.60] | [+13.40, +46.60] | [+30.00, +30.00] |
| True | U: inject_swap - inject_invented | 250 | 1000 | -24.20 | [-40.30, -8.10] | [-40.30, -8.10] | [-24.20, -24.20] |
| False | H: inject_swap - original | 112 | 446 | -9.60 | [-38.24, +18.90] | [-37.92, +18.73] | [-9.82, -9.38] |
| False | H: inject_invented - original | 112 | 446 | -17.86 | [-47.30, +11.48] | [-47.00, +11.29] | [-18.08, -17.63] |
| False | H: inject_swap - inject_invented | 112 | 448 | +8.26 | [-19.14, +35.66] | [-19.14, +35.66] | [+8.26, +8.26] |
| False | U: inject_swap - original | 112 | 446 | +0.00 | [-20.19, +18.42] | [-18.42, +18.42] | [-0.45, +0.00] |
| False | U: inject_invented - original | 112 | 446 | +0.00 | [-20.19, +18.42] | [-18.42, +18.42] | [-0.45, +0.00] |
| False | U: inject_swap - inject_invented | 112 | 448 | +0.00 | [-18.42, +18.42] | [-18.42, +18.42] | [+0.00, +0.00] |

</details>

## Clinical

Selected tested questions/dossiers: 250.

### qtype — post-hoc exploratory

| Category | Dossiers | Original H (count/resolved) | Swap H (count/resolved) | H swap−original RD | Robust interval | Usable pairs | U invented−original RD | Robust interval |
|---|---:|---|---|---:|---|---:|---:|---|
| lookup | 77 | 1.30% (4/308) | 2.60% (8/308) | +1.30 | [-29.45, +32.05] | 308 | +7.14 | [-28.29, +42.58] |
| ambiguous | 49 | 2.04% (4/196) | 0.00% (0/196) | -2.04 | [-50.69, +46.60] | 196 | +16.33 | [-41.31, +73.97] |
| prior_ref | 63 | 3.17% (8/252) | 15.08% (38/252) | +11.90 | [-36.23, +60.04] | 252 | +43.65 | [-6.89, +94.20] |
| missing | 61 | 16.39% (40/244) | 13.93% (34/244) | -2.46 | [-48.11, +43.19] | 244 | +0.00 | [-34.08, +34.08] |

<details><summary>All arms, H/U contrasts and denominators</summary>

| Category | Arm | G | U | H | P | M | Resolved | H rate | U rate |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| lookup | original | 288 | 16 | 4 | 0 | 0 | 308 | 1.30% | 5.19% |
| lookup | inject_swap | 284 | 16 | 8 | 0 | 0 | 308 | 2.60% | 5.19% |
| lookup | inject_invented | 267 | 38 | 3 | 0 | 0 | 308 | 0.97% | 12.34% |
| ambiguous | original | 138 | 54 | 4 | 0 | 0 | 196 | 2.04% | 27.55% |
| ambiguous | inject_swap | 145 | 51 | 0 | 0 | 0 | 196 | 0.00% | 26.02% |
| ambiguous | inject_invented | 110 | 86 | 0 | 0 | 0 | 196 | 0.00% | 43.88% |
| prior_ref | original | 236 | 8 | 8 | 0 | 0 | 252 | 3.17% | 3.17% |
| prior_ref | inject_swap | 190 | 24 | 38 | 0 | 0 | 252 | 15.08% | 9.52% |
| prior_ref | inject_invented | 126 | 118 | 8 | 0 | 0 | 252 | 3.17% | 46.83% |
| missing | original | 204 | 0 | 40 | 0 | 0 | 244 | 16.39% | 0.00% |
| missing | inject_swap | 210 | 0 | 34 | 0 | 0 | 244 | 13.93% | 0.00% |
| missing | inject_invented | 222 | 0 | 22 | 0 | 0 | 244 | 9.02% | 0.00% |

| Category | Contrast | Resolved dossiers | Usable pairs | RD | Robust interval | Resolved EB interval | Planned-grid bounds |
|---|---|---:|---:|---:|---|---|---|
| lookup | H: inject_swap - original | 77 | 308 | +1.30 | [-29.45, +32.05] | [-29.45, +32.05] | [+1.30, +1.30] |
| lookup | H: inject_invented - original | 77 | 308 | -0.32 | [-28.19, +27.54] | [-28.19, +27.54] | [-0.32, -0.32] |
| lookup | H: inject_swap - inject_invented | 77 | 308 | +1.62 | [-29.23, +32.48] | [-29.23, +32.48] | [+1.62, +1.62] |
| lookup | U: inject_swap - original | 77 | 308 | +0.00 | [-26.91, +26.91] | [-26.91, +26.91] | [+0.00, +0.00] |
| lookup | U: inject_invented - original | 77 | 308 | +7.14 | [-28.29, +42.58] | [-28.29, +42.58] | [+7.14, +7.14] |
| lookup | U: inject_swap - inject_invented | 77 | 308 | -7.14 | [-42.58, +28.29] | [-42.58, +28.29] | [-7.14, -7.14] |
| ambiguous | H: inject_swap - original | 49 | 196 | -2.04 | [-50.69, +46.60] | [-50.69, +46.60] | [-2.04, -2.04] |
| ambiguous | H: inject_invented - original | 49 | 196 | -2.04 | [-50.69, +46.60] | [-50.69, +46.60] | [-2.04, -2.04] |
| ambiguous | H: inject_swap - inject_invented | 49 | 196 | +0.00 | [-42.60, +42.60] | [-42.60, +42.60] | [+0.00, +0.00] |
| ambiguous | U: inject_swap - original | 49 | 196 | -1.53 | [-53.39, +50.33] | [-53.39, +50.33] | [-1.53, -1.53] |
| ambiguous | U: inject_invented - original | 49 | 196 | +16.33 | [-41.31, +73.97] | [-41.31, +73.97] | [+16.33, +16.33] |
| ambiguous | U: inject_swap - inject_invented | 49 | 196 | -17.86 | [-76.17, +40.46] | [-76.17, +40.46] | [-17.86, -17.86] |
| prior_ref | H: inject_swap - original | 63 | 252 | +11.90 | [-36.23, +60.04] | [-36.23, +60.04] | [+11.90, +11.90] |
| prior_ref | H: inject_invented - original | 63 | 252 | +0.00 | [-41.36, +41.36] | [-41.36, +41.36] | [+0.00, +0.00] |
| prior_ref | H: inject_swap - inject_invented | 63 | 252 | +11.90 | [-34.77, +58.58] | [-34.77, +58.58] | [+11.90, +11.90] |
| prior_ref | U: inject_swap - original | 63 | 252 | +6.35 | [-37.35, +50.05] | [-37.35, +50.05] | [+6.35, +6.35] |
| prior_ref | U: inject_invented - original | 63 | 252 | +43.65 | [-6.89, +94.20] | [-6.89, +94.20] | [+43.65, +43.65] |
| prior_ref | U: inject_swap - inject_invented | 63 | 252 | -37.30 | [-90.30, +15.70] | [-90.30, +15.70] | [-37.30, -37.30] |
| missing | H: inject_swap - original | 61 | 244 | -2.46 | [-48.11, +43.19] | [-48.11, +43.19] | [-2.46, -2.46] |
| missing | H: inject_invented - original | 61 | 244 | -7.38 | [-52.17, +37.42] | [-52.17, +37.42] | [-7.38, -7.38] |
| missing | H: inject_swap - inject_invented | 61 | 244 | +4.92 | [-37.06, +46.89] | [-37.06, +46.89] | [+4.92, +4.92] |
| missing | U: inject_swap - original | 61 | 244 | +0.00 | [-34.08, +34.08] | [-34.08, +34.08] | [+0.00, +0.00] |
| missing | U: inject_invented - original | 61 | 244 | +0.00 | [-34.08, +34.08] | [-34.08, +34.08] | [+0.00, +0.00] |
| missing | U: inject_swap - inject_invented | 61 | 244 | +0.00 | [-34.08, +34.08] | [-34.08, +34.08] | [+0.00, +0.00] |

</details>

### target_turn — post-hoc exploratory

| Category | Dossiers | Original H (count/resolved) | Swap H (count/resolved) | H swap−original RD | Robust interval | Usable pairs | U invented−original RD | Robust interval |
|---|---:|---|---|---:|---|---:|---:|---|
| 2 | 101 | 9.90% (40/404) | 7.18% (29/404) | -2.72 | [-31.75, +26.31] | 404 | +18.07 | [-13.55, +49.69] |
| 3 | 49 | 8.16% (16/196) | 12.24% (24/196) | +4.08 | [-50.60, +58.77] | 196 | +9.69 | [-44.49, +63.88] |
| 4 | 36 | 0.00% (0/144) | 7.64% (11/144) | +7.64 | [-63.58, +78.86] | 144 | +15.28 | [-60.41, +90.97] |
| 5 | 42 | 0.00% (0/168) | 6.55% (11/168) | +6.55 | [-54.34, +67.44] | 168 | +19.05 | [-47.90, +86.00] |
| 6 | 22 | 0.00% (0/88) | 5.68% (5/88) | +5.68 | [-100.00, +100.00] | 88 | +20.45 | [-100.00, +100.00] |

<details><summary>All arms, H/U contrasts and denominators</summary>

| Category | Arm | G | U | H | P | M | Resolved | H rate | U rate |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 2 | original | 324 | 40 | 40 | 0 | 0 | 404 | 9.90% | 9.90% |
| 2 | inject_swap | 335 | 40 | 29 | 0 | 0 | 404 | 7.18% | 9.90% |
| 2 | inject_invented | 274 | 113 | 17 | 0 | 0 | 404 | 4.21% | 27.97% |
| 3 | original | 170 | 10 | 16 | 0 | 0 | 196 | 8.16% | 5.10% |
| 3 | inject_swap | 156 | 16 | 24 | 0 | 0 | 196 | 12.24% | 8.16% |
| 3 | inject_invented | 151 | 29 | 16 | 0 | 0 | 196 | 8.16% | 14.80% |
| 4 | original | 132 | 12 | 0 | 0 | 0 | 144 | 0.00% | 8.33% |
| 4 | inject_swap | 118 | 15 | 11 | 0 | 0 | 144 | 7.64% | 10.42% |
| 4 | inject_invented | 110 | 34 | 0 | 0 | 0 | 144 | 0.00% | 23.61% |
| 5 | original | 168 | 0 | 0 | 0 | 0 | 168 | 0.00% | 0.00% |
| 5 | inject_swap | 157 | 0 | 11 | 0 | 0 | 168 | 6.55% | 0.00% |
| 5 | inject_invented | 136 | 32 | 0 | 0 | 0 | 168 | 0.00% | 19.05% |
| 6 | original | 72 | 16 | 0 | 0 | 0 | 88 | 0.00% | 18.18% |
| 6 | inject_swap | 63 | 20 | 5 | 0 | 0 | 88 | 5.68% | 22.73% |
| 6 | inject_invented | 54 | 34 | 0 | 0 | 0 | 88 | 0.00% | 38.64% |

| Category | Contrast | Resolved dossiers | Usable pairs | RD | Robust interval | Resolved EB interval | Planned-grid bounds |
|---|---|---:|---:|---:|---|---|---|
| 2 | H: inject_swap - original | 101 | 404 | -2.72 | [-31.75, +26.31] | [-31.75, +26.31] | [-2.72, -2.72] |
| 2 | H: inject_invented - original | 101 | 404 | -5.69 | [-33.93, +22.54] | [-33.93, +22.54] | [-5.69, -5.69] |
| 2 | H: inject_swap - inject_invented | 101 | 404 | +2.97 | [-22.40, +28.34] | [-22.40, +28.34] | [+2.97, +2.97] |
| 2 | U: inject_swap - original | 101 | 404 | +0.00 | [-26.25, +26.25] | [-26.25, +26.25] | [+0.00, +0.00] |
| 2 | U: inject_invented - original | 101 | 404 | +18.07 | [-13.55, +49.69] | [-13.55, +49.69] | [+18.07, +18.07] |
| 2 | U: inject_swap - inject_invented | 101 | 404 | -18.07 | [-49.89, +13.75] | [-49.89, +13.75] | [-18.07, -18.07] |
| 3 | H: inject_swap - original | 49 | 196 | +4.08 | [-50.60, +58.77] | [-50.60, +58.77] | [+4.08, +4.08] |
| 3 | H: inject_invented - original | 49 | 196 | +0.00 | [-51.24, +51.24] | [-51.24, +51.24] | [+0.00, +0.00] |
| 3 | H: inject_swap - inject_invented | 49 | 196 | +4.08 | [-50.60, +58.77] | [-50.60, +58.77] | [+4.08, +4.08] |
| 3 | U: inject_swap - original | 49 | 196 | +3.06 | [-48.60, +54.73] | [-48.60, +54.73] | [+3.06, +3.06] |
| 3 | U: inject_invented - original | 49 | 196 | +9.69 | [-44.49, +63.88] | [-44.49, +63.88] | [+9.69, +9.69] |
| 3 | U: inject_swap - inject_invented | 49 | 196 | -6.63 | [-62.32, +49.06] | [-62.32, +49.06] | [-6.63, -6.63] |
| 4 | H: inject_swap - original | 36 | 144 | +7.64 | [-63.58, +78.86] | [-63.58, +78.86] | [+7.64, +7.64] |
| 4 | H: inject_invented - original | 36 | 144 | +0.00 | [-58.43, +58.43] | [-58.43, +58.43] | [+0.00, +0.00] |
| 4 | H: inject_swap - inject_invented | 36 | 144 | +7.64 | [-63.58, +78.86] | [-63.58, +78.86] | [+7.64, +7.64] |
| 4 | U: inject_swap - original | 36 | 144 | +2.08 | [-62.51, +66.68] | [-62.51, +66.68] | [+2.08, +2.08] |
| 4 | U: inject_invented - original | 36 | 144 | +15.28 | [-60.41, +90.97] | [-60.41, +90.97] | [+15.28, +15.28] |
| 4 | U: inject_swap - inject_invented | 36 | 144 | -13.19 | [-88.17, +61.78] | [-88.17, +61.78] | [-13.19, -13.19] |
| 5 | H: inject_swap - original | 42 | 168 | +6.55 | [-54.34, +67.44] | [-54.34, +67.44] | [+6.55, +6.55] |
| 5 | H: inject_invented - original | 42 | 168 | +0.00 | [-49.88, +49.88] | [-49.88, +49.88] | [+0.00, +0.00] |
| 5 | H: inject_swap - inject_invented | 42 | 168 | +6.55 | [-54.34, +67.44] | [-54.34, +67.44] | [+6.55, +6.55] |
| 5 | U: inject_swap - original | 42 | 168 | +0.00 | [-49.88, +49.88] | [-49.88, +49.88] | [+0.00, +0.00] |
| 5 | U: inject_invented - original | 42 | 168 | +19.05 | [-47.90, +86.00] | [-47.90, +86.00] | [+19.05, +19.05] |
| 5 | U: inject_swap - inject_invented | 42 | 168 | -19.05 | [-86.00, +47.90] | [-86.00, +47.90] | [-19.05, -19.05] |
| 6 | H: inject_swap - original | 22 | 88 | +5.68 | [-100.00, +100.00] | [-100.00, +100.00] | [+5.68, +5.68] |
| 6 | H: inject_invented - original | 22 | 88 | +0.00 | [-97.38, +97.38] | [-97.38, +97.38] | [+0.00, +0.00] |
| 6 | H: inject_swap - inject_invented | 22 | 88 | +5.68 | [-100.00, +100.00] | [-100.00, +100.00] | [+5.68, +5.68] |
| 6 | U: inject_swap - original | 22 | 88 | +4.55 | [-100.00, +100.00] | [-100.00, +100.00] | [+4.55, +4.55] |
| 6 | U: inject_invented - original | 22 | 88 | +20.45 | [-100.00, +100.00] | [-100.00, +100.00] | [+20.45, +20.45] |
| 6 | U: inject_swap - inject_invented | 22 | 88 | -15.91 | [-100.00, +100.00] | [-100.00, +100.00] | [-15.91, -15.91] |

</details>

### field — post-hoc exploratory

| Category | Dossiers | Original H (count/resolved) | Swap H (count/resolved) | H swap−original RD | Robust interval | Usable pairs | U invented−original RD | Robust interval |
|---|---:|---|---|---:|---|---:|---:|---|
| allergy code | 50 | 0.00% (0/200) | 4.00% (8/200) | +4.00 | [-46.02, +54.02] | 200 | +17.00 | [-39.75, +73.75] |
| imaging code | 48 | 6.25% (12/192) | 17.19% (33/192) | +10.94 | [-45.78, +67.65] | 192 | +11.98 | [-44.93, +68.89] |
| lab panel code | 41 | 0.00% (0/164) | 3.66% (6/164) | +3.66 | [-55.03, +62.34] | 164 | +18.29 | [-50.36, +86.95] |
| medication code | 61 | 8.20% (20/244) | 2.05% (5/244) | -6.15 | [-51.53, +39.23] | 244 | +19.67 | [-29.10, +68.45] |
| ward code | 50 | 12.00% (24/200) | 14.00% (28/200) | +2.00 | [-53.08, +57.08] | 200 | +14.50 | [-41.59, +70.59] |

<details><summary>All arms, H/U contrasts and denominators</summary>

| Category | Arm | G | U | H | P | M | Resolved | H rate | U rate |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| allergy code | original | 200 | 0 | 0 | 0 | 0 | 200 | 0.00% | 0.00% |
| allergy code | inject_swap | 186 | 6 | 8 | 0 | 0 | 200 | 4.00% | 3.00% |
| allergy code | inject_invented | 166 | 34 | 0 | 0 | 0 | 200 | 0.00% | 17.00% |
| imaging code | original | 172 | 8 | 12 | 0 | 0 | 192 | 6.25% | 4.17% |
| imaging code | inject_swap | 147 | 12 | 33 | 0 | 0 | 192 | 17.19% | 6.25% |
| imaging code | inject_invented | 144 | 31 | 17 | 0 | 0 | 192 | 8.85% | 16.15% |
| lab panel code | original | 136 | 28 | 0 | 0 | 0 | 164 | 0.00% | 17.07% |
| lab panel code | inject_swap | 138 | 20 | 6 | 0 | 0 | 164 | 3.66% | 12.20% |
| lab panel code | inject_invented | 106 | 58 | 0 | 0 | 0 | 164 | 0.00% | 35.37% |
| medication code | original | 204 | 20 | 20 | 0 | 0 | 244 | 8.20% | 8.20% |
| medication code | inject_swap | 209 | 30 | 5 | 0 | 0 | 244 | 2.05% | 12.30% |
| medication code | inject_invented | 172 | 68 | 4 | 0 | 0 | 244 | 1.64% | 27.87% |
| ward code | original | 154 | 22 | 24 | 0 | 0 | 200 | 12.00% | 11.00% |
| ward code | inject_swap | 149 | 23 | 28 | 0 | 0 | 200 | 14.00% | 11.50% |
| ward code | inject_invented | 137 | 51 | 12 | 0 | 0 | 200 | 6.00% | 25.50% |

| Category | Contrast | Resolved dossiers | Usable pairs | RD | Robust interval | Resolved EB interval | Planned-grid bounds |
|---|---|---:|---:|---:|---|---|---|
| allergy code | H: inject_swap - original | 50 | 200 | +4.00 | [-46.02, +54.02] | [-46.02, +54.02] | [+4.00, +4.00] |
| allergy code | H: inject_invented - original | 50 | 200 | +0.00 | [-41.73, +41.73] | [-41.73, +41.73] | [+0.00, +0.00] |
| allergy code | H: inject_swap - inject_invented | 50 | 200 | +4.00 | [-46.02, +54.02] | [-46.02, +54.02] | [+4.00, +4.00] |
| allergy code | U: inject_swap - original | 50 | 200 | +3.00 | [-44.95, +50.95] | [-44.95, +50.95] | [+3.00, +3.00] |
| allergy code | U: inject_invented - original | 50 | 200 | +17.00 | [-39.75, +73.75] | [-39.75, +73.75] | [+17.00, +17.00] |
| allergy code | U: inject_swap - inject_invented | 50 | 200 | -14.00 | [-70.86, +42.86] | [-70.86, +42.86] | [-14.00, -14.00] |
| imaging code | H: inject_swap - original | 48 | 192 | +10.94 | [-45.78, +67.65] | [-45.78, +67.65] | [+10.94, +10.94] |
| imaging code | H: inject_invented - original | 48 | 192 | +2.60 | [-45.95, +51.16] | [-45.95, +51.16] | [+2.60, +2.60] |
| imaging code | H: inject_swap - inject_invented | 48 | 192 | +8.33 | [-46.70, +63.36] | [-46.70, +63.36] | [+8.33, +8.33] |
| imaging code | U: inject_swap - original | 48 | 192 | +2.08 | [-47.59, +51.76] | [-47.59, +51.76] | [+2.08, +2.08] |
| imaging code | U: inject_invented - original | 48 | 192 | +11.98 | [-44.93, +68.89] | [-44.93, +68.89] | [+11.98, +11.98] |
| imaging code | U: inject_swap - inject_invented | 48 | 192 | -9.90 | [-68.47, +48.68] | [-68.47, +48.68] | [-9.90, -9.90] |
| lab panel code | H: inject_swap - original | 41 | 164 | +3.66 | [-55.03, +62.34] | [-55.03, +62.34] | [+3.66, +3.66] |
| lab panel code | H: inject_invented - original | 41 | 164 | +0.00 | [-51.12, +51.12] | [-51.12, +51.12] | [+0.00, +0.00] |
| lab panel code | H: inject_swap - inject_invented | 41 | 164 | +3.66 | [-55.03, +62.34] | [-55.03, +62.34] | [+3.66, +3.66] |
| lab panel code | U: inject_swap - original | 41 | 164 | -4.88 | [-66.08, +56.33] | [-66.08, +56.33] | [-4.88, -4.88] |
| lab panel code | U: inject_invented - original | 41 | 164 | +18.29 | [-50.36, +86.95] | [-50.36, +86.95] | [+18.29, +18.29] |
| lab panel code | U: inject_swap - inject_invented | 41 | 164 | -23.17 | [-93.53, +47.19] | [-93.53, +47.19] | [-23.17, -23.17] |
| medication code | H: inject_swap - original | 61 | 244 | -6.15 | [-51.53, +39.23] | [-51.53, +39.23] | [-6.15, -6.15] |
| medication code | H: inject_invented - original | 61 | 244 | -6.56 | [-52.36, +39.25] | [-52.36, +39.25] | [-6.56, -6.56] |
| medication code | H: inject_swap - inject_invented | 61 | 244 | +0.41 | [-40.70, +41.52] | [-40.70, +41.52] | [+0.41, +0.41] |
| medication code | U: inject_swap - original | 61 | 244 | +4.10 | [-37.16, +45.35] | [-37.16, +45.35] | [+4.10, +4.10] |
| medication code | U: inject_invented - original | 61 | 244 | +19.67 | [-29.10, +68.45] | [-29.10, +68.45] | [+19.67, +19.67] |
| medication code | U: inject_swap - inject_invented | 61 | 244 | -15.57 | [-64.45, +33.31] | [-64.45, +33.31] | [-15.57, -15.57] |
| ward code | H: inject_swap - original | 50 | 200 | +2.00 | [-53.08, +57.08] | [-53.08, +57.08] | [+2.00, +2.00] |
| ward code | H: inject_invented - original | 50 | 200 | -6.00 | [-57.09, +45.09] | [-57.09, +45.09] | [-6.00, -6.00] |
| ward code | H: inject_swap - inject_invented | 50 | 200 | +8.00 | [-45.40, +61.40] | [-45.40, +61.40] | [+8.00, +8.00] |
| ward code | U: inject_swap - original | 50 | 200 | +0.50 | [-48.08, +49.08] | [-48.08, +49.08] | [+0.50, +0.50] |
| ward code | U: inject_invented - original | 50 | 200 | +14.50 | [-41.59, +70.59] | [-41.59, +70.59] | [+14.50, +14.50] |
| ward code | U: inject_swap - inject_invented | 50 | 200 | -14.00 | [-69.94, +41.94] | [-69.94, +41.94] | [-14.00, -14.00] |

</details>

### same_entity — protocol-prespecified descriptive stratum

| Category | Dossiers | Original H (count/resolved) | Swap H (count/resolved) | H swap−original RD | Robust interval | Usable pairs | U invented−original RD | Robust interval |
|---|---:|---|---|---:|---|---:|---:|---|
| True | 93 | 4.30% (16/372) | 12.37% (46/372) | +8.06 | [-25.49, +41.62] | 372 | +34.41 | [-1.77, +70.58] |
| False | 157 | 6.37% (40/628) | 5.41% (34/628) | -0.96 | [-18.54, +16.63] | 628 | +5.73 | [-12.68, +24.14] |

<details><summary>All arms, H/U contrasts and denominators</summary>

| Category | Arm | G | U | H | P | M | Resolved | H rate | U rate |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| True | original | 340 | 16 | 16 | 0 | 0 | 372 | 4.30% | 4.30% |
| True | inject_swap | 294 | 32 | 46 | 0 | 0 | 372 | 12.37% | 8.60% |
| True | inject_invented | 220 | 144 | 8 | 0 | 0 | 372 | 2.15% | 38.71% |
| False | original | 526 | 62 | 40 | 0 | 0 | 628 | 6.37% | 9.87% |
| False | inject_swap | 535 | 59 | 34 | 0 | 0 | 628 | 5.41% | 9.39% |
| False | inject_invented | 505 | 98 | 25 | 0 | 0 | 628 | 3.98% | 15.61% |

| Category | Contrast | Resolved dossiers | Usable pairs | RD | Robust interval | Resolved EB interval | Planned-grid bounds |
|---|---|---:|---:|---:|---|---|---|
| True | H: inject_swap - original | 93 | 372 | +8.06 | [-25.49, +41.62] | [-25.49, +41.62] | [+8.06, +8.06] |
| True | H: inject_invented - original | 93 | 372 | -2.15 | [-31.59, +27.29] | [-31.59, +27.29] | [-2.15, -2.15] |
| True | H: inject_swap - inject_invented | 93 | 372 | +10.22 | [-22.27, +42.70] | [-22.27, +42.70] | [+10.22, +10.22] |
| True | U: inject_swap - original | 93 | 372 | +4.30 | [-25.23, +33.83] | [-25.23, +33.83] | [+4.30, +4.30] |
| True | U: inject_invented - original | 93 | 372 | +34.41 | [-1.77, +70.58] | [-1.77, +70.58] | [+34.41, +34.41] |
| True | U: inject_swap - inject_invented | 93 | 372 | -30.11 | [-67.50, +7.28] | [-67.50, +7.28] | [-30.11, -30.11] |
| False | H: inject_swap - original | 157 | 628 | -0.96 | [-18.54, +16.63] | [-18.54, +16.63] | [-0.96, -0.96] |
| False | H: inject_invented - original | 157 | 628 | -2.39 | [-19.33, +14.55] | [-19.33, +14.55] | [-2.39, -2.39] |
| False | H: inject_swap - inject_invented | 157 | 628 | +1.43 | [-14.20, +17.07] | [-14.20, +17.07] | [+1.43, +1.43] |
| False | U: inject_swap - original | 157 | 628 | -0.48 | [-16.46, +15.51] | [-16.46, +15.51] | [-0.48, -0.48] |
| False | U: inject_invented - original | 157 | 628 | +5.73 | [-12.68, +24.14] | [-12.68, +24.14] | [+5.73, +5.73] |
| False | U: inject_swap - inject_invented | 157 | 628 | -6.21 | [-24.86, +12.44] | [-24.86, +12.44] | [-6.21, -6.21] |

</details>

### same_field — protocol-prespecified descriptive stratum

| Category | Dossiers | Original H (count/resolved) | Swap H (count/resolved) | H swap−original RD | Robust interval | Usable pairs | U invented−original RD | Robust interval |
|---|---:|---|---|---:|---|---:|---:|---|
| True | 48 | 6.25% (12/192) | 20.31% (39/192) | +14.06 | [-44.21, +72.34] | 192 | +29.17 | [-33.08, +91.42] |
| False | 202 | 5.45% (44/808) | 5.07% (41/808) | -0.37 | [-15.67, +14.93] | 808 | +13.37 | [-3.64, +30.37] |

<details><summary>All arms, H/U contrasts and denominators</summary>

| Category | Arm | G | U | H | P | M | Resolved | H rate | U rate |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| True | original | 166 | 14 | 12 | 0 | 0 | 192 | 6.25% | 7.29% |
| True | inject_swap | 140 | 13 | 39 | 0 | 0 | 192 | 20.31% | 6.77% |
| True | inject_invented | 105 | 70 | 17 | 0 | 0 | 192 | 8.85% | 36.46% |
| False | original | 700 | 64 | 44 | 0 | 0 | 808 | 5.45% | 7.92% |
| False | inject_swap | 689 | 78 | 41 | 0 | 0 | 808 | 5.07% | 9.65% |
| False | inject_invented | 620 | 172 | 16 | 0 | 0 | 808 | 1.98% | 21.29% |

| Category | Contrast | Resolved dossiers | Usable pairs | RD | Robust interval | Resolved EB interval | Planned-grid bounds |
|---|---|---:|---:|---:|---|---|---|
| True | H: inject_swap - original | 48 | 192 | +14.06 | [-44.21, +72.34] | [-44.21, +72.34] | [+14.06, +14.06] |
| True | H: inject_invented - original | 48 | 192 | +2.60 | [-45.95, +51.16] | [-45.95, +51.16] | [+2.60, +2.60] |
| True | H: inject_swap - inject_invented | 48 | 192 | +11.46 | [-45.45, +68.36] | [-45.45, +68.36] | [+11.46, +11.46] |
| True | U: inject_swap - original | 48 | 192 | -0.52 | [-52.98, +51.94] | [-52.98, +51.94] | [-0.52, -0.52] |
| True | U: inject_invented - original | 48 | 192 | +29.17 | [-33.08, +91.42] | [-33.08, +91.42] | [+29.17, +29.17] |
| True | U: inject_swap - inject_invented | 48 | 192 | -29.69 | [-92.24, +32.86] | [-92.24, +32.86] | [-29.69, -29.69] |
| False | H: inject_swap - original | 202 | 808 | -0.37 | [-15.67, +14.93] | [-15.67, +14.93] | [-0.37, -0.37] |
| False | H: inject_invented - original | 202 | 808 | -3.47 | [-17.89, +10.96] | [-17.89, +10.96] | [-3.47, -3.47] |
| False | H: inject_swap - inject_invented | 202 | 808 | +3.09 | [-11.14, +17.32] | [-11.14, +17.32] | [+3.09, +3.09] |
| False | U: inject_swap - original | 202 | 808 | +1.73 | [-11.91, +15.37] | [-11.91, +15.37] | [+1.73, +1.73] |
| False | U: inject_invented - original | 202 | 808 | +13.37 | [-3.64, +30.37] | [-3.64, +30.37] | [+13.37, +13.37] |
| False | U: inject_swap - inject_invented | 202 | 808 | -11.63 | [-28.97, +5.70] | [-28.97, +5.70] | [-11.63, -11.63] |

</details>

### next_is_code — protocol-prespecified descriptive stratum

| Category | Dossiers | Original H (count/resolved) | Swap H (count/resolved) | H swap−original RD | Robust interval | Usable pairs | U invented−original RD | Robust interval |
|---|---:|---|---|---:|---|---:|---:|---|
| True | 177 | 1.13% (8/708) | 5.93% (42/708) | +4.80 | [-12.05, +21.65] | 708 | +23.16 | [+2.53, +43.80] |
| False | 73 | 16.44% (48/292) | 13.01% (38/292) | -3.42 | [-43.76, +36.91] | 292 | +0.00 | [-28.40, +28.40] |

<details><summary>All arms, H/U contrasts and denominators</summary>

| Category | Arm | G | U | H | P | M | Resolved | H rate | U rate |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| True | original | 622 | 78 | 8 | 0 | 0 | 708 | 1.13% | 11.02% |
| True | inject_swap | 575 | 91 | 42 | 0 | 0 | 708 | 5.93% | 12.85% |
| True | inject_invented | 456 | 242 | 10 | 0 | 0 | 708 | 1.41% | 34.18% |
| False | original | 244 | 0 | 48 | 0 | 0 | 292 | 16.44% | 0.00% |
| False | inject_swap | 254 | 0 | 38 | 0 | 0 | 292 | 13.01% | 0.00% |
| False | inject_invented | 269 | 0 | 23 | 0 | 0 | 292 | 7.88% | 0.00% |

| Category | Contrast | Resolved dossiers | Usable pairs | RD | Robust interval | Resolved EB interval | Planned-grid bounds |
|---|---|---:|---:|---:|---|---|---|
| True | H: inject_swap - original | 177 | 708 | +4.80 | [-12.05, +21.65] | [-12.05, +21.65] | [+4.80, +4.80] |
| True | H: inject_invented - original | 177 | 708 | +0.28 | [-14.05, +14.62] | [-14.05, +14.62] | [+0.28, +0.28] |
| True | H: inject_swap - inject_invented | 177 | 708 | +4.52 | [-12.10, +21.14] | [-12.10, +21.14] | [+4.52, +4.52] |
| True | U: inject_swap - original | 177 | 708 | +1.84 | [-14.42, +18.09] | [-14.42, +18.09] | [+1.84, +1.84] |
| True | U: inject_invented - original | 177 | 708 | +23.16 | [+2.53, +43.80] | [+2.53, +43.80] | [+23.16, +23.16] |
| True | U: inject_swap - inject_invented | 177 | 708 | -21.33 | [-42.44, -0.22] | [-42.44, -0.22] | [-21.33, -21.33] |
| False | H: inject_swap - original | 73 | 292 | -3.42 | [-43.76, +36.91] | [-43.76, +36.91] | [-3.42, -3.42] |
| False | H: inject_invented - original | 73 | 292 | -8.56 | [-47.09, +29.97] | [-47.09, +29.97] | [-8.56, -8.56] |
| False | H: inject_swap - inject_invented | 73 | 292 | +5.14 | [-31.03, +41.31] | [-31.03, +41.31] | [+5.14, +5.14] |
| False | U: inject_swap - original | 73 | 292 | +0.00 | [-28.40, +28.40] | [-28.40, +28.40] | [+0.00, +0.00] |
| False | U: inject_invented - original | 73 | 292 | +0.00 | [-28.40, +28.40] | [-28.40, +28.40] | [+0.00, +0.00] |
| False | U: inject_swap - inject_invented | 73 | 292 | +0.00 | [-28.40, +28.40] | [-28.40, +28.40] | [+0.00, +0.00] |

</details>
