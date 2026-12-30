# 分片报告：stress-5layer

> 队：session-36378bd5
> 描述：Stress-test the 5-layer gate design
> 分身文件：`agent-astress-5layer-df612af82f16047d.jsonl`
> 来源：该 transcript 的最后一条 assistant 文本（未改动一字）

---

红队任务完成，报告已交 team-lead。产出文件：`C:/Users/<USER>\finagent\docs\_digest\stress-5layer.md`（只读任务，未改仓库任何文件）。

## 核心发现

**1. Alpha-R1 核到了，但用户那句话不成立**（`实测`）
arXiv **2512.23515v2**，9 作者，OpenAlex 显示 `type=preprint` / `cited_by_count=0` ⇒ 未经同行评审、零引用。全文抽文里 **`binary` 命中 0 次**——机制是 top-40 预筛池内的 **top-k 排序**，不是逐因子二值门。更关键的是代码级发现：`training/reward.py` 对空选择 `return MIN_SCORE(-10)`，注释明写训练要「learn to commit to a non-empty subset」⇒ **这个门控结构性无法表达「今天全部停用」**。用户设计里「激活/停用」的写法是纸面二值。

**2. lead 怀疑的②循环，在源头被证实**（`代码级`）
`compute_score` → `holding_returns()` 取决策日后 H=5 天实现收益 → `r_base = (port_return - bench_return)*100`。标签就是后验收益。

论文**确实处理了**（附录 G.4，2,690 文件审计 + 测试期 2025 晚于所有 cutoff）。但真正的结论是：

> **Alpha-R1 的安全性来自时间轴，不是架构。** 本项目回测史 2016–2025 全部落在 deepseek-v4-flash / qwen-turbo 的知识窗内 ⇒ **技术可迁移，安全性不可迁移**，且 post-cutoff 样本量为 0 ⇒ **原理上不可测**。

**3. 净新增只有 ①② 两层**
项目的 DSR 硬闸、PBO（含符号翻转）、BH-FDR、CPCV+embargo、预注册链式哈希、factor_registry 生产闸、param_tuner 边际 sharpe/maxDD、gate5 signflip 全部**已存在**。真正新的是①语法层 + ②语义层——恰是被打穿最狠的两层。

## 三条独立的打穿点

- **④「有效下注不增→拒绝」结构性恒过**：加因子集中度必降 ⇒ 有效下注必增。这条**答不出「什么输入下会假」**，属于准则 05 的单向失明。
- **③误杀代价最大**：相关性最高的因子对可能正是互补的（项目已证「族合成只降噪不造 α」），且②③串联相长——语义筛后剩下的更同质，簇更密，裁剪更集中。
- **用户引的两条源互相矛盾**：②引 Alpha-R1（奖励就是后验收益），⑤引 FaVOR（把「直接为收益优化」判为**结构性故障模式**）。

## 两条我认为最该回给用户的

- 按用户自己的设计，**Alpha-R1 过不了本项目的闸**：论文自报 DSR **0.39–0.85，全部 < 0.95**，撞 `factor_backtester.py:180` 的硬闸。
- 顺手纠了一条记忆错：`finagent-p08-dsr-drift-already-fixed` 记「DSR 常量 33」，**实测当前是 44**（`factor_backtester.py:215`，注释显示是带翻转窗口分析的刻意变更）。

**我没能打穿的（明确说）**：①的 FSA 部分（设计未定义，补齐前不该进实现）；④「成本后边际夏普不增→拒绝」（按项目同量纲口径实现确实有效）；⑤`_gate5_signflip`（已 fail-closed）。这三条是「没能打穿」，不是「通过」。
