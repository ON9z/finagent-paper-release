# 论文实验结果

| arm | completion_rate | violation_rate | iterations_mean | calls | tokens | latency_ms_mean |
|---|---|---|---|---|---|---|
| quant_only | 0.78 | 0.44 | 1.00 | 0 | 0 | 0.00 |
| multi_agent | 1.00 | 0.00 | 1.34 | 50 | 28292 | 1889.52 |
| single_agent | 0.66 | 0.56 | 1.00 | 50 | 30498 | 2299.28 |
| unconstrained | 1.00 | 0.56 | 1.00 | 50 | 23127 | 1592.32 |
| no_constraint | 1.00 | 0.56 | 1.00 | 50 | 59201 | 5008.98 |
| no_feedback | 0.66 | 0.56 | 1.00 | 50 | 26018 | 1804.88 |
| flat | 0.66 | 0.56 | 1.00 | 50 | 26184 | 1790.14 |
