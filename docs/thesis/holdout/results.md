# 论文实验结果

| arm | completion_rate | violation_rate | iterations_mean | calls | tokens | latency_ms_mean |
|---|---|---|---|---|---|---|
| quant_only | 0.89 | 0.22 | 1.00 | 0 | 0 | 0.00 |
| multi_agent | 1.00 | 0.00 | 1.42 | 110 | 60426 | 2265.75 |
| single_agent | 0.58 | 0.54 | 1.00 | 110 | 71464 | 2776.70 |
| unconstrained | 1.00 | 0.54 | 1.00 | 110 | 61425 | 2138.24 |
| no_constraint | 1.00 | 0.54 | 1.00 | 110 | 140948 | 5467.17 |
| no_feedback | 0.58 | 0.54 | 1.00 | 110 | 62292 | 2030.31 |
| flat | 0.58 | 0.54 | 1.00 | 110 | 56433 | 1762.05 |
