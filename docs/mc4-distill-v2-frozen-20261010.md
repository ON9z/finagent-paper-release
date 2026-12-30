# MC-4 蒸馏 v2 —— 冻结件（2026-10-10）

**状态：FROZEN —— 已冻结，⛔ 今夜不执行。** 本文件只冻结「形状 + 硬门 + 停手条件」，
⛔ 不含任何已产生的数据，也⛔ 不是执行许可。

## 0. 为什么单独一个文件（机制适配，不是新造机制）

- 本仓**已有**预注册机制：`docs/v3-preregistry.jsonl`（append-only + 链式哈希，写入器
  `src/agent/preregistry.py`）。⚠ **但它按【因子】定形** —— 必填 `factor` / `windows` /
  `direction` / `construct`，`windows` 被强制转成整数（`_parse_windows`），且
  `docs/preregistration-layered-validation.md` 的三层表是
  「上组合 / 过滤器 / 记录」的**因子**分层。
- 本对象 = **训练/蒸馏方法**，⛔ 不是因子 ⇒ 硬塞进去要在 `windows` 里编一个假值（= 说谎）。
  ⇒ 判据：**宁可用本仓另一条既有惯例**（`evals/run.py` 旁边记 `harness_sha256`；
  `v3-preregistry.chainhash` 是**旁挂哈希**）—— 即「冻结件正文」+「**旁挂 `.sha256`**」，
  ⛔ **不把哈希写进正文**（自指 = 结构上不可能，且「读回核」的基准⛔ 不能取自改动后的对象）。
- ⚠ 来源裁决：顾问第 27 轮 Q3（逐字「**蒸馏 v2 冻结**」）；正文口径见
  `docs/mc4-method-update-20261010.md` §7.2 / §7.4（**本文件是它的可核冻结副本**，
  ⚠ 若两者将来不一致 ⇒ **以本文件为准**，并在 §7 记一次订正）。

## 1. 冻结的流程（6 条，逐字取自 §7.2）

1. 老师**只生成 `prompt + canonical`** —— ⛔ **老师不产 criteria**。
2. **criteria 由确定性脚本从答案编译**，并用 `_score_*` 自证。
3. 每条附字段：`id / split=train_fit / type / prompt / canonical / criteria /
   skeleton_id / signature / source=teacher_gen / synthetic / generator / validation`。
4. **只进 `train_fit`** —— ⛔ 绝不碰 `mine` / `local_test`。
5. 先 **30 条 pilot**（按类型缺口分配）才允许放大。
6. ⚠ 「**300 是上限，不是目标**」。

## 2. 冻结的硬门（30 条 pilot，逐字取自 §7.2 第 5 条）

| # | 硬门 | 判据来源 |
|---|------|----------|
| G1 | `canonical_score == 1` | 每条 pilot |
| G2 | 至少一负例 `score == 0` | 每条 pilot |
| G3 | `criteria_selfcheck_pass_rate == 100%` | 全 pilot 聚合 |
| G4 | `skeleton_union_intersect(mine, local_test) == 0` | **并查集原子单元**（(skeleton, 签名)） |
| G5 | `format` 额外**值校验** pass | ⚠ 因 §7.3 实测 `_score_format` **不校值** |

⚠ `_score_*` 的自证口径（冻结，⛔ 不许中途放宽）：**canonical 必 1 · 负例必 0 ·
允许变体必 1 · 禁止变体必 0**。且必须**拿已知坏样本喂一遍**证明它会红（⛔「没跑」≠「通过」）。

## 3. 冻结的停手条件（逐字取自 §7.2 第 6 条）

- pilot 通过率 **< 80%** ⇒ 停
- 新增有效单元 **= 0** ⇒ 停
- 与 `mine`/`local_test` 交集 **> 0** ⇒ 停
⇒ ⭐ 停 = **不花剩下的 270 次**。

## 4. 冻结的老师预算口径

- 上限 = **300+ 次调用**（用户口头加码；原探针为 32 行 × R=5 = 160）。
- ⚠ **不是目标，是上限**：真实花费由 §2/§3 的 pilot 结果决定。
- ⛔ **对已有题重打一遍不在本件范围内** —— §7.3 实测：`classify`/`extract` 单解、
  `format` 多解是 scorer 漏洞（采纳 = 教错值）、`tool_call` 的真多解被 `RULE_TARGET_TYPES` 封
  ⇒ 那条路**当场死**（顾问第 27 轮 Q1 已毙）。

## 5. 反证 / 未核（⚠ 不许把本件当结论）

- 本件**零执行**：⛔ 无 pilot 结果、⛔ 无生成语料、⛔ 未动 `evals/frozen/`。
- **未核**：`criteria` 的**脚本编译器**尚不存在（今夜不写）。
- **未核**：30 条的**类型缺口分配比例**未定（依赖 §6.1 的多 seed 结果 + §8.2 的判决）。
- 反证信号：若 pilot 通过率 < 80% ⇒ **本形状证伪**，回到「蒸馏不增量」的旧结论
  （[[finagent-distillation-verdict-not-yet]]），⛔ 不许把否决框成「再调一下参数」。

## 6. 冻结哈希

旁挂：`docs/mc4-distill-v2-frozen-20261010.sha256`（sha256 of 本文件字节）。
核验：`sha256sum docs/mc4-distill-v2-frozen-20261010.md`（或
`python -X utf8 -c "import hashlib,pathlib;print(hashlib.sha256(pathlib.Path('docs/mc4-distill-v2-frozen-20261010.md').read_bytes()).hexdigest())"`）。

## 相关

- 正文：`docs/mc4-method-update-20261010.md` §7（蒸馏）/ §8（防、减）
- 尺子：`evals/frozen/tool_contract_v1/tasks.jsonl`（203 题）· 打分器 `evals/run.py`（⛔ 不可改）
- 顾问：`docs/audit-20261010/deepseek-mc4-round27-reshape-20261010.md`
