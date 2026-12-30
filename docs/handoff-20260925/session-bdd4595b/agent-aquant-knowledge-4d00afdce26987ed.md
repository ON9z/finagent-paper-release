# 分片报告：quant-knowledge

> 队：session-bdd4595b
> 描述：Map quant knowledge pipeline
> 分身文件：`agent-aquant-knowledge-4d00afdce26987ed.jsonl`
> 来源：该 transcript 的最后一条 assistant 文本（未改动一字）

---

- **零 skill 消费者**：`grep -rn "卖方\|金工\|广发" .claude/skills/` = **0 命中**

**⚠ 买菜不做饭 —— 判定成立，且是分层的（已核）**
- `knowledge-gf-quant-sources.md` 是**纯生产者**：产出 K8/K9/K11/K13/K14/K15/K16/K17（`:96-143`）+ K19/K20/K21（`:304-309`）= **14 条可执行项**，其中 K18（PCF）探针已完成、判据齐全 —— 但这些编号在总账 `docs/backlog-master-20260917.md` 里 grep **0 命中**（该文件只有 §24 的 K1–K7）
- 记忆索引 `MEMORY.md` 里也没有它们；仅 K18 的结论以另一名字进了索引（`PCF申赎清单源=半活` → `finagent-pcf-source-availability.md`）
- `knowledge-sellside-quant-20260920.md` 是**半成品**：K1–K7 进了总账 §24（`docs/backlog-master-20260917.md:1469-1486`），但状态列显示 K1/K2 = ⏳ 待办、K3 = 候选、K4/K6/K7 = 登记、K5 = ✅ 已结 ⇒ **进了台账、没进代码**
- 因子侧唯一的「卖方知识进代码」是 **09-03** 的 gf P0/P1（`src/agent/factor_library.py:900`）—— 早于 09-20 知识档，两者无引用关系

---

## 5. 缺陷 —— 最该修一处

**首选（已核）：`docs/knowledge-gf-quant-sources.md` 的 14 条 K 项从未落进总账**
- 证据：`docs/knowledge-gf-quant-sources.md:96-143` 与 `:304-309` 产出了 K8–K21；`grep -n "K8\|K9\|K11\|K13\|K16\|K17\|K18" docs/backlog-master-20260917.md` = **0 命中**
- 理由：总账自述是「**唯一落盘的待办总账**（不活在对话里）」（同文件头部），且 `scripts/check_pending.py:35` 挂在 SessionStart ⇒ **不在总账 = 对每轮会话不可见**。这正是用户三大根因「状态代时长」＋记忆 `work-style-finish-then-read-user`「产出放错位置=看着已交付实则不在库里」的同族
- 损失最大的一条是 **K18（PCF 超低配因子）**：只读探针 `scripts/_probe_sse_pcf.py` 已完成、判据完整（深交所有历史 ≥2013-01-04、11 列字段、含 `目标指数代码`），是**已知可行且我们零覆盖**的每日新数据源，却没有任何编号能被 `check_pending.py` 打印出来。次一条是 **K13b**（为什么 2016–2025 分钟线几乎没有，出处 `docs/knowledge-gf-quant-sources.md:169-173`）
- **推断**（未读到直接证据）：未落总账的原因是缺一个「知识档→总账编号」的登记动作，而非有意归档；因为 09-20 当天 K1–K7 明确进了 §24，同一天写的另一份档却没进

**次级（已核）**：无到期日/新鲜度机制（见 §3）—— 但「有内容却不可见」比「内容会过期」更该先修。

---

## 链路状态：**半活**

**判据**
1. 生产者**活**：两份档 09-20 当天完成，含实测自我推翻（`docs/knowledge-gf-quant-sources.md:145`）与只读探针（`scripts/_probe_sse_pcf.py`）—— 质量不是死档
2. **不是死的**：有一条到台账的链 `docs/backlog-master-20260917.md:1471 → scripts/backlog_status.py:31 → SessionStart hook`
3. **不是活的**：四环里三环未闭环 —— 更新=纯手动、零调度（`src/scheduler.py` 0 命中）/零钩子；部署=0 代码消费者、0 skill 消费者，且一半产出（gf 档 K8–K21）连台账都没进；验证=只剩「待检验候选」（K3，`docs/knowledge-sellside-quant-20260920.md:135`）而无对应脚本
