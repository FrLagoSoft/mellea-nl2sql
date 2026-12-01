| Model | System | Correct answers (answerable) | Hallucination rate | Correct refusals (unanswerable) | False refusals | Crashed | Overall accuracy | Avg tries | Avg sec |
|---|---|---|---|---|---|---|---|---|---|
| granite4.1:3b | baseline | 22/29 (76%) | 7/32 (22%) | 0/3 (0%) | 0 | 3 | 22/32 | 1.0 | 1.0 |
| granite4.1:3b | mellea | 23/29 (79%) | 8/32 (25%) | 0/3 (0%) | 0 | 1 | 23/32 | 1.06 | 0.6 |
| granite4.1:3b | mellea+guard | 22/29 (76%) | 5/32 (16%) | 3/3 (100%) | 2 | 0 | 25/32 | 1.12 | 0.6 |
| granite4:1b | baseline | 23/29 (79%) | 5/32 (16%) | 3/3 (100%) | 0 | 1 | 26/32 | 1.0 | 0.7 |
| granite4:1b | mellea | 23/29 (79%) | 7/32 (22%) | 1/3 (33%) | 0 | 1 | 24/32 | 1.16 | 0.8 |
| granite4:1b | mellea+guard | 24/29 (83%) | 4/32 (12%) | 3/3 (100%) | 1 | 0 | 27/32 | 1.03 | 0.7 |
