# DeepSeek 咨询（2026-10-05）：**补上「成本口径」重跑脚本的设计形状**（账本行 `24` / `#362`）

> ⚠ 提问**不含**凭据、⛔ 不含用户数据、⛔ 不含真实路径/标识符；只含**机制形状 + 计数**。
> ⭐ 喂进去的前提**本笔已自核**：三口径与 A/B/C 三维度读自框架文档逐字；「成本口径无脚本」是 `ls` 实测；「`bt.backtest()` 签名无 `dynamic_cost`」读自源码签名。

## 我的提问（全文）

> # 待咨询：一套回测系统里「补上第三条判决口径的重跑脚本」——请挑形状的错
> 
> ## 背景（抽象化）
> 
> 一个 A 股因子回测系统，对每个因子算「净超额收益」（gross 减交易成本）与它的
> Newey-West t 值（`t_nw`）。
> 
> 系统有**三套判决口径**（caliber）：`NW-t` / `0.7-split` / `成本`。文档写死优先级：
> **成本 = 最终判决口径**（含流动性非线性 + 印花税按日期分档），`NW-t` = 中期，
> `0.7-split` = 探索。
> 
> 成本口径的实现有两个参数轴：
> 
> - `dynamic_cost`（bool）：开 = 按个股流动性（ILLIQ）非线性 + 印花税按日期分档；
>   关 = 静态常量成本。
> - `cost_scale`（float）：整体成本伸缩倍数。
> 
> 现状：**成本口径这一支没有单独的重跑脚本**，而另两支各有（`NW-t`、
> `0.7-split` 各一支）。文档逐字：「成本口径的 B/C 数据尚未重跑，『成本层』当前不可用」。
> 
> ## 翻转判定框架（文档写死）
> 
> 三个**维度** A/B/C：
> 
> - A = verdict 翻转（pass ↔ fail）
> - B = 净额**符号**翻转（sign）
> - C = 显著性翻转（|t| 跨 2.0）
> 
> 且规定两条硬约束：
> 
> 1. **口径间的比较只能叫「口径变化」，⛔ 不是「翻转」。**
> 2. **真翻转需要「同口径两测点」**（同一 caliber 下，旧测点 vs 新测点）；
>    若没有旧同口径测点 ⇒ 返回 `zero_object:no_same_caliber_baseline`
>    （⛔ **不是** `False` —— `False` 的含义是「测了，没翻」）。
> 
> ## 我要做的事
> 
> 补上成本口径那一支的重跑脚本。我打算这么做 —— 请**逐条挑错，尤其是没说出口的隐含假设**：
> 
> 1. **轴**：扫 `cost_scale ∈ {0.5, 1.0, 1.5}`（1.0 = 生产值）×
>    `dynamic_cost ∈ {True, False}`，共 4 个点；每个点对每个 (因子, horizon)
>    各跑一遍完整回测 + 过拟合检验 + 分 regime。默认只跑 5 个「在生产中被观察」的
>    因子 × 3 个 horizon；其余按需再跑。
> 
> 2. **落盘形状**：逐行落 (因子, horizon, 口径标签, `dynamic_cost`, `cost_scale`,
>    成本模型签名哈希, 净额, `t_nw`, verdict, 失败的门, regime 最差, B/C 维度标记)。
> 
> 3. **B/C 语义**：因为这是**单点测量**（每个口径只跑一次、没有「旧同口径测点」），
>    我打算让每一行都如实返回 `zero_object:no_same_caliber_baseline`。
>    ⚠ **但这里我有一个不自洽的地方想请你判**：这次重跑的**整个意义**，就是拿新的
>    成本口径数去比「**已有的生产记录数**」。而按框架，若「已有记录数」也是成本口径、
>    且成本模型版本没变，那它就是一个合法的「同口径旧测点」⇒ 那就**不是**
>    `zero_object`，而是真的两测点比较；可「成本模型有 3 个版本史」，若旧记录是旧版本
>    成本模型算的，比较就降级为「口径变化」。
>    ⇒ **「旧记录到底算不算同口径」，该由脚本自动判，还是必须在脚本里显式记录
>    「旧记录的成本模型版本」再由人判？** 我担心自动化会把「口径变化」伪装成「翻转」。
> 
> 4. **完成判据的形状**：这条待办的原始完成判据是**下游**的（「另一个系统的某道闸
>    不再恒为 False」），而那道闸**还有第二个阻塞**（与本条无关）⇒ 即使本条做完，
>    那道闸**仍会是 False**。
>    ⇒ **「本条做完」的诚实判据该写成什么？** 我倾向于把它闭成「缺脚本」这一半，
>    并显式写明「下游闸仍 False 的原因不是本条」。这个切法对吗？有没有更不容易被
>    后人误读的写法？
> 
> 5. **比例**：4 口径 × 5 因子 × 3 horizon = 60 次完整回测（每次含过拟合检验，
>    预计单次数十秒到数分钟）。这算合理，还是应该先只跑 1 个口径（生产值）作基线、
>    其余按需？
> 
> ## 请给
> 
> ① 我在 1-5 里哪几条的**形状**是错的（不是措辞，是形状）；
> ② 第 3、4 条的直接答案；
> ③ 你会怎么改这个脚本的最小骨架。

### 结论（`content`）

先说总形状：你把**测量行**、**两测点比较行**、**任务/闸门状态**揉成一层了。  
正确形状至少三层：

1. `measurement`：一个配置点跑出来的一条观测。  
2. `comparison`：拿 candidate 去比 baseline，才谈 A/B/C、`zero_object`、同口径/口径变化。  
3. `blocker/status`：任务完成、下游闸、第二阻塞，单独记。  

下面逐条说。

---

## ① 1-5 里形状错在哪

### 1. 轴与矩阵：形状错

- `cost_scale ∈ {0.5,1.0,1.5}` × `dynamic_cost ∈ {True,False}` 是 **3×2=6 个点**，不是 4 个点。  
  如果实际只跑 4 个，必须显式说明哪两个点被合并/剔除、为什么，不能口算成 4。
- “1.0 = 生产值”不完整。生产点应是一个二元组：  
  `(dynamic_cost=True, cost_scale=1.0)`，前提是文档里的最终成本口径确实含流动性非线性和印花税分档。  
  `(dynamic_cost=False, cost_scale=1.0)` 不是生产点，是静态成本对照。
- 参数扫描点不是天然“同口径新旧测点”。  
  `cost_scale=0.5` 比旧生产 `cost_scale=1.0`，这是参数扰动/敏感性分析，不是时间上的旧测点 vs 新测点。不能直接进 A/B/C 真翻转。
- 默认只跑 5 个“在生产中被观察”的因子，有选择偏差。  
  作为探索可以，但必须标 `exploratory=true`；作为完成判据或成本层可用判据，形状错。

### 2. 落盘形状：错

- `B/C 维度标记` 不是单点测量字段。  
  单点没有“符号翻转”“显著性翻转”。B/C 是 pairwise comparison 的结果。
- `zero_object` 也不是 measurement 字段。  
  它是“尝试找同口径旧 basline 但找不到”的比较结果。
- 需要至少两张表：`measurements` 和 `comparisons`，不能一行塞完。
- `口径标签 + dynamic_cost + cost_scale + 成本模型签名哈希` 要拆开：
  - `caliber_family`：`cost`
  - `cost_model_rule_version`
  - `cost_model_rule_hash`：只哈希规则/代码/税率表/ILLIQ 定义
  - `config_hash`：再叠加 `dynamic_cost`、`cost_scale`、factor、horizon、universe 等运行参数
  否则你分不清“规则版本变了”还是“参数变了”。
- 缺关键元数据：`run_id`、`code_commit`、`data_version`、`universe_id`、`nw_lag_rule`、`gate_version`、`seed`、`coverage/complete` 标记。
- `失败的门`、`regime 最差` 应结构化落 JSON 或规范表，不要压成字符串。

### 3. B/C 语义：形状错

- “每一行都返回 `zero_object:no_same_caliber_baseline`”是错的。  
  正确说法是：**每个 measurement 之后尝试生成 comparison**；有可证明同口径旧 baseline，就做真比较；没有，才在该 comparison 行写 `zero_object:no_same_caliber_baseline`。
- 同口径不能只看 `caliber_family='cost'`。  
  至少要检查：成本规则版本、`dynamic_cost`、`cost_scale`、税率表版本、ILLIQ 规则版本、universe、horizon、NW lag、gate 版本、测量窗口等。
- 如果 candidate 是 `(True,0.5)`，旧生产是 `(True,1.0)`，那不是真翻转，是参数变化/敏感性。  
  即使同属“成本口径”，也不能叫 A/B/C 翻转。

### 4. 完成判据：形状错

- 把下游闸 `不再恒为 False` 当作本任务完成判据，形状错。  
  下游闸有第二个阻塞，本任务做完它仍然 False，这会导致本任务永远“未完成”。
- 你倾向“闭成缺脚本这一半”方向对，但“缺脚本”不是完成物，是 blocker id。  
  完成判据应是：blocker 解除 + 可验证产物 + schema/证据。下游闸单列。

### 5. 比例：算术和排序形状错

- 若 6 个点：`6 × 5 × 3 = 90` 次，不是 60。  
  若 4 个点才是 60，但 4 个点本身错。
- 更合理的是先跑生产点 `(True,1.0)` 作基线，再按需扫其余点。  
  全扫是敏感性分析，不是“补成本口径 B/C 数据”的最小必要动作。
- 如果全扫结果用于正式判决，还要处理多重比较和因子选择偏差。

---

## ② 第 3、4 条直接答案

### 3. 旧记录算不算同口径：脚本自动判，但只能基于显式元数据判

不是“人判还是脚本判”的二选一。正确做法是：

1. **旧记录必须显式记录成本模型版本。**  
   至少要有：`cost_model_rule_version`、`cost_model_rule_hash`、`dynamic_cost`、`cost_scale`、税率表版本、ILLIQ 规则版本、universe、NW lag、gate 版本。

2. **脚本自动比对，但保守。**
   - 字段完整且匹配：`same_caliber_baseline=true`，进入真 A/B/C 翻转测试。
   - 字段存在但不匹配：标 `caliber_change` 或 `parameter_change`，不是 flip。
   - 字段缺失：不能猜。应保守返回 `zero_object:no_same_caliber_baseline`，若允许可加 `unverifiable_baseline`。不能因为旧记录标签写着“成本”就自动当同口径。

3. **人不能直接判“算同口径”并覆盖结果。**  
   人只能补元数据、修映射、审计。最终判定仍由脚本按字段跑。

4. 你扫的 `0.5/1.5` 点与旧生产 `1.0` 点：  
   即使成本规则版本相同，如果 `cost_scale` 不同，也不能当同口径时间测点。应标为 `parameter_change` / `sensitivity`，不进 A/B/C 真翻转。

一句话：  
**自动判可以，但判据必须是显式字段；缺字段时 fail closed，不能自动升级为同口径。**

---

### 4. 完成判据怎么写

你的切法方向对，但写法要从“完成布尔”改成“blocker 状态 + 可验证产物”。

推荐写成这样：

```yaml
task_id: cost_caliber_rerun_script
state: DONE

deliverable:
  script: scripts/rerun_cost_caliber.py
  schema: schema/measurement_comparison_v1.sql
  artifact:
    - measurements for production point (dynamic_cost=True, cost_scale=1.0)
    - comparisons vs old production records
  verifier:
    - command: python scripts/rerun_cost_caliber.py --point production --factors ... --horizons ...
    - expected: measurements + comparisons 落盘，schema 校验通过

blockers:
  - id: BLOCKER_1_cost_caliber_rerun_script_missing
    state: RESOLVED
    resolved_by: cost_caliber_rerun_script
  - id: BLOCKER_2_<second_blocker>
    state: OPEN

downstream_gate:
  state: False
  false_due_to:
    - BLOCKER_2_<second_blocker>
  not_due_to:
    - BLOCKER_1_cost_caliber_rerun_script_missing
```

不要写“成本层可用”，除非你确实跑完了你定义的完整范围。  
如果你只补脚本、只跑生产基线，就说“脚本已补，生产基线已重跑”；不要说“成本层 B/C 数据已完整重跑”。

---

## ③ 最小脚本骨架

### 1. 两张表

```python
Measurement = {
    "run_id": str,
    "factor_id": str,
    "horizon": int,
    "caliber_family": "cost",
    "dynamic_cost": bool,
    "cost_scale": float,
    "cost_model_rule_version": str,
    "cost_model_rule_hash": str,
    "tax_rule_version": str,
    "illiq_rule_version": str,
    "config_hash": str,
    "code_commit": str,
    "data_version": str,
    "universe_id": str,
    "nw_lag_rule": str,
    "gate_version": str,
    "net_excess": float,
    "t_nw": float,
    "verdict": "pass" | "fail",
    "failed_gates_json": list,
    "regime_results_json": dict,
    "regime_worst_json": dict,
    "run_timestamp": str,
    "status": "ok" | "failed",
}

Comparison = {
    "comparison_id": str,
    "candidate_run_id": str,
    "baseline_run_id": str | None,
    "equivalence_status": str,
    "comparison_type": str,
    "same_caliber_family": bool,
    "same_cost_rule": bool,
    "same_cost_params": bool,
    "same_measurement_definition": bool,
    "A_verdict_flip": bool | None,
    "B_sign_flip": bool | None,
    "C_sig_flip": bool | None,
    "reason": str,
    "policy_version": str,
}
```

### 2. 跑点定义

```python
PROD = {
    "caliber_family": "cost",
    "dynamic_cost": True,
    "cost_scale": 1.0,
    "label": "production",
}

SWEEP = [
    {"caliber_family": "cost", "dynamic_cost": True,  "cost_scale": 1.0, "label": "production"},
    {"caliber_family": "cost", "dynamic_cost": True,  "cost_scale": 0.5, "label": "sensitivity"},
    {"caliber_family": "cost", "dynamic_cost": True,  "cost_scale": 1.5, "label": "sensitivity"},
    {"caliber_family": "cost", "dynamic_cost": False, "cost_scale": 1.0, "label": "static"},
    {"caliber_family": "cost", "dynamic_cost": False, "cost_scale": 0.5, "label": "static_sensitivity"},
    {"caliber_family": "cost", "dynamic_cost": False, "cost_scale": 1.5, "label": "static_sensitivity"},
]
```

### 3. 主流程

```python
def run_one(factor, horizon, point):
    cfg = build_config(factor, horizon, point)
    result = backtest_with_overfit_and_regime(cfg)

    m = Measurement(
        run_id=new_id(),
        factor_id=factor,
        horizon=horizon,
        caliber_family=point["caliber_family"],
        dynamic_cost=point["dynamic_cost"],
        cost_scale=point["cost_scale"],
        cost_model_rule_version=cfg.cost_model_rule_version,
        cost_model_rule_hash=cfg.cost_model_rule_hash,
        tax_rule_version=cfg.tax_rule_version,
        illiq_rule_version=cfg.illiq_rule_version,
        config_hash=cfg.config_hash,
        code_commit=cfg.code_commit,
        data_version=cfg.data_version,
        universe_id=cfg.universe_id,
        nw_lag_rule=cfg.nw_lag_rule,
        gate_version=cfg.gate_version,
        net_excess=result.net_excess,
        t_nw=result.t_nw,
        verdict=result.verdict,
        failed_gates_json=result.failed_gates,
        regime_results_json=result.regime_results,
        regime_worst_json=result.regime_worst,
        run_timestamp=now(),
        status="ok",
    )
    save_measurement(m)
    c = compare_to_old_baseline(m)
    save_comparison(c)
    return m, c
```

### 4. 比较逻辑

```python
def compare_to_old_baseline(candidate):
    baseline = find_older_measurement(
        factor=candidate.factor_id,
        horizon=candidate.horizon,
        caliber_family=candidate.caliber_family,
        # 先不要求参数相同，取回来后再分类
    )

    if baseline is None:
        return Comparison(
            candidate_run_id=candidate.run_id,
            baseline_run_id=None,
            equivalence_status="zero_object:no_same_caliber_baseline",
            comparison_type="none",
            A_verdict_flip=None,
            B_sign_flip=None,
            C_sig_flip=None,
            reason="no older baseline row",
        )

    if missing_required_meta(baseline):
        return Comparison(
            candidate_run_id=candidate.run_id,
            baseline_run_id=baseline.run_id,
            equivalence_status="zero_object:no_same_caliber_baseline",
            comparison_type="none",
            A_verdict_flip=None,
            B_sign_flip=None,
            C_sig_flip=None,
            reason=f"baseline missing metadata: {missing_required_meta(baseline)}",
        )

    same_family = baseline.caliber_family == candidate.caliber_family
    same_rule = (
        baseline.cost_model_rule_version == candidate.cost_model_rule_version
        and baseline.cost_model_rule_hash == candidate.cost_model_rule_hash
        and baseline.tax_rule_version == candidate.tax_rule_version
        and baseline.illiq_rule_version == candidate.illiq_rule_version
    )
    same_params = (
        baseline.dynamic_cost == candidate.dynamic_cost
        and baseline.cost_scale == candidate.cost_scale
    )
    same_measure = same_measurement_definition(baseline, candidate)

    if same_family and same_rule and same_params and same_measure:
        return Comparison(
            candidate_run_id=candidate.run_id,
            baseline_run_id=baseline.run_id,
            equivalence_status="same_caliber_baseline",
            comparison_type="flip_test",
            A_verdict_flip=baseline.verdict != candidate.verdict,
            B_sign_flip=sign(baseline.net_excess) != sign(candidate.net_excess),
            C_sig_flip=(abs(baseline.t_nw) >= 2.0) != (abs(candidate.t_nw) >= 2.0),
            reason="same caliber and same measurement definition",
        )

    if same_family and same_rule and not same_params:
        return Comparison(
            candidate_run_id=candidate.run_id,
            baseline_run_id=baseline.run_id,
            equivalence_status="not_same_caliber_baseline",
            comparison_type="parameter_change",
            A_verdict_flip=None,
            B_sign_flip=None,
            C_sig_flip=None,
            reason="same cost rule but different dynamic_cost/cost_scale",
        )

    return Comparison(
        candidate_run_id=candidate.run_id,
        baseline_run_id=baseline.run_id,
        equivalence_status="not_same_caliber_baseline",
        comparison_type="caliber_change",
        A_verdict_flip=None,
        B_sign_flip=None,
        C_sig_flip=None,
        reason="cost model rule/version or measurement definition changed",
    )
```

### 5. 跑法建议

- 第一阶段：只跑生产点 `(dynamic_cost=True, cost_scale=1.0)` × 目标因子 × horizon。  
- 第二阶段：与旧生产记录比较，先验证同口径判定和 schema。  
- 第三阶段：如果要扫 6 个点，标成 `sensitivity` / `parameter_change`，不要和真翻转混在一起。  
- `False` 只表示：同口径 baseline 存在、测了、A/B/C 都没翻。  
- `zero_object:no_same_caliber_baseline` 只表示：没有可证明同口径旧测点。  
- 两者不能混。

### 推理链（`reasoning_content`）

我们需要回答中文。需要逐条挑错，尤其隐含假设。需要判断形状错误。要直接回答第3、4。给最小骨架。需要理解问题。需要仔细思考。

用户描述一个回测系统补成本口径重跑脚本。三套判决口径 NW-t / 0.7-split / 成本。文档优先级成本=最终判决，NW-t=中期，0.7-split=探索。成本实现两参数 dynamic_cost bool, cost_scale float。现状成本口径无单独重跑脚本，另两支有。文档说成本口径B/C数据尚未重跑，成本层当前不可用。

翻转判定框架：三维 A/B/C: A verdict 翻转 pass<->fail, B 净额符号翻转 sign, C 显著性翻转 |t|跨2.0。硬约束：1 口径间比较只能叫口径变化，不是翻转。2 真翻转需同口径两测点；若没有旧同口径测点 => zero_object:no_same_caliber_baseline（不是 False，False 含义测了没翻）。

用户打算：
1 轴：扫 cost_scale {0.5,1.0,1.5} × dynamic_cost {True,False}，共 4 个点？ 注意组合 3*2=6，不是4。他说共4个点明显错。可能他认为 dynamic_cost True only? 但列了 True,False 和三个 scale =>6。这是形状错误。默认只跑5因子×3 horizon；其余按需。
2 落盘逐行 (因子,horizon,口径标签,dynamic_cost,cost_scale,成本模型签名哈希,净额,t_nw,verdict,失败的门,regime最差,B/C维度标记)。
3 B/C语义：单点测量，每行返回 zero_object。但不自洽：这次重跑意义是拿新成本数与已有生产记录数比。若已有记录数也是成本口径且成本模型版本没变，则合法同口径旧测点 =>不是 zero_object，真两测点比较；若旧记录是旧版本成本模型算的，比较降级为口径变化。问旧记录算不算同口径，该脚本自动判还是必须显式记录旧记录成本模型版本再由人判？担心自动化把口径变化伪装成翻转。
4 完成判据形状：原始完成判据下游（另一个系统某闸不再恒 False），而那道闸还有第二个阻塞（无关）=>即使本条做完仍 False。问“本条做完”诚实判据怎么写？倾向闭成“缺脚本”这一半，显式写明下游闸仍 False原因不是本条。这个切法对吗？更不易误读写法？
5 比例：4 口径×5因子×3 horizon =60 次完整回测（含过拟合）预计数十秒到分钟。合理，还是先只跑1口径生产值基线，其余按需？

请给：
① 1-5哪几条形状错（不是措辞，是形状）；
② 第3、4直接答案；
③ 会怎么改脚本最小骨架。

需要提供详细但不过度。需要识别隐含假设。

Let's parse.

首先第1条：轴组合数错：3 cost_scale * 2 dynamic_cost = 6，不是4。除非 dynamic_cost=True时cost_scale irrelevant? 或者只跑 (True,1.0),(False,0.5),(False,1.0),(False,1.5)? 但他说扫 cost_scale × dynamic_cost {True,False} 共4个点，数学不一致。还隐含：dynamic_cost=False时 cost_scale 仍有效？ 静态常量成本乘 scale 可能有效。但若 dynamic_cost=True 且 cost_scale 伸缩整个成本？ 需要定义。另一个隐含：生产值只有 cost_scale=1.0,dynamic_cost=True？ 还是 production值可能是 dynamic_cost=True, cost_scale=1.0。他称1.0=生产值，但未说明 dynamic_cost 哪个是生产值。生产配置必须明确：生产口径不是一维 cost_scale，而是 (dynamic_cost, cost_scale) 二元组。文档说 dynamic_cost 开=非线性+印花税分档；关=静态常量。若最终口径含流动性非线性+印花税日期分档，则生产应 dynamic_cost=True。因此基线点应是 (True,1.0)。 他写的 "1.0 = 生产值" 不完整/错误：只有当 dynamic_cost=True 时才是生产；若 dynamic_cost=False,1.0 不是生产，而是静态常量口径。需给每个点 qualitative label：production, perturbations, static, etc. 6点不是4。若只关心 production 和对照，至少6。

另外 horizon 和因子选择按需可能造成选择偏差/多重比较。如果只跑5个“在生产中被观察”的因子，这是 selection on observed? 应记录选择规则/全集，并避免用这些结果声称总体。默认跑5×3可能合理探索，但若作为完成判据/生产验证则不足，需预注册或全量。隐含假设：horizon 独立。回测可能横截面因子，horizon 内相关，需要多重检验或FDR。但问题问形状。

落盘形状：逐行落 (因子,horizon,口径标签,dynamic_cost,cost_scale,成本模型签名哈希,净额,t_nw,verdict,失败的门,regime最差,B/C维度标记)。形状问题：B/C 维度标记不能每行落，因为 B/C 是两测点比较的结果，不是单点属性。单点行不能有 sign flip / t crossing 标记，除非相对于某个 baseline。A verdict flip 同理。若每行都标 zero_object，则不是 run record 的字段。应该分两层：measurement/run table（单点观测）和 comparison/judgment table（pairwise comparisons，含 baseline_id / candidate_id / same_caliber? / same_cost_model_hash? / comparison_type=flip|caliber_change|zero_object|no_flip / dimensions A/B/C）。口径标签不能只字符串，需要结构化：caliber_family, dynamic_cost, cost_scale, cost_model_version/hash, tax_rule_version, illiq_version, universe? 成本模型签名哈希需要覆盖所有成本参数和日期分档版本。净额、t_nw 有重复运行随机性？ 需落 run_id, git commit, data version, config, seed, timestamp, code hash, universe, horizon, rebalance, factor version. “失败的门” 可能是 verdict 的产出，若 pass/fail 多门需要结构化列表，不能单字符串。regime 最差：需定义 regime 集合、指标、窗口，且避免 cherry-pick? “最差”是聚合统计，需要 null 处理。

另外落盘行粒度可能不够：一个 (factor,horizon,caliber) 可能对应多组参数/日期/子样本。若过拟合检验、regime 是多结果，逐行扁平化会丢失结构。应 JSON/嵌套或规范化表。成本模型签名哈希：要包含 dynamic_cost, cost_scale? 若 hash 包含 cost_scale，则同一成本模型版本与参数不同？ 需区分代码版本/规则版本 vs 运行参数。旧记录比较需要 cost_model_version（规则实现）和参数。若 hash 包含 cost_scale，则旧记录 cost_scale=1.0 hash 不同? 不，同参数。但“成本模型版本史”需要 version。签名哈希应可重算，且包含规则版本、data分档表、dynamic开关、scale? 比较同口径要求 cost_model_version 相同且参数相同？ 同口径定义：同一 caliber family + 同一成本模型版本 + 同一参数（dynamic, scale? 但测点就是参数变化？ 翻转要求同口径两测点，旧测点 vs 新测点。这里“口径”可能指判决口径（成本）不是参数点。但如果重跑扫 cost_scale，它是口径内参数扰动，不是同口径? 需要明确。

B/C语义：他打算每行返回 zero_object，但这是错的形状。单点测量本身不产生翻转判定；zero_object 是“尝试做同口径两测点比较时，找不到旧同口径 baseline”的比较结果，不是 measurement 的属性。对于新跑的点，若存在旧同口径记录，则应生成 comparison 行，结果可能 flip/no_flip/zero_object/caliber_change。若把每行都标 zero_object，会掩盖有 baseline 的比较。所以对于每个新测点，应查询旧记录；若没有同 caliber baseline（相同 caliber family + same cost model rule version? + same parameter?）则比较记录为 zero_object。但“已有生产记录数”是否是同口径旧测点取决于其 cost_model_version 和参数是否与当前新测点匹配。这里要拆：
- 旧生产记录是成本口径吗？若是，且其 cost_model_version == 当前成本模型规则版本，且 dynamic_cost/cost_scale 等参数与新测点相同，则同一测点？ Wait “同口径两测点”是什么意思：同一 caliber 下，旧测点 vs 新测点。测点可能指时间点？ 还是配置点？ 用户说“这次重跑整个意义就是拿新的成本口径数去比已有的生产记录数”。已有生产记录数是旧测点（旧数据版本/旧代码?）同口径（成本）但可能旧成本模型版本。如果成本模型版本没变，则是合法同口径旧测点，可以判翻转。若旧记录旧版本成本模型，则比较降级为口径变化。因此同口径比较需要：caliber=成本 且 cost_model_version 相同（规则版本）且关键参数? 若旧记录是生产配置 (dynamic=True, scale=1.0)，新跑同一配置但数据/代码更新，可以比较。但新扫的 (dynamic=False, scale=0.5) 与生产旧记录不是同口径参数，所以不能判翻转，只能口径变化？ Need define same caliber: likely same caliber label "成本" but parameter axis? Documentation says cost caliber implementation has two parameter axes. The "caliber" is cost; dynamic_cost/cost_scale are parameters within cost caliber. If old production record is cost caliber with production params. A new run at same dynamic/scale but newer code/data is a new测点. A new run at different scale/dynamic is different parameterization, so comparison to production old record is within cost caliber but parameter change? Is that "口径变化" or still same caliber? The hard constraint says 口径间比较只能叫口径变化，不是翻转. 口径 = caliber, not parameter. So comparing cost_caliber/dynamic=False/scale=0.5 vs cost_caliber/dynamic=True/scale=1.0: same caliber (成本) but different parameterization. Is that a "测点" under same caliber? The framework says 真翻转需要同口径两测点（同一 caliber 下，旧测点 vs 新测点）. It doesn't explicitly require same parameters. But if parameters differ, then difference may be due to parameter change, not time. Does that count as flip? Dangerous. Need distinguish same_caliber_baseline vs same_config_baseline. For true flip, need same caliber AND same configuration/model version? Otherwise comparing different cost_scale is an intervention, not a temporal re-measurement. The "测点" likely refers to measurement episodes (old data vs new data) under same configuration. If you intentionally vary cost_scale, that's sensitivity, not flip. So B/C flip dimensions should only be evaluated for pairs that match the measurement definition (same factor, horizon, caliber family, cost model version, dynamic_cost, cost_scale, data construction? maybe code version can differ? Actually old vs new run should have same methodology except time/data? Hmm).

The user's self-contradiction: They plan to compare new cost numbers to existing production records. Existing production record is cost caliber. If cost model version unchanged, it's a legal same-caliber old measurement. But if old record used old cost model version, compare downgraded to caliber change. Question: should script auto-judge whether old record counts same caliber, or must explicitly record old record's cost model version and human judge? Worry automation disguises caliber change as flip.

Direct answer: It should be deterministic and data-driven, but not a human-only judgment. Script should not auto say "same caliber" based only on label. It must require a machine-checkable equivalence key for "same caliber baseline": (caliber_family=成本, cost_model_rule_version/hash, dynamic_cost, cost_scale, tax_rule_version, illiq_rule_version, universe/cost application scope, maybe data vintages? old/new measurement time allowed). If old record lacks that metadata, script must emit zero_object or an "unverifiable_baseline" state, not false and not flip. If metadata exists and matches, script can auto classify as same_caliber_baseline. If metadata exists and mismatches, classify as caliber_change (not flip). Human review can only override by adding missing metadata / correcting mapping, not by eyeballing. Also record both raw versions and comparison type. The concern about automation: automate the gate only on explicit fields; no inference from "成本" label or date. So answer: 自动判，但自动判的是“可证明同口径”；缺字段时不能自动升级。必须显式落旧记录成本模型版本；脚本可自动比对，但不能仅凭人类口头认定。 若必须人判，则必须有审计字段并默认保守 zero_object/口径变化. 我倾向：显式记录 + 自动比对 + 缺元数据保守为 zero_object/unverifiable，人工只能在补元数据后重跑比较。不能由脚本“猜”。

第4：完成判据。原始完成判据下游闸不再恒 False，但还有第二个阻塞。用户倾向闭成“缺脚本”这一半，并显式写明下游闸仍 False 不是本条。这个切法对吗？ 更不易误读写法？

Shape issue: Completion criterion should be about this task's deliverable, not downstream gate. Downstream gate is a monitoring/observability criterion. If include it, false negative. If close as "缺脚本" half, need be precise: "成本口径重跑脚本存在并满足 X，且已产出成本口径的 B/C 数据（或可产出），并验证能用于同口径比较；下游闸是否仍 False 不在本任务验收内。" 但要注意“缺脚本”是原因，不是完成物。完成判据应可验证：脚本在给定配置下能跑，落盘 schema 校验，能生成比较表，文档中“成本口径 B/C 数据尚未重跑”被替换为具体状态? 不要写“缺脚本已补”太模糊。 要显式写 “下游闸仍为 False；阻塞项为 <second blocker>，不是本任务”。 更不易误读的写法：将状态分开：
- 本任务状态：DONE，verifier: command + artifact + schema/hash.
- 成本层状态：B/C 数据已重跑 for production baseline? 或 partial? 不是全量. 如果只跑基线/部分，不能说成本层可用。
- 下游闸状态：BLOCKED_BY(second_blocker)，证据：闸表达式或日志；本任务只解除 BLOCKER_1（缺脚本）。
用依赖图/阻塞列表，而非布尔完成。 避免“下游闸不再 False”作为完成判据。 可以写：“本任务完成 ≠ 下游闸切换。本任务只负责移除 BLOCKER_1: cost_caliber_rerun_script_missing。验收: 脚本可运行、输出 schema、至少生产口径 rerun 完成并落盘；下游闸仍 False，因 BLOCKER_2: ...。当 BLOCKER_2 解决后，下游闸才会 True。” 这样清楚。

第5：比例。6 points (if corrected) ×5×3=90 not 60. 若只 production baseline 1 point×5×3=15. 先跑1口径生产值作基线合理，因为最终判决口径是成本，生产配置是 (dynamic=True, scale=1.0)。扫参数是敏感性/机制分析，不是“补 B/C 数据”最小必要。应先跑 production 口径，与旧生产记录同配置比较，验证脚本/schema/同口径判定。然后再按需跑 6 点（或关键对照：dynamic_cost=False 1.0 隔离动态成本；cost_scale 0.5/1.5 看成本伸缩敏感性）。注意 3 scale ×2 dynamic =6，不是4。若目的是让下游闸解除，需明确下游闸需要哪些数据（可能只需 production B/C?）。 若成本层当前不可用因为 B/C 未重跑，至少生产口径 B/C。 其余按需。 计算预算：90 次全回测，单次数十秒到数分钟，约 90*30s=45min 到 90*5min=7.5h，可能可接受但含过拟合/regime 更久。但先生产基线 15 次，约 7.5min-75min。合理。 还要考虑多重比较：扫描 6 口径点若作为正式判决，需修正多重性；探索可。 因子选择 5 个 “在生产中被观察” 有选择偏差：如果“被观察”是因为表现好，拿它们验证成本口径会偏。 应记录选择原因，或先全量（如果可行）或预注册子集。 形状错误：把“按需”与“完成判据”混在一起。完成判据不能依赖按需。

Need provide ① which items shape wrong. Let's classify 1-5.

1 shape errors:
- 组合数错：3×2=6，不是4。
- 生产值定义不完整：1.0 只是 cost_scale，生产值需要 dynamic_cost 的取值；若最终口径含流动性非线性+印花税分档，则生产点是 (dynamic_cost=True, cost_scale=1.0)。(False,1.0) 不是生产值，是静态成本对照。
- “每个点对每个 (因子,horizon) 各跑一遍完整回测 + 过拟合检验 + 分 regime” 可能可以，但需区分“测量矩阵”与“比较矩阵”；扫描点不是同口径旧/新测点，不应直接进入翻转判定。形状缺：参数点 ID、配置签名、基线标记。
- 默认只跑 5 个“在生产中被观察”的因子是 selection bias；若作为完成/判决，形状错。应定义全集或预注册子集；否则只是探索。
- 若只跑部分 horizon，需在落盘标记 coverage/complete=False，不能声称成本层 B/C 数据完整。
2 shape errors:
- B/C 维度标记不能逐行单点落。单点行没有翻转。应分 measurements 和 comparisons 两表。
- zero_object 不能是 measurement 的字段；它是 comparison 的结果。
- 口径标签要用结构化键，不能只有字符串；必须包含 cost_model_version/hash 等。
- 成本模型签名哈希若包含 cost_scale，会混淆规则版本与参数；应拆 cost_model_rule_version 与 run params。签名可以包含两者但比较时分别检查。
- 失败的门、regime 最差 需要结构化，不要压成字符串；需定义 verdict 来源、门列表、regime 定义。
- 缺少 identity/run metadata: run_id, code commit, data version, universe, timestamp, seed, factor version, horizon, rebalance, etc.
- 缺少 comparison 表：baseline_run_id, candidate_run_id, same_caliber_evidence, comparison_type, A/B/C 结果, reason。
3 shape errors:
- “每一行都如实返回 zero_object” 是错：如果没有 baseline 的比较，不是每行测量都有 zero_object；zero_object 是 pairwise comparison 的结果。若存在旧同口径记录，必须生成非 zero_object 比较；没有则生成 zero_object 比较行。测量行不应判。
- 把“同口径”与“同成本模型版本”混在一起：同口径是 caliber family，真翻转需要同测点定义；若旧记录成本模型版本不同，比较是“口径变化”或“不可比”，不是真翻转。需要显式 equivalence key。
- 自动化风险：不能仅凭“成本”标签或日期自动认定。应自动比对显式元数据；缺元数据保守不可比。 人判不是不能，但必须转成显式字段后由脚本判。 直接答案上面。
4 shape errors:
- 把下游闸的布尔值作为本任务完成判据是错的形状；完成判据应是本任务可交付物与证据，不是下游全局状态。下游有第二个阻塞，作为完成判据会导致永远未完成。
- 用户倾向闭成“缺脚本”这一半基本对，但“缺脚本”是原因不是完成物；应写成“阻塞项 BLOCKER_1 已解除：脚本存在且产出可校验数据；BLOCKER_2 仍存在，故下游闸仍 False”。用阻塞列表而非单一完成布尔。
- 更不易误读：状态分层 + 阻塞图 + 证据命令。不要写“本条做完”模糊；写 task_id, blocker_id, verifier, artifact。
5 shape errors:
- 算术错：如果6点，是90，不是60；如果4点是60，但4点本身错。
- 比例合理与否取决于目标。补成本层 B/C 数据的最小可判定集是生产口径与旧生产记录比较，先跑 (True,1.0) 基线。全扫是敏感性分析，不是完成判据；若全扫并用于判决，多重比较/选择偏差需处理。
- “其余按需”可以，但需在状态中区分 baseline_complete vs sweep_complete。不要以按需模式声称成本层可用。
- 先 1 口径基线更合理。

Need maybe answer ① as list by item: 1 错, 2 错, 3 错, 4 错, 5 错. Some partially.

Need provide ③ minimal skeleton. Could give pseudocode Python-like. Need design.

Let's think of minimal skeleton robust.

We need suggest two tables：

A. run_measurements (one row per actual backtest)
Fields:
- run_id (uuid)
- factor_id
- horizon
- caliber_family: enum('nw_t','split_0.7','cost')
- dynamic_cost: bool nullable
- cost_scale: float nullable
- cost_model_rule_version: string/int (not hash? plus hash)
- cost_model_rule_hash: hex (hash of rules, excluding parameter values? maybe including? Better separate)
- tax_rule_version
- illiq_rule_version
- config_hash
- code_commit
- data_version
- universe_id
- run_timestamp
- seed
- net_excess
- t_nw
- verdict (pass/fail)
- failed_gates (JSON list)
- regime_results (JSON nested)
- regime_worst (JSON with regime_id, metric, value)
- status (ok/failed)
- maybe measurement_time/period_start/end.

B. comparisons (one row per candidate paired with baseline)
Fields:
- comparison_id
- candidate_run_id
- baseline_run_id nullable
- comparison_scope: same_factor_horizon
- candidate_caliber_family
- baseline_caliber_family
- same_caliber_family: bool
- same_cost_model_rule_version: bool/null
- same_cost_params: bool (dynamic_cost, cost_scale)
- same_measurement_definition: bool (universe, horizon, weighting, data construction, etc.)
- equivalence_status: 'same_caliber_baseline' | 'caliber_change' | 'unverifiable_baseline' | 'no_same_caliber_baseline'
- comparison_type: 'flip_test' if same_caliber_baseline else 'caliber_change' if same family? etc.
- A_verdict_flip: bool/null
- B_sign_flip: bool/null
- C_sig_flip: bool/null
- reason / evidence
- baseline_metadata_present: bool
- policy_version

Comparison logic:
1. For each candidate measurement at (factor,horizon,caliber config), find old records.
2. Candidate same-caliber baseline requires:
   - baseline.caliber_family == candidate.caliber_family
   - baseline.cost_model_rule_version == candidate.cost_model_rule_version (if cost caliber)
   - baseline.dynamic_cost == candidate.dynamic_cost
   - baseline.cost_scale == candidate.cost_scale
   - baseline.tax_rule_version == candidate.tax_rule_version
   - baseline.illiq_rule_version == candidate.illiq_rule_version
   - same factor, horizon, universe, measurement definition, etc.
   - baseline is old measurement (e.g., older run_timestamp/data_version), not same run.
3. If baseline missing or metadata incomplete => equivalence_status = no_same_caliber_baseline or unverifiable_baseline, A/B/C = null. Note: user wanted zero_object:no_same_caliber_baseline. We can use that string for missing baseline. But if metadata incomplete, maybe zero_object:unverifiable_baseline? The framework only defines no_same_caliber_baseline. To not invent? But we can mention if metadata missing, treat as no_same_caliber_baseline or separate unverifiable. They said zero_object:no_same_caliber_baseline. The direct answer: if old record lacks cost model version, cannot call same caliber, so return zero_object:no_same_caliber_baseline? But that means no same-caliber baseline; but there is a baseline but unverifiable. Maybe framework doesn't have unverifiable. To be conservative, yes no_same_caliber_baseline (or add unverifiable if allowed). We can say if schema allows, add `zero_object:unverifiable_baseline`; if not, map to `no_same_caliber_baseline` and log reason. But hard constraint says if no old same caliber baseline => no_same_caliber_baseline. If old record exists but cannot prove same caliber, then effectively no known same-caliber baseline. So OK.
4. If same_caliber_baseline but cost_model_rule_version differs => comparison_type = 'caliber_change' not flip, A/B/C maybe null or "caliber_change_delta" but not flip.
Wait if caliber family same but cost model rule version differs, is that "口径变化"? The hard constraint says 口径间比较只能叫口径变化. Here same caliber family cost but rule version differs. They said "若旧记录是旧版本成本模型算的，比较就降级为「口径变化」." So yes.

5. If same_caliber_baseline true, compute A/B/C:
- A = verdict pass/fail differs.
- B = sign(net_excess) differs (define zero handling; sign flip if old>0 new<0 etc; if zero? Need policy).
- C = (abs(t_nw)>=2.0) differs (|t| crosses 2.0). Maybe "跨 2.0" means one below one above. Use threshold inclusive? Define.
Return true flip if any A/B/C? The framework dimensions A/B/C, "真翻转" maybe any. Need not discuss.

6. If same_caliber_baseline false but same caliber family? Actually if cost_scale differs, same family but different parameters. Is that caliber change? The user's hard constraint 1 says 口径间比较只能叫口径变化. But parameter change within same caliber? It's not "口径间" (between calibers). It's "参数变化". To avoid masquerade, classify as `parameter_change` or `sensitivity`, not flip. But docs only have "口径变化". We can suggest add `comparison_type='parameter_change'` if allowed; otherwise mark as caliber_change? Need be careful. The question's concern：旧记录旧成本模型版本 => 口径变化. But new run at different cost_scale vs old production (scale=1.0) is same cost caliber but parameter different. Is that a flip? It shouldn't. The framework says true flip needs same caliber two测点. Does same caliber include same parameters? I think yes: "同口径" likely same caliber and same cost model version? But cost_scale is part of cost model? Hmm.

Let's define equivalence key for "同口径旧测点" must include both cost_model_rule_version and parameters (dynamic_cost,cost_scale) because otherwise a deliberate parameter perturbation would be misread as temporal flip. If comparing new scale=0.5 to old production scale=1.0, it's a parameter change/sensitivity, not a temporal flip. But is that "口径变化"? The hard constraint 1 says 口径间比较只能叫口径变化，不是翻转. Here same caliber family but different parameter. Maybe call `configuration_change` not flip. To stay within docs, if docs only allow labels, treat as `caliber_change`? That might be semantically off but safer than flip. However the user specifically asks "旧记录到底算不算同口径" and mentions cost model version. They may not be considering cost_scale matching. We should point out: same_caliber_baseline should require same cost model version AND same cost parameter point if you want temporal flip; otherwise varying cost_scale is an intervention. If the goal is compare new cost_scale points to old production, that's not true flip; it's sensitivity/口径变化. Need state.

But wait: "真翻转需要「同口径两测点」" Could mean same caliber (cost) but different parameter points? e.g., old production record cost caliber at scale=1.0 dynamic=True; new run cost caliber at scale=0.5 dynamic=True. Same caliber (cost) but different parameter. They call "同口径两测点" maybe old测点 vs 新测点 under same caliber, not same config. But then any cost_scale scan would count as flip? That seems wrong. The framework likely designed to compare same caliber across data/code updates, not parameter sweep. The user's plan is to scan parameters and compare to old production. That's a shape error: parameter sweep is not flip testing. Need highlight.

Thus in 1, shape wrong: treating parameter sweep points as candidates for same-caliber flip. Need separate baseline comparison for production config and sensitivity sweep. For sweep, comparisons to production are not flips unless production config same; they are parameter/caliber changes. This is an implicit assumption.

Let's structure answer.

Potential final structure:

开场：先给结论：1-5 都有形状问题，核心是把“测量矩阵”“参数扫描”“翻转比较”“完成状态”混成一层。应拆成三层：measurement run -> pairwise comparison -> blocker/状态。下面逐条。

① 逐条挑形状错
1. 轴/矩阵：
   - 3×2=6 不是4。如果只跑4，说明漏点或把 dynamic/cost_scale 耦合了；需明说哪些点，为什么。
   - 生产点不是 cost_scale=1.0，而是 (dynamic_cost=True, cost_scale=1.0)（若文档最终口径含非线性+印花税分档）。必须显式定义 production axis point。
   - 参数扫描是敏感性/机制，不是 B/C 重跑本身；不应默认与旧生产记录做“翻转”。
   - 5因子按观察选择有 selection bias；若作为判决/完成，形状错；若探索，标记 exploratory。
2. 落盘：
   - B/C 维度不是单点字段；zero_object 也不是单点字段。单点表只落测量。
   - 需要 comparison 表。
   - 口径标签/成本哈希需结构化，拆 rule_version vs run params vs config_hash。
   - 缺 run metadata、coverage/complete 标记。
   - failed gates/regime_worst 应 JSON/规范化。
3. B/C：
   - “每行 zero_object”错。zero_object 是 pairwise comparison 的 outcome，不是 measurement。
   - 同口径判定不能只看 caliber 标签；必须用显式 equivalence key。
4. 完成判据：
   - 把下游闸布尔作为本任务完成判据形状错。应写成 blocker解除 + artifact/verifier；下游闸状态单列。
   - “缺脚本这一半”方向对，但“缺脚本”是 blocker id，不是 completion；需要可验证产物。
5. 比例：
   - 算术：6点=90，不是60；4点才60但4点错。
   - 先跑生产口径基线更合理；全扫是敏感性，不是最小完成。若全扫用于判决需多重性/选择偏差修正。

② 第3、4直接答案
3. 旧记录算不算同口径：必须显式记录旧记录成本模型版本等元数据；脚本自动比对，但不能自动“猜”。具体：产生 comparison row；若 baseline.caliber_family=成本 且 cost_model_rule_version/hash、dynamic_cost、cost_scale、tax/illiq规则版本、universe/measurement definition 都匹配，则 same_caliber_baseline=true，做真翻转 A/B/C。若版本不匹配，则 comparison_type=caliber_change（或 configuration_change if only params differ），A/B/C只作为变化量，不得标 flip。若旧记录缺版本字段，保守返回 zero_object:no_same_caliber_baseline（或 unverifiable，若允许），不得当同口径。人工只能补元数据/修映射，不能绕过脚本判定。这样自动化不会伪装；伪装来自缺字段时默认同口径。 
Need mention: cost_scale/dynamic变化 vs old production: if new point params differ from old baseline, not same temporal测点; label as parameter_change/sensitivity, not flip. If the framework insists same caliber includes only family, then at minimum require same config for true flip. 
4. 完成判据：写本任务完成 = 脚本存在、跑通、产出 measurement + comparison artifacts、schema/证据校验通过；成本口径生产基线 B/C 数据已重跑（或若只做脚本则“脚本可重跑”）。下游闸仍 False 单列，原因是 BLOCKER_2，不是本任务。推荐格式：
```
task_status:
  task_id: add_cost_caliber_rerun
  state: DONE
  deliverable:
    - script: ...
    - run_id(s): ...
    - schema_version: ...
  verifier:
    - command: ...
    - expected: ...
  blockers:
    - id: BLOCKER_1 cost_caliber_rerun_script_missing
      state: RESOLVED by task_id
    - id: BLOCKER_2 <second>
      state: OPEN
  downstream_gate:
    state: False
    false_due_to: [BLOCKER_2]
    not_due_to: [BLOCKER_1]
```
不要写“成本层可用” unless full required sweep done. 
③ 最小骨架
Could provide Python pseudocode. Need not full implementation but enough.

Let's design skeleton:

```
# 1. Config
Caliber = ...
RunSpec:
  factor_id
  horizon
  caliber_family
  dynamic_cost: Optional[bool]
  cost_scale: Optional[float]
  cost_model_rule_version: str
  cost_model_rule_hash: str
  tax_rule_version: str
  illiq_rule_version: str
  code_commit
  data_version
  universe_id
  measurement_period
  run_id

PRODUCTION = CaliberPoint(caliber_family='cost', dynamic_cost=True, cost_scale=1.0)
SWEEP = [CaliberPoint('cost', True, 1.0), ('cost', True, 0.5), ...] # 6 points
```

Maybe define points:
```
points = [
  ("cost", True, 1.0, "production"),
  ("cost", True, 0.5, "sensitivity"),
  ("cost", True, 1.5, "sensitivity"),
  ("cost", False, 1.0, "static"),
  ("cost", False, 0.5, "static_sensitivity"),
  ("cost", False, 1.5, "static_sensitivity"),
]
```
But if dynamic=False, cost_scale maybe still scales static cost. Good.

Run function:
```
def run_one(factor, horizon, point, run_mode):
    cfg = build_config(...)
    ensure cost_model_rule_hash excludes run params? Actually rule_hash = hash of code rules + tax table version + illiq definition; config_hash = hash(rule_hash, dynamic_cost, cost_scale, factor, horizon, universe...)
    result = backtest(...)
    measurement = Measurement(...)
    write_measurement(measurement)
    return measurement
```

Comparison:
```
def compare_to_baseline(candidate, baseline_policy='latest_same_keys'):
    baselines = query_old_measurements(
        factor=candidate.factor,
        horizon=candidate.horizon,
        caliber_family=candidate.caliber_family,
        # do NOT require params here; retrieve all and classify
        older_than=candidate.run_timestamp
    )
    # filter to same temporal measurement definition
    baseline = select_baseline(baselines, candidate, policy)
    if baseline is None:
        return Comparison(
            candidate_id=candidate.run_id,
            baseline_id=None,
            equivalence_status='zero_object:no_same_caliber_baseline',
            comparison_type='none',
            A=None,B=None,C=None,
            reason='no baseline row'
        )
    missing = required_meta_missing(baseline)
    if missing:
        return Comparison(... equivalence_status='zero_object:no_same_caliber_baseline', reason=f'missing {missing}')
    same_rule = baseline.cost_model_rule_version == candidate.cost_model_rule_version and baseline.cost_model_rule_hash == candidate.cost_model_rule_hash
    same_params = baseline.dynamic_cost == candidate.dynamic_cost and baseline.cost_scale == candidate.cost_scale
    same_measure = same_measurement_definition(baseline, candidate)  # universe, horizon, factor, data construction, etc.
    same_caliber = baseline.caliber_family == candidate.caliber_family
    if same_caliber and same_rule and same_params and same_measure:
        A = flip_verdict(baseline.verdict, candidate.verdict)
        B = flip_sign(baseline.net_excess, candidate.net_excess)
        C = flip_t(threshold=2.0, baseline.t_nw, candidate.t_nw)
        return Comparison(equivalence_status='same_caliber_baseline', comparison_type='flip_test', A=A,B=B,C=C)
    else:
        # not a true flip
        return Comparison(
            equivalence_status='not_same_caliber_baseline',
            comparison_type='caliber_change' if not same_caliber or not same_rule else 'parameter_change',
            A=None,B=None,C=None,
            reason=...
        )
```

But user says if no old same caliber baseline return zero_object. If baseline exists but different rule, that's "口径变化", not zero_object. If baseline exists same family but diff params, maybe parameter_change. Need include.

Maybe schema DDL:

```
measurements(
 run_id PK,
 factor_id, horizon,
 caliber_family,
 dynamic_cost, cost_scale,
 cost_model_rule_version, cost_model_rule_hash,
 tax_rule_version, illiq_rule_version,
 config_hash, code_commit, data_version, universe_id,
 net_excess, t_nw, verdict, failed_gates_json,
 regime_results_json, regime_worst_json,
 run_timestamp, status, coverage_json
)

comparisons(
 comparison_id PK,
 candidate_run_id FK,
 baseline_run_id FK NULL,
 equivalence_status, comparison_type,
 same_caliber_family, same_rule_version, same_params, same_measurement,
 A_verdict_flip, B_sign_flip, C_sig_flip,
 reason, policy_version, created_at
)
```

Need mention no per-row B/C in measurements.

Maybe include run matrix:
```
phase 0: schema + dry run
phase 1: production baseline only: (True,1.0) × full target factors/horizons
phase 2: compare to old production records using comparison logic
phase 3: if needed, sweep 6 points marked exploratory/sensitivity
```
If completion criterion: phase 1+2 for required scope? Or script only? The user asks "补上成本口径那一支的重跑脚本". Completion maybe script exists. But if they want B/C data, phase 1+2. Need distinguish.

Let's consider edge cases: "成本口径的 B/C 数据尚未重跑，成本层当前不可用" The user wants补脚本. The original completion is downstream闸不再恒 False. They ask "本条做完诚实判据". Maybe the task is just script. If script exists but not run, downstream闸 still false. Completion should be "脚本已提供并通过 dry run / 至少生产基线跑通". But if "成本层当前不可用" due to B/C not rerun, then just script not enough? They said "补上成本口径那一支的重跑脚本" not necessarily run full. But completion criterion should include what task delivers. We can say if task is "补脚本"，完成判据 = script + schema + dry-run/production baseline artifact. If task is "让成本层可用"，then need production B/C data and comparison. Don't conflate. Downstream gate has second blocker, so task cannot be "gate true". Use blocker list.

Need maybe mention "zero_object vs False": comparison table. If same caliber baseline exists and compute A/B/C all false, return False (or no_flip). If no baseline, zero_object. If baseline exists but not same caliber, caliber_change. If baseline missing metadata, unverifiable/no_same_caliber. Do not use False for missing.

Need answer "① 哪几条的形状是错的" maybe say all? But item 1 has arithmetic and production point. Item 2 mostly shape wrong due to B/C per row. Item 3 shape wrong. Item 4 shape wrong. Item 5 arithmetic and sequencing.

Let's also discuss "失败的门" and "regime最差": In measurement row, "失败的门" is okay if verdict failure. But "B/C维度标记" not. "口径标签" maybe need distinguish `caliber_family` and `run_label`. If `口径标签` includes dynamic/cost_scale, then comparing labels? Better use structured fields.

Potential hidden assumptions:
- Assumes cost_scale=1.0 is production regardless of dynamic_cost.
- Assumes all combinations valid/meaningful (dynamic_cost=False with cost_scale variations? maybe static cost scale yes).
- Assumes every (factor,horizon,point) independent and can be compared row-wise.
- Assumes old production records have enough metadata. Maybe not.
- Assumes cost model version can be inferred from hash or date. Should not.
- Assumes "raw net excess" comparable across cost model versions. If cost model changes, net excess not comparable for flip; only caliber change.
- Assumes B/C can be computed from single run. No.
- Assumes completion can be downstream gate. No.
- Assumes 60 runs enough. Actually 90 if 6 points; if only production baseline 15.
- Assumes 5 factors representative. Selection bias.
- Assumes horizon 3 and factor set fixed. If horizon changes, multiple testing.
- Assumes t_nw threshold |t|>2.0. Need exact crossing definition and Newey-West lag config as part of measurement definition. If lag config changes, same caliber? Should be same measurement definition. Need include `nw_lag_rule` in equivalence key.
- Assumes sign flip with zero. Need define zero sign as 0, crossing positive/negative. If net=0, sign flip? Usually zero not sign. Need policy.
- Assumes verdict pass/fail from gates with thresholds. If gate definitions change, comparison not same measurement definition. Need version gates.
- Assumes regime worst comparable. Need regime set/version.

Could mention these in ①.

Let's formulate final nicely.

Need maybe include "最小骨架" as code block. Desired oververbosity 5. We can be moderately detailed. The final answer should be in Chinese. Use headings. Avoid too long but complete.

Let's draft.

Start:

> 先说总形状：你把「测量」「比较」「任务状态」揉成一行/一个布尔了。正确形状至少三层：run_measurement -> pairwise_comparison -> blocker/status。B/C、zero_object、同口径都只属于第二层；下游闸属于第三层。

Then ① 逐条.

Let's ensure direct answers to ②.

For ③, code block.

Let's refine 第3 answer:

Question: "旧记录到底算不算同口径，该由脚本自动判，还是必须在脚本里显式记录旧记录的成本模型版本再由人判？我担心自动化会把口径变化伪装成翻转。"

Direct answer:
- 必须显式记录旧记录的成本模型版本（以及 dynamic_cost, cost_scale, tax/illiq rule version, measurement definition）。这不是“由人判一次” vs “脚本判”的二选一；正确做法是“先显式落元数据，脚本用这些字段做保守自动判”。
- 脚本可以自动判，但只允许在字段完整且匹配时判 same_caliber_baseline=true。字段缺失 => zero_object:no_same_caliber_baseline 或 unverifiable，不得当同口径。字段存在但不匹配 => comparison_type=caliber_change/parameter_change，不是 flip。人工只在补元数据/修映射时介入，不能直接在结果上盖“翻转”章。
- 对旧生产记录：如果 caliber=成本、cost_model_rule_version 与当前相同、dynamic_cost/cost_scale 与当前测点相同、tax/illiq/universe/NW lag/gate version 等测量定义相同，才是合法同口径旧测点。若只是“成本口径”但版本或参数不同，是口径/参数变化。
- 另外：你扫的 0.5/1.5 等点与旧生产点不是同参数测点；拿它们比旧生产应标 parameter_change/sensitivity，不应进入 A/B/C 真翻转，除非你们文档明确把参数点也算同口径（那很危险）。

第4 direct:
- 切法方向对，但不要写成“缺脚本已补”这种完成物。写成 blocker 解除 + artifact/verifier；下游闸单列状态和原因。完成判据示例:
```
本任务 done iff:
1. cost_caliber_rerun 脚本存在，支持 production 点 (dynamic_cost=True, cost_scale=1.0) 的 factor×horizon 矩阵；
2. 至少 dry-run 或指定 scope 实跑生成 measurements + comparisons；
3. schema 校验通过，cost_model_rule_version/hash 等元数据完整；
4. 文档中 BLOCKER_1 状态从 OPEN 改为 RESOLVED。
不包含:
- downstream_gate == True。
downstream_gate 当前: False
false_due_to: BLOCKER_2 <id>
not_due_to: BLOCKER_1
```
更不易误读：使用 blocker 表和证据命令，不用“本条做完”单布尔。

第5:
- 6点90次；4点60但4错。先跑生产基线 (True,1.0) ×5×3=15 次，验证脚本和同口径比较；再跑其余5个点共75次作敏感性。若完成目标是“成本层可用/下游闸需要”，先确认下游闸需要什么 scope；不要用按需模式声称完整。

Now skeleton. Let's write pseudocode in Python-ish. Need maybe include DDL? Could include concise.

```
# schemas
Measurement = {
 run_id, factor_id, horizon,
 caliber_family: 'cost',
 dynamic_cost, cost_scale,
 cost_model_rule_version, cost_model_rule_hash,
 tax_rule_version, illiq_rule_version,
 config_hash, code_commit, data_version, universe_id,
 nw_lag_rule, gate_version,
 net_excess, t_nw, verdict, failed_gates_json,
 regime_results_json, regime_worst_json,
 run_timestamp, status
}

Comparison = {
 comparison_id, candidate_run_id, baseline_run_id,
 equivalence_status, comparison_type,
 same_caliber_family, same_cost_rule, same_cost_params, same_measure_def,
 A_verdict_flip, B_sign_flip, C_sig_flip,
 reason, policy_version
}
```

Run matrix:
```
PROD = CostPoint(dynamic_cost=True, cost_scale=1.0, label='production')
SWEEP = [
 CostPoint(True, 1.0, 'production'),
 CostPoint(True, 0.5, 'sensitivity'),
 CostPoint(True, 1.5, 'sensitivity'),
 CostPoint(False, 1.0, 'static'),
 CostPoint(False, 0.5, 'static_sensitivity'),
 CostPoint(False, 1.5, 'static_sensitivity'),
]
```

Functions:
```
def run_measurement(factor, horizon, point):
    cfg = make_config(...)
    res = backtest_and_tests(cfg)
    m = Measurement(...)
    db.insert_measurement(m)
    return m

def compare(candidate):
    baselines = db.old_measurements_same_factor_horizon(candidate)
    baseline = select_latest_verifiable(baselines, candidate)
    if baseline is None:
        return Comparison(..., equivalence_status='zero_object:no_same_caliber_baseline')
    if missing_required_meta(baseline):
        return Comparison(..., equivalence_status='zero_object:no_same_caliber_baseline', reason='missing metadata')
    same_rule = baseline.cost_model_rule_version == candidate.cost_model_rule_version and baseline.cost_model_rule_hash == candidate.cost_model_rule_hash
    same_params = baseline.dynamic_cost == candidate.dynamic_cost and baseline.cost_scale == candidate.cost_scale
    same_measure = same_measurement_definition(baseline, candidate) # universe, horizon, nw lag, gates, data construction
    if baseline.caliber_family == candidate.caliber_family and same_rule and same_params and same_measure:
        return Comparison(
            equivalence_status='same_caliber_baseline',
            comparison_type='flip_test',
            A_verdict_flip = baseline.verdict != candidate.verdict,
            B_sign_flip = sign(baseline.net_excess) != sign(candidate.net_excess),
            C_sig_flip = (abs(baseline.t_nw)>=2.0) != (abs(candidate.t_nw)>=2.0),
        )
    else:
        return Comparison(
            equivalence_status='not_same_caliber_baseline',
            comparison_type='caliber_change' if (not same_rule or baseline.caliber_family != candidate.caliber_family) else 'parameter_change',
            A=None,B=None,C=None,
            reason=...
        )
```

Maybe mention `False` only when same_caliber_baseline and all A/B/C false? Actually if same_caliber_baseline true, comparison_type flip_test, return A/B/C booleans. If all false, that's "测了，没翻". Could have `flip_any=False`. The `False` in framework maybe boolean result. So in comparison row, A/B/C each false. Good.

Need mention `zero_object` isn't per measurement. In run script, after each measurement, call compare. If no baseline, write comparison row with zero_object. Do not write zero_object in measurement.

Maybe include "run phases":
```
phase0: migrate schema + backfill old records metadata
phase1: PROD only
phase2: compare to old PROD
phase3: SWEEP exploratory, comparisons labeled parameter_change unless exact config old baseline exists
```

Let's also mention "旧记录元数据回填" critical. If old records lack cost model version, need backfill or mark unverifiable. This is a hidden assumption: existing production records may not have cost_model_version. The script cannot infer. Need explicit mapping table from date/run_id to cost model version. If absent, comparison cannot be same caliber. This is important.

Maybe mention "成本模型有3个版本史" => create `cost_model_registry` mapping version -> rule hash, effective date, parameters. Old records need `cost_model_version_id`. If not, map by run timestamp/code commit if documented; otherwise unverifiable.

Let's consider if need answer "自动判还是人判" maybe: Neither purely. The script should automatically judge using explicit `cost_model_version_id`; the human/process must ensure old records have that field (backfill). If the field is absent, automation must fail closed, not guess. So the answer: "自动判，但判据是显式字段；人不能直接判'算同口径'，只能补元数据/审计。缺元数据 => zero_object/unverifiable."

Now let's think about possible nuance: "口径间的比较只能叫口径变化，不是翻转" means if comparing different calibers (NW-t vs cost), not flip. In user's plan, all runs are cost caliber but parameter variations. Comparing cost_scale=0.5 vs cost_scale=1.0: is that "口径间"? No, same caliber, different config. The framework doesn't explicitly name. We can suggest `parameter_change` to avoid calling flip. If they insist only two categories, mark as `caliber_change`? Hmm. The question asks "旧记录到底算不算同口径". They may want if old cost record with same cost model version is same caliber. We should say: same caliber family yes, but for true flip you also need same measurement configuration incl. cost params. Parameter sweep is not a temporal旧/新测点. So if comparing new scale=0.5 to old scale=1.0, it's not a true flip; label `parameter_change` (or at least not flip). This is important.

Let's maybe define equivalence key:
```
same_caliber_baseline =
  caliber_family equal
  AND cost_model_rule_version equal
  AND dynamic_cost equal
  AND cost_scale equal
  AND tax/illiq/rule versions equal
  AND factor/horizon/universe/NW lag/gate version equal
  AND baseline is an older run of same measurement definition
```
If `cost_scale` is intentionally being varied, then no candidate except production baseline at same scale has same-caliber old baseline (unless old run at that scale exists). So sweep points mostly zero_object for true flip, and comparisons to production are parameter_change. That aligns with user's plan? They planned every row zero_object because single point. But actually if old production exists at scale=1.0, the new production rerun at scale=1.0 has same caliber baseline -> true comparison. The other sweep points (0.5,1.5) may have no old baseline -> zero_object for true flip, but can be compared to production as parameter_change. So not every row zero_object.

Need mention "成本模型版本没变" not enough; also cost_scale/dynamic and measurement definition. If old record is production (True,1.0) and new candidate is (True,1.0), yes. If new candidate is (False,1.0), no.

What about "成本模型签名哈希" if cost model version changed but hash same? Version is human label, hash code. Need both. If version label same but hash differs, mismatch. If hash same but version label differs, maybe same rule but metadata inconsistent; treat as unverifiable/mismatch until resolved.

Need mention "成本模型签名哈希" should not include cost_scale if it's meant to identify rule version, else same rule with different scale yields different hash and you can't distinguish rule change vs parameter change. Actually if hash includes cost_scale, then comparing old production (scale=1.0) and new scale=0.5 will have different hash, and script might call it caliber change due to cost model version mismatch, but it's parameter change. So better separate:
- `cost_model_rule_hash`: hash of implementation + tax tables + illiq formula + rule versions, excluding run params.
- `run_config_hash`: hash of rule_hash + dynamic_cost + cost_scale + factor/horizon/universe.
Then same_rule checks rule_hash; same_params checks dynamic/scale. Good.

Need include "tax_rule_version" because cost口径含印花税按日期分档. If data date range changes, tax rule version maybe same but data version? The印花税分档按日期, so if backtest period extends, tax events differ. Same measurement definition requires same period? For old vs new测点, maybe new测点 uses updated data/period. If period differs, sign flip may be due to period, not cost model. True flip framework likely same factor/horizon but new data? Hmm. Need not overcomplicate but mention measurement definition includes backtest window, universe, rebalance, data vintage. If new run uses newer data, is that a new测点? Yes, old vs new measurement time. But to isolate cost model, same period? Actually if old production record used old data and new rerun uses new data, difference includes data update. But that's the intended "新测点" maybe. Need record data_version.

Potential "过拟合检验" may have randomness or multiple trials. Need record seed and test config. If overfitting test uses random splits, same caliber requires same split policy/seed? If new run updates data, splits differ. But for flip, maybe compare verdicts from same procedure. Record `overfit_test_version`, `split_seed_policy`. Good.

Now final answer should not be too enormous. Desired oververbosity 5. But user asks detailed. We can produce maybe 2000-3000 Chinese words. That's okay.

Let's outline final:

```
先说总形状：...
① 逐条形状错
1...
2...
3...
4...
5...
② 直接答案
3...
4...
③ 最小骨架
- 表
- 点
- 流程
- 代码
- 完成状态模板
```

Need ensure "① 哪几条形状错" maybe not all? We can say 1-5 都有形状错，只是程度不同. Then list.

Let's write in Chinese with precise terminology.

Let's craft each section.

Detailed ①:

1. 轴与生产点：
```
- 3×2=6，不是4。
- 生产点是 (dynamic_cost=True, cost_scale=1.0)（若最终口径含流动性非线性+印花税分档）；只写1.0=生产值错。
- 参数扫描点不是同口径新旧测点；它们是 sensitivity/parameter_change。把它们和旧生产记录比，不应进入 A/B/C 真翻转。
- 5个被观察因子有选择偏差；若用于完成/判决需预注册或全量，否则标 exploratory。
```
2. 落盘：
```
- B/C 维度、zero_object 不是 measurement 字段。
- 需要 measurements/comparisons 两表。
- 口径标签结构化；hash拆 rule hash vs config hash。
- 缺 metadata: run_id, code commit, data version, universe, NW lag, gate version, seed, coverage.
- failed_gates/regime 用 JSON/规范表。
```
3. B/C:
```
- 每行 zero_object 错。zero_object 是 pairwise comparison outcome.
- 同口径判定需显式 equivalence key；不能只看标签。
- 参数不同 vs 旧生产是 parameter_change/sensitivity，不是 flip.
```
4. 完成:
```
- 下游闸布尔不是本任务完成判据；形状错。
- 方向对但需 blocker 表+artifact+verifier.
```
5. 比例:
```
- 算术错：6点=90；4点=60但4错。
- 先生产基线更合理；全扫是敏感性。若全扫用于判决需多重比较。
```

② 直接答案:
第3 detailed. 第4 template.

③ Skeleton. Let's write code:

```
# 表
Measurement(...)
Comparison(...)

# 点
PROD = CostPoint(caliber='cost', dynamic_cost=True, cost_scale=1.0, label='production')
SWEEP = [...]

# 主流程
for factor in FACTORS:
  for horizon in HORIZONS:
    for point in POINTS:
      m = run_backtest(factor,horizon,point)
      save_measurement(m)
      c = compare_to_baseline(m)
      save_comparison(c)
```

But note if run all points, compare_to_baseline for each. For sweep points, compare_to_baseline may find old baseline at same config? likely none; may find production baseline but same_config false. The function should query old records with same factor/horizon/caliber family and maybe same config. If none same config, zero_object. But for parameter change, we might also want comparison to production baseline. That is separate `sensitivity_comparison`. To keep minimal, comparison table can allow `baseline_id` and `comparison_type`. For each candidate, there can be:
- true flip comparison to same-config old baseline if exists.
- parameter_change comparison to production baseline if desired.
But don't mark A/B/C as flip for parameter_change. Maybe if we only need B/C true flip, zero_object for no same config old baseline. For sensitivity, separate report. The user wants B/C dimensions? They want B/C data. Hmm.

Maybe skeleton:
```
def compare_to_old(candidate):
    # 1) true flip: same full config older baseline
    b = find_old_same_config(candidate)
    if not b:
        write comparison(type='flip_test', equivalence='zero_object:no_same_caliber_baseline', A/B/C=None)
    elif missing_meta(b):
        write comparison(type='flip_test', equivalence='zero_object:no_same_caliber_baseline', reason='missing cost_model_version')
    elif same_rule_and_params_and_measure(b, candidate):
        write comparison(type='flip_test', equivalence='same_caliber_baseline', A/B/C=...)
    else:
        write comparison(type='caliber_change' or 'parameter_change', equivalence='not_same_caliber_baseline', A/B/C=None)
    # 2) optionally sensitivity vs production baseline
    p = find_production_baseline(...)
    if p and config differs:
        write comparison(type='parameter_change', delta=...)
```
But minimal maybe enough.

Comparison function code:

```
def classify(candidate, baseline):
    if baseline is None: return zero_object...
    if missing_meta(baseline): return zero_object...
    same_rule = ...
    same_params = ...
    same_measure = ...
    same_family = ...
    if same_family and same_rule and same_params and same_measure:
        return Comparison(
            equivalence_status='same_caliber_baseline',
            comparison_type='flip_test',
            A=..., B=..., C=...
        )
    if same_family and same_rule and not same_params:
        return Comparison(equivalence_status='not_same_caliber_baseline', comparison_type='parameter_change', A=None,B=None,C=None)
    return Comparison(equivalence_status='not_same_caliber_baseline', comparison_type='caliber_change', A=None,B=None,C=None)
```

Need mention `False` only when same_caliber_baseline and all A/B/C false; `zero_object` when no verifiable same-caliber baseline.

Maybe include finish status template:

```
task_id: cost_caliber_rerun_script
state: DONE
blockers:
  BLOCKER_1 cost_caliber_rerun_script_missing: RESOLVED
  BLOCKER_2 <second>: OPEN
downstream_gate:
  state: False
  false_due_to: [BLOCKER_2]
  not_due_to: [BLOCKER_1]
```

Now final. Need ensure no unsupported "4 points" maybe if they meant 2 dynamic * 2 scale? But they explicitly set {0.5,1.0,1.5} × {True,False} =6. So yes.

Let's also maybe mention "如果 dynamic_cost=True 时 cost_scale 被忽略，那轴设计要显式写成条件参数，且点数另算；不能嘴上说 3×2 又说4." Good.

Potential final answer should be self-contained.

Let's write final with headings.

Need not mention "A 股" etc.

Let's craft final in Chinese.

Double-check direct answer to 4: "这个切法对吗？" Say 方向对，但要把“缺脚本”写成 blocker id，不是完成物。完成判据应为“BLOCKER_1 解除 + 可验证产物”；下游闸仍 False 单列原因。更不易误读的写法是 blocker 表。 Good.

Direct answer to 3: "自动判 + 显式元数据；缺元数据保守 zero_object；人只能补元数据不能绕过." Good.

Maybe mention "旧记录成本模型版本必须显式记录" yes.

Let's final.
