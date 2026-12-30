# DeepSeek 咨询：审计 keep 的可复核机制（2026-09-26）

## 我问的（抽象化后）

> 我在维护一个大型个人量化交易代码库（FinAgent）。库内有一套**内部审计 agent**：它逐条审阅一份 196 条的待办总账，对每条给出 action 字段，取值有 keep / update_cell / close / unverifiable / split。现在实测：196 条里有 94 条被打成 keep（= 不许关闭）。
> 
> 问题：**人类 owner 应以什么机制对待这 94 条 keep？**
> - 极端一：把 keep 当终审 ⇒ agent 的判决锁死账本，人无从降低存量（而且这个 keep 是 agent 判的，不是人判的）。
> - 极端二：每次复核都推翻 keep ⇒ 审计失去意义，且会把「已实测的否决」重新打开，产生翻工。
> 
> 请给出一个**可操作的中间机制**：谁能推翻 keep、凭什么样的证据、推翻时必须留下什么（留底/可复算证据）、如何避免「复核一次就把全部 keep 开掉」这类连锁，以及怎么让这个机制**自己不会腐烂**（例如审计本身也会过时）。请务实、给具体规则，不要只给原则。

## DeepSeek 的回答（逐字）

# 对 94 条 keep 的可操作中间机制

下面给一套可以直接落进 FinAgent 的规则。核心思想：**keep 不是"不许关闭"，而是"关闭需要走一条更贵的通道"**。把 keep 从"否决权"降级为"举证责任转移"。

---

## 1. 先把 keep 拆成三类（这一步不做，后面全是扯皮）

审计 agent 的 keep 现在是一个黑箱。要求它输出时必须带 `keep_reason`，只允许三种取值：

| 类型 | 含义 | 谁有权推翻 |
|---|---|---|
| `keep_evidence` | agent 引用了具体证据（代码行、回测记录、日志、commit）证明该条仍活跃 | **只有 owner**，且需反证 |
| `keep_policy` | 该条被某条规则/合规/风控约束钉住（如"实盘开关未关"） | **只有 owner + 该规则 owner 双签** |
| `keep_unverifiable` | agent 自己也没找到证据，只是"不敢关" | **owner 单签即可关**，且应优先清理 |

**规则 1.1**：任何 keep 若无法归入以上三类，视为 `keep_unverifiable`，自动降级。
**规则 1.2**：`keep_unverifiable` 占比若 > 30%，说明审计本身失效，触发 §5 的审计自检。

这一步直接把 94 条里"agent 不敢关"的部分和"agent 有证据"的部分分开——前者本来就该由人来关。

---

## 2. 谁能推翻 keep：分级授权，不是"人 vs agent"

不要设"人类 owner 一票否决"这种笼统权限。按**证据强度**分级：

- **L0 自动过期**：`keep_unverifiable` 且 90 天内无人引用 → 系统自动转 `close`，无需人签。这是默认泄压阀。
- **L1 owner 单签**：owner 可关闭任何 `keep_unverifiable`，或 `keep_evidence` 中证据已失效的条目。
- **L2 owner + 反证**：关闭 `keep_evidence` 必须附**反证**（见 §3），否则系统拒绝。
- **L3 双签**：关闭 `keep_policy` 需 owner + 该策略 owner 双签，且记录策略变更单号。

**规则 2.1**：agent 永远不能"锁死"账本——它只能提高关闭成本，不能禁止关闭。
**规则 2.2**：owner 也不能"一键全关"——L2/L3 的条目必须逐条附反证，系统层面禁止批量操作。

---

## 3. 推翻时必须留下什么：反证 + 可复算

关闭一条 keep 时，必须写入 `close_record`，字段强制：

```
close_record:
  todo_id
  closed_by: <owner_id>
  closed_at: <ts>
  keep_type: keep_evidence | keep_policy | keep_unverifiable
  counter_evidence:
    kind: code_grep | test_run | backtest | log_query | manual_inspect
    command: <可复算的命令或查询>
    result_hash: <输出哈希>
    observed_at: <ts>
  reopen_condition: <什么情况下这条应被重新打开>
```

**规则 3.1**：`counter_evidence.command` 必须是**可复算的**——别人跑同一条命令应得到同结果。禁止"我看过了"这种自由文本。
**规则 3.2**：`reopen_condition` 必填。这是防止"翻工"的关键：如果将来条件触发，系统自动重开，而不是靠人回忆。
**规则 3.3**：`keep_evidence` 的反证必须是**同一证据源**的反驳（agent 说"第 42 行还在"，你就得 grep 第 42 行），不能换维度。

---

## 4. 防止"复核一次全开掉"的连锁

这是最危险的操作风险。用**配额 + 冷却 + 抽样**三重限制：

- **规则 4.1 单次配额**：一次复核会话中，owner 最多关闭 `min(10, 当前 keep 总数 × 5%)` 条。94 条 → 单次最多 10 条。超出的进队列，下次再来。
- **规则 4.2 冷却**：同一 todo 被 close 后 7 天内不得 reopen；同一 owner 24 小时内不得对同一 `keep_type` 批量操作超过配额。
- **规则 4.3 抽样复核**：每次关闭后，随机抽 20% 由**另一个 reviewer**（或 agent 二次审）验证反证是否成立。抽检不通过 → 该批次全部回滚，owner 记一次。
- **规则 4.4 熔断**：若单周关闭率 > 30%，系统自动暂停关闭权限，触发 §5 审计自检。

配额不是官僚，是**强制 owner 逐条看证据**——批量关闭之所以危险，是因为它跳过了"读反证"这一步。

---

## 5. 让机制自己不腐烂：审计也会过时

审计 agent 的判决有保质期。规则：

- **规则 5.1 TTL**：每条 keep 带 `expires_at`，默认 90 天。到期未复核 → 自动降级为 `keep_unverifiable`，进入 L0 泄压通道。
- **规则 5.2 证据漂移检测**：agent 引用的证据（文件行、commit、回测 ID）若发生变更（文件被改、commit 被 revert、回测被覆盖），系统自动把该 keep 标 `stale`，强制重审。
- **规则 5.3 审计自检指标**（每月跑）：
  - `keep_unverifiable` 占比 > 30% → 审计失效
  - `keep_evidence` 中 `stale` 占比 > 20% → 证据链腐烂
  - 关闭后被 reopen 的比例 > 15% → 关闭质量差
  - 任一指标越线 → 冻结关闭权限，先修审计
- **规则 5.4 审计版本化**：agent 每次升级 prompt/模型/规则，旧判决全部标 `audit_version`，新版本必须重跑一遍，不能混用。
- **规则 5.5 反向抽样**：每月随机抽 10 条 `close` 的条目，让 agent 重新审。若 agent 又判 keep 且证据成立 → 说明当初关错了，回滚并记录。

---

## 6. 落地到 94 条的具体动作

1. 让 agent 重跑一遍，输出 `keep_reason` 三分类。预计 `keep_unverifiable` 会占相当比例。
2. `keep_unverifiable` 全部设 90 天 TTL，到期自动 close，owner 不用动手。
3. `keep_evidence` 逐条核对证据是否 `stale`，stale 的降级。
4. `keep_policy` 单独列表，找策略 owner 双签。
5. owner 每周开一次复核会话，配额 10 条，优先关 `keep_unverifiable` 和 `stale`。
6. 每月跑 §5.3 指标，越线就停手修审计。

---

## 一句话总结

**keep 不是"不许关"，是"关之前必须留下可复算的反证 + 重开条件"；owner 有最终关闭权，但被配额、冷却、抽检、TTL 四道闸限制；审计本身有保质期和自检指标，腐烂时自动冻结关闭权限。** 这样既不让 agent 锁死账本，也不让 owner 一键清空，还让机制自己能老化、能被发现老化。
