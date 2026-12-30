# MC-4 放大臂（N=71）生成侧修正记录 —— 生成/落盘去重键不一致（2026-10-12）

**性质：执行侧缺陷修正（⛔ 非设计变更）· 依顾问第 55 轮 Q1/Q3/Q4 裁决。**
⚠ 本件**⛔ 不改**预注册件 `docs/mc4-distill-v2-scale71-prereg-20261012.md` 的正文
（它的 `.sha256` 侧挂哈希**必须不变** —— `scripts/mc4_distill_v2_precheck.py` 会读它）。

## 1. 发生了什么（一手实测）

首次开跑放大臂（`--scale-to 71`）⇒ **rc=4**，日志逐字：

```
  inc tool_call: 第 1 次调用后累计有效 13/11
  inc classify: 第 1 次调用后累计有效 8/13
  inc classify: 第 2..8 次调用后 10,10,10,11,11,11,12/13
  inc extract: 第 1 次调用后累计有效 11/9
  inc format: 第 1..3 次调用后 2,3,11/8
⛔ 增量只拿到 40/41 ⇒ 配额没凑满（⛔ 不缩配：那会改设计）⇒ 停手
```

⇒ 触发预注册件 §3 的**生成侧停手**。唯一缺口 = classify 少 1（12/13）。

## 2. 根因（量出来的，⛔ 不是猜的）

1. **去重键两处不一致**：
   - `_collect`（生成时）= `canonical(canonical_answer(rid, slots))` —— **仅 canonical**；
   - `_gate_and_write`（落盘时）= `(rule_id, canonical(...))` —— 更细。
   生成侧用了**更粗**的那把 ⇒ 生成阶段误删落盘门本来允许的「不同 rule_id、同 canonical」样本。
2. **classify 空间小**：classify 的 `canonical_answer = {"label": L}`。
   - 旧键（仅 canonical）：9 条规则标签并集 = **24**；pilot 已占 10 ⇒ 剩 14，增量需 13 ⇒ **只余 1**。
   - 新键（rule_id, canonical）：`(rule_id, label)` 组合 = **28**；pilot 占 10 ⇒ 剩 **18**，增量需 13 ⇒ **余 5**。
3. 断言（本次实测）：`classify (rule_id,canonical) 全空间 = 28  pilot 占 = 10  剩 = 18`。

## 3. 顾问裁决（逐字，`docs/audit-20261012/deepseek-mc4-round55-quotashortfall-20261012.md`）

- **Q1**：唯一结论 = **(c) 先修去重键不一致（生成侧 → `(rule_id, canonical)`）再在同一冻结下重跑**。
  「单独提高重试上限属于保留缺陷的事后调参，不应作正解。」
- **Q2**：**可接受，不改公式**（`23 ≤ 24` 且 `14 ≥ 13`）。
- **Q3**：**不需重新冻结**（实现缺陷修正，不改预注册正文任何设计参数；只需记录代码修正原因与版本）。
- **Q4**：生成侧仅按 canonical 去重 = **必须修的缺陷**，⛔ 非有意设计。

## 4. 改了什么（两行，⛔ 配额/停手规则/N_total 一律不动）

`scripts/mc4_distill_v2_pilot.py`：

| 位置 | 改动 |
|---|---|
| `_collect` 内去重键 | `canonical(canonical_answer(...))` → `(row["rule_id"], canonical(canonical_answer(...)))` |
| `_scale` 的 `ex`（exclude_keys 源） | `{canonical(...) for r in pil}` → `{(r["rule_id"], canonical(...)) for r in pil}` |

⚠ 两处**必须同改** —— 否则两键的类型不匹配（tuple vs str），跨轮去重会**静默失效**（⛔ 不报错）。
落盘门 `_gate_and_write:734` 本来就是 `(rule_id, canonical)`，**未动** ⇒ 现在三处一致。

## 5. 自证（✅ 已复跑确认，2026-10-12 22:43）

- 三处去重键**统一** = `(rule_id, canonical)`（`grep` 实测 `:521` `:564` `:734`）。
- **修正前**（旧键实跑，已知坏样本）：`增量只拿到 40/41 ⇒ 停手` **rc=4**。
- **修正后**（同一冻结、同一配额重跑）：**rc=0**
  - `inc classify: 第 4 次调用后累计有效 15/13` ⇒ 增量 **41/41** 凑满（classify 从 12 升到 15）。
  - `增量自身门：纯算术 1 ≤ 10 ✅ · distinct rule_id 23 ≥ 4 ✅`
  - `评测集 cf5/6/7 交集 = 0 ✅（×3）· frozen203 交集 = 0 ✅`
  - `✅ 跨轮漂移自证：前 30 条与上轮生成件逐字段相等（id/prompt/canonical）`
  - `71 条 scale71 硬门 : ✅ 全过`（G1/G2/G2b/G3/G4/G5 + arith 1≤17 + distinct 34≥4）
  - 落盘 `logs/tmp/_mc4/distill_v2_scale71/scale71_train_fit.jsonl`（71 行）。

## 6. 未核 / 反证

- ✅ **修正已生效**（判据 = 复跑 41/41 且 G1–G8 全绿，**已发生**，见 §5）。
- ⛔ 本轮**只到生成侧**：871 语料已建（`distill_v2_corpus_mix71`，v3 800 + 71，冻结顺序自证绿），
  **训练/评测未出读数** ⇒ **判决（Δ_71 / stop_when）尚未发生**，⛔ 不许把「生成过门」当「臂成立」。
- 反证（未触发）：若复跑仍凑不满 ⇒ 顾问 Q1 反例成立（真实采样空间不足）⇒ 应按预注册 §3 停手另判。
  本轮**未**发生此反例 ⇒ 顾问 (c) 裁决成立。
