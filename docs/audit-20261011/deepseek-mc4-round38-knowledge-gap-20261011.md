# DeepSeek 咨询（2026-10-11）MC-4 第三十八轮：覆盖修好之后——金标答案不在题面里

> ⚠ 触发：用户 2026-10-11 逐字「蒸馏、训练模型一定要做、一定要成功、长期做且不断进步（利用一切手段进行研究、我全部同意、无需询问）」；本轮 = 覆盖修落地后宏平均几乎没动，残败面全是「金标要求题面未给的域知识」。
> ⚠ 结论**未落地** —— 本页只是提问与答复，落地另记。

- 时间：2026-10-11 15:51:06
- 模型：deepseek-flash
- 顾问回复 finish_reason=stop，2552 字符

---

## Q1 判决：尺子缺陷（题面未声明的规范化映射）

**唯一结论**：extract 的 `event_type` 金标若要求“表面词→规范标签”的映射，而题面只声明键名、不声明允许标签表，则评分函数不是题面的函数，是隐藏映射的猜测。该尺子不可复算，必须修：在 `build_prompt` 中声明 `Enum(event_type)` 与 `Alias(event_type, v)`；`index_code` 同理声明 `Name→Code` 表。不接受“靠密度学”的辩护，因为密度再高也不能把未声明约定变成可判定。

**当场判据**：对每个 `(x, y)` 与当前 prompt 计算
```
under_specified(x,y,prompt) =
  ∨_{f∈dom(y)} [
      y_f ∉ x
      ∧ y_f ∉ Enum(prompt,f)
      ∧ ¬∃a∈Alias(prompt,f,y_f): a ⊆ x
  ]
```
若 `under_specified=1`，该样本的金标值是题面未给约定。

- `x="600346 完成股份回购注销 0.7 万股"`，`y.event_type="回购注销"`：`回购注销 ∉ x`，`Enum` 空，`Alias` 空 → `under_specified=1`。
- `x="中证1000今日收涨 0.62%。"`，`y.index_code="000852"`：`000852 ∉ x`，无 `Name→Code` 表 → `under_specified=1`。

冻结字段：`U = |{(x,y)∈cf4_extract : under_specified=1}| / 71`。只要 `U>0`，尺子缺陷成立；实测失败集全落此列。

---

## Q2 裁决：选 (C) 题面侧注入 / 约束解码，不重训

**唯一结论**：下一步做 (C)。理由：(c) 已证明金标要求的答案不在题面；(e) 已证明重训侧此消彼长。A/B 都是训练侧，在缺声明映射时只会把更多表面词硬编码，不能修复“题面不可判定”。

**动作**：修改 `build_prompt` 的 extract 分支，注入：
- `event_type` 的 8 个允许取值；
- 从训练语料反推的 `Alias(event_type, v)`（如 `回购注销 ← 股份回购注销`）；
- `index_code` 的 `Name→Code` 表（如 `中证1000 → 000852`）。
不重训，直接评 cf4 的 extract 71 题。

**可证伪判据：一个数分开“3B 容量天花板”与“训练数据不够”**
用留一记忆探针数 `A_mem`：
```
从 corpus v3 中，对每个契约值 v 留出 1 条 (x,y)；
H = 留出集，|H| = |Enum(event_type)| + |index_code|；
删 H 重训 1 seed；
A_mem = (1/|H|) Σ_{(x,y)∈H} [ ŷ(x)=y ]
```
判决：
- `A_mem ≥ 0.90`：3B 能记住留出实例 → 失败来自数据覆盖/题面信息不够；
- `A_mem < 0.80`：3B 容量天花板；
- `0.80 ≤ A_mem < 0.90`：重复探针 3 seed，看 `A_mem` 标准差是否跨 0.80；跨则判容量不足。

命令：
```
python -m eval --bench cf4 --prompt build_prompt_v4_enum --model v3 --no_train --out cf4_v4_enum.jsonl
python -m probe --corpus corpus_v3 --holdout-per-value 1 --seed 0 --out A_mem.json
```

---

## Q3 判决：非训练侧解决

**唯一结论**：这类失败更适合题面/解码/后处理，不适合重训。判据是冲突率 `ρ`：
```
S = 训练语料中出现的表面词集合（如“定增”“披露”“问询”）
对 s∈S，统计其映射到的金标标签分布 P(Y|s)
ρ = |{s : H(Y|s) > 0 且 count_train(s) < K_min}| / |S|，K_min=5
```
若 `ρ>0` 且 `U>0`，则同一表面词在不同样本中被要求映射到不同规范标签，或金标不在题面。重训会在 `P(Y|s)` 上拟合噪声，必然此消彼长。实测 `event_type` 每个取值训练例数低于 `K_min`，且 `U>0`，所以判非训练侧。

**动作**：在 `build_prompt` 中显式给出 `Enum` 与 `Alias`；若模型仍不遵守，加 grammar/约束解码，把 `event_type` 输出限制在 `Enum` 内，把 `index_code` 限制在 `CodeMap` 内。后处理只做规范化映射，不引入新标签。

---

## Q4 唯一下一步动作 + 停止条件

**动作**：只改 `build_prompt` 的 extract 分支，注入 `event_type` 枚举 + 别名表 + `index_code` 名称→代码表；冻结模型与解码参数，评 cf4 的 extract 71 题。

**停止条件**（一个数，当场可算）：
```
F0 = 注入前 cf4_extract 失败数
F1 = 注入后同一 cf4_extract 失败数
ΔF = F0 - F1
若 ΔF / F0 < 0.40 → 停止题面注入路线，转 A_mem 探针；
若 ΔF / F0 ≥ 0.40 → 继续把同一注入推广到 tool_call 的 index_code 参数，并重评 cf4 全量。
```
`ΔF/F0 < 0.40` 是停止门：说明别名/代码表注入修不动大部分 extract 失败，题面侧不是主因；反之继续沿非训练侧推进。
