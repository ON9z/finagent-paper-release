# 论文实验结果

| arm | completion_rate | violation_rate | iterations_mean | calls | tokens | latency_ms_mean |
|---|---|---|---|---|---|---|
| quant_only | 0.80 | 0.40 | 1.00 | 0 | 0 | 0.00 |
| multi_agent | 1.00 | 0.00 | 1.72 | 50 | 27899 | 1895.84 |
| single_agent | 0.28 | 1.00 | 1.00 | 50 | 30765 | 2173.44 |
| unconstrained | 1.00 | 1.00 | 1.00 | 50 | 27607 | 1822.14 |
| no_constraint | 1.00 | 1.00 | 1.00 | 50 | 59399 | 4818.68 |
| no_feedback | 0.28 | 1.00 | 1.00 | 50 | 27407 | 1888.96 |
| flat | 0.28 | 1.00 | 1.00 | 50 | 25111 | 1836.12 |
