# Results: test split (40 judged queries)

Parameters: {'k1': 0.9, 'b': 0.3, 'lam': 0.2, 'gamma': 0.15, 'lam_noauth': 0.1}. Cutoff 5 (the judging pool depth); unjudged passages count as not relevant.

## Strict relevance (grade >= 2)

| System | P@1 | P@3 | P@5 | MRR@5 | AP@5 | nDCG@5 | Auth@5 |
|---|---|---|---|---|---|---|---|
| bm25 | 0.350 | 0.292 | 0.280 | 0.440 | 0.223 | 0.586 | 0.625 |
| dense | 0.425 | 0.433 | 0.430 | 0.547 | 0.342 | 0.807 | 0.790 |
| hybrid_noauth | 0.475 | 0.458 | 0.445 | 0.595 | 0.375 | 0.836 | 0.790 |
| hybrid_auth | 0.550 | 0.483 | 0.460 | 0.637 | 0.400 | 0.871 | 0.910 |

## Lenient relevance (grade >= 1)

| System | P@1 | P@3 | P@5 | MRR@5 | AP@5 | nDCG@5 | Auth@5 |
|---|---|---|---|---|---|---|---|
| bm25 | 0.800 | 0.650 | 0.645 | 0.834 | 0.352 | 0.586 | 0.625 |
| dense | 0.950 | 0.933 | 0.910 | 0.958 | 0.523 | 0.807 | 0.790 |
| hybrid_noauth | 0.975 | 0.933 | 0.920 | 0.983 | 0.538 | 0.836 | 0.790 |
| hybrid_auth | 1.000 | 0.950 | 0.940 | 1.000 | 0.566 | 0.871 | 0.910 |

## MRR@5 by category (strict)

| Category | n | bm25 | dense | hybrid_noauth | hybrid_auth |
|---|---|---|---|---|---|
| cap_gap | 3 | 0.667 | 0.667 | 0.667 | 0.667 |
| cpt | 5 | 0.067 | 0.290 | 0.440 | 0.400 |
| employment_other | 3 | 0.667 | 0.500 | 0.667 | 0.500 |
| grace_period | 4 | 0.500 | 0.688 | 0.562 | 0.708 |
| on_campus | 2 | 1.000 | 1.000 | 1.000 | 1.000 |
| opt | 6 | 0.250 | 0.306 | 0.361 | 0.500 |
| reduced_course_load | 2 | 0.500 | 1.000 | 1.000 | 1.000 |
| status | 2 | 0.250 | 0.500 | 0.500 | 0.500 |
| stem_opt | 5 | 0.700 | 0.767 | 0.900 | 0.900 |
| transfer | 3 | 0.333 | 0.389 | 0.389 | 0.556 |
| travel | 5 | 0.350 | 0.467 | 0.500 | 0.600 |

## Largest BM25 vs dense disagreements (strict RR)

| qid | query | RR bm25 | RR dense | bm25 top-1 | dense top-1 | Cause |
|---|---|---|---|---|---|---|
| Q14 | can an F-1 grad student take a leave of absence for fall and | 1.00 | 0.00 | university: Leave of Absence | university: F-1 Pre-Completion Optional Practical Tr | |
| Q20 | my OPT is pending and the employer needs a start date | 0.00 | 1.00 | community: B1/B2 visa change status to F1 (2018). N | university: Optional Practical Training | |
| Q33 | can i take only 2 classes my last semester | 0.00 | 1.00 | community: Travelling abroad after change of status | university: Optional Practical Training | |
| Q35 | stem extension how long and how do i apply | 0.00 | 1.00 | university: STEM OPT Extension | federal: Optional Practical Training Extension fo | |
| Q17 | does automatic visa revalidation apply if my visa expired an | 0.25 | 1.00 | community: Automatic US visa revalidation - boardin | university: Automatic Revalidation | |
| Q30 | do i need a new visa stamp if mine expired but my i20 is sti | 1.00 | 0.33 | university: Post-Completion Optional Practical Train | community: B1/B2 visa validity after getting F1 | |
| Q36 | does full time cpt kill my opt | 0.33 | 1.00 | university: Post-Completion OPT | university: Curricular Practical Training | |
| Q54 | What are the employer obligations under the 24-month STEM OP | 1.00 | 0.33 | regulation: 8 CFR 214.2 | university: STEM OPT Extension Based on a Prior Degr | |
| Q19 | is it allowed to work online on an F-1 visa | 1.00 | 0.50 | community: Adsense income (Online Blogging) issue f | university: On-Campus Employment for F-1 Students | |
| Q31 | how long can i stay in the us after i graduate | 0.00 | 0.50 | community: Applying for f1 visa after staying in US | community: How can international student stay perma | |
