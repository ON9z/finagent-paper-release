# BCHECK-OUT-2 —— B 栏 B15–B27 误杀取证（只读）

- 分片：B 栏核验片 2 · 总体 = `docs/falsified-registry.md` §2 B 栏 **B15–B27（13 条）**（自己读 `## 2. B 栏` 确认，`:101-134`）
- 日期：2026-09-25 · ⛔ 只读：未改账本/`src/**`/`tests/**`/记忆库/`~/.claude/**`，无 git 写
- 计数：**MIS_KILL 5 / CONSISTENT 8 / UNDECIDABLE 0（合计 13）**
- 机器可读：`docs/audit-staleness-20260925/BCHECK-OUT-2.json`

## 0. 先读被怀疑对象自己声明的规矩（这三条改变了判决口径）

| 对象 | 自述（读于 2026-09-25） | 效果 |
|---|---|---|
| `src/agent/factor_registry.py:27-32` | 「`factor_registry.state` **没有任何行为消费者**」 | 本片所有误杀均在**语义层**；但该自述**已被实测订正**（见 §3-⑤） |
| `src/agent/red_flag_guard.py:1-15` | 「09-03 把 LLM 从『选股打分器』降级为『排雷护栏』」「这不是 alpha…是护栏」 | B20 改判为**设计如此** |
| `src/analysis/short_term_sentiment.py:425` / `factor_researcher.py:431` | 「仅观察层语义，不是交易信号」「record-only 观察层，非信号」 | B24 改判为**设计如此** |

## 1. 逐条（13 条，全文见 JSON）

| B | 主体 | 判定 | 一句话依据 |
|---|---|---|---|
| B15 | hot_north 拥挤规避过滤器 | CONSISTENT | 三处死判决都带「作为**正向**因子」修饰；但 A19 影响面指路写 **B14**（应为 B15），且 `grep -rn hot_north src/` **零命中** = 未落地非误杀 |
| B16 | gap 低开=排除过滤器 | **MIS_KILL** | 死判决只写「低吸」；同表 `debt_to_asset`/`sector_rel_ret` 的 DEAD_EVIDENCE **都**写了「只能当过滤器/排除项」，`gap` 缺 ⇒ state=dead 被读成全死 |
| B17 | debt_to_asset 高杠杆排除 | CONSISTENT | 死判决逐字保留「只能当过滤器/排除项，不是信号」 |
| B18 | super_large 净流出规避 | **MIS_KILL** | 仓库**已有**一手发现：`_recon/factor-layer-repair-plan.md:378-389` 指出「无 alpha」应为「显著负 alpha（t −3.56/−3.63）」⇒「回避价值被一起埋掉」 |
| B19 | 现金管理/逆回购 | CONSISTENT | 零死亡判决；已落地 `cash_manager.py` |
| B20 | 排雷护栏 | CONSISTENT | 自述「非 alpha 是设计」；已由 `dividend_lowvol_selector.py:198` 消费 |
| B21 | 涨停/封板反向规避 | CONSISTENT | A18 影响面逐字「已落地『涨停次日不追』硬过滤…回测坐实拦对了」；C5「是对的、应保留」 |
| B22 | 打板收益区间视排板能力 | **MIS_KILL** | 唯一吞它的是速记清单 `evidence-20260919-futures-cup.md:236`「已死清单：追涨/**打板**/连板」（严重度低，见 JSON `why`） |
| B23 | 打板 3板+ 次日卖 | **MIS_KILL** | 同上一条清单 |
| B24 | 封板质量/机会清单=理解层变现 | CONSISTENT | 自述 record-only；`factor_researcher.py:422/:434` 有真实消费者 |
| B25 | LOF 折价收敛留口待验 | **MIS_KILL** | 同一记忆里补正(`:47`)在前，**收尾 meta(`:84`)与文件头 description 又退回整族写法**，索引 `MEMORY-FULL-INDEX.md:289` 只抄 description |
| B26 | 分钟线近端缺口可补 | CONSISTENT | 死判决三处都带「**深历史**」修饰；同文件 `:26-34` 已写成独立 carve-out 小节 |
| B27 | ETF/国债 sleeve 升级 | CONSISTENT | 零死亡判决；已落地 `allocation_backtester.py` BOND_ETF/BOND_WEIGHT |

## 2. 最值钱的三条

1. **B18** —— `src/agent/factor_registry.py` `DEAD_EVIDENCE["super_large_flow"]`「同族, 资金流死」把「显著负 α」写成「无 alpha」；**`docs/_recon/factor-layer-repair-plan.md:378-389` 已逐字写下同一判断**（含 ex −0.75%/t −3.56、ex −0.83%/t −3.63 两个实测数）。⇒ 不是我的推断，是仓库既有的一手证据，B 栏只是把它挂回了因子名。
2. **B16** —— 同表内**不对称**：`factor_registry.py:93-94`(debt_to_asset)、`:107-109`(sector_rel_ret) 的 DEAD_EVIDENCE 都写了「过滤器/负向」 carve-out，`gap`(`:79`) 只写「低吸=落刀」。⇒ 同一个 `DEAD_EVIDENCE` 里，规则只用在了部分条目上。
3. **B25** —— 误杀**只发生在检索层**：`docs/falsified-registry.md:95` A39 标题已写「折价收敛(**封闭式基金**)载体已消亡」（做对了），但 `memory/finagent-nonquant-research-20260903.md` 的 `description` + 收尾 `:84` + `MEMORY-FULL-INDEX.md:289` 是无修饰语整族版 ⇒ 查这一族时先看到的是「载体消亡」。

## 3. 我认为 lead 的总体/判据有错或需补的地方（附实测）

① **总体本身对，但已被先登记过 —— 别把它当新发现。** `docs/backlog-master-20260917.md` **P0-G-1（`:3798-3815`）逐字写下了本片要找的结论**：
> 「`factor_registry` 的 `live / observing / wired / dead / untested` **没有任何一个态能表达「作为负向过滤器可执行」** ⇒ 每一条 B 栏的**负向**结论（`sector_rel_ret` 板块内胜者、**低开排除**、**高杠杆排除**、**资金流净流出规避**、**游资拥挤规避**…）**都被迫落进 `dead`**。」

这句话点名了 B4/B16/B17/B18/B15 五条 —— 与本片 MIS_KILL 高度重合。⇒ 请 lead 先核这条是否已在待办/裁决清单里；若在，本片应**并入它**而非另立为「新发现」（否则就是把已裁决结论框成「我刚发现」）。

② **判据缺一层：本仓的「下游」是三层，口径不同步。** (a) `factor_registry` 表 / `DEAD_EVIDENCE`（语义层）· (b) `docs/*.md` 复述（派生层）· (c) 记忆库 `description` + 索引行（**检索层**）。
B25 的误杀**只发生在 (c)**——(a)(b) 反而做对了。⇒ 只扫 `src/` + `docs/` 会漏掉这一类；只 grep 记忆正文会漏掉索引行。**建议判据加一句**：三条通路各自查，且 (c) 必须查「文件头 `description` + `MEMORY-FULL-INDEX.md` 索引行」这一对。

③ **搜索面漏了真正的状态源。** `factor_registry` 的**状态在 DB 里**（我实测 `<EXCLUDED_DATA_ROOT>\database\market_data.db` 表 `factor_registry` = **46 行**，状态分布 dead 28 / observing 5 / untested 11 / wired 2），不是从 `DEAD_EVIDENCE` 推出来的。lead 给的搜索面只列了 `.py` 文件 ⇒ 建议补一行：`python -c "import sqlite3;print(sqlite3.connect(r'<EXCLUDED_DATA_ROOT>\database\market_data.db').execute('SELECT factor,state FROM factor_registry').fetchall())"`。

④ **B22/B23 的判定强度与方法不同，请 lead 复核是否接受。** 这两条**没有**逐条死亡判决吞掉它们；唯一吞掉的是 `docs/evidence-20260919-futures-cup.md:236` 的**速记清单**（「已死清单：追涨/打板/连板」）。我按 lead 的字面判据（「下游把它当死 + 口径不覆盖」）判 MIS_KILL 并在 JSON `why` 里标了严重度。若 lead 认为速记清单不算判决，这两条应降为 CONSISTENT ⇒ 计数变为 **MIS_KILL 3 / CONSISTENT 10**。

⑤ **一条与 lead 担心的方向相反、但更该先处理的实测。** `docs/_recon/factor-layer-repair-plan.md:375` 实测订正了 `factor_registry.py:27` 的自述：
> 「逐字『`factor_registry.state` **没有任何行为消费者**』⛔ **不准确**：有 1 处**报表行为**消费者（`scripts/_spike_dead_symmetry.py:192` 的 `st=="dead"` 门槛）+ 1 处自校验读回（`factor_pnl_tracker.py:188`）」

⇒ 「改态无副作用」这个前提**不成立**。同一份文档 `:365-367` 已预警副作用：「移出 `dead` 后它**不再被这份周度报表复验** ⇒ **失去唯一的持续监视**」。**⇒ 若 lead 要据此改 `gap`/`super_large_flow` 的状态，务必先读 `scripts/_spike_dead_symmetry.py:192` 的 `st=="dead"` 分支**，否则会把因子从周报里静默摘掉（`work-style-tier-not-delete` 同族）。我没有改任何文件。

⑥ **根因是「措辞规则只在部分条目上执行」。** B16/B18 被吞，都是因为 `DEAD_EVIDENCE` 的 carve-out 句**有的条目写了、有的没写**。⇒ 建议给 `DEAD_EVIDENCE` 加一条**格式约束**（凡死因含「显著负」必写「回避侧可用/不可用」），否则同类会持续复发（这正是用户「藏着掖着」的机制）。

## 4. 未做 / 边界

⚠⚠ **本片最强证据落在 git-ignored 目录里。** B18 的关键证据 `docs/_recon/factor-layer-repair-plan.md` 所在目录 **`.gitignore:47` = `docs/_recon/`（已忽略）**；按 `.gitignore` 文本判定（未跑 git 写操作）。⇒ 若 lead 据此改 `DEAD_EVIDENCE`，**请把该处引文抄进 tracked 文件**（否则新克隆看不到依据；`salvage-must-scan-credentials` 同族：一旦 ignore，它就是唯一副本）。
✅ 本片两个产出**不被忽略**：`.gitignore` 里无 `docs/audit-staleness-*` / 无 `docs/*.json` / 无 `*.md` 规则（`*.txt`(`:114`)、`docs/_digest/`(`:35`)、`docs/_recon/`(`:47`)、`docs/handoff-20260925/`(`:58`)、`data/*.json`(`:29`) 都不匹配本路径）。

- 未核：B15 的「inst_net 做多 + 排除 hot_north 拥挤」组合**从未落地**这一点的**是否已被裁决**（我只证了 `src/**` 零命中 + `factor_graveyard.py:60-61` 只删了正向的 confidence 乘数）。
- 未核：`reverify_factors.json` 的 `DSR T=165` 口径漂移（`_recon/factor-layer-repair-plan.md:374` 提过），本片只转述，未复算。
- 未查：`tests/**`（lead 未列入搜索面）。
