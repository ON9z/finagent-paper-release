# 复测登记册（2026-12-14）：之前所有模型研究

规则：同一 checkpoint + 同一题集 + **修正后的定义/缺陷**重跑；原数 vs 新数并列入台账；
不能复测（缺产物/仪器被否决）标「未核/不适用」，⛔ 不混过。

| # | 研究/主张 | 原结果 | 依赖件（存在性已查） | 复测命令 | 成本 | 状态 |
|---|---|---|---|---|---|---|
| RT1 | R-trace 蒸馏 | 16/28 | `_adapter_r_trace_full` + R test | `_mc4_eval_r_student.py --adapter ... --arm trace --set test --max-new 800` | ~8 min | **已复测 14:06：16/28（0.571，与原数同）** |
| RT2 | R3/R4 剂量 | 4/7、3/7 | `_adapter_r34` | 同上 `--type R3/R4` | ~10 min | **已复测 14:14/14:19：R3 4/7、R4 3/7（与原数同）** |
| RT3 | R2 clean 多步比率 | 1/13 | `_adapter_r2_clean` | 同上 `--type R2` | ~6 min | **已复测 14:21：0/7（原写 1/13 —— 分母不同，标『部分复测』）** |
| RT4 | quote v1 30 面（span） | 0.767 | `_adapter_quote_v1` + `_quote_eval_tasks.jsonl` | `_mc4_quote_eval.py --schema span` | ~6 min | **已复测 14:24：0.800（24/30；原 0.767=23/30，差 1 题）** |
| RT5 | quote v3（电池-only 遗忘） | 30 面 0.586 / multi-hop 0.1 | `_adapter_quote_v3` | 同上 | ~6 min | **已复测 14:27：30 面 final 0.586、multi-hop 0.1（与原数同）** |
| RT6 | v8r 四面 + guard | A 1.0/B/C/D 1.0；OOD 200/200 | `_adapter_quote_v8r` | `_mc4_v8_eval.py`（今日已跑：即新数） | 0 | 已复测(今日) |
| RT7 | P2 事实/安全 | 3.58 / 77-68 | F1 adapter | `_mc4_eval_p2_student.py`（v2 定义） | 31 条 | **已复测 17:00：F1+风险规则 facts 4.94 / no_cert 0.935 / risk 1.000（31/31）** |
| RT8 | 治理 120（含提示） | 1.0/1.0 | `_gov_*` 原始 | 重算即可（原始全存） | CPU | **已重算 14:36：system GATE PASS；model-only 0.383/0.667（与原数一致）** |
| RT9 | 解剖：L26 首 token 0.417、末层 override、早退 2/3/3、patching | 见 `docs/mc4-anatomy-r-20261212.md` | 同一 R adapter + 探针脚本 | `_mc4_anatomy_r/gen/layers/early_exit/patch` | ~40 min | **已复测 14:36（_retest_anatomy_r.json）** |
| RT10 | 解剖：梯度质量 99.4%@q、credit 抵消 99%、读出=一行 unembedding | 见台账/记忆 | 同 checkpoint + 探针 | 重跑对应探针 | ~40 min | **已复测 14:41（_retest_patch.json）** |
| RT11 | LLM 选股≈随机（工具驱动 12 日期） | t=0.04 | `_mc4_agent_eval.py` + 原始 | 重跑（同日期集） | ~20 min | **已复测：工具臂 diff_t 0.043（≈随机，与原数同）** |
| RT12 | 因子 0/61 过硬闸 | — | 自建因子库（用户否决） | — | — | **不适用**（D14） |
