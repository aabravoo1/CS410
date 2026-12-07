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
| Q14 | can an F-1 grad student take a leave of absence for fall and | 1.00 | 0.00 | university: Leave of Absence | university: F-1 Pre-Completion Optional Practical Tr | Dense drift on a multi-concept query: it matched "pre-completion OPT" and returned generic OPT pages (grade 1). BM25 matched the rarer phrase "leave of absence" and found the two passages that answer (grade 2). |
| Q20 | my OPT is pending and the employer needs a start date | 0.00 | 1.00 | community: B1/B2 visa change status to F1 (2018). N | university: Optional Practical Training | Keyword collision in BM25: "start date" and "pending" matched an M-1 program start date page and a B1/B2 change-of-status forum thread (grade 0). Dense understood the OPT context and found the EAD start-date rule. |
| Q33 | can i take only 2 classes my last semester | 0.00 | 1.00 | community: Travelling abroad after change of status | university: Optional Practical Training | Vocabulary mismatch: "only 2 classes my last semester" shares almost no words with "part-time registration in the final semester". BM25 matched incidental words ("take", "semester") and returned unrelated forum and leave-of-absence text; dense found three passages that answer. |
| Q35 | stem extension how long and how do i apply | 0.00 | 1.00 | university: STEM OPT Extension | federal: Optional Practical Training Extension fo | BM25 favors a long Purdue-specific passage that repeats "STEM extension" (the tuned b = 0.3 weakens length normalization, which may help long passages) over the passage that explains how to apply. The question words "how long and how do I apply" carry no signal for BM25. Dense matched the how-to intent. |
| Q17 | does automatic visa revalidation apply if my visa expired an | 0.25 | 1.00 | community: Automatic US visa revalidation - boardin | university: Automatic Revalidation | Forum answer outranking official text: BM25's top 3 are long first-person Stack Exchange accounts that repeat "automatic visa revalidation" but none was graded as answering the question (grade 1). Dense retrieved three official AVR explanations (grade 2). |
| Q30 | do i need a new visa stamp if mine expired but my i20 is sti | 1.00 | 0.33 | university: Post-Completion Optional Practical Train | community: B1/B2 visa validity after getting F1 | Dense drift: "visa" and "expired" pulled forum threads about B1/B2 validity and a German transit visa (grade 1). BM25 ranked a university OPT FAQ passage first (grade 2). Dense still found a grade-2 forum answer at rank 3. |
| Q36 | does full time cpt kill my opt | 0.33 | 1.00 | university: Post-Completion OPT | university: Curricular Practical Training | Vocabulary mismatch plus keyword hits in worked examples: BM25's top 2 are OPT FAQ examples that contain "full-time CPT" but do not answer (grade 0). The informal "kill my OPT" does not match "lose eligibility". Dense mapped it to the CPT/OPT-eligibility passages. |
| Q54 | What are the employer obligations under the 24-month STEM OP | 1.00 | 0.33 | regulation: 8 CFR 214.2 | university: STEM OPT Extension Based on a Prior Degr | Formal query that reuses regulation wording ("employer", "Form I-983"): BM25 ranks 8 CFR 214.2(f)(10)(ii)(C) first (grade 2). Dense preferred university explainers on completing the I-983, which describe the form rather than the employer's obligations (grade 1). |
| Q19 | is it allowed to work online on an F-1 visa | 1.00 | 0.50 | community: Adsense income (Online Blogging) issue f | university: On-Campus Employment for F-1 Students | Forum answer outranking official text, in BM25's favor: the Stack Exchange answers on online income directly state that remote work in the US is unauthorized (grade 2). Dense drifted from "work online" to on-campus employment (grade 1) and ranked the forum answer second. |
| Q31 | how long can i stay in the us after i graduate | 0.00 | 0.50 | community: Applying for f1 visa after staying in US | community: How can international student stay perma | Casual phrasing, both fail at rank 1: "stay in the US" matched unrelated forum threads (ESTA, Russian visa) in BM25, and a thread about staying permanently in dense (grade 1). The official 60-day rule appears at ranks 2 and 3 for dense only. |
