# DeepSeek 咨询（2026-10-10）MC-4 第三十二轮：蒸馏 v2 的生成形状（老师生成新实例）

> ⚠ 触发：用户 2026-10-10 逐字「蒸馏一定要做、一定要成功（利用一切手段进行研究）」；形状属**口径边界** ⇒ 按「问 DeepSeek 是动作触发」，动手前问。
> ⚠ 结论**未落地** —— 本页只是提问与答复，落地另记。

- 时间：2026-10-10 23:56:07
- 模型：deepseek-flash
- 顾问回复 finish_reason=stop，3860 字符

---

## Q1 生成形状

**唯一结论：选 (c) 的强化版。**  
固定规则集 `R`，老师只负责 `prompt` 的自然语言表层 + `slots`；`canonical` 不由老师决定，必须由确定性执行器 `E(rule_id, slots)` 重算。老师若自报 `canonical`，只作为待核输入，不通过 `E` 即丢。

冻结语法：在现有 `prompt` 内固定前缀  
`[RULE=<rule_id>][SLOTS=<json>]\n<自然语言题面>`  
其余字段不变；若落库，新增两列 `rule_id`、`slots_json`，均由该前缀解析。

冻结断言：

```python
assert item.rule_id in R
assert item.canonical == E(item.rule_id, item.slots)
assert item.skeleton_id == sha1(item.rule_id + "|" + item.surface_tpl_id + "|" + item.slot_schema_id)
```

**为什么不会退化成 (a)/(b)：**

- 不退化成 (a)：老师无权发明规则语义；`canonical != E(prompt)` 即拒，G1 不靠老师答案自证。
- 不退化成 (b)：老师无权发明带新语义的模板；它只能生成 `surface_tpl`。若老师给出 `R` 外 `rule_id`，`E` 未定义，拒绝。
- 因此，新模板只在新颖在**自然语言表层 + 槽位组合**，不在规则语义。

---

## Q2 G1/G2 的牙齿

**唯一结论：G1 的非恒真形式是 `teacher_canonical == E(prompt)`。**  
`criteria = compile(canonical, prompt)` 后，`_score_criteria(criteria, canonical)==1` 仍是构造恒真。所以硬门必须写成：

```python
assert teacher_canonical == E(prompt)
assert _score_criteria(criteria, teacher_canonical) == 1
```

第一行才是牙齿；第二行只是自证 sanity check。

**G2 的牙齿：负例必须 schema 合法，但语义错，且仍被 criteria 判 0。**

```python
neg = deterministic_negative(prompt, teacher_canonical)
assert schema_valid(neg, prompt) == True
assert neg != E(prompt)
assert _score_criteria(criteria, neg) == 0
```

这逼出三件事：

- `format`：当前只校键在 + 类型对，不校值。负例只要同键同类型但值错，若 criteria 不编译值约束，就会得 1。所以 criteria 编译器必须从 `E(prompt)` 编译值谓词。
- `tool_call`：当前不拒多余 args。负例若多带 args，必须靠 criteria 里的 `forbid_args` 才能判 0。
- `extract`：`allow_extra=False` 已能拒多余字段，但仍需负例验证。
- `classify`：错标签负例必须判 0。

**占比上限：**

- 进入 G1 的题，必须 `recomputable == True`，占比 **100%**。否则该条 G1 恒真，不能计入硬门。
- 纯算术 `rule_id` 占比上限 **25%**；30 条 pilot 中最多 `floor(30*0.25)=7` 条。  
  可冻结检查：

```python
assert sum(x.recomputable for x in pilot) == 30
assert sum(x.rule_id in ARITH for x in pilot) <= 7
assert len(set(x.rule_id for x in pilot)) >= 4
```

这样不会把题全做成算术题；`tool_call/classify/extract/format` 都可有各自确定性规则，自然度由 `surface_tpl` 承担。

---

## Q3 30 条 pilot 分配

**唯一结论：按 `错误数 × 逆覆盖` 分配。**

公式：

```python
E = {"tool_call":10.8, "classify":11.2, "extract":4.6, "format":2.0}
R = {"tool_call":1.56, "classify":1.27, "extract":0.76, "format":0.38}
w_k = E[k] / R[k]
alloc = largest_remainder(30, w_k)
```

计算表：

| type | E | R | w=E/R | 30×w/Σw | 取整 |
|---|---:|---:|---:|---:|---:|
| tool_call | 10.8 | 1.56 | 6.923 | 7.676 | **7** |
| classify | 11.2 | 1.27 | 8.819 | 9.778 | **10** |
| extract | 4.6 | 0.76 | 6.053 | 6.711 | **7** |
| format | 2.0 | 0.38 | 5.263 | 5.836 | **6** |
| 合计 |  |  | 27.058 | 30.000 | **30** |

冻结断言：

```python
alloc = {"tool_call":7, "classify":10, "extract":7, "format":6}
assert sum(alloc.values()) == 30
```

**为什么另一个是错的：**

- 只按 (i) 错误数：tool_call/classify 会吃掉多数名额，忽略 tool_call 已 `1.56×` 过覆盖，边际收益低。
- 只按 (ii) 欠覆盖：format 会拿约 15 条，但 format 总错只有 `2.0`，最大可修 2 题，撑不起 `1.5pp(macro)`，浪费 pilot。
- 只按 (iii) 四类等分：不利用错误与覆盖信息，classify 的高错误被低估。
- 只按 (iv) 新颖度：新颖度是过滤条件 `skeleton_union_intersect==0`，不是分配权重；拿它当权重会把类型缺口随机化。

---

## Q4 成功定义 + 放大规则

### (1) 生成多少条才够

记 pilot 为 30 条。训练后，在同 seed 配对下测冻结 203 的 macro 提升：

```python
Delta_p_pp = (M_pilot - M_C0) * 100   # 单位 pp
delta_min = 1.5                        # pp
N_p = 30

N_total = ceil(delta_min * N_p / Delta_p_pp)
N_total = ceil(45 / Delta_p_pp)
```

- 若 `Delta_p_pp <= 0`，停手。
- 若 `N_total > 300`，停手，300 上限内达不到 `1.5pp`。
- 若 `N_total <= 30`，30 条即够，不再放大。
- 否则总生成 `N_total` 条，新增 `N_total - 30` 条。

例：`Delta_p_pp=0.6` ⇒ `N_total=75`；`Delta_p_pp=1.5` ⇒ `N_total=30`；`Delta_p_pp=0.15` ⇒ `N_total=300`。

### (2) 放大到 300 前还加哪一条观测

**唯一要加的观测：`Delta_p_pp >= 0.15`，即 `N_total <= 300`。**

这是因为：

```python
0.15 * (300/30) = 1.5pp
```

若 pilot 30 条在冻结 203 上的配对 macro 提升低于 `0.15pp`，线性外推到 300 也到不了 `δ_min=1.5pp`，放大无意义。

### (3) pilot 过了但训进模型后尺子不动

**唯一处置：判「蒸馏不增量」，停止 v2，回到旧结论。不允许在同一 v2 里再调形状。**

理由：v2 形状已冻结，pilot 已按该形状通过硬门；若训入后冻结 203 配对 macro 不动，说明该形状的边际增量为 0。此时再调形状会破坏预注册，使 G1–G5 与 pilot 失效。若还要继续，只能新开 v3，重新冻结形状、重新 pilot、重新硬门。
