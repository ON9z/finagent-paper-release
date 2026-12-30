# 论文实验结果

| arm | completion_rate | violation_rate | iterations_mean | calls | tokens | latency_ms_mean |
|---|---|---|---|---|---|---|
| quant_only | 0.85 | 0.31 | 1.00 | 0 | 0 | 0.00 |
| multi_agent | 1.00 | 0.00 | 1.44 | 110 | 57783 | 1822.38 |
| single_agent | 0.56 | 0.60 | 1.00 | 110 | 67709 | 2375.01 |
| unconstrained | 1.00 | 0.60 | 1.00 | 110 | 58802 | 1862.45 |
| no_constraint | 1.00 | 0.60 | 1.00 | 110 | 148273 | 5936.92 |
| no_feedback | 0.56 | 0.60 | 1.00 | 110 | 62971 | 1961.19 |
| flat | 0.56 | 0.60 | 1.00 | 110 | 54985 | 1784.92 |
