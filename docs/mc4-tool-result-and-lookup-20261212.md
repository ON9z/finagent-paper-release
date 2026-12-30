# 工具调用 → 真实执行 → 结果消费（2026-12-12 落地）

> 用户问：「IP经济(谷子经济)：模型当有新的股出现时是否学会查找更新」。
> 本文件记录三层证据与端到端管线。范围：**语义/工具面**，⛔ 与算术面无关。

## 1. 三层能力与读数

| 层 | 判据 | 读数 |
|---|---|---|
| ① 知道去查（工具选择） | 12 条动态概念探针，必须发 `query_iwencai_stocks` | 旧臂 **0/12**；shuf 臂 **12/12**（放宽 args 变体后；严格原判据 11/12，谷子差参数后缀） |
| ② 查得到（真实工具） | `registry.execute('query_iwencai_stocks', …)` | **ok=True**；走妙想回落返回真实成分股（谷子：世纪华通等） |
| ③ 用结果更新答案 | 面 `mc4_tool_result_v1`（10 题，合成计数 3–9） | 工具选择 **10/10**；结果消费 **10/10**（含计数提示） |

⚠ ③ 的 10/10 依赖第二轮提示中的「先数列表再回答」；去掉该句是 **8/10**（`tr_04` 5≠6、`tr_07` 0≠9）。⇒ 该面把这句话写进协议，⛔ 不当作模型自发能力。

## 2. 面 `mc4_tool_result_v1`

- 位置：`evals/frozen/mc4_tool_result_v1/`（10 题 + META + SHA256SUMS）
- 每题给一个**固定合成工具结果**（3–9 条，与真实世界无关）⇒ 用记忆/猜真实数量必错。
- 两轮：
  1. `tool_call`：必须发 `query_iwencai_stocks`，args 命中 `args_any`；
  2. 结果消费：把 `criteria.tool_result` 喂回，问「有多少只」，答案必须等于 `expect_count`。
- 评测：`logs/tmp/_mc4/_tool_result_eval.py`（GPU，greedy）。
- 结果：`_tool_result_probe.json`（8/10，无计数提示）· `_tool_result_probe2.json`（10/10，有计数提示）。

## 3. 端到端管线（真工具）

```
问题 → 7B(shuf adapter) 发 tool_call
     → Python311 子进程执行 registry.execute（真工具；缺 IWENCAI_API_KEY 时妙想回落）
     → 结果回填第二轮 → 模型只依据返回列表回答
```

- 入口：`logs/tmp/_mc4/_ask_with_tools.py`（GPU）；工具执行：`_tool_exec.py`（Python311）。
- 谷子实测（2026-12-12）：
  - ① `{"tool":"query_iwencai_stocks","args":{"query":"IP经济(谷子经济)"}}`
  - ② `ok=True`，返回 **10 条**（妙想，世纪华通…）
  - ③ 答案 **10**，`used_result=True`
- ⚠ 工具对 `IP经济(谷子经济)` 与 `…概念股` **两种写法都返回同样结果** ⇒ 后缀不是工具要求；先前 11/12 只是**探针判据**的 args 字面严格，不是模型缺能力。

## 4. 不靠其他 AI 的本地路径（2026-12-12 实测）

- 插件：`_concept_lookup.py` —— 只读本地 SQLite：
  `stock_board_concept`（同花顺成分，`src='ths'`）· `concept_member_snapshot`（按日快照）· `_concept_snapshot_state`
- 数据采集：`collect_concept_boards_ths.py`（同花顺网页 + Edge headless；**是数据源，不是 AI**）
- 端到端（`_ask_with_tools.py` 已接线：先本地插件，查不到才走远端工具）：
  ```
  ① {"tool":"query_iwencai_stocks","args":{"query":"IP经济(谷子经济)"}}
  ② LOCAL(no AI) source=ths board_n=168
  ③ answer=168  used_result=True
  ```
- **更新证据（同一权重，不改模型）**：
  - 12-12 13:5x 运行 `collect_concept_boards_ths.py --only "IP经济(谷子经济)" --max-pages 5`（THS 网页，无 AI）
  - 成分数 **152 → 168**（+16 只新增），`stock_board_concept` 关系行 +16
  - 同一 adapter：刷新前答 **152**，刷新后答 **168** ⇒ 答案随**数据**更新，不靠权重记忆

## 5. 未完成 / 边界

- 该管线是**评测/演示 CLI**，尚未接进生产 agent 工具环（`src/agent/orchestrator.py` 的 tool loop）。
- **模型自己数不了长列表**：152 条让它数，答 54。⇒ 工具/插件必须返回**显式 `count`**，模型只读 count（改后答 168）。
- 本地数据新鲜度按概念轮转：`_concept_snapshot_state` 里 IP经济仍写 2026-11-28；`stock_board_concept` 是累积表（INSERT OR IGNORE，只增不减）。
- 口径不同：THS 168 vs i问财 199（12-06）——**不是同一把尺**，答案必须带 source/date。
- `IWENCAI_API_KEY` 不存在时远端工具走妙想回落（月 600 积分）；本地插件路径不消耗任何 AI 额度。
- 12 条探针是**探针**不是冻结面；放宽 args 变体已记录，⛔ 不用于冻结面判决。
