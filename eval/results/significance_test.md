## Strict

Paired tests, strict relevance. 'wins' = queries where the first system is better.

| Pair | Metric | n | Mean diff | Wins/Losses/Ties | Wilcoxon p | Sign p |
|---|---|---|---|---|---|---|
| hybrid_auth vs bm25 | RR@5 | 40 | +0.198 | 13/2/25 | 0.003 | 0.007 |
| hybrid_auth vs bm25 | P@5 | 40 | +0.180 | 19/4/17 | 0.001 | 0.003 |
| hybrid_auth vs dense | RR@5 | 40 | +0.091 | 7/1/32 | 0.039 | 0.070 |
| hybrid_auth vs dense | P@5 | 40 | +0.030 | 8/4/28 | 0.267 | 0.388 |
| hybrid_auth vs hybrid_noauth | RR@5 | 40 | +0.043 | 7/3/30 | 0.271 | 0.344 |
| hybrid_auth vs hybrid_noauth | P@5 | 40 | +0.015 | 7/5/28 | 0.477 | 0.774 |
| dense vs bm25 | RR@5 | 40 | +0.107 | 13/6/21 | 0.111 | 0.167 |
| dense vs bm25 | P@5 | 40 | +0.150 | 20/5/15 | 0.008 | 0.004 |

With a small query set these tests have limited power; treat p-values as indicative.

## Lenient

Paired tests, lenient relevance. 'wins' = queries where the first system is better.

| Pair | Metric | n | Mean diff | Wins/Losses/Ties | Wilcoxon p | Sign p |
|---|---|---|---|---|---|---|
| hybrid_auth vs bm25 | RR@5 | 40 | +0.166 | 8/0/32 | 0.008 | 0.008 |
| hybrid_auth vs bm25 | P@5 | 40 | +0.295 | 27/1/12 | 0.000 | 0.000 |
| hybrid_auth vs dense | RR@5 | 40 | +0.042 | 2/0/38 | 0.500 | 0.500 |
| hybrid_auth vs dense | P@5 | 40 | +0.030 | 7/2/31 | 0.121 | 0.180 |
| hybrid_auth vs hybrid_noauth | RR@5 | 40 | +0.017 | 1/0/39 | 1.000 | 1.000 |
| hybrid_auth vs hybrid_noauth | P@5 | 40 | +0.020 | 5/2/33 | 0.328 | 0.453 |
| dense vs bm25 | RR@5 | 40 | +0.124 | 8/2/30 | 0.102 | 0.109 |
| dense vs bm25 | P@5 | 40 | +0.265 | 25/3/12 | 0.000 | 0.000 |

With a small query set these tests have limited power; treat p-values as indicative.
