# 否定判决 · 假阴性复核（A 股因子/数据线）· 2026-10-31

> **任务**：`/goal` 指令 1 —— 检索全部「为否 / fail / 败 / 伪」的条目，逐项复核是否存在
> 「**本应成立却判失败**」，是否遗漏其他因素与维度，**注意连锁效应**。
> **域界**：本件只覆盖 **A 股因子/数据/回测线**。
> ⚠ 依据 `docs/llm-lifecycle-negative-verdict-census-20261022.md` §4 第 3 条**它自己声明的域界**
> （「A 股因子/数据线的判否**不在本件域内** —— 若要覆盖全仓，分母另算」）。
> ⇒ LLM 线（10-22 census C1–C14 · 10-27 audit A1–A7 · MC4 台账 §203.20/§203.21）**不在本件分母内**，只引用不重做。
> **期货线**：按指令 ⛔ 不碰（`docs/futures-cup-*`、`_fcup_*`、`_panda_*`）。
> **只读声明**：本笔 ⛔ 未写生产库、⛔ 未改 `src/`、⛔ 未改任何账本状态格、⛔ 未 commit。
> **解释器**：全部读数为 `C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe`
> （重依赖用这条；`python` = 3.14.6 在本笔只用于不存在的场景）。每条命令后面标 `rc`。

---

## 0. 一句话结论

**真正的假阴性 / 判不了只有 5 类，其中 4 类已经落在「判决作废 / 判不了」，不是「维持死亡」；第 5 类是记录层，判决没翻但消费者读到的是错的。**

1. `analyst_rating` / `rating_upgrade` 的「死」= **尺子选错对象**（`rank(pct=True, method="first")`
   + `ORDER BY code,date`），不是因子死 ⇒ **判不了**（另一 agent 的 2c 件已证，本笔独立复跑 rc=0）。
2. 生成沙箱里 **16 个因子名从未走到回测判决**（20 条沙箱异常 + 6 次超时），是**机械杀**，不是 alpha 判。
3. **13 个 `fpit_*` 落 `dead` 但 DB `note` 为空** —— 死因只写在代码常量里，**没有写进被 `report()` 消费的那一列**。
4. **`n_trials` 从 45 涨到 56（今天 +11）** —— 登记新因子会**回溯收紧**所有旧因子的 DSR 闸门，单向、无守卫。
   本笔量到翻转窗口宽 **0.008061**；按代码注释里那次全仓扫描（本笔**未重扫**，标转述），
   已记录判决 **0 行**落在窗口内 ⇒ **潜在**假阴性，非实际翻号。
5. **B 栏「有条件活」的 5 个 `filter` 因子在 `src/` 里 0 个真正的过滤器消费者** ——
   「可用作排除项」是标签，不是接线。

**维持原判的**：`falsified-registry` A 栏 40 条（记录级）、`dead-family-8` 三尺度重测 8/8 同样成立、
`fpit` 11/13 明确 FAIL（另 2 条带样本 caveat）、`block_inst_ratio` 稳健 FAIL。

---

## 1. 分母（准则 24：先列名单，再数）

| # | 清单 | 路径 | 总数 | 本轮逐条核 | 跳过 | 跳过原因 |
|---|---|---|---:|---:|---:|---|
| L1 | 10-16 审计 §3 候选 | `docs/goal1-negverdict-audit-20261016.md` §3.1–3.13 | 13 | **12** | 1 | §3.5 是期货线（指令 ⛔） |
| L2 | 10-16 审计 §4 未核缺口 | 同上 §4 顶部编号 1–7 | 7 | **6** | 1 | 第 4 条是期货线（指令 ⛔） |
| L3 | 已证伪登记簿 | `docs/falsified-registry.md` | **85**（A40 · B27 · C18） | **85** | 0 | — |
| L4 | 生产登记簿 | `factor_registry` 表 | **63**（dead40 · filter5 · untested11 · observing5 · wired2） | **63** | 0 | — |
| L5 | 假设表 | `factor_hypotheses` 表 | **28** | **28** | 0 | — |
| L6 | 生成沙箱审计 | `generated_factors/generation_audit.jsonl` | **75 行 / 57 名** | **75 行 / 57 名** | 0 | — |
| L7 | 复活登记簿 | `docs/factor-resurrection-registry.json` | **32** | **32** | 0 | — |
| L8 | 环境图 | `docs/factor-environment-map.json` | **65 轴级 none** | 0 | 65 | 10-17 已逐条对拍；文件 mtime **10-17 14:33** 未变 ⇒ 本轮标「未重跑」 |
| **合计** | 去重前 | — | **350** | **283** | **67** | `283 + 67 = 350` ✓；其中 L8 的 65 条=「已闭未重跑」，非「没做」 |

**补充分母（其他 agent 今日已跑、本笔引用不复跑）**：

| 清单 | 件 | 条数 | 读数 |
|---|---|---:|---|
| 死因只有家族标签的 8 个 dead 因子 | `docs/audit-20261031/dead-family-8-retest-20261031.md` | 8 因子 × 3 尺度 = 24 行 | **8/8 同样成立 · 可能过早 0 · 判不了 0**；**24/24 净 t < 0** |
| `finance_pit` 13 因子首次回测 | `docs/audit-20261031/fpit-13-first-backtest-20261031.md` | 13 | **13/13 FAIL**，max ｜test_t｜=1.365 |
| 2c 尺子探针 | `scripts/_probe2c_tiebreak_20261031.py` | 2 因子 × 5 日 | 本笔独立复跑 **rc=0 · 5/5 PASS** |

---

## 2. 五问判据（逐项表用的编码）

- **(a) 维度遗漏**：`0`=未发现；`1`=发现且已补量；`2`=发现**未补量**（未核）。
  覆盖子域 / 时间段 / 尺度 / 内外 / 数据源 / 成本 / 容量 / 风控 / 判据口径 / 链条依赖。
- **(b) 误判**：`0`=否；`1`=**判据失效**（尺子错）；`2`=**机械失败**（OOM/超时/异常）；`3`=**功效不足**（样本/覆盖）。
- **(c) 连锁效应**：`0`=无下游；`1`=有下游且**已量**；`2`=有下游**未量**。
  链条：data→feature→sandbox→backtest→verdict→registry→report→deployment。
- **(d) 干预穷尽**：列已试 / 未试的干预轴（权重·课程·数据·架构·解码·校准·集成·回滚·影子）。
- **(e) 归因**：`数据` / `实现` / `假设` / `成本` / `稳定性` / `容量` / `维度缺口` / `闸门问题` / `市场任务错配`。

---

## 3. 逐项表

### 3.1 L1 —— 10-16 审计 §3 的 13 条候选

| 对象ID | 原判决（10-16） | 审计日 | (a) 维度 | (b) 误判 | (c) 连锁 | (d) 干预穷尽 | (e) 归因 | 证据（文件:行 / 命令+rc+读数） | 新分类 | 补救方案 | 部署方式 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 3.1 registry 9 条 MIS_KILL 仍 dead / filter 零行 | 9 条停 dead；filter 0 | 10-31 | 2（9 条名单未核） | 0 | 1 | 未试：逐条重跑（R1 占内存） | 维度缺口 | 当场只读：`select state,count(*)` → dead40 · filter**5** · untested11 · observing5 · wired2 | **部分已闭**（filter 不再为 0；9 条名单**未核**） | 把 9 条名单从 §3.1 抄出来逐条对 `state` | 观察池 |
| 3.2 两份登记簿互不等（analyst_rating / rating_upgrade） | 死因文本三处互不等 | 10-31 | 0 | **1** | **2**（report 读 DB note） | 未试：跑 `annotate`（写库，需授权） | 实现 | 代码 `factor_registry.DEAD_EVIDENCE` 已是「三面互不等」新文案；DB `note` 仍是旧文案（`analyst_rating` **78 字符** vs 代码 **495 字符**；`rating_upgrade` **93** vs **411**；字符数，`len()` 实测）。全表：**45 行 dead｜filter 中 24 行 note ≠ 代码证据** | **判不了 + 记录假阴性** | 跑 `python -m src.agent.factor_registry annotate`（写库 ⇒ 需点名）；并给 `check_summary_consistency` 加**文本**判据（现在只比名字集合） | 重新设计 |
| 3.3 `sector_rel_ret` death_category 仍 `truly_dead` 而 registry=`filter` | 记录不一致 | 10-31 | 0 | 0 | 1 | — | 实现 | `factor_registry`: `sector_rel_ret` `filter` since 2026-10-16；`docs/factor-resurrection-registry.json` 仍 `truly_dead` / `revived=false` | **维持判决 · 修记录** | 复活簿改 `filter`，`revive_condition` 保留「仅单边负向过滤器」 | 条件触发 |
| 3.4 `_spike_dead_symmetry.py` 行号/谓词旧版 | 引用陈旧 | 10-31 | 0 | 0 | 0 | — | 实现 | `scripts/_spike_dead_symmetry.py:196` 已含 `if st in (fr.DEAD, fr.FILTER)` + :192-197 修改注释 | **已闭（维持）** | — | 淘汰 |
| 3.6 `CAPACITY_MIN_AMOUNT = 1e7` 假设已错、常量仍在跑 | 假设错 | 10-31 | 1 | 0 | 1 | 未试：W59 冻结重估 | 假设 | `src/agent/factor_backtester.py:187` `CAPACITY_MIN_AMOUNT = 1.0e7`；消费者 `:1343` `:1359`；重开闸 `exec_fills=0`、`slippage_bps` 非空=0 ⇒ 未开 | **维持常量 · 但 B1 已被它误杀** | 见 §4 FN-3（amihud） | 条件触发 |
| 3.7 DSR `n_trials` 逐行漂移 | 99 行 98 个 T（286–386） | 10-31 | 0 | **1（潜在）** | **2**（所有判决） | 未试：无 | 闸门问题 | 逐行漂移**已于 09-17 修**（`:282` `DSR_N_TRIALS = fl.independent_factor_count()`；`:1327` 固定族大小）。⚠ 但**今天** `len(FACTORS)=61`、`independent=56` ⇒ **T=56**；as-of 记录仍是 **T=45**（`docs/dsr-trials-asof.jsonl` 2026-10-18） | **新机制：族大小漂移** | 见 §4 FN-6 | 重新设计 |
| 3.8 `analyst_rating` 两个陈述面反着说 | 描述域 vs 登记域 | 10-31 | 0 | **1** | 2 | 未试：全历史重跑（R1 内存） | 实现 | DB note「无样本…无有效指标」；代码证据「① 旧文案 ② 覆盖闸 ③ rank 并列选空 bug（最低分并列 54%）；修后净 t=−11.94/−10.96/−10.84」 | **判不了（原判据作废）** | 跑 annotate + 预注册重跑 | 观察池 |
| 3.9 `reverify_factors.json` 引作「成本修后」 | 已订正 | 10-31 | 0 | 0 | 0 | — | — | 10-16 已标「仅登记，用于对账」，本轮未见新用法 | **维持（已闭）** | — | 淘汰 |
| 3.10 环境图 65 条轴级 `none` | 6 条数据不足 + 59 条真不显著 | 10-31 | 0 | 0 | 1 | — | — | 10-17 已逐条对拍；`docs/factor-environment-map.json` mtime **2026-10-17 14:33** 未变 | **维持（未重跑）** | 若要改「两态分开」需点名 | 淘汰 |
| 3.11 A5 C-M4 承重理由为假 · 结论可守 | 理由假 | 10-31 | — | — | — | — | — | **本轮未读**（L1 里唯一一条我只做了存在性检查的） | **未核** | 下一轮读 §3.11 全文 + 重跑其判据 | — |
| 3.12 §2.2「(A) 不成立」一步越射 | 3 个被质疑变量只量了 2 个 | 10-31 | 1 | 0 | 0 | — | 方法 | 本笔补量第 3 个（族大小漂移）：见 3.7 / FN-6 | **部分已补** | — | 淘汰 |
| 3.13 `direction` 列 ≠ 实跑方向（id 8/9/14） | 证伪清单把没测过的 low 臂写成已证伪 | 10-31 | 0 | **0（已加固）** | **0** | — | 实现 | `factor_hypotheses` id 8/9/14 `direction='low'`；`batch_run.log:1` 逐字「本批 6 条 direction=high」含 `inventory_buildup`(id14) ⇒ low 臂**从未跑**。⚠ 但 `factor_researcher.py:872-885` 已在 2026-10-17 用户授权下加标注：「⚠ **direction 未实测**（…推断，非回测测得）⇒ ⛔ 「low 方向无 alpha」**不是**本行的实测结论」，聚合层见 `:1138-1152` | **记录列未改 · 报告已加标注（非假阴性）** | 维持（用户已裁「改标注不改列」） | 淘汰 |

### 3.2 L2 —— 10-16 审计 §4 的 7 条未核缺口

| 对象ID | 原状态（10-16） | 审计日 | (a) | (b) | (c) | (d) | (e) | 证据 | 新分类 | 补救 | 部署 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| §4-1 `backlog-master` 577 条 A 栏正文 | 只扫骨架 + 前 60 行 | 10-31 | 2 | — | 2 | — | — | 本轮仍未读（5050 行） | **未核** | 不在本笔预算内；需单独立项 | — |
| §4-2 `docs/audit-2026*/` 212 件正文 | 读了最大单件 + 11 件 | 10-31 | 2 | — | 2 | — | — | 本轮未读 | **未核** | 同上 | — |
| §4-3 `generation_audit.jsonl` | 10-17 读 36 行 / 30 名 | 10-31 | 1 | 2 | 1 | — | 实现 | **本轮全量重读：75 行 / 57 名**（10-17→10-30 新增 39 行） | **已重读** | 见 §4 FN-4/FN-5 | 观察池 |
| §4-4 期货线两件 | 已闭（7 条本应对） | 10-31 | — | — | — | — | — | 指令 ⛔ 不碰 | **域外** | — | — |
| §4-5 环境图 65 条 | 已闭 10-17 | 10-31 | 0 | 0 | 1 | — | — | 文件未变 | **维持** | — | 淘汰 |
| §4-6 生产库其他表 | 已闭 10-17（0 强假阳性） | 10-31 | 0 | 0 | 1 | — | — | **本轮复跑对账**：registry 63 行 vs 52 个有干预的因子 ⇒ `last intervention != registry` = **0**；`orphan` = **0**；无干预的 11 行**全部是 `untested`**（符合 seed 语义） | **维持** | — | 淘汰 |
| §4-7 `logs/tmp_handoff/*.json` 60 件 | 已闭 10-17 | 10-31 | — | — | — | — | — | 本轮未重跑 | **未核（沿用 10-17 结论）** | — | — |

### 3.3 L3/L7 —— 已证伪登记簿 85 条 与 复活簿 32 条（记录级）

| 对象ID | 原判决 | 审计日 | (a) | (b) | (c) | (d) | (e) | 证据 | 新分类 | 补救 | 部署 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| A 栏 40 条（真死） | 真死 | 10-31 | 0 | 0 | 1 | 未试：全量重跑（面板 8.9 GB > 2 GiB 上限） | — | 全文读毕（257 行）；meta-rule 5 的 4 条 bug 修正项均「修后重跑仍死」 | **维持（记录级）** | — | 淘汰 |
| B 栏 27 条（有条件活） | 有条件活 | 10-31 | 1 | 0 | **2** | — | 维度缺口 | 27 条里**只有 10 条有对应 factor_registry 行**：`amihud_illiq`=**untested** · `sector_rel_ret`/`debt_to_asset`/`gap`/`main_net_flow`/`super_large_flow`=**filter** · `dt_inst_net`/`size`=observing · `dividend_lowvol`/`panic_extreme`=wired。**其余 17 条是策略/理解层结论，没有因子行** | **维持 · 部署缺口** | 见 §4 FN-3 / FN-7 | 条件触发 |
| C 栏 18 条（证据不足） | 证据不足 | 10-31 | 0 | 0 | 1 | — | — | 全文读毕；C18 = 原 A34 基金持仓（未回测）已正确降级 | **维持** | — | 观察池 |
| 表头计数 | 「A 真死 41 · B 27 · C 17」 | 10-31 | 0 | **1（记录）** | 0 | — | 实现 | 实测：§1 标题「A 栏（40 条）」、§3 标题「C 栏（18 条）」、正文 `**B1**…**B27**` 27 条 ⇒ **40/27/18**。表头「41/17」是 A34→C18 迁移后**没同步** | **判决全维持 · 表头错** | 改表头一行（记录面，不需点名） | 淘汰 |
| 复活簿 32 条 | 27 truly_dead / 2 beta_disguise / 2 data_defect / 1 regime_tailwind | 10-31 | 0 | 0 | **1** | — | 实现 | 全文读毕。`sector_rel_ret` 仍 `truly_dead` 但 registry=`filter`（见 3.3）；`analyst_rating` `data_defect` **仍与 2c 的「判不了」不一致** | **维持 · 2 条记录未同步** | 同步 `sector_rel_ret` / `analyst_rating` 两条 | 重新设计 |

### 3.4 L4 —— `factor_registry` 63 行（不变量 + 对账）

| 对象ID | 原判决 | 审计日 | (a) | (b) | (c) | (d) | (e) | 证据 | 新分类 | 补救 | 部署 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 40 条 dead | 已证伪 | 10-31 | 0 | **1** | **2** | — | 实现 | `check_summary_consistency.py` **rc=0**（dead∪filter == DEAD_EVIDENCE，**按名字集合**）；但 **13/40 条 dead 的 `note` 为空**（全部 `fpit_*`），另有 11 条 note 与代码证据不等 ⇒ 全表 **24/45 条 note 与代码不一致** | **判决维持 · 记录假阴性** | 见 §4 FN-5 | 重新设计 |
| 5 条 filter | 负向证据成立 | 10-31 | 0 | **1** | **2** | — | 部署 | `sector_rel_ret`/`debt_to_asset`/`gap`/`main_net_flow`/`super_large_flow`。`grep -rn <f> src/ --include=*.py` 排除 registry/library 后：**0 处作为过滤器被调用**（`constraint_judge.py:712` 只是参数迁移试验的**被测对象**，不是过滤器） | **判决维持 · 接线=0** | 见 §4 FN-7 | 条件触发 |
| 11 条 untested | 未测 | 10-31 | 2 | 0 | 2 | 未试：无（受内存上限阻塞） | 维度缺口 | `amihud_illiq` 在列；无干预记录（11/11 都是 seed 默认） | **判不了（从未测）** | 见 §4 FN-3 | 观察池 |
| 5 条 observing + 2 wired | 观察/接线 | 10-31 | 0 | 0 | 1 | — | — | `dividend_lowvol`/`panic_extreme` wired；`dt_inst_net` 等 5 条 observing | **维持** | — | 观察池 |

### 3.5 L5 —— `factor_hypotheses` 28 行

| 对象ID | 原判决 | 审计日 | (a) | (b) | (c) | (d) | (e) | 证据 | 新分类 | 补救 | 部署 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 8 条 `rejected@gen:backtest` | FAIL | 10-31 | 1 | 0 | 0 | — | 实现 | 其中 id 8/9/14 的 `direction='low'` 与实跑 `high` 冲突（3.13）；⚠ 报告层已加「direction 未实测」标注（`factor_researcher.py:872-885`） | **8 维持** | 见 FN-9（已加固） | 淘汰 |
| 6 条 `rejected@res:A1` | A1 闸拒 | 10-31 | 0 | 0 | 0 | — | 闸门问题 | A1 = 反作弊闸；未见误杀证据 | **维持** | — | 淘汰 |
| 1 条 `rejected@res:A4` / 2 schema / 1 future / 1 output / 1 sandbox | 各类 | 10-31 | 0 | 0 | 0 | — | — | 逐条读过状态串；future_function = 正确杀 | **维持** | — | 淘汰 |
| 8 条 `pending`（id 21/22/24/25/27 low 等） | 待测 | 10-31 | **2** | 0 | 2 | 未试：从没跑过 | 维度缺口 | 其中 **5 条 direction=low 从未测**；`factor_hypotheses` 28 行里 low 共 13 行，只有 8 行有判决 | **判不了** | 下一轮按 R1 退出后排队 | 观察池 |

### 3.6 L6 —— 生成沙箱 75 行 / 57 名

| 对象ID | 原判决 | 审计日 | (a) | (b) | (c) | (d) | (e) | 证据 | 新分类 | 补救 | 部署 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 45 行 `reject_stage=backtest` | `verdict=FAIL` | 10-31 | 0 | 0 | 1 | — | — | 全量重读；`block_inst_ratio` 2026-10-30 首次进回测：test_t=1.577、coverage=1.47%，**删掉覆盖闸仍 FAIL** | **维持** | — | 淘汰 |
| 20 行 pyarrow 异常 + 6 行超时 = **26 行 `sandbox_runtime`** | 沙箱拒 | 10-31 | 0 | **2** | **2** | 未试：换 parquet 读取路径重跑 | 实现 | 按 `reject_reason` 分组：7+5+5+2+1=**20** pyarrow/dataset；**6** 超时 | **判不了（机械杀）** | 见 FN-4 | 重新设计 |
| 16 个**从未到回测**的因子名 | 无 alpha 判决 | 10-31 | **2** | **2** | **2** | 未试：全部 | 实现 | 按名去重：`analyst_net_upgrade_momentum`·`block_amt_ratio`（future_function，正确杀）·`insider_net_persistence`（output_contract，NaN 100%）·`return_autocorr_20`（schema）· 其余 **16 个都是 sandbox_runtime**。其中 3 个自 **2026-10-15** 起再未重试：`ocf_yield`·`profit_elasticity`·`target_price_revision_momentum` | **判不了（机械杀）** | 见 FN-4 | 重新设计 |
| 2 行 `future_function` | 正确杀 | 10-31 | 0 | 0 | 0 | — | — | reject_reason「t+1→t+2 有 N 行值依赖未来数据」 | **维持** | — | 淘汰 |
| 1 行 `schema`（缺 `def compute`） | 正确杀 | 10-31 | 0 | 0 | 0 | — | — | `return_autocorr_20` | **维持** | — | 淘汰 |
| 1 行 `output_contract`（NaN 100%） | 正确杀 | 10-31 | 1 | **3** | 1 | 未试：拆 NaN 成因 | 数据 | `insider_net_persistence`；NaN 100% 可能是上游字段缺失⇒「无覆盖」是**结论**不是**机制** | **判不了** | 先量 NaN 来自哪张表 | 观察池 |

### 3.7 已由其他 agent 今日重测的两批

| 对象ID | 原判决 | 审计日 | (a) | (b) | (c) | (d) | (e) | 证据 | 新分类 | 补救 | 部署 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 8 个「死因只有家族标签」的因子（ret/rel_ret/ret_vol/close_pos/turnover_avg/turnover_zscore/vol_ratio/gap） | 无 alpha | 10-31 | 1（补了 h=5/10/20） | 0 | 1 | — | 稳定性 | `dead-family-8-retest-20261031.md`：24/24 行跑完、errors=0、**8/8 同样成立**；**24/24 净 t < 0** ⇒ 死因应改写成「按登记方向**显著亏**」而非「无 alpha」 | **维持（死因文案需订正）** | 把 6 条 `DEAD_EVIDENCE` 从「无 alpha」改成带方向的写法（记录面） | 淘汰 |
| `fpit_*` 13 因子 | 13/13 FAIL | 10-31 | 1（补了 h=5/10 + 剔金融） | 0 | 1 | — | 维度缺口 | `fpit-13-first-backtest-20261031.md`：max ｜t｜=1.365；覆盖 46.5%–96.5%；**T=56**（今天值，非 45） | **11 维持 · 2 带样本 caveat**（`fpit_inv_income_dep` 46.5% / `fpit_nonop_dep` 53.6%） | 2 条留观察池；其余淘汰 | 观察池 / 淘汰 |

---

## 4. 「本应成立却判失败」候选清单（每一条都**当场跑过**；FN-9 复核后**撤销**）

### FN-1 `rating_upgrade` —— 原判据把 96.6%–99.8% 的样本选成同值

- **为什么本应成立**：负判决由「横截面十分位」产生；若十分位本身被并列值/代码序填满，
  它测的不是因子，是排序伪影 ⇒ 该判决**不能记为「因子死」**，只能记「判据失效」。
- **复核命令**（本笔原样跑过）：
  ```bash
  C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe -X utf8 scripts/_probe2c_tiebreak_20261031.py
  ```
- **实测读数**：`rc=0` · `5/5 assertions PASS` ·
  `rating_upgrade` 每日 `f=0` 占比：**98.1% / 96.6% / 98.3% / 99.8% / 98.9%**（5 个交易日）。
- **代码根因**（独立复核）：`src/agent/factor_backtester.py:1658-1660` 用
  `rk = g["f"].rank(pct=True, method="first")`；数据源 `:584`
  `FROM stock_daily_qfq ... ORDER BY code,date` ⇒ 并列时按 **code 升序**破平。
- **结论**：**判不了**（⛔ 不是「因子活」—— 见 2c 件自己的边界声明）。

### FN-2 `analyst_rating` —— 底十分位每天 100% 取最小值，篮子=代码最小的 ~450 只

- **复核命令**：同上 `scripts/_probe2c_tiebreak_20261031.py`（rc=0）。
- **实测读数**：底十分位取 min 值比例 **449/449 · 453/453 · 453/453 · 455/455 · 457/457**（=100%）；
  选中代码为 `002/000/001` 段 = 深市主板**代码序**，不是因子序。
- **另一条独立证据**：`src/agent/factor_backtester.py:821-822`
  `df["upgrade"] = df["upgrade"].fillna(0)`；⚠ **该 `fillna` 是已声明的语义，不是缺陷** ——
  `:808` 逐字：「无事件=0(非缺失)」。⇒ 它带来的是**量纲问题**：覆盖闸量的是「非 NaN 占比」
  （`:1654-1657` `n_cov = len(g)` / `cov = n_cov / n_uni`，而 `g = g[g["f"].notna()]`），
  对「稀疏事件因子」这个量**不测量事件稀疏性**。
  ⚠ **本笔未取到 `rating_upgrade` 的实测 `coverage` 读数** ⇒ 「覆盖闸因此恒过」这一句
  标 **未核**，⛔ 不作为结论使用。
- **结论**：**判不了**（原判据作废）。

### FN-3 `amihud_illiq` —— 证据说 h=60 净 PASS，登记簿却写 `untested`（0 个消费者）

- **为什么本应成立**：`docs/falsified-registry.md:186-190` ★1 逐字：
  「h=60 净 PASS(t=3.40/net+5.07%/DSR0.968, **已过 gate11**)」；
  「正确状态：窄而真 + 有条件可交易」。
- **反证（当场只读）**：
  ```bash
  python311 -c "select factor,state,since,note from factor_registry where factor='amihud_illiq'"
  ```
  → `('amihud_illiq','untested','2026-09-20','未测: 已入库但从未在当前口径下过闸…')`；
  `factor_interventions` 里**没有** `amihud_illiq` 的任何一行（11 个无干预行之一）。
- **另一个数**：`src/agent/factor_backtester.py:237` 注释仍写
  「DSR@33=0.968 ≥ 0.959972」，而同一文件 `:270` 已订正该上界应为 **0.960740** ⇒ **0.968 仍安全**，
  所以这条**不是** DSR 翻号，是**状态没落地**。
- **结论**：**裁决待定**（两份记录冲突：审计件说活、登记簿说未测）。
  ⛔ 本笔不改状态（只读 + 需点名）。
- **补救**：把 h=60 的 PASS 结果作为一条 `factor_interventions` 写进 registry；
  或反过来，在 ★1 上标明「该结论未进登记簿」。二选一**需你点名**。

### FN-4 生成沙箱：**20** 个因子名**从未走到 alpha 判决**（机械杀；其中 16 名只被沙箱杀过）

- **为什么本应成立**：沙箱 `rc=1`（pyarrow）/ 超时 ≠ 「因子无 alpha」。
- **复核命令**（本笔原样跑过）：
  ```bash
  python311 -c "读 generated_factors/generation_audit.jsonl，按 name 去重，
               取从未出现 reject_stage=='backtest' 的名字"
  ```
- **实测读数**：**57 名 / 75 行**；从未到回测 **20 名**，其中
  - `future_function` 2（正确杀）
  - `output_contract` 1、`schema` 1（另论）
  - **`sandbox_runtime` 16 名 / 17 行**：`rc=1`（pyarrow）10 行 · 超时 4 行 · **`_ArrayMemoryError` 3 行**
    （`target_price_revision_momentum` · `profit_elasticity` · `ocf_yield`，reject_reason 逐字
    「Unable to allocate 4.35 GiB for an array with shape (52, 11234363)」）
    ⇒ 后 3 行是**内存不足**，与环境容量有关，与因子价值无关
  - 自 **2026-10-15** 起再未重试的 3 个：`ocf_yield` · `profit_elasticity` · `target_price_revision_momentum`
- **连锁**：这些名字没有 `verdict` ⇒ 不进 `dead_factors()` ⇒ 不影响交易；但它们的
  `reject_stage` 会被任何「失败率」统计读成「因子质量差」。
- **结论**：**判不了**（机械失败）。
- **补救**：换 parquet 读取路径（`pyarrow.dataset` → `pq.read_table` 或 DuckDB）后重跑这 16 名；
  OOM 那 3 名另需限并列/分块（`shape (52, 11234363)` float64 = 4.35 GiB 单次分配）。

### FN-5 13 个 `fpit_*` 落 `dead` 但 DB `note` 为空 + 全表 24/45 条 note 与代码不一致

- **为什么本应成立**：`factor_registry.py:15` 自己的准入规则是
  「`dead` **必配** `DEAD_EVIDENCE` 死因」；`report()` 打印的是 **DB `note` 列**，不是代码常量。
- **复核命令**（本笔原样跑过）：
  ```bash
  python311 -I -X utf8 -c "import sys;sys.path.insert(0,'.');
    from src.agent.factor_registry import DEAD_EVIDENCE;
    # 逐行对比 factor_registry.note 与 DEAD_EVIDENCE[factor]"
  ```
- **实测读数**：`dead|filter` 共 **45** 行 → 与代码证据**完全相等 21 行**、不相等 **24 行**；
  `dead` 40 行中 **note 为空 13 行**（全部 `fpit_*`，`updated_at=2026-10-31T05:11:17`）。
- **闸为什么是绿的**：`scripts/check_summary_consistency.py:148-161` 的判据是
  `covered = {dead 的名字} ∪ {filter 的名字}` 与 `set(DEAD_EVIDENCE)` **比集合**：
  名字在就过 ⇒ **空 note 也过**。这正是「判据粒度粗于事实粒度」（准则 29）。
  本笔跑 `python311 scripts/check_summary_consistency.py` → **rc=0**、`✅ 一致性检查 PASS`。
- **结论**：**判决维持 · 记录假阴性**（消费者读到空/旧死因）。
- **补救**：跑 `python -m src.agent.factor_registry annotate`（**写库，需点名**）；
  并给 consistency 加一条「note 非空 + 与 DEAD_EVIDENCE 相等」的**文本**判据。

### FN-6 `n_trials` 族大小漂移：45 → 56（今天 +11），单向收紧、无守卫

- **为什么是假阴性机制**：DSR 的零假设门槛随 `n_trials` 增大而变严。
  登记**任何**新因子都会让**所有旧因子**的 DSR 下降 ⇒ 同一条因子在不同日期**不可复现**，
  且方向**只会更严，永远不会更松**（准则 18 的「单向守卫」）。
- **复核命令**（本笔原样跑过）：
  ```bash
  python311 -I -c "import sys;sys.path.insert(0,'.');from src.agent import factor_library as fl;
  from src.agent.factor_backtester import DSR_N_TRIALS;print(len(fl.FACTORS),fl.independent_factor_count(),DSR_N_TRIALS)"
  ```
- **实测读数**：`len(FACTORS)=61` · `independent=56` · `DSR_N_TRIALS=56`。
  对照 `docs/dsr-trials-asof.jsonl`：`2026-10-18T00:31:56` → `T=45 / indep=45 / n_factors=48`。
  今天 `fpit` 13 个因子在 **03:45–04:07** 登记 ⇒ T 由 45 抬到 56。
- **翻转窗口**（用仓里自己的 `_norm_ppf` 现算）：
  `T 45→56: upper=0.958061 · width=0.008061`（对比 `44→48: width=0.003383`）。
  ⇒ 任何 DSR ∈ **[0.950000, 0.958061)** 的旧判决会被**回溯翻成 FAIL**。
- **实际翻了几条**：**0**。已记录判决里 ≥0.9 的只有 **0.9594**（> 0.958061）与
  `amihud` 的 **0.968**（> 0.958061）⇒ 都不在窗口内。
  ⚠ 该「≥0.9 只有一个值」来自 `factor_backtester.py:270-272` 的**转述**（作者扫过 93 个 json / 88 个 DSR 值）；
  **本笔未重扫全仓 JSON** ⇒ 标「转述，未核」。
- **第二条机制缺陷**：`scripts/record_dsr_trials_asof.py:6-7` 自己写
  「`DSR_N_TRIALS` 仍由 `independent_factor_count()` **在导入时**算出」
  而 `recompute_rule` 字段写「**每年 1 月**重估（用户 2026-10-18 批准）」
  ⇒ **声明的规则没有实现**：实际是「登记即重估」。`record_dsr_trials_asof.py` 只记录、不设闸。
- **结论**：**潜在假阴性（0 条实际翻号）**。
- **补救（需点名）**：① 判决时读**该判决件落盘时**的 `T`（as-of 查表），而不是导入时的活值；
  ② 或把 `T` 冻结在预注册件里；③ 给 consistency 加一条「同日判决件的 `T=` 必须等于 as-of 记录」的判据。

### FN-7 5 个 `filter` 因子在 `src/` 里 0 个真正的过滤器消费者

- **为什么本应成立**：`factor_registry.py:633-634` 的 `filter` 标签逐字写着
  「负向证据成立(**可用作排除/回避过滤器**, ⛔ 非正向 α)」；`falsified-registry` B 栏也写
  「已落 #29 闸」「排除项可用」。但「可用」没有变成「在用」。
- **复核命令**（本笔原样跑过）：
  ```bash
  for f in sector_rel_ret debt_to_asset gap main_net_flow super_large_flow; do
    grep -rn "$f" src/ --include=*.py | grep -v "factor_library.py\|factor_registry.py"; done
  ```
- **实测读数**：
  - `sector_rel_ret` → 只有 `constraint_judge.py:712` 的一个**参数迁移试验名单**（被测对象，不是过滤器）
  - `debt_to_asset` / `main_net_flow` / `super_large_flow` / `gap` → 只有 `factor_env_map.py` 的**分类字典**
    与 `proxy_family.py` 的**族定义**
  - **0 处**在选股/风控/过滤链里被调用
- **结论**：**判决维持 · 部署缺口**（B 栏「有条件活」的条件未接线）。
- **补救**：要么接一条真的排除闸（需点名），要么把 B 栏的「可用」改成「未接线」。

### FN-8 `falsified-registry` 表头计数（41/27/17）与正文（40/27/18）不符

- **复核命令**（本笔原样跑过）：
  ```bash
  python311 -c "数 '| **B{n}**' 行 + 读 §1/§3 标题"
  ```
- **实测读数**：表头 `:5` = 「85 条 —— A 真死 **41** · B 27 · C **17**」；
  §1 标题 `:41` = 「A 栏 —— 真死 (**40** 条)」；§3 标题 `:138` = 「C 栏 … (**18** 条)」；
  `**B1**…**B27**` = 27。
- **结论**：**判决全维持 · 表头错一行**（A34→C18 迁移后未同步）。
- **补救**：改表头为 40/27/18（记录面，不需点名）。

### FN-9 `direction` 列把「没测过的 low 臂」写成「已证伪」—— **已加固，不列为假阴性**

- **为什么曾疑为假阴性**：`factor_researcher.dead_factors()` 按 `(factor, direction)` 聚合，
  `report()` 渲染成「`{factor}` low: 1次证伪 → **无 alpha**」；对 id 8/9/14 的 low 臂**从未跑过**。
- **复核命令**（本笔原样跑过）：
  ```bash
  python311 -c "select id,name,direction,status from factor_hypotheses where direction='low'"
  grep -n "direction=" generated_factors/batch_run.log | head -1
  ```
- **实测读数**：id 1/2/8/9/14/18/19/21/22/24/25/27 = `low`（13 行）；
  `batch_run.log:1` 逐字「本批 6 条 **direction=high**」且该批含 `inventory_buildup`(id14)。
- **为什么最终不判为假阴性**：`src/agent/factor_researcher.py:872-885` 已在
  2026-10-17 用户授权下追加标注：「⚠ **direction 未实测**（…按 rationale 语义**推断**，非回测测得）
  ⇒ ⛔ 「low 方向无 alpha」**不是**本行的实测结论」；聚合层 `:1138-1152` 逐行数
  `_migration.direction_inferred`。⇒ **报告消费者看到的是带免责句的行**，不是裸的「无 alpha」。
  剩余缺陷只有 `direction` 列值本身未改，而「⛔ 不改列」正是用户 2026-10-17 的裁决。
- **结论**：**不是假阴性（已按用户裁决加固）**。

---

## 5. 未核清单（⛔ 不写成「没有」）

| # | 对象 | 为什么没核 | 需要什么才能核 |
|---|---|---|---|
| U1 | 10-16 §3.1 的 **9 条 MIS_KILL 名单** | §3.1 正文只给计数，我没把 9 个名字抄出来逐条对 `state` | 读 §3.1 全文 + 逐名 `select state` |
| U2 | 10-16 §3.11（A5 C-M4 承重理由） | 本轮未读全文 | 读 §3.11 + 重跑其判据 |
| U3 | 10-16 §4-1 `backlog-master` **577 条 A 栏正文** | 5050 行 / 4.3 MB，不在本笔预算 | 单独立项，逐条读 |
| U4 | 10-16 §4-2 **212 件 audit 正文** | 同上 | 抽样 + 骨架先列 |
| U5 | 10-16 §4-7 `logs/tmp_handoff/*.json` 60 件 | 10-17 已闭，本轮未重跑 | 重跑对账脚本 |
| U6 | **A 栏 40 条的逐条重跑** | 面板 peak **8.94 GB** > 本笔 2 GiB 上限；R1 正在训练 | R1 退出后串行重跑（`dead-family` 脚本可复用） |
| U7 | **45 条 `backtest` FAIL 的逐条重跑** | 同上（内存） | 同上 |
| U8 | **11 条 `untested`** | 从未跑过；无历史结果可复核 | 排进下一轮队列 |
| U9 | **`n_trials` 全仓 DSR 值重扫** | 本笔只算了窗口，没重扫 93 个 JSON | 跑 `scripts/*` 的既有扫描器（需先确认它在哪） |
| U10 | **`fpit` 2 条低覆盖（46.5% / 53.6%）的样本量** | 未拆「缺样本 vs 机制不存在」 | 补覆盖诊断 |
| U11 | **LLM 线**（10-22 census C1–C14 / 10-27 audit A1–A7 / MC4 台账） | **域外**（该 census 自己声明 A 股线不在其域内） | 由 LLM 线自己的审计件承担 |
| U12 | **期货线** | 指令 ⛔ | — |

---

## 6. 部署建议（每条一个动作，⛔ 不写「综合考虑」）

| 对象 | 建议部署 | 触发/停止条件 |
|---|---|---|
| `analyst_rating` / `rating_upgrade` | **重新设计**（判据） | 先把 `rank(method="first")` 的破平口径改成**因子序内的稳定破平**（或对离散因子用分组均值），再预注册重跑；在此之前**不得**把它们当「已死」用于任何族级结论 |
| `amihud_illiq` | **条件触发** | 条件 = h=60 PASS 进 `factor_interventions` 且有一条真排除/持有载体；⛔ 现在不动状态 |
| 5 个 `filter` 因子 | **条件触发** | 条件 = `src/` 里出现至少 1 个真实过滤器调用点；在此之前 B 栏「可用」降级为「未接线」 |
| 16 个机械杀因子 | **观察池** | 停止条件 = 沙箱换 parquet 读取路径后重跑一次；仍 rc=1 ⇒ 淘汰 |
| `fpit_*` 13 条 | **观察池（2 条低覆盖）/ 淘汰（11 条）** | 2 条低覆盖：补覆盖诊断后重跑；若仍 ｜t｜<2 ⇒ 淘汰 |
| `dead-family-8` | **淘汰**（判决维持） | 只订正 `DEAD_EVIDENCE` 文案为「按登记方向显著亏」 |
| DSR `n_trials` | **重新设计**（闸） | 停止条件 = 判决件里的 `T=` 改为读**落盘时 as-of 记录**，且 consistency 加「同日 T 一致」判据 |
| registry `note`（24/45） | **重新设计**（闸） | 停止条件 = consistency 从「名字集合」升级为「note 非空且相等」；跑一次 `annotate` |

---

## 7. 本笔跑过的命令（复跑清单）

```bash
# 1) 登记簿不变量（按名字集合）
C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe -X utf8 scripts/check_summary_consistency.py
# → rc=0 · ✅ PASS · dead40 filter5 untested11 observing5 wired2 · 63 行

# 2) 2c 尺子探针（5 日）
C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe -X utf8 scripts/_probe2c_tiebreak_20261031.py
# → rc=0 · 5/5 assertions PASS · f=0 占比 98.1/96.6/98.3/99.8/98.9%

# 3) DSR 族大小
C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe -I -c "import sys;sys.path.insert(0,'.');from src.agent import factor_library as fl;from src.agent.factor_backtester import DSR_N_TRIALS;print(len(fl.FACTORS),fl.independent_factor_count(),DSR_N_TRIALS)"
# → 61 56 56   （as-of 记录：45）

# 4) 干预↔登记簿对账
# → registry 63 行 / 52 个有干预 / 0 mismatch / 0 orphan / 11 个无干预全是 untested

# 5) note vs 代码证据
# → dead|filter 45 行 · 完全相等 21 · 不等 24 · dead 中 note 为空 13（全 fpit）

# 6) 生成沙箱
# → 75 行 / 57 名 · backtest45 · sandbox_runtime26 · future_function2 · output_contract1 · schema1
# → 从未到回测 20 名（16 sandbox_runtime）
```

---

## 8. 本笔**没有**做的事（照实列）

1. ⛔ 没有改任何状态格、没有跑 `annotate`、没有写生产库。
2. ⛔ 没有重跑 A 栏 40 条 / `backtest` 45 条（内存上限 + R1 在跑）。
3. ⛔ 没有做新实验、没有开新臂。
4. ⛔ 没有碰 LLM 线、期货线、两条支线目录、主线台账、`docs/anchor/`。
5. ⛔ 没有 commit / push。

---

## 9. 本笔**之后**的处置（2026-10-31 14:5x 追加 · 只记已落的，⛔ 不把未做的写成做了）

| 项 | 现状 | 一手依据 |
|---|---|---|
| **FN-6（`n_trials` 45→56 单向收紧、无守卫）** | ✅ **已修**（本笔之后 ~1.5 h） | `factor_backtester.DSR_N_TRIALS` 由 `fl.independent_factor_count()`（活值）改为**整数字面量 56**；追加 2026 as-of 记录（`as_of=2026-10-31T14:39:21+08:00 · T=56 · n_factors=61 · non_indep=5`）；**旧守卫被证实恒真**（`== independent_factor_count()` 在常量由该函数赋值时必然成立）⇒ 换成「右值必须是整数字面量」+「常量 == 当年最新 as-of 记录」两条真判据，并喂了两次已知坏样本（改 55 / 改回活值）**实测都变红**，还原后 `13 passed` |
| FN-1 / FN-2（`analyst_rating` / `rating_upgrade` 尺子选错） | ⏳ **未做**，按本节 §6 的「重新设计判据」排队 | 需先预注册新判据再重跑；⚠ R1 在跑 + 本机内存上限，本轮⛔ 不开新臂 |
| FN-3（`amihud_illiq` 状态与证据不符） | ⏳ **未动状态** | 依 §6「条件触发」：要 `factor_interventions` 有载体才动 |
| FN-4（16 个机械杀） / FN-5（`fpit_*` note 空） / FN-7（5 个 filter 未接线） | ⏳ **未做** | FN-5/FN-7 的落点是 `annotate` 与 B 栏状态 ⇒ **写生产库**，须用户点名 |
| FN-8（表头计数 41/27/17 vs 正文 40/27/18） | ⏳ **未改** | 纯文案，但改的是「已证伪登记簿」的表头计数 —— 属记录层，等与 FN-5 同批办 |
| **本节没有做的** | ⛔ **没改任何状态格 / 没跑 `annotate` / 没写生产库 / 没开新臂 / 没 commit** | 同上 |

⚠ **一条口径提醒**：FN-6 的修法**钉的是 56**（今天代码实际在用的值）而⛔ 不是回到 as-of 记录里的 45 —— 因为 45→56 是**收紧**方向，56→45 是**放松**方向，而放松是需要独立证据的裁决，⛔ 不能顺带做。

---

## 10. 2026-10-31 14:49 追加 —— `amihud_illiq` 的证据基座从「二手转录」换成「一手日志」

**触发**：核 `docs/audit-20261031/decision-lists-20261031.md` §⑩ 时发现它 §⑩.5③ 写着「`logs/researched_factors_20260920.log` 被 `.gitignore` 忽略，**可能已不存在**」⇒ 去查，**文件在盘上**。

- `logs/researched_factors_20260920.log`：**4,634 B**，mtime `Sep 20 01:22`；同名 `.err` **0 B**（无 stderr）。
- 直读（逐字）：
  - `:2`　`[researched_factors] df shape=(11170344, 50)  since=2018-01-01 selection=0.1 only=None`
  - `:7` / `:20`　`[amihud_illiq dir=high] verdict=FAIL test_t=1.134235304543486 net=-0.003759855574826694 cov=0.9981829015184175`
  - 全部 11 行判决串每行都带 `DSR>=0.95(去膨胀,T=44)`
  - `:1`　`_load_qfq: 2599 行 close 送转断点(|ret|>30%) 置 NaN`（⚠ 这个 **2599 是「被置 NaN 的行数」**，⛔ 与 A 的 **`n_dates=2597`「交易日数」** 不是同一个量）
  - **`grep -ic horizon` = 0**（rc=1；全文 29 行，`wc -l`）⇒ **horizon 从未被打印过**

**对 FN-3 的意义：不变。** FN-3 讲的是「h=60 的 PASS 没落进 `factor_registry`」；本节补到的是一条 **`h=5 · since=2018-01-01`** 的一手读数。两条**不是同一个量**（`work-style-two-denominators-both-correct`），⛔ 不能互相印证也不能互相抵消。

**⭐ 一条写给以后的约束**：**B 的 `h=5` 仍是代码推定，⛔ 不是直读。** 依据 = `backtest_generated(..., horizon=None)`（`git show 223d823e:src/agent/factor_backtester.py:1383-1384`）＋调用方不传（`scripts/run_researched_factors.py:108`）＋ `h = horizon or self.horizon` ＋ `__init__(db_path=DB, horizon: int = 5)`（同文件 `:1045`，测试两解释器均无 `sitecustomize`）。要变成直读**只有重跑一条路**（会 +1 到 `factor_trial_count.json`、吃内存，本轮未跑）。

⚠ 本节**⛔ 未改代码 · ⛔ 未写生产库 · ⛔ 未改任何状态格 · ⛔ 未 commit**。

---

## 11. 2026-10-31 14:53 —— ⑪ `annotate` 实跑后，**FN-5 的现值 = 2/45**（不是 0，也不是「已解决」）

**授权**：用户逐字「⑪ annotate 写生产库（40 行 / 1 张表）」。

**实跑**：`python311 -X utf8 -m src.agent.factor_registry annotate` ⇒ **rc=0 · `annotated=40`**。
九项跑后核验全绿（含**反向**两条：其余 23 行 `updated_at` 无一被刷成今天；`factor_interventions` 仍是 72 行 / max_id 72、新增 0）。完整读数见 `docs/audit-20261031/decision-lists-20261031.md` §⑬.3。

**FN-5 现值（口径：`DEAD_EVIDENCE` 45 条中，`factor_registry.note` 逐字 ≠ 证据全文的条数）**：

| 量 | 跑前 | 跑后 |
|---|---|---|
| `fpit_*` 的 `note = NULL` | **13** | **0** |
| 45 条中 note ≠ 证据全文 | **24** | **2** |
| 那 2 条是谁 | — | `gap` · `debt_to_asset` |

⇒ **2 条都 `state='filter'`**，被 `annotate_dead()` 的 `if not row or row[0] != DEAD: continue`（`factor_registry.py:456`）**按设计跳过**。
⚠ **⛔ 不是漏跑**；也**不该**用「死因文案」去覆盖一条 `filter`（=活的过滤器）行的 note —— 那是**语义错位**，不是补全。
⇒ 要闭这 2 条，必须**另立裁决**（「给 `filter` 行写什么 note」本身是个未定的口径问题），⛔ 不能算作本笔的遗留缺陷。

> ⚠ **口径澄清（2026-10-31 15:0x 补，见 §12.3①；本节正文一字未改）**：**2** 与 **5** 是两个不同的量，⛔ 不可相减、也不可互代 ——
> **`annotate_dead()` 跳过的行 = 5**（全部 `state='filter'`：`debt_to_asset` · `gap` · `main_net_flow` · `sector_rel_ret` · `super_large_flow`；与预检的 `skipped 5` 一致）；
> **其中 note 与证据文本不等的 = 2**（`gap` · `debt_to_asset`）—— 另外 3 条的 note 恰好已逐字等于证据全文，所以它们**既被跳过、也不需要改**。

**§9 表 FN-5 行「⏳ 未做」作废**（那条讲的就是 NULL 与 note 不一致这两件事）—— **以本节为准**。FN-7（5 个 `filter` 因子在 `src/` 里 0 个消费者）**不受本笔影响，仍开**。

---

## 12. 2026-10-31 14:59 —— FN-4 / FN-7 只读复核（⛔ 未改 DB · ⛔ 未改代码）

> 授权：team-lead 本轮「FN-4 / FN-7：只做只读复核 + 结论写进」。
> 解释器：`C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe`。

### 12.1 FN-4 —— 读数**逐项复现**，但「补救」那一句要改

**复跑**（只读 `generated_factors/generation_audit.jsonl`，rc=0）：

| 量 | 本笔 §4 FN-4 记载 | 本次复核 | |
|---|---|---|---|
| 行 / 名 | 75 行 / 57 名 | **75 / 57** | ✅ 一致 |
| 从未到 `backtest` | 20 名 | **20** | ✅ 一致 |
| 其中 `future_function` | 2 名 | **2**（`analyst_net_upgrade_momentum` · `block_amt_ratio`） | ✅ |
| `output_contract` / `schema` | 1 / 1 | **1 / 1**（`insider_net_persistence` · `return_autocorr_20`） | ✅ |
| `sandbox_runtime` | 16 名 / 17 行 | **16 名 / 17 行** | ✅ |
| 其中 pyarrow / 超时 / `_ArrayMemoryError` | 10 / 4 / 3 行 | **10 / 4 / 3 行** | ✅ |
| 10-15 起未重试 | 3 名 | **3 名**（`ocf_yield` · `profit_elasticity` · `target_price_revision_momentum`） | ✅ |

**新增的一条读数（改变补救判断）**：把 17 行的 `reject_reason` 逐字读完后，**13/17 行是「分配失败」**，不是 API 用法错：

- `pyarrow.lib.ArrowMemoryError: malloc of size 4681552960 failed`（**4.68 GB**）—— 4 行：`analyst_target_revision_20` · `intraday_info_ratio_20` · `net_cash_to_market_cap` · `operating_leverage_surprise`
- `ArrowMemoryError: malloc of size 8388608 / realloc of size 16777216 failed`（**8 / 16 MB**）—— 6 行：`cash_roe` · `fundamental_acceleration` · `high_52w_proximity` · `overnight_momentum`(第 1 次) · `super_large_persistence` · `vol_price_corr`
- `numpy._core._exceptions._ArrayMemoryError: Unable to allocate 4.35 GiB ... shape (52, 11234363)` —— 3 行（原文已记）

⇒ ⚠ **8 MB 的 `malloc` 失败只能发生在进程已贴近内存上限时** ⇒ 这 13 行指向**同一个主因：沙箱运行时的内存天花板**，而不是「pyarrow.dataset 读取路径有 bug」。
⚠ **沙箱本身没有设内存上限**：`grep -rn "RLIMIT\|setrlimit" src/ --include=*.py` ⇒ **rc=1 · 0 行**（只读 grep，rc 取自完整跑完的那条）；`src/agent/factor_generator.py` 只有 `TIMEOUT_S=120`（`:39`）与 `subprocess timeout`（`:563`），**无内存配额**。

**结论**：FN-4 的**判定不变**（`判不了 · 机械杀`），但**补救从「换 parquet 读取路径」改成「先做内存预算」**：
1. 换 `pq.read_table` / DuckDB 只能修「API/文件级」错误；
2. 对 4.68 GB 与 4.35 GB 的单次分配，换路径**不解决**，必须限并列 + 分块读取（列裁剪/按日期分片）；
3. 8–16 MB 的失败是**结果**不是原因 —— 它说明当时进程已经贴顶，重跑时要**单独跑、不与其他重活并发**。
⚠ 这是**推断**（没有重跑、没有拿到 sandbox 的内存上限，也没有 control）；标 `未核`。

### 12.2 FN-7 —— **原结论「5 个 0 消费者」不成立：3/5 有活的过滤器消费者，2/5 为零**

**复核命令**（只读，rc=0）：

```bash
for f in sector_rel_ret debt_to_asset gap main_net_flow super_large_flow; do
  grep -rn "$f" src/ --include=*.py | grep -v "factor_library.py\|factor_registry.py"; done
```

**原记载 vs 本次实测**：

| 因子 | 本笔 §4 FN-7 记载 | **本次实测（有出处）** | 判定 |
|---|---|---|---|
| `sector_rel_ret` | 「只有 `constraint_judge.py:712` 参数试验名单」 | **`src/analysis/chase_filters.py:162` `_check_sector_winner`** —— `#29 板块内胜者追高` 回避闸，docstring 逐字引用 `sector_rel_ret` 高组负 α；由 `orchestrator.py:2011-2012` 与 `trading_daemon.py:1919-1920` 调用 | ✅ **有**（重实现构造） |
| `debt_to_asset` | 「只有分类字典/族定义」 | **`src/agent/red_flag_guard.py:93`** `debt > 70 and industry not in FINANCIAL_L1` ⇒ 红旗；经 `dividend_lowvol_selector.py:308/385` `_red_level` 进 `u = u[u["red"] != "高危"]`（`:309`）过滤链；另 `tools/local_screener.py:107` `debt_low` 条件 | ✅ **有**（列级 + 真排除） |
| `main_net_flow` | （名字级 0） | **`chase_filters.py:139` `_check_money_flow_chase`** 读 `money_flow_daily.main_net`，`#30 资金流追高`，同一条 `apply_chase_filters` 链 | ✅ **有**（列级） |
| `super_large_flow` | 0 | **无** —— `super_large` 仅作为数据列（`money_flow.py`）与回测面板列出现，**没有任何过滤器读它** | ⛔ **0** |
| `gap` | 0 | **无** —— `chase_filters` / `red_flag_guard` / `local_screener` 里 `低开\|open_gap\|跳空` **0 命中**；`DEAD_EVIDENCE` 自己也写「那句补记仍未被证实也未被推翻」 | ⛔ **0** |

**为什么原 grep 会漏**（准则 24：grep 只在你猜对了词时有效）：
- `main_net_flow` 这个**因子名**在消费端根本不存在 —— 消费者读的是**列名** `main_net`；
- `debt_to_asset` 的消费者 `red_flag_guard.py` 早就存在（mtime **2026-09-06**，早于本笔），所以漏的不是「树变了」，是**那一次 grep 的读法**；
- `sector_rel_ret` 的消费者是**重实现**（`_check_sector_winner` 现场算行业等权 10 日收益），不是调用 `factor_library._sector_rel_ret`。

**修正后的结论**：
1. **FN-7 的对象要缩**：从「5 个 filter 因子 0 消费者」缩成 **2 个：`super_large_flow` · `gap`**；
2. 另外 3 个不是「部署缺口」，但**也不是「因子已接线」**——它们用的是**原始列 / 重实现**，没有走 `compute_factor`，所以「`filter` 状态被消费」这件事仍不成立（口径写清楚：**构造在用 ≠ 因子序列在被消费**）；
3. ⭐ **一条记录级新缺陷**：`factor_registry.py:203`（`super_large_flow` 的 `DEAD_EVIDENCE`）逐字写「回避用法在跑（`chase_filters._check_money_flow_chase`, B18）」——**该函数只读 `main_net`，不读 `super_large`** ⇒ 这句话是**假的**；而 §11 的 `annotate` 已把它逐字写进 DB `note`。⛔ 本轮**无写库授权**，只记不改。

**⛔ 本节没有做**：未改任何状态格、未写 `factor_registry`、未跑重测、未改代码。`super_large_flow` 的假 note 需要**另立一次写库裁决**（或改 `DEAD_EVIDENCE` 文案后重跑 `annotate`）。

### 12.3 team-lead 字串级独立复核 —— lane-a 的 5 条主张**全部成立**，另加 3 条精度修正 · 2026-10-31 15:0x · 只读

> 规矩来源：跨文件缺陷指控必须**逐字复核**（[[work-style-crossfile-defect-claim-needs-string-check]]）；否定结论必须**换一条不含 `head` 的通路**（`/goal` 工程准则 **[07]**）。
> 解释器与 rc：全部为 `bash` + GNU grep，**rc 取自完整跑完的那一条**（⛔ 不是管道末端）；`tools/` 目录**不存在**（`ls` 实测报 `No such file`）⇒ 后续 grep 只用 `src/ scripts/`，⛔ 不用三路径混跑（混跑会出 `rc=2` = 有路径错，读数不可采信）。

**① 复核命令与逐条读数（全部 rc=0，除注明 rc=1 的否定项）**

| 命令 | rc | 读数 | 支持哪条主张 |
|---|---|---|---|
| `grep -rn "apply_chase_filters" --include=*.py src/ scripts/` | 0 | **8 行**：`orchestrator.py:2011-2012` · `trading_daemon.py:1919-1920` · `trading_daemon.py:1934-1935`（hunter 版） | `#29/#30` 在**两条真活链**上（鳄鱼盘后 + 猎豹盘中） |
| 全读 `src/analysis/chase_filters.py`（225 行，1–225） | — | `_check_money_flow_chase` 定义 `:139-159`，**唯一 SQL** = `SELECT main_net FROM money_flow_daily`(`:150`)；`_check_sector_winner` 定义 `:162-211`，**无任何 factor_library 调用**，行业等权**现场算**（`:182-203`） | `sector_rel_ret` = 重实现；`main_net_flow` = 列级 |
| 全读 `src/agent/red_flag_guard.py:85-115` | — | `:93` `debt = d["debt_to_asset"]`；`:100` `if debt is not None and debt > 70 and industry not in FINANCIAL_L1` ⇒ 红旗；`level='高危'` 条件 `n>=2`（`:112`） | `debt_to_asset` = **列级 + 真排除** |
| `sed -n '305,312p;383,390p' src/agent/dividend_lowvol_selector.py` | 0 | `:308` `u["red"] = u["code"].map(lambda c: _red_level(c, asof))` ⇒ `:309` `u = u[u["red"] != "高危"]`；`:196-199` `_red_level` 调 `red_flags(...).get("level")` | 红旗 ⇒ **真删行**的传导链成立 |
| `grep -rn "super_large" --include=*.py src/` | 0 | **8 个文件**：`factor_backtester.py:688`(面板列) · `factor_library.py:308/1208/1751/2021`(定义/注册) · `factor_env_map.py:82` · `factor_registry.py:203`(死因) · `factor_researcher.py:653`(注释) · `proxy_family.py:52` · `src/data/money_flow.py`(采数) · `src/ml/trainer.py:410`(ML 特征) | **无一个是决策时刻的过滤器** |
| `grep -rn "super_large" --include=*.py scripts/` | 0 | **23 个文件**，逐类：回补 6 · 审计/校验 5 · 预注册/IC 研究 7 · 一次性工具 5 —— **全部离线** | 同上 |
| `grep -nE "open_gap\|低开\|跳空\|entry_gap\|gap_pct\|\\bgap\\b"` on the 3 filter modules | **1** | **0 行** | `gap` = 三个过滤器模块**零命中**（确认 lane-a） |
| `grep -rnE "RLIMIT\|setrlimit" src/ --include=*.py` | **1** | **0 行** | lane-a §12.1 的「沙箱无内存上限」**旁证成立** |

**② 三条精度修正（不改 lane-a 的结论方向，改的是它的边界与措辞）**

1. ⭐ **`super_large_flow` 的假 note 不只是「指错函数」，是「指反方向」**：`docs/falsified-registry.md:125`（B18）逐字 ——「**super_large 净流出 t=−3.15** 可做「**规避重仓流出**」」；而 `_check_money_flow_chase` 是 `#30` 的**追高（净流入）闸**，判据逐字 `_mf_mean > 8.0`（`chase_filters.py:155`）。⇒ 一个卡**流出**、一个卡**流入**，**方向相反**。`factor_registry.py:203` 把 B18 挂到 `#30` 上，**两处都错**（函数不读该列 + 方向反了）。
   ⚠ 而 `main_net_flow` 那条（`:202`）是**对的** —— 它挂的 `B5/#30` 就是流入追高（`falsified-registry.md:112` 逐字「已落 #30 闸(主力净流入近5日均>+8%≈p95 → 否决), 与 #27(流出)是同一 main_net 两端」）⇒ 两行 note 的差别不是笔误，是**复制粘贴时把 B5 换成了 B18 却没换函数**。
2. ⚠ **「`super_large` 零覆盖」要加一句，否则读者会以为仓里没有任何流出闸**：实现流出规避的是 **`#27 主力净流出`**（`chase_filters.py:111-120`，`_mf5 < -15.0 and _mf_today < 0`），它读 **`main_net`**。按 `scripts/backfill_money_flow_sina.py:70-72` 的构造 `super_large = r0_ratio*100` / `large = main - super_large` ⇒ **`main_net` 是 `super_large` 的父集**。
   ⇒ 正确措辞 = 「**通道级（`super_large`）消费 = 0；聚合级（`main_net`）间接覆盖存在**」，⛔ 不是「流出规避不存在」。
   ⚠ **本条标半未核**：`main == super_large + large` 只是**其中一种口径**的构造等式（`src/data/money_flow.py:59` 逐字「`money_flow_daily` 里**同时存着两种口径的行**」，`:154` 只是「签名检查」而非全库断言）⇒ 该等式 **⛔ 不是全库恒真**，我没有量过另一种口径下是否也成立。
3. ⭐ **FN-7 的分桶应改成三档，不是两档**（lane-a 写成 3/2）：

   | 档 | 因子 | 精确判定 |
   |---|---|---|
   | 甲 · **有决策消费者，但不消费因子序列**（走原始列 / 重实现） | `sector_rel_ret` · `debt_to_asset` · `main_net_flow` | 「负向结论已落地」= **真**；「`filter` 状态的**因子序列**被消费」= **假**（⛔ 三个都不经过 `compute_factor`） |
   | 乙 · **只有聚合口径间接覆盖，无通道级消费** | `super_large_flow` | B18 要求的「超大单通道」判定 = **未实现**；`#27` 只读父集 `main_net` |
   | 丙 · **零覆盖** | `gap` | 三个过滤器模块 grep 零命中（rc=1，见上表） |

**③ FN-7 的最终口径（本笔定稿，供后续引用）**

> **FN-7 不缩成「2 个 0 消费者」，改成两句分开写：**
> **(a) 接线缺口 = 3 个**（`sector_rel_ret`/`debt_to_asset`/`main_net_flow`）——它们的负向结论**在决策路径上活着**，只是**不经过因子层**；这是「**构造在用 ≠ 因子序列在被消费**」的口径问题，⛔ 不是「未部署」。
> **(b) 部署缺口 = 2 个**（`super_large_flow` = 通道级未实现 · `gap` = 零消费）——这两个的负向结论**没有对应的活闸**。
> ⇒ 原句「5 个 filter 因子 0 个真正的过滤器消费者」**作为一句话是假的**（3 个有）；但**作为「因子层接线数 = 0」是真的**（5 个都成立）。⚠ **这正是「两个分母都对，⛔ 不许相减」的形状**：一句话里混了两个问题。

**④ 本节没有做**：未写库、未改 `DEAD_EVIDENCE`、未跑重测、未改任何代码。`super_large_flow:203` 的假 note 仍需**另立一次写库裁决**（它现在**已经**被 §11 的 annotate 逐字写进生产库 `note` ⇒ 若要改，必须按写库流程走，⛔ 我不是顺手改代码就完事 —— 改代码**不会**改DB）。
⚠ **`super_large_flow` 的 note 长度 `188` 与 `DEAD_EVIDENCE` 完全相同**（§12.3① 的 DB 实测），所以它**不在** §11 那 2 条 note 不等之列 —— **本节的「假 note」与 §11 的「note≠证据」是两个正交的问题**（一个查「是否被写过」，一个查「写的内容对不对」）。

---

## 13. **FN-10（结构性）：40 张「死刑判决书」里，30 张**没有记录它在哪个 horizon 上判的**** —— 2026-10-31 14:58 · 零 GPU · 只读

> ⚠ **编号说明**：本节原标 `## 12.`，与 `lane-a-backlog-v3` 同窗口追加的 §12（14:59，FN-4/FN-7 复核）**撞号** ⇒ 本节改 **13**。本文件按**追加顺序**排列，⛔ 未重排任何正文；指向「§12」的引用一律指 lane-a 那一节。

> 触发：⑩ 对账证明了 `amihud_illiq` 的净超额是一个 **h 曲面**（h=5 负 · h=20 正 · h=60 正）。一个 **h 曲面**上的因子被判死，判决书里却没写 h，那么**这张判决书就无法复核**。⇒ 去问：**这种判决书有多少张？**

### 12.1 结论（先给可数的东西，⛔ 不给「可能很多」）

| 量 | 数 | 口径 |
|---|---:|---|
| `factor_registry` 里 `state='dead'` 的行 | **40** | `[实测]` |
| 表里**有没有** `horizon` 列 | **没有** | `PRAGMA table_info` ⇒ 列只有 `factor / state / since / note / updated_at` |
| 这 40 张判决书里，**`factor_hypotheses` 有该因子的 `horizon_days`** | **6** | `holder_change` · `moneyflow_surge` · `rating_upgrade` · `rel_ret` · `ret_vol` · `turnover_zscore` |
| 另加：**note 文本里明写「逐 horizon／FAIL×N／三 horizon」** | **4** | `ps_ttm` · `pcf_ncf` · `sector_ret` · `bm_ttm` |
| **两处并集** | **10** | 两来源无交集 `[实测]` |
| ⭐ **两处都没有 —— 即：无法知道它是在哪个 h 上被判死的** | **30** | = 40 − 10 |

**两条独立通路复核**（准则 07）：

1. Python 集合：`hyp ∩ dead` = 6，`note 正则命中` = 4，并集 10 ⇒ 余 **30**；
2. SQL `LEFT JOIN`：`dead=40`、`有 hypothesis=6`、`无=34` —— 与通路 1 的 34 差 4，**差的正是那 4 个只在 note 里提到 horizon 的** ⇒ 两路自洽。

⚠ **窄/宽口径都跑过**：窄 `h\s*=\s*\d+` 命中 **0**；宽 `horizon|持有期|\d+\s*日` 命中 **4**（这 4 条的原文贴在上文），且**逐条读过**，不是靠正则猜。

### 12.2 ⛔ 这**不是**说「30 个因子被判错了」

**只能**说：**30 张判决书在「horizon 维度」上不可复核**。

- 它们可能**真死**（如 `fpit_*` 一整族已被 2026-10-31 的独立首测复核过，`max|t| = 1.365`）；
- 也可能像 `amihud_illiq` 一样，只是**当时那个 h 上死**。
- ⭐ 而**从这个记录里分不出这两类** —— 这才是缺陷。违反的是「判据的粒度不得粗于事实的粒度」：判决书按 `(因子)` 一张，而事实的最小单位是 `(因子, h)`。

### 12.3 一手证据（可复跑）

```sql
-- 1) 登记表根本没有 h 列
PRAGMA table_info(factor_registry);   -- factor / state / since / note / updated_at
-- 2) 40 dead 里，哪些有 hypothesis 侧的 h
SELECT COUNT(DISTINCT r.factor) FROM factor_registry r
  JOIN factor_hypotheses h ON h.factor = r.factor WHERE r.state='dead';   -- 6
-- 3) dead 总数
SELECT COUNT(*) FROM factor_registry WHERE state='dead';                  -- 40
```

### 12.4 补救（按代价从低到高，⛔ 都不需要重跑回测）

| # | 动作 | 代价 | 能闭什么 |
|---|---|---|---|
| **甲** | 给 `factor_registry` **加一列 `judged_horizon`**，并**回填**：能从 `factor_hypotheses` 或 note 读出 h 的 10 个填真值，其余 30 个填 **`'unrecorded'`**（⛔ 不填猜测值） | 1 张表 DDL + 40 行 UPDATE | 把「不知道」**显式写成 `unrecorded`**，从此任何「这因子死了」的查询都会撞见这 30 条 |
| **乙** | 只写一份**名单文件**（`docs/.../horizon-unrecorded-40.md`），不改表 | 0 个 DB 写 | 同上，但**不在自动通路上**（准则：一条不在自动通路上的规矩＝不存在） |
| **丙** | 对 30 条里**最有价值的那几条**按多 h 重测 | 每因子 ≥1 次回测（吃内存；R1 在跑，本轮 ⛔） | 把 `unrecorded` 真正消掉 |

⚠ **甲/乙 都需要用户点名**（甲=写生产库 DDL，乙 只需落文档但价值低）。**本轮 ⛔ 一个都没做。**

### 12.5 部署方式
**观察池**。⛔ 不淘汰、⛔ 不复活 —— 现状不变，只是把「不可复核」标出来。

### 12.6 本节怎么算我错

1. 若我把「30 条没有记录」写成「**30 个因子是假阴性**」⇒ 红线（把「判不了」写成结论）；
2. 若 `factor_hypotheses` 的 `factor` 列语义与 `factor_registry.factor` **不是同一套名字** ⇒ 我的 6 会被低估，30 会被高估。**能让我错的输入**：hypothesis 侧用的是**生成因子名**（形如 `gen_*`）而 registry 用登记名 —— 本次未逐名对拍两张表的命名域；
3. 若 `note` 的宽口径正则误命中（如 `\d+\s*日` 撞上别的意思）⇒ 4 会偏高。**已逐条打印原文核对**，这 4 条都是真提到 horizon 的；
4. 若我据此认为「加一列就解决了」⇒ 错 —— 列只是**把未知显式化**，⛔ 不产生任何重测，`amihud` 那类 h 曲面仍然要重跑才能判。

## 14. 2026-10-31 15:1x —— ⑦ 落库：那 1 行**写进去了**，但 **`annotate` 根本没碰它**（机制偏差必须记）

> 只记**偏差**与指针，完整读数在台账 **§203.87.3** 第四、五节（⛔ 不在本文件重复，避免两处口径）。

| 项 | 实测 |
|---|---|
| 用户 ⑦ 的措辞 | 「改 `DEAD_EVIDENCE` 里 `super_large_flow` 的假 note **并重跑 annotate**（写生产库，1 行）」 |
| `annotate` 的**作用域** | `state='dead'` 的行（`src/agent/factor_registry.py:461` `if not row or row[0] != DEAD: continue`） |
| 目标行的 state | **`filter`** ⇒ **不在作用域内** |
| `annotate` 实跑读数 | `rc=0` · `annotated=40` · 目标行 `updated_at` 仍 `2026-10-16T18:32:50` · 假话仍在 |
| 实际写入入口 | `register('super_large_flow','filter',…,note=DEAD_EVIDENCE[...])` 的**状态不变分支**（`:318-322`：只 UPDATE note+updated_at，**不追加干预行**）→ 返回 `False` |
| 写后核验 | 13 条断言全绿 · `VERDICT_ALL_GREEN: True` · note 188→**582** 且与 `DEAD_EVIDENCE` 逐字相等 · 旧断言句 `该记方向；**回避用法在跑**` 已不在 · `state` 未变 · `factor_interventions` `72/72` 未动 · 其余 62 行 note 一字未动 |

⚠ **这一节存在的理由**：`annotated=40` 看起来就是「用户要的那件事做成了」，而它**从未覆盖**目标行。⛔ 若只跑 `annotate` 就回报「已修」= 把「它跑了」当成「它生效了」。

⚠ **本节不主张 FN-7 收口**。只证明：**那一行的 note == 证据源**。**未判**三件：① 证据源本身是否成立（只做过字串级复核）；② 其余 4 条 `filter` 行（`debt_to_asset` · `gap` · `main_net_flow` · `sector_rel_ret`）要不要修；③ 剩余 `note ≠ 证据` 的 2 条（`debt_to_asset` · `gap`）归谁。
