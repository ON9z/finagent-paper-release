# 分片报告：deadmap

> 队：session-bdd4595b
> 描述：Build falsified registry from memory
> 分身文件：`agent-adeadmap-27447f604eb164ff.jsonl`
> 来源：该 transcript 的最后一条 assistant 文本（未改动一字）

---

证伪登记簿已完成并回报 team-lead。

**产出**: `C:/Users/<USER>\finagent\docs\falsified-registry.md`（243 行 / 56KB）

**覆盖**: 323 个记忆文件全量 ls，逐文件读 judgement 正文，入库 **85 条**（A 真死 41 · B 有条件活 27 · C 证据不足 17）。

**核心发现**: 任务要求的三栏结构证明是必要的 —— 27 条「有条件活」在历史上一度被写成「死」，其中 5 条已被明确复审捞回（amihud h=60 / sector_rel_ret / 连板打板口径 / 封板时序 / dt_inst_net），误杀机制可归因到具体的闸门缺陷：容量闸门假设把账户总资金当单票金额、覆盖闸门不区分「事件本质稀疏」与「数据缺失」、DSR n_trials 逐行漂移导致判决可因评测顺序翻转。

**元限制已与 A 栏并列标注**: 全库 33 因子的「OOS」实为 60/40 单次切分 + horizon/存活全样本偷看，0 强 OOS —— 唯一真强 OOS 是 #311 资金流追高预注册。这不是推翻 A 栏（多数条目另有机制与独立数据源支撑），但读者不能把 A 栏的 FAIL 当作预注册级证据。

**纪律**: 只读 + 只写这一个文件；每条附出处记忆文件名；报「0」的 10 处统一列入 §4 并标注类型（零对象 / 零触发 / 测了没翻 / 数学不可能）。
