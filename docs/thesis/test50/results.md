# 论文实验结果

| arm | completion_rate | violation_rate | iterations_mean | calls | tokens | latency_ms_mean |
|---|---|---|---|---|---|---|
| quant_only | 0.76 | 0.44 | 1.00 | 0 | 0 | 0.00 |
| multi_agent | 1.00 | 0.00 | 1.76 | 50 | 29483 | 2671.14 |
| single_agent | 0.24 | 1.02 | 1.00 | 50 | 29228 | 2690.80 |
| unconstrained | 1.00 | 1.02 | 1.00 | 50 | 26496 | 2444.28 |
| no_constraint | 1.00 | 1.02 | 1.00 | 50 | 74763 | 7330.40 |
| no_feedback | 0.24 | 1.02 | 1.00 | 50 | 27387 | 2254.24 |
| flat | 0.24 | 1.02 | 1.00 | 50 | 30112 | 2722.92 |
