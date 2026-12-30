# 未收口项收口审计（2026-11-05）

> 执行者：收口专员（team-lead 派出）
> 口径：**只做 A 桶**。A 桶 = 证据已存在、只需补一行状态格的项。
> 结论先行：**A 桶 = 0 条，账本一格未改。** B = 33 · C = 4 · D = 0。
> 这不是「没找到活」，而是「37 条的末段各自写着一条**仍然成立**的阻断」，逐条见 §2。

---

## 0. 我做了什么、没做什么

**做了**（全部只读）：
- 用权威解析器取基线：`scripts/backlog_status.py --open`（**不是**手搓正则 —— 锚点 `:630` 记着手搓两次都错）。
- 逐条把 37 条的**末段阻断句**抽出来（脚本 `logs/tmp/_list_open_tails_20261105.py`），再对其中可当场复核的项跑真命令/读真源码。
- 跑 6 个账本闸（基线，无改动）。

**没做**（按约束）：
- 没 commit / 没 push / 没建分支 / 没 `git stash`。
- 没碰期货、没读 `DEEPSEEK_API_KEY` 的值、没杀 `backfill_idle.py`、没编辑正在运行的脚本、没改任何冻结件。
- 没写生产库（所有 DB 读都走 `file:///...?mode=ro` + `uri=True`）。
- 没起 GPU 作业；没发外部 API 调用。
- **没改 `tests/test_no_wrongly_closed_items.py` 的 EXCEPTIONS 表**（brief 明确：改它需用户裁决）。

---

## 1. 基线计数（`--open` 原始输出，逐字）

命令：

```
C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe -X utf8 scripts/backlog_status.py --open
```

完整 260 行输出（30,631 B）原文如下（同时落在 `logs/tmp/_open_baseline_20261105.txt`）：

```text
==============================================================================
📋 总账状态机 —— 630 项 / 已收口 461 / 未收口 37 / 无状态格(第三态) 132   (backlog-master-20260917.md)
⚠ 四值 unknown（格内无任何标记）= 90 条（其中【按旧判据仍算未收口】的 0 条）
   ⚠ 这些条目的状态格**没有任何标记** ⇒ 旧判据的规则 3 把它们【一律兜成「已收口」】。
   ⚠ **另一条已知的偏同时存在**（状态列停在「开」⇒ 系统性偏高，见 `:187-197`）
      ⇒ **两个相反方向的偏混在一起，净方向未知** —— ⛔ 别把任一个数当真相。
   ⚠ **本条口径未变**：用户 2026-10-31 裁决（账本 `A93`）处理的是【无状态格】，⛔ 不是本块。
⭐ A93 第三态（用户 2026-10-31 裁决 · 账本 `A93`）：无状态格 = 132 条 —— 既**不计入 done**、也**不计入 open**，单列。
   状态格定位：按【表头点名的状态列】取 498 条 / 回退旧规则（末格）132 条（= 无状态格）　共 630 条
   覆盖闭合：done 461 + open 37 + 无状态格 132 = 630（总项 630） ✓
   ⚠ 其中按旧判据 `_is_done` 本会算 82 done / 50 open ⇒ 裁决后这 132 条【两样都不计】
==============================================================================

【🧭 2026-09-23 夜场产出入口（⚠ 本节是快照，不是索引 —— 见 A39）】 未收口 0/6
 ❓ 1    [⭐ 选 B（本地 qwen2] D1 模型
 ❓ 2    [🧊 物理接线不接（sigma] D5 接线
 ❓ 3    [⚠ 接受长期无值（实测不可点] sigma_eta
 ❓ 4    [🧊规模保护传感器（⚠ 实测参] P_max
 ❓ 5    [📝 ⚠⚠ 只否证，不证实 —] 24 个月样本外测试
 ❓ 6    [🚧 部分完成 2026-09] 前向影子的实现

【🚧 活动挂起项】 未收口 5/134
 ❗ A135 [⏳ 待裁（2026-10-3] ⭐ A8/#128 的【残留三条】 —— ⚠ 与 A8 的区别（另立依据，⛔ 不是重复）：A8/#128 的对象 = 「周/月度全量备份有没有跑过」（2026-10-31 判【假】并收口，见 A8 末格）；本条的对象 =
 ❗ A80  [⏳ 到期核查（2027-03] ⏰ 到期核查：N2 覆盖率地板的【审查条款】（用户 2026-09-24 22:4x 裁决时指定） 背景：COVERAGE_SPARSE_MIN 5%→3%（已改，见 src/agent/factor_backteste
 ❗ A137 [本行未收口的原因 = 还剩两] ⭐ /goal 指令1 的落实载体：A 股线【否定结论】逐项复核（⛔ 与 MC-4 线判决无关） —— 该项在 docs/mc4-negative-result-audit-20261028.md §二.3 第2条被明确
 ❗ A95  [⏳ 待做（⚠ 先判：N5 要] ⚠⚠ factor_env_map.run() 的生产者【跑不完】—— 而 N5 的处方正是「跑它」（2026-09-26 我实测，⛔ 非推断）。 两条一手测量：(a) python -m src.agent.facto
 ❗ A87  [⏳ 到期核查（466 交易日] ⏰ 到期核查：时间门禁的 466 交易日 到期点 —— ⚠ 它的原登记处是 A57，而 A57 一旦被收口这个提醒就没了（K4 的性质逐字是「关掉 = 销毁提醒」；同族先例 = 本节的 A80）。 背景：docs/des

【已收口（每条附 commit）】 未收口 0/2
 ❓ A2   [98d265c ✅ 真收口 ] 备份归档的是 C:\...\finagent\agent_memory.db（139,264 B 陈旧死文件），活库在 <EXCLUDED_DATA_ROOT>/database/（1,536,000 B，11 倍差）。vacuu
 ❓ #63  [— ⏳ 仍开 —— 等：补该] 见上 A3

【🔴 N12（2026-09-22 实测）：etf_premium_daily 停更 —— 三层叠加的「报告成功但没写数据」】 未收口 0/5
 ❓ 1    [✅ 唯一返回 IOPV实时估] ak.fund_etf_spot_em（东财）
 ❓ 2    [❌ 已被否：该位是盘口 D\] 新浪 hq.sinajs.cn 实时第 33 位
 ❓ 3    [❌ 有单位/累计净值，无 I] ak.fund_etf_spot_ths（同花顺）
 ❓ 4    [❌ 连净值列都没有 📝 记录] ak.fund_etf_category_sina
 ❓ 5    [⚠ 不同字段组：那些是 OH] 项目自有 ETF K 线链（baostock/tencent/Sina/fund_etf_hist_sina、source_chain.py）

【🔴🔴 [4] §C 反面 —— 蒸馏的前提不成立（llm-distill，关键一条我复核且它指的是我）】 未收口 0/6
 ❓ P1   [它的串味机制解释错，L2 原] 修掉样板串味后，baseline 下 ex-04+ex-06 双双转绿，23/32 → 25/32
 ❓ P2   [那些失败是重复循环而非格式问] 换成派生 schema 后，60 篇/日批上 JSONDecodeError/空回复失败率 →0
 ❓ P2   [— 📝 记录·复核结论（同节] ⚠ 2026-09-22 当晚已答掉，不必等到 09-29：失败机制既不是「重复循环」也不是格式 —— 是 max_tokens 被推理吃光（实测 max_tokens=10⇒空、100/500/2000⇒正常）。⇒ P
 ❓ P3   [≥6 题 ⇒ 基座 3B 有] 格式/结构化 24 题上，任何 SFT/LoRA 本地模型不会比「few-shot + 类型正确 schema」的 22/24 高出 ≥6 题
 ❓ P4   [≥7/8 ⇒ 语义族可被提示] classify 5/8 在「few-shot + 约束解码 + 标签定义」叠加下仍 ≤6/8
 ❓ P5   [>5 CNY/月 ⇒ 它的量] 未来 30 天生产 LLM 月成本 ≤5 CNY（核对 2026-10-22）

【🔴 [4] §B 路线（llm-distill，两条最可操作的我已经复核）】 未收口 0/5
 ❓ B0   [表建了没人写 —— 判据必须] 先把线上失败变成题（第 0 步）
 ❓ B1   [⚠ schema 类型写错比] 结构化输出走约束解码
 ❓ B2   [⚠ 4 题位移 < McNe] 每类型一条 few-shot
 ❓ B4   [口径混淆：申万 L1/L2/] 用「查表」替代「知识」
 ❓ B6   [记了账没人看 ⇒ 又一个 w] 成本记账诚实化（不是省钱）

【🔴 复盘/学习审计（队员 capability-gap §A1，承重部分我已独立复核）】 未收口 0/5
 ❓ 1    [✔ 全仓只有 1 处命中 =] attribution_review 零消费者
 ❓ 2    [✔ :2127 赋值后弃用；] reflections 死变量
 ❓ 3    [✔ recall/remem] 归因 P0 建议写进 category="general"，而该 category 无人检索
 ❓ 4    [⚠ 队员跑的，我未复核（库中] LearningOfficer 的 reflection 记忆（category="reflection"）同样无人检索
 ❓ 5    [✔ 方向我已独立复算一致（口] wisdom→置信度通道宽度 ~1/137

【🔴🔴 审计 3/3 —— BUY 通路被自断（双侧互证），但框架要纠正】 未收口 0/3
 ❓ P1   [我漏了一条 BUY 通路 ⇒] 09-23~09-29 sim_trades 的 BUY 至多 1~2 笔（仅 news_event 窄通路）
 ❓ P2   [有人配了 key ⇒ 「分层] DASHSCOPE_API_KEY 未配期间，route_model 对全部 T1 task 恒返回 deepseek
 ❓ P3   [弱反馈线比判定的重要 ⇒ 那] lesson_learned ∧ importance≥0.7 含 6 位股票代码的行数 7 天内仍 ≤3

【📌 2026-09-22 深夜 · 之前未处理的，全部挂这里（用户第 4 条：「记得挂待办」）】 未收口 0/18
 ❓ U1   [⚠ 2026-09-22 复] _panic_mode 单向闩锁（唯一写 True、全仓无写回 False；_daily_pnl_snapshots 纯内存）
 ❓ U2   [✅ 已收口（2026-10-] RiskManager 死路径 + config/risk/default.yaml 死配置（改 yaml 看不出差别）
 ❓ U3   [✅ 已处置（判决=「改注释」] factor_graveyard.py:30 那句过度概括的注释（第 27 行有口径、第 30 行没有）
 ❓ U4   [🚧 口径订正（2026-09] 资金流通道全死（push2 被拒 ⇒ get_cached 恒 None ⇒ B→A 升级 + ±0.08 规则全失效）
 ❓ U5   [✅ 已修（2026-09-2] 执行只取 signals[:3]（硬截断）
 ❓ U6   [✅ 已收口（2026-10-] 20 道闸门里 10+ 从未触发 ⇒ 不能算「已验证的防线」
 ❓ U7   [✅ 已判决（取 B：接受现状] 买入侧学习通道结构性为空（n_buy=0 ⇒ momentum 权重永不更新）
 ❓ U8   [🟡 待办（⚠ 本笔实测：其处] announcement_parser 的 2/37 空响应失败（换提示词后仍在）
 ❓ U9   [✅ 2026-09-28 措] --reparse 先清后写不原子（中断则那批标注停在 NULL；可重跑 ⇒ 可自愈）
 ❓ U10  [🔴 [4] 的第 0 步（用] 线上失败零落盘（llm_call_log 无 prompt/原始回复；无「LLM 错」类别）
 ❓ U11  [🔴 [4] 的前置：不补功效] 评估尺子欠功效（n=32，最小可测差异 6 题/18.8pp）
 ❓ U12  [🟢 最便宜：几行，且修的是「] 评测契约串味（evals/run.py 把只对部分题成立的契约无条件追加）
 ❓ U13  [✅ 已收口（2026-09-] factor_generator 未登记 TASK_TIERS ⇒ 落 DEFAULT；9 个登记的 task 从没被 route_model 查过
 ❓ U14  [✅ 已判决：接受「多数公告对] _SYSTEM 提示词的「情感仍是 62.9% 中性」（提示词只解释了一部分）
 ❓ U15  [🟡 可选 ⏳ 仍开·可选 —] 33 个孤儿文档要不要逐个判定
 ❓ U16  [✅ 已收口（2026-10-] N12（etf_premium 三层静默） 修法
 ❓ U17  [✅ 已闭 【⚠ 2026-0] limit_board_ladder 的消费者（a/b/c）
 ❓ U18  [✅ 已收口（2026-10-] ⚠ 风控「日内交易笔数上限」三值并存、无单一事实源 —— 实测三个数：① config/default.yaml 的 portfolios.hunter / portfolios.validator 各写 max_tra

【⏰ 下次收盘后必做：D-B 改动效果复核（09-19 埋，未验证）】 未收口 0/4
 ❓ 1    [SELECT gate,CO] 两个新闸门真的落库
 ❓ 2    [跑 analyze_miss] 口径变化如预期：gate 桶↑、signal 桶↓
 ❓ 3    [查当天交易时段有无异常长 c] 性能回归真的修掉
 ❓ 4    [09-21 若是节假日 ⇒ ] 非交易日则顺延

【① 分身标识符 → 正式编号（恢复「编号只增不改」）】 未收口 0/6
 ❓ H1   [备份无磁盘空间预检 → 盘满] #129
 ❓ H2   [vacuum_db.py 无] #130
 ❓ H3   [两条 VACUUM 路径竞争] #131
 ❓ H4   [cleanup_old() ] #132
 ❓ H5   [backup_task.ba] #133
 ❓ H6   [results 用中文描述做] #134

【🔴 最高优先（已复核，影响「系统告诉你的事实」）】 未收口 0/5
 ❓ A1   [学习层连续 3 周给操作员相] 归因把「被闸门拦」误报成「无信号」 — attribution.py:294 只在 if code in signaled 内部才查 rejected；而 signaled 取自 pre_gate_signals（闸门之
 ❓ A2   [被标为「P0 不可恢复」的 ] 备份备的是「错误且陈旧」的 agent_memory.db
 ❓ A3   [✅份可能缺当日成交；chec] 备份对 WAL 活库做撕�裂拷贝
 ❓ A4   [重跑 → 现金 +3.9%、] rollback_300438.py 重跑会凭空造 ¥19,832.67 现金
 ❓ A5   [跑在 T+3 挂单存续期 →] clean_test_orders.py 删全部 live 挂单

【🟠 高（已复核或高置信）】 未收口 0/8
 ❓ B1   [[我复核] #366 文件 ] DSR 闸门 n_trials 逐行漂移 → 判决可因评测顺序翻转
 ❓ B2   [[我复核] 实库已 0 条裸] migrate_357_bridge.py:147 盲改状态摧毁 A4 溯源
 ❓ B3   [[复核] 死锁已由我实测；[] pre-commit 钩子死锁 + 两个 fail-open 洞
 ❓ B4   [[报告] sim_trade] 同一列两种时间戳格式
 ❓ B5   [[报告] 最险：script] 15 个文件在 import 期改库，无 main 守卫
 ❓ B6   [[报告] ①DROP TAB] 审计器扫不到三类写
 ❓ B7   [[报告] market_ec] 学习层多个指标是「构造性真」
 ❓ B8   [[报告] 7 个 daemo] 500k 账户的学习记录无账户标签

【审计总览（6 路，2026-09-17）】 未收口 0/6
 ❓ 1    [T1 分红送转永不执行；T2] 交易/执行
 ❓ 2    [D1′ 四个估值列 100%] 数据层
 ❓ 3    [B1 DSR 计数漂移；B2] 因子研究
 ❓ 4    [D1 watchdog 重启] 守护/调度
 ❓ 5    [A1 归因把「被闸门拦」误报] 学习/记忆
 ❓ 6    [A2 备份备错文件；A4 r] 根脚本

【真待办 · P0（污染结论 — 判据：会让「系统存下来的结论/证据」失真）】 未收口 0/8
 ❓ 7    [✅ 读码 + 查库     ] :811 的裸值闸门 _resolve_rejected_status 09-17 已修；实库裸 rejected = 0 @00:54:42（总 17 行 = @gen:* 11 + @res:A1 6）⇒「持续产生脏
 ❓ 8    [✅ 读码          ] factor_backtester.py:150 DSR_N_TRIALS = 33、:897 已改用常量。且翻转「0 行决定性」 —— _verdict 是「任一闸门不过即 FAIL」，能改判决的充要条件 =「DSR 
 ❓ 9    [✅ 读码          ] 三分映射已在 scripts/migrate_357_bridge.py:176-185（ad64f9a 09-17 20:35）；11 条 jsonl 的 code_sha256 全在库、status='rejecte
 ❓ 1    [—             ] *（P0-1 成员仍在跑，未回）*

【真待办 · P2（研究/接线）】 未收口 1/7
 ❗ 24   [开 ⭐⭐ 2026-09-2] 成本口径 B/C 未重跑(#362)，成本层当前不可用

【数据 / 回补】 未收口 1/7
 ❗ 45   [开 【⚠ 2026-09-2] PEAD 补 ann_date 后重测

【执行 / 稳定性】 未收口 2/11
 ❗ 52   [开 【⚠ 2026-09-2] 挂单无过期/自动作废机制 → 永久 pending
 ❗ 53   [开 【⚠ 2026-09-2] sim_trades 26 只净额≠0 但无持仓(未验证)

【审计 · 交易/执行】 未收口 4/27
 ❗ 951  [⏳ 开（2026-11-05] #95 子项①：_force_liquidate_hunter 的 available_qty or total_qty 回退会造 T+1 违规单（被拒故无损，但 /position-lifecycle 的「T+1 sa
 ❗ 954  [⏳ 开（待定位）      ] #95 子项④：主力控盘 conf 调整未写回 sig ⇒ 分级与仓位不一致。判据：定位主力控盘调整 conf 的那处代码，确认调整后的值写回 sig（只改局部变量则不算）。2026-11-05 拆行时未定位到该处 ⇒ 
 ❗ 955  [⏳ 开（2026-11-05] #95 子项⑤：pending_orders 无过期机制且 _has_pending_buy 无年龄过滤 ⇒ 未成交挂单永久阻塞该标的重入。判据：读 src/agent/trading_daemon.py 的 _has_
 ❗ 957  [⏳ 开（2026-11-05] #95 子项⑦：_lot_size 要求 688 板 200 股整数倍，与 constraints.get_board_lot_rule（688 = 最低 200 后 1 股递增）两套实现不一致。2026-11-05 实

【审计 · 数据层】 未收口 1/11
 ❗ 106  [开 【⭐⭐ 2026-09-] 数据路中低 6 项(datalen=500 静默截断 / cache 淘汰算错 / itick min(t) / 残bar 缓存 / 北交所地址错 / akshare 列契约)

【十七、09-18 凌晨追加（只增不改）】 未收口 16/57
 ❗ A133 [🚧 进行中（2026-10-] ⭐ MC-4：本地 QLoRA 蒸馏（面④/⑤）—— 全量训练+评测已完，⛔ 四个端未收口（⚠ 2026-10-10 立；⭐ 立条理由 = 本工作流此前只活在 docs/anchor/NOW.md + 两份 audit 
 ❗ A140 [⏳ 未收口（并报义务未上任何] ⭐ v5 格 B 成立，但「+67」里 +63 来自一个族；且产物把两个 p 存成字面 0.0 —— b=114,c=47,n_paired=906（学生 850 / 老师 783），精确单侧 6.58929702116
 ❗ A141 [⏳ 未收口（措辞禁令没有任何] ⭐ D 组「只差 12」是含口径罚分的描述量，能力差净口径是 −29 —— 剔除 pr4_p3_name2code 20 题（老师 0%、学生 17）后 D 组 = 382 题 · 341 vs 370 · −29；pr
 ❗ A144 [⏳ 未收口（2026-11-] ⭐ 「A/A 是噪声地板」的撤回成立，但撤回后留下一个没人补的洞：训练侧噪声仍未量 —— 两份 adapter 逐字节相同（sha256 两边同为 b3960022c4735c89…，各 161,533,192 B）；1
 ❗ A145 [⏳ 未收口（断言已作废 · ] ⭐ 「没有做过量化损失的独立测量」是假的：同一件、同一 adapter、同一 decoding，bf16 167 vs nf4 145（N=203，差 22） —— logs/tmp/_mc4/full_eval_res
 ❗ A146 [⏳ 未收口（906/837/] ⭐ 「K-906」的 906 是行数，不是独立题数：去重 837 行、86 个 skeleton —— K_rows=906 · K_unique_content=837 · dup_groups=69（全为 2 行）；
 ❗ A147 [⏳ 未收口（判决行仍未并报 ] ⭐ V1（P 组 ≥24/33）的抽样精度没有可信估计 —— 33 行只有 4 个 skeleton（组均 8.2）；ICC 从 −0.032（v5）到 +0.041（v6）；design effect 0.77–1.3
 ❗ A149 [⏳ 未收口（互斥分桶要求未上] ⭐ 契约条款级普查：评测 18 种写法 vs 训练 4 种、逐字交集 0；且按条款分桶不可相加 —— 162 道 K 亏损题共带 224 个标签 ⇒ 求和放大 1.38×；必须改互斥划分（17 组）；A 轴条款是正 li
 ❗ A154 [⏳ 未收口（判据不稳定 · ] ⭐ ghi 的「68.9%」复算不出来；同一请求三种契约写法给出三种判决 —— §8.6 pr4b_q5_04 fail / pr4c_a7_04 pass（同一请求）；§8.5 改参数名两组 25.4% vs 28.6
 ❗ A157 [⏳ 未收口（需要只动极性的单] ⭐ 「语料没教『最多 N 条 × search_news』⇒ 不会传 limit」被推翻：正面契约 7/7 全对；且极性与 kw 完全共线 —— 现有题面上，契约极性（正向教／负向禁）与 kw 侵入无法分离。 判据 / 
 ❗ A158 [⏳ 未收口（判决格已落 rc] ⭐ v3 格 D 的「未达标」成立，但判决句单引 p=0.320281 会读错三处 —— ① 件里自标 _budget_asymmetry：老师 3 票多数 vs 学生 1 次贪心 ⇒ p=0.32 只能读「预算不对称下
 ❗ A159 [⏳ 未收口（观察池 · 「探] ⭐ v6-p1 的 p=0.00739 是探索读数，⛔ 不是判决 —— §5.1 自述「不是判决」；13 个错误里 11 个集中在同一个 pair ⇒ 未做多重校正 + 高度集中，⛔ 不能当机制证据。⚠ 本条的风险方向与
 ❗ A160 [⏳ 未收口（契约改写未预注册] ⭐ §197.5 的「双尺并报」已补做（D3 停掉后它无人承载）—— 但结论要反过来读：金标与【题面第 4 条】逐字一致，这不是「标错」，是契约把语义题写成了子串题 —— ① 三条官方读数先复现（准则 32）：老师 51
 ❗ A161 [⏳ 未收口（「并报两个数」的] ⭐ 学生在 是否关联交易 这条轴上是「语义自洽」而不是「不会」：纯否定的 5 题全答 False，非否定 9 题答对 8 题（Fisher 双侧 p=0.0030） —— 96 面里金标 true 的题共 14 道：纯否
 ❗ A177 [⏳ 待办（口径已定 · 实现] ⭐⭐ 账本「重号」= 裸 id 不是主键，⛔ 不是 44 个编号错误 —— 权威解析器 backlog_status.parse() 实测（2026-11-01）：620 项 / 唯一 id 526 / 重号 id 44
 ❗ A179 [⏳ 进行中（2026-11-] ⭐⭐ 分钟模型「考虑 n 种维度因素」= 重新设计立案 —— ⚠ 与既往条目的区别（⭐ 立本条前必须写明的那句）：既往分钟线条目记的是数据有没有／补没补；本条记的是模型本身是一个零 edge 的单一维度物，且存在一条尚无

【十九、4 项 backlog 的当前代码核实（09-18 16:5x，子智能体独立复核 + 我读 docstring 复核）】 未收口 0/4
 ❓ #149 [⚠ 「恒 True」应降级为] 仍存在
 ❓ #150 [✅ 18:18 收口 —— ] 仍存在
 ❓ #151 [实测确认：FACTORS(3] 仍存在
 ❓ #152 [⚠ 「JSON 3 条」已过] 部分修复（数字过时，实质缺陷仍在）

【21.2 用户批准立项（09-19 11:4x「都要」）】 未收口 0/16
 ❓ #177 [穷举 ETF 的源（含 so] ⚠ 原诊断有误，已订正（09-19 11:5x 自查）。原写「tushare 兜底的宇宙扩到含 ETF」—— 做不到，且前提是错的：_universe()(:94-96) 读的就是 stock_daily 全宇宙（本来就
 ❓ #178 [前缀白名单可删除且全历史 待] already_done 改「比源头行数」 —— 把 fetch_day 返回的 len(df)（源头那天给了多少行）存下来，判据改为「本地非空码数 ≥ 源头给的码数」。⇒ 连 ETF/北交所的前缀白名单都不需要（源头返
 ❓ #179 [无需修 —— 判据成立即关闭] ✅ 已关闭（09-19 12:0x 实测）—— 答案是「全部停牌」，非缺陷。 判据（三重）：① 12 只在 stock_daily 里 09-17 与 09-18 的 close 完全相同、volume 恒为 0.0（对
 ❓ #199 [修法（未做，需设计 + 喂靶] 多 watchdog 并存 ⇒ 推断的重启风暴（09-21 17:4x 实测：3 个 watchdog 同时跑，最老的从 09-17 00:06 起，已 4 天） FinAgent_Watchdog 定时任务每 5 分钟
 ❓ #200 [✅ 开（2026-09-28] ⚠ get_prev_day_limitup_set 读的是【从不填充】的 is_st 列 ⇒ 主板 ST 的「涨停日」被系统性漏判（⚠⚠ 当前被一个默认值挡着、无可观测影响 —— 属【隐患】而非缺陷） ⭐ 形状（逐字）
 ❓ #201 [⏳ 开（2026-09-28] ⛔⛔ stocks.is_st 是【从不填充】的列 ⇒ 凡用它做 ST 判定的处，都是【死闸】——而全仓这样的处有 ~12 个（⚠ 这是类级条目；⚠ 单处的那一条已另立 #200） ⭐ 判据列自己的声明（PRAGMA t
 ❓ #202 [⏳ 待办 · ⭐ 下一步 =] 🔴🔴 minute_bars.timestamp 同一列两种格式，而【活写者写的是无秒那种】 —— 实测 771 万行（42%）是无秒形，且 778,222 个 (code, 分钟) 两格式并存 ⇒ 该分钟的 bar 被
 ❓ #203 [✅ 2026-10-02 收] ⚠ 定期自查（2026-09-29 00:2x）抓到我自己 6 处 —— 用户 09-23 设定的自查，我对「实测还是转述」逐条问了一遍。 (V1) 我把「字节数降低」说成了「效率提高」：实测的只有接手读入字节（993,
 ❓ #204 [✅ 2026-10-02 收] 🔴 自查（2026-09-29 02:2x）抓到我自己一处真违反：拿【截断输出】下了一个全域结论。 ⚠ 违反：我为「推未收口」找入口时用权威入口列未收口，⭐ 却只看了它的【前 46 行】，据此写下「178 里绝大多数是 
 ❓ #205 [✅ 可复跑判据（两条，互相独] ⚠⚠ factor_generator._run_sandbox 把临时脚本写在产物旁边，而【从不回收】⇒ 11 个已【提交进仓】（2026-09-29 03:3x 我从 #352/「全轨迹落库」那条线摸进来的；⚠ 一手
 ❓ #206 [✅ 可复跑判据（三条，互相独] ⚠⚠ factor_generator 的审计记录【没有实现设计文档 §4.8 的规格】—— 差三件，而其中一件带 α 后果（2026-09-29 03:1x 我从 #352/「全轨迹落库」那条线摸进来，⚠ 一手实测） 
 ❓ #207 [⭐ 可复跑判据（两条）： ㈠] ⚠⚠ 【定期自查（用户 09-23 设定）】我把「时刻」写成了没量过的数，一夜 4 次 —— ⚠ 而其中第 4 次是在我刚写完那条纪律之后（2026-09-29 04:2x 自查抓到；⚠ 一手，有 git 时刻为证） ①
 ❓ #208 [⭐ 可复跑判据（两条）： ㈠] ⚠⚠ 【定期自查（用户 09-23 设定）】我在【多轮汇报】里重复写「全套 2055 passed / 0 failed」，⚠ 而那是我【03:50 测的】—— 此后我提交了 10+ 次（2026-09-29 06:2x
 ❓ #209 [⭐ 可复跑判据（两条）： ㈠] ⚠⚠ 【定期自查（用户 09-23 设定）】本窗口我违反了【硬规矩】：「⛔ 文本进 shell ⇒ 先 Write 到 .py 文件再跑」 —— ⚠ 而代价是一条控制字节进了锚点（2026-09-29 06:4x，⚠ 被
 ❓ #210 [⭐ 做完判据（⚠ 三条都要，] ⚠⚠ 「机制优化」这件事【自己没有做完判据】—— 而我今天才发现（2026-09-29 12:1x；⚠ 一手，用户当面问「这个研发成功没有？测试没有？」） ① 症状（⚠ 我问自己「怎么算做完了」，答不出来）：⭐ 本次机制
 ❓ #211 [⭐ 外部顾问的判 + 本笔的] ⭐⭐ 每次会话自动注入的机制量：一个 55 KB 的脚本 + 20 KB 的清单 + 57 KB 的宿主索引 ⇒ ≈135 KB / 会话（2026-09-29 12:3x 实测；⚠ 用户授权「研发直到最优」） ① 实测

【21.3 连带查清：fund_holdings 域（用户 09-19 问「之前好像叫 daily_fund_holding 的回补」）】 未收口 0/1
 ❓ #170 [P2 · 开 【⚠ 2026] factor-resurrection-registry.json 键集漂移（#152 的子项，非取代）

【二、⚠️ 结构发现：登记一个新因子要同步 ≥4 处平行 keyspace，且无任何守卫能发现漏改】 未收口 0/4
 ❓ 1    [主表 📝 记录·结构核查结论] factor_library.FACTORS
 ❓ 2    [check_directio] factor_library.FACTOR_DIRECTION
 ❓ 3    [KeyError 崩（根治见] check_summary_consistency.DIMENSIONS
 ❓ 4    [一致性检查报 missing] factor_registry（DB 表）

【待办（从卖方金工材料得出的、可执行的）】 未收口 0/5
 ❓ S1   [能算出「相对指数的超额」并与] 指数基准：bench_ret 现为覆盖子集等权均值（factor_backtester.py:1151），卖方全部用指数 ⇒ 补一个真指数基准并列输出
 ❓ S2   [至少补到「规模/价值/动量/] Barra 风格暴露分解：本项目只有 neutralize='sector,size' 两维且只在诊断轨（:1162）
 ❓ S3   [有一份人可读的定期产出 ⏳ ] 可交付形态：把已有结论变成「周报/组合超额」形态（⚠ 该表有消费者，缺的是交付形态，不是 N5 的零消费者）
 ❓ S4   [同口径（现行）+ h=60 ] amihud_illiq 现行口径 + h=60 重测 ⇒ 判 falsified-registry.md:108 的 B1（h=60 净 PASS）在现行口径下是否仍成立
 ❓ S5   [出一份「他们的 PIT vs] 卖方 PIT 写法的对照复核：广发金工的做法是「T 月末只能用 T-1 与 T-2 的差分」（滞后期显式建模）⇒ 与本项目 available_since/shift(h) 契约逐条对照，看有无可借

【⚠️ 计数订正两处（原检测器少算，非笔误）】 未收口 0/2
 ❓ #68  [原口径只看裸 ast.Exp] 15 个文件
 ❓ #69  [漏 CREATE TABLE] 3 类盲点

【5 条裁决（team-lead）】 未收口 0/5
 ❓ 1    [不是 —— 已定案（eb7a] #96 是不是缺陷
 ❓ 2    [同意删它那个（repair_] fix-data-layer 造了重复脚本
 ❓ 3    [接受订正、不 amend（见] 它 commit message 措辞过头
 ❓ 4    [不做 —— 最简修法会产生周] #80 的 >24h 残余（stuck-running 不报）
 ❓ 5    [它的解释成立、我的判断被纠正] fix-guard-infra 的 to_sql 追问

【⚠️ 仍待用户裁的 4 项（team-lead 建议附后）】 未收口 0/4
 ❓ C1   [选 OPT-A（换成 Sha] #149 _UTIL_TOL 量纲错（现行通过 1151/1152 = 99.913% ⇒ 该闸门已在空转）
 ❓ C2   [单独立项，不与 C1 合并（] #110 块长 20→80（gate3 通过 320→244，−24%）
 ❓ C3   [✅ 已执行并验证（2026-] #104 存量修复对生产库执行（62,262 行）
 ❓ C4   [随 C3 ✅ 真收口 —— ] 若 C3 不授权 ⇒ --full-history 改 report-only

【F. ⏳ 待用户裁（本轮新增 2 项）】 未收口 0/2
 ❓ C5   [✅ 已修（2026-09-2] 止损/止盈 SELL（trading_daemon.py:2875-2876）只吞不整理 —— except 里无 ROLLBACK 无 close() ⇒ 盘满时每 tick 泄漏一连接 + 一开着写事务，自加剧锁竞争
 ❓ C6   [09-25 周五让 --al] minute_bars.db 10.26 GB 从未备份；--all 被 backup_task.bat:80 星期五门控

【B. ✅ 两个恒过的闸门（同族：判据在那个场景下永远为真）】 未收口 0/2
 ❓ C1   [改同量纲（Sharpe 之差] _gate2_aux 拿 Sharpe 量纲的 _UTIL_TOL 去比收益量纲的均值差。根因不是阈值太小 —— 容差 0.02 大于 net_F 全体绝对值的上界 0.018 ⇒ 除非灾难性反转恒过
 ❓ C2   [按 314 条真实序列标定块] _keep_bootstrap_ci 把块长取成 h（持有期 20），而 w 是强自相关序列（ρ₁ 中位 0.931、τ 中位 39.83）⇒ 保留不住持续性

【C5. 🔴 A7 的真实状态：只剩 #72 的埋点，且「同步边界 = watchdog 停机窗口」（all-or-nothing）】 未收口 0/1
 ❓ 9920292 [#74 唯一创建点 _spa] 

【C7. ⏰ 两条带日期的可证伪预测 —— 会过期，过期就查不出（队员 freshness-sentinel-fix，cf7e415）】 未收口 0/2
 ❓ P1   [那个修复没生效（或循环没被走] 09-19 落地的 gate='capacity_top3' 可见性修复 ⇒ 从 09-21 起 gate_rejections 应出现 capacity_top3 行
 ❓ P2   [届时仍 0 行 ⇒ 真缺陷 ] exec_nav 首次写入应在 2026 年 9 月最后一个交易日（_is_month_end 路径：execution_pipeline.py:552）

【🔴 P0-G-1 结构性缺陷：五状态模式无法表达「反向 / 过滤器价值」】 未收口 0/1
 ❓ W58  [✅ 部分完成（2026-09] factor_registry 五状态无法表达「反向/过滤器价值」⇒ B 栏负向结论被迫落 dead ⚠ 本项原以 ### P0-G-1 节标题形态存在（见本文件 :3798）⇒ 改用 W58 是因为解析器只收 ^#?[

【⭐ §5④ 成本/容量附条件 —— 机制已建，但两个前提当前均不可用（2026-09-25）】 未收口 1/1
 ❗ W59  [🚧 部分完成 —— 机制已建] 框架 docs/factor-composite-framework.md §5.4 逐字要求「每个代理级结论都带『在什么换手/容量预算下成立』」；§5 标题逐字是「需要的新基建(没有这些, 上面全是空话)」。①②③ 均

【F. 分片第二轮回交后的追加（同日 12:2x，只增不改）—— 已动手的、更正的、与一条新隐患】 未收口 1/5
 ❗ W10  [⏳ 未收口（2026-11-] 🔴🔴 新隐患（分片提出线索，我实测放大）：git clean -X 一条命令会删掉 .env —— git check-ignore -v .env ⇒ .gitignore:61:.env（未跟踪且被忽略），而 git

【H. 分片第三轮（同日 12:2x，只增不改）—— 改单 v2 的订正 + 一条仪器自污染】 未收口 5/54
 ❗ W26  [核实等级：分片实测（.env] ⚠ W24 的三条补正 + 一处我自己的措辞错误（独立复核分片 DIAG-FEISHU-SPAM.md，我读过其 §0/证据段）。① ⛔ 我的提交信息 967cb1f 写「11 条『推送失败: HTTP Error 40
 ❗ W41  [⏳ 已点名（用户 2026-] A54 子项 E-1：Step 3.5 口径 —— 同 W39，从 A54 拆出。⚠ 该子项需用户点名（分片明确标注）。出处：logs/tmp_handoff/D12-OUT-D5.json；2026-09-25
 ❗ W57  [⏳ 待做。判据：① 把 93] ⭐⭐ P3 普查的最重要结论（p3-census v2，我未独立复算、标转述）：212 条「已建未使用」里 48 条（23%）属于【已被证伪的族】 —— A10 量价技术 · A11 LMW 形态 · A3+A8 基本面
 ❗ W62  [⏳ 另一半【已裁】2026-] ⚠⚠ 我又凭感觉写时刻，超前 15–25 分钟（⚠ 同一轮内第三次「没先读对象自己的声明」）—— 2026-09-29 我把 13:0x / 13:1x 写进了 两个交接块（handoff/000009.md · 000
 ❗ W72  [⚠ 未闭 —— ⭐ 四条里只] ⚠⚠ llm-distill 四条预测的核对日到，但【四条里三条卡在同一个前提上】：ollama 不在跑。⭐ 数字（先给数）：⭐ ① ollama 端口探测 = 000 · 进程 = 0 个 ⇒ ⭐ P1/P3/P4 全

   ⚠ 标记：`❗` = 未收口 · `❓` = 无状态格（第三态，⛔ 不计入未收口）· 空白 = 已收口

==============================================================================
⛔ 硬规矩：任何「收口/完成」结论前，先跑本脚本并贴出输出。
```

---

## 2. A / B / C / D 四桶（37 条逐条，无省略）

### 桶的定义（我实际使用的判据）

| 桶 | 判据 |
|---|---|
| **A 可当场收口** | 证据已在盘上，且该格**没有**任何未满足的阻断；只需 `_ledger_edit.py --set-lead` |
| **B 需要代码/数据改动** | 下一动作是代码、数据、文档或实验工作；含 **B-等条件 / B-等时间**（当前无可执行动作，条件达成后才动） |
| **C 需要用户裁决** | 下一动作**只能**由用户裁决或授权，agent 做了就是越权 |
| **D 其实早已收口 / 已不适用** | 对象已不存在或结论已被推翻，无需动作 |

**统计：A = 0 · B = 33 · C = 4 · D = 0。**

### 逐条

| # | 项 | 账本行 | 桶 | 阻断 / 下一动作（逐条引自该行末段） | 证据指针 |
|---|---|---|---|---|---|
| 01 | A135 | L165 | **C** | 等用户：`.env` 加密/权限方案（2026-11-05 W10 实测 icacls 与仓外相同）。备注：`market_data.db` 还原演练**已于 2026-11-05 03:09 做完**并 append（integrity_check=ok，行数 stock_daily 12,898,842），该行首标记仍是 ⏳ ⇒ **只差用户那半** | 账本 L165 末段 |
| 02 | A80 | L260 | **B-等时间** | 到期核查 2027-03-31（或 #6 数据侧解冻）；判据 = 重跑格内三条通路 | 账本 L260；另受审计否决票约束（见 §6） |
| 03 | A137 | L265 | **B-代码/数据** | 第 2 批（DEAD_EVIDENCE 另 37 条）逐条复核 + 第 3 层真引擎 cov 读数，**都还没开工** | 账本 L265 |
| 04 | A95 | L267 | **B-等条件** | 生产者需可用内存 > 5 GB。**本笔实测 `psutil`：avail = 1.17 GB / 15.69 GB（92.6% used）** ⇒ 条件不成立 | `python -c "import psutil;print(psutil.virtual_memory())"`；代码侧已修处 `src/agent/param_tuner.py:192` |
| 05 | A87 | L286 | **B-等时间** | 到期点 466 交易日（≈2028-08，超本仓日历上界 2026-12-31） | 账本 L286 |
| 06 | #24 | L2409 | **B-数据** | 等 team-lead（D2 线）`downstream_gate_W59.state=true` 的产物刷新 | `scripts/_cost_rerun_results.json`：`"state": false`, `false_due_to: ["capacity_min_amount_falsified(C13)"]` |
| 07 | #45 | L2450 | **B-等条件** | 覆盖增长（Q3d 带时分通路覆盖 15,540/86,984 = 17.87%）⇒ Q3d 仍 `not_computable` | `python -X utf8 scripts/pead_check_closure.py` ⇒ rc=0，`closure_verdict = blocked`（2026-11-02 现跑；产物运行前后逐字节相同 2,337 B） |
| 08 | #52 | L2462 | **C** | 用户 2026-11-05 已裁「现在不做」，登记为**解除 `FAST_TRACK_READ_ONLY` 时的前置条件** ⇒ 不是「等你答」，是「等一个未来的交易链路决定」 | `src/simulation/paper_broker.py:27 FAST_TRACK_READ_ONLY = True` |
| 09 | #53 | L2463 | **C** | 同上：等 `FAST_TRACK_READ_ONLY` 设回 False 才可判（现存判据是**空对象可满足**） | 账本 L2463；`docs/audit-staleness-20260925/D12-OUT-D2.md:38` |
| 10 | #951 | L2533 | **B-代码** | `_force_liquidate_hunter` 的 `available_qty or total_qty` 回退会造 T+1 幻觉卖出量 | **`src/agent/trading_daemon.py:2515`** `qty = int(pos.available_qty or pos.total_qty or 0)`（本笔 grep 复核仍在） |
| 11 | #954 | L2536 | **B-代码** | 主力控盘 conf 调整未写回 `sig` ⇒ 分级与仓位不一致 | **`src/agent/trading_daemon.py:3919-3935`**：`conf` 是局部量，`:3931 conf -= 0.10` / `:3933 conf += 0.05`，分级用 `conf`，**全文无 `sig["confidence"] = conf`**（本笔读完整段确认） |
| 12 | #955 | L2537 | **B-代码** | `_has_pending_buy` 无年龄过滤 ⇒ 未成交挂单永久阻塞重入 | **`src/agent/trading_daemon.py:3031`**，SQL `WHERE symbol=? AND portfolio=? AND status='pending' AND direction='BUY'` —— 无任何时间谓词 |
| 13 | #957 | L2539 | **B-代码** | 两处整手规则不一致 | **`src/simulation/execution_ledger.py:59 _lot_size`**（688→200，其余→100，**无北交所 100/100 的「股」与「元」之别**）vs **`src/simulation/constraints.py:281 get_board_lot_rule`**（返回 (200,1)/(100,1)/(100,100)）。本笔 grep 两处仍在 |
| 14 | #106 | L2560 | **B-等条件** | 等触发条件：`exec_positions` 出现北交所（920 开头）持仓。**本笔只读实测：exec_positions 共 10 行，920 前缀 = 0 行**（601×3 / 600×2 / 000×2 / 511 / 510 / 001） | `logs/tmp/_probe_db3_20261105.py`（`mode=ro`） |
| 15 | A133 | L2974 | **B-代码/运行** | 等 team-lead 排期：`_queue_n1rule_20261021.sh` 尚未跑 | 账本 L2974 |
| 16 | A140 | L2977 | **B-代码** | 0.0 占位守卫未上通路；浮点 `0.0` 能通过 `isinstance(p, (int, float))` | **`scripts/_apply_s37_cell_20261027.py:218`** `if not isinstance(p, (int, float)):`（本笔 grep 复核仍在） |
| 17 | A141 | L2978 | **B-代码** | 措辞禁令没有任何自动通路在守 | 账本 L2978 |
| 18 | A144 | L2981 | **B-实验** | 2026-11-03 回退后重做；现有只是既有臂普查读数 | 账本 L2981 |
| 19 | A145 | L2982 | **B-文档/口径** | 引用改口径未执行（须写「已有独立测量（单 seed、单量级）」） | 账本 L2982 |
| 20 | A146 | L2983 | **B-文档** | 报告件固定并报 906/837/86 未做 | 账本 L2983 |
| 21 | A147 | L2984 | **B-文档** | 判决行并报 ICC / design effect / 有效 n 未做 | 账本 L2984 |
| 22 | A149 | L2986 | **B-文档/代码** | 分桶互斥 + 不带该条款的对照列未做 | 账本 L2986 |
| 23 | A154 | L2991 | **B-文档** | 判据形状重写（域排除 + 计数单位=同段引用句）尚未做 ⇒ 改完才能判 | 账本 L2991 |
| 24 | A157 | L2994 | **B-实验** | 只动极性的**单变量题面臂**尚未设计 | 账本 L2994 |
| 25 | A158 | L2995 | **B-文档** | 判决句固定三句 + 并报义务未做 | 账本 L2995 |
| 26 | A159 | L2996 | **B-文档** | 观察池读数带「探索」标签 + 确认性预注册未做 | 账本 L2996 |
| 27 | A160 | L2997 | **B-实验/预注册** | v3 采纳三件套（改题面第 4 条 + 重新预注册 + 全臂重跑）；在此之前只许标「反事实」 | 账本 L2997 |
| 28 | A161 | L2998 | **B-文档** | 引用该轴必须并报两个数（13/14 · 8/14）未上通路 | 账本 L2998 |
| 29 | A177 | L3014 | **B-代码** | 等 team-lead 实现 Gate G 新用例（口径 2026-11-05 已定：追加行=描述首词∈固定白名单）。⚠ 加用例 = 新增闸 ⇒ 与 MECH_FROZEN 冲突，需先确认解冻范围 | `.githooks/pre-commit` Gate G（约 :694） |
| 30 | A179 | L3016 | **B-代码/实验** | 行内写「M1 待跑」，但盘上已有 M1/M2N1/M2N2 三份 finding；**M2 目标对比 / M3（GPU 排队）/ M4（影子部署）仍未做** ⇒ 不闭 | `docs/research/marathon-20261103/FINDING-MINUTE-V3-M1-20261105.md` 等三份；详见 §5-③ |
| 31 | W59 | L4082 | **B-等条件** | `exec_fills` 行数 ≥200 且 `slippage_bps` 非空 ≥200。**本笔只读实测：exec_fills = 0 行** | `logs/tmp/_probe_db3_20261105.py`；`scripts/_cost_rerun_results.json` |
| 32 | W10 | L4755 | **C** | 用户裁 `.env`（含密钥）要不要移出仓库/进密码管理器；且验收动作「在 `.githooks/pre-commit` 前置拦截」= **新增守卫 ⇒ MECH_FROZEN** | 账本 L4755；`tests/test_env_file_is_durable.py` 本笔跑过 **9 passed in 1.64s** |
| 33 | W26 | L4786 | **B-数据** | 改从日志判；判据 = 日志 400 响应体含「空 webhook」 | 账本 L4786 |
| 34 | W41 | L4796 | **B-代码** | PIT 前提 + 实施；判据 = `grep list_score_available_before` 命中 > 0 | 账本 L4796 |
| 35 | W57 | L4812 | **B-数据/普查** | ① 93 条族定位、③ 61 条三分法仍未做完（② 49 条已证伪族改判**已于 2026-11-05 获批**） | 账本 L4812 |
| 36 | W62 | L4815 | **B-代码** | ②③④ 三个产物写入 `generated_at`（同一命令）未做 | 账本 L4815 |
| 37 | W72 | L4825 | **B-等条件** | 起 ollama 或另找免费本地路；判据 = P2 出一次读数。**本笔实测：`curl 127.0.0.1:11434/api/tags` 空响应，`tasklist` 无 ollama.exe** ⇒ 条件仍不成立 | `curl -s -m 3 http://127.0.0.1:11434/api/tags`；`tasklist //FI "IMAGENAME eq ollama.exe"` |

---

## 3. A 桶实际改了哪些格 + 6 个闸的原始输出

### 3.1 改动：无

**A 桶 0 条 ⇒ 用 `scripts/_ledger_edit.py` 改了 0 格。**
`docs/backlog-master-20260917.md` 本笔**一个字节都没动**（未 `git add`，未 `_ledger_edit.py`，未手改）。

- 改前：`--open` ⇒ 630 项 / 已收口 461 / **未收口 37** / 无状态格 132
- 改后：同上（同一命令、同一份文件）

### 3.2 六个账本闸（定义取自 `.githooks/pre-commit:482-487` 的 `_lgrtests`）

```
tests/test_ledger_cell_counts.py
tests/test_no_wrongly_closed_items.py
tests/test_closed_rows_have_evidence.py
tests/test_ledger_status_marks_are_ambiguous.py
tests/test_backlog_no_duplicate_ids_within_section.py
tests/test_backlog_uid_is_unique.py
```

跑法：`python -X utf8 -m pytest -v <上面六个文件>`，rc = 0。原始输出：

```text
============================= test session starts =============================
platform win32 -- Python 3.11.9, pytest-9.1.1, pluggy-1.6.0 -- C:/Users/<USER>\venvs\train-qlora\Scripts\python.exe
cachedir: .pytest_cache
rootdir: C:/Users/<USER>\finagent
configfile: pyproject.toml
plugins: anyio-4.14.2, platformdirs-4.14.0
collecting ... collected 32 items

tests/test_ledger_cell_counts.py::test_ledger_has_no_new_split_rows PASSED [  3%]
tests/test_ledger_cell_counts.py::test_allowlist_is_not_stale PASSED     [  6%]
tests/test_ledger_cell_counts.py::test_lock_is_not_vacuous PASSED        [  9%]
tests/test_ledger_cell_counts.py::test_no_truncated_rows PASSED          [ 12%]
tests/test_ledger_cell_counts.py::test_no_spilled_rows PASSED            [ 15%]
tests/test_ledger_cell_counts.py::test_trunc_allowlist_is_not_stale PASSED [ 18%]
tests/test_ledger_cell_counts.py::test_spill_allowlist_is_not_stale PASSED [ 21%]
tests/test_ledger_cell_counts.py::test_not_todo_marks_are_lead_only PASSED [ 25%]
tests/test_no_wrongly_closed_items.py::test_census_is_not_vacuous PASSED [ 28%]
tests/test_no_wrongly_closed_items.py::test_no_new_wrongly_closed PASSED [ 31%]
tests/test_no_wrongly_closed_items.py::test_exception_table_is_not_stale PASSED [ 34%]
tests/test_no_wrongly_closed_items.py::test_guard_fails_on_known_bad PASSED [ 37%]
tests/test_no_wrongly_closed_items.py::test_calibration_samples_hold PASSED [ 40%]
tests/test_no_wrongly_closed_items.py::test_hash_ids_are_flagged_open_verbatim PASSED [ 43%]
tests/test_no_wrongly_closed_items.py::test_hash_ids_real_ledger_spotcheck SKIPPED [ 46%]
tests/test_no_wrongly_closed_items.py::test_hash_id_guard_fails_on_known_bad PASSED [ 50%]
tests/test_closed_rows_have_evidence.py::test_census_is_not_vacuous PASSED [ 53%]
tests/test_closed_rows_have_evidence.py::test_no_new_unverifiable_closures PASSED [ 56%]
tests/test_closed_rows_have_evidence.py::test_status_cell_relocation_invariants PASSED [ 59%]
tests/test_closed_rows_have_evidence.py::test_evidence_field_is_bidirectional PASSED [ 62%]
tests/test_closed_rows_have_evidence.py::test_guard_fails_on_known_bad PASSED [ 65%]
tests/test_closed_rows_have_evidence.py::test_calibrated_samples PASSED  [ 68%]
tests/test_ledger_status_marks_are_ambiguous.py::test_census_is_not_vacuous PASSED [ 71%]
tests/test_ledger_status_marks_are_ambiguous.py::test_ambiguous_marks_do_not_grow PASSED [ 75%]
tests/test_ledger_status_marks_are_ambiguous.py::test_guard_fails_on_known_bad PASSED [ 78%]
tests/test_ledger_status_marks_are_ambiguous.py::test_calibrated_samples PASSED [ 81%]
tests/test_backlog_no_duplicate_ids_within_section.py::test_no_NEW_duplicate_ids_within_a_section PASSED [ 84%]
tests/test_backlog_no_duplicate_ids_within_section.py::test_census_is_not_vacuous PASSED [ 87%]
tests/test_backlog_uid_is_unique.py::test_uid_guard_is_not_vacuous PASSED [ 90%]
tests/test_backlog_uid_is_unique.py::test_every_item_has_a_uid PASSED    [ 93%]
tests/test_backlog_uid_is_unique.py::test_uids_are_unique PASSED         [ 96%]
tests/test_backlog_uid_is_unique.py::test_uid_disambiguates_the_known_collisions PASSED [100%]

======================== 31 passed, 1 skipped in 6.86s ========================
```

⚠ 一处必须点明：`test_hash_ids_real_ledger_spotcheck SKIPPED`。**跳过 ≠ 通过** —— 该测自己的 docstring 逐字写着「本测**不是承重的** …… 承重的是夹具那条 `test_hash_ids_are_flagged_open_verbatim`」（后者 PASSED）。跳过原因：真账本里已没有开着的 `#` id。

---

## 4. 附：为什么 A 桶是 0（这不是「没查」，是「查了每条都还开着」）

37 条的**末段**，我逐条抽出来看过（`logs/tmp/_list_open_tails_20261105.py`），**每一条都带一句仍在成立的阻断**：

- 等用户裁决：A135、#52、#53、W10
- 等时间：A80（2027-03-31）、A87（≈2028-08）
- 等外部条件：A95（内存）、#45（覆盖）、#106（北交所持仓）、W59（成交行数）、W72（ollama）
- 未开工的工作：A137、A133、A140、A141、A144、A145、A146、A147、A149、A154、A157、A158、A159、A160、A161、A177、A179、W26、W41、W57、W62
- 别人排期：#24（team-lead D2 线）

**其中 15 条我在本笔重新落到了文件/行号或现跑命令上**（#951/#954/#955/#957/#106/#45/#24/W59/A140/A95/A179/W10/A135/W72 + 账本行的原样末段），其余 22 条**只读了账本原样文字**（标「未核」——见 §5）。

---

## 5. 我没能收口的、以及最不确定的三条

### 5.1 一条结构性的坏消息：**7 条被审计否决票锁住，任何人翻 ✅ 都会把闸打红**

`open ∩ vetoed = 7`：**A80、#24、#45、#52、#53、#106、W10**（`scripts/audit_actions_queue.py` 输出，`账本：开`）。

这 7 条**没有一条**在 `EXCEPTIONS` 里（本笔现算：`EXCEPTIONS n=122`，`open ∩ vetoed ∩ EXCEPTIONS = []`）。

⇒ 后果：即使某天证据齐了，把它们翻成 ✅ 会让 `test_no_new_wrongly_closed` **必红**，而补登例外需要**用户裁决**（brief 明令我不能改那张表）。
⇒ 这不是我这轮造成的，是**既有的结构性约束**；但它意味着这 7 条的实际收口路径是「先请用户批 EXCEPTIONS 例外，再翻格」，而不是「补一行状态」。

### 5.2 三个最不确定的判断

**① #106（数据路中低 6 项）—— 我只复核了「触发条件」，没复核 6 个子项各自现状。**
我实测的是 `exec_positions` 920 前缀 0 行（触发条件不成立）。但该行同时写着子项 ②③⑤「已修」、④「仍开」——**这四个「已修」我没有逐个复跑**。
⇒ 「本条仍开」这个结论，**锚在触发条件 + 账本自述**上，不是锚在六个子项全量复核上。

**② A95（`factor_env_map.run()` 跑不完）—— 我量的是内存，没跑那个生产者。**
本笔实测 avail = 1.17 GB（阈是 > 5 GB），所以「跑不了」这个结论有独立佐证；但**我没有真去跑 `python -m src.agent.factor_env_map` 确认它现在仍然失败**（那会是一次重活，且当时内存确实不够）。
⇒ 「条件不成立」是实测；「失败形态仍是当初那个」是转述。

**③ A179（分钟模型 v3）—— 状态格文字已过期，但我不敢据此动它。**
行内写「M1 待跑」，而盘上 `FINDING-MINUTE-V3-M1-20261105.md` / `-M2N1-` / `-M2N2-` 三份都在。我读了 M1 的头：方向面 0/42 通过预注册双闸，波动面 IC 0.72–0.85。
⇒ **但**：(a) 我**没有**核这三份 finding 是不是用冻结仪器产出的、M2 的目标对比是否已完成；(b) M3 要 GPU（当前被 P1 占满）、M4 是影子部署 ⇒ 本条**无论如何不闭**。
⇒ 正确动作是「append 一段证据订正」，而**那不属于 A 桶（不是收口）**，所以本笔没做。这是最接近「可以动一下」的一条，也是最容易被误读成「M1 没跑」的一条。

---

---

## 5.3 ✅ 复核（主 session，2026-11-05 14:0x 当场重跑）

本件的**承重主张**（§5.1 那 7 条）由我**独立重跑**，不是转述：

```
$ "C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe" -X utf8 logs/tmp/_gate_intersect_20261105.py
EXCEPTIONS n=122
open n=37
open ∩ vetoed = 7: ['A80', '24', '45', '52', '53', '106', 'W10']
of those in EXCEPTIONS: []
vetoed total n=182
```

⇒ 三个数与 §5.1 **逐字一致** ✅。

**裁决：⛔ 不翻这 7 条。**
理由不是「怕闸红」，是 `/goal` 十条红线的第 8 条：**未过闸不得包装为通过**。
这 7 条各自的阻断（等用户 / 等时间 / 等条件）**仍然成立** ⇒ 把它们翻成 ✅ 就是把「没过」写成「过了」。
⇒ 正确路径仍是 §5.1 写的「先由用户批 EXCEPTIONS 例外，且**只有当阻断真的解除时**才翻格」。
⚠ 本条**不是**「等一张纸」，是**等阻断解除**。

---

## 6. 可复跑命令清单（本笔用过的全部现跑证据）

```bash
# 1) 基线
C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe -X utf8 scripts/backlog_status.py --open

# 2) 37 条的末段阻断句 + 账本行号
python -X utf8 logs/tmp/_list_open_tails_20261105.py
python -X utf8 logs/tmp/_uid_lines_20261105.py

# 3) open ∩ 审计否决票 ∩ EXCEPTIONS
python -X utf8 logs/tmp/_gate_intersect_20261105.py

# 4) 只读库探针（106 / W59）
python -X utf8 logs/tmp/_probe_db3_20261105.py

# 5) 内存（A95）
python -c "import psutil;m=psutil.virtual_memory();print(m.available/2**30, m.total/2**30)"

# 6) ollama（W72）
curl -s -m 3 http://127.0.0.1:11434/api/tags ; tasklist //FI "IMAGENAME eq ollama.exe"

# 7) PEAD 闭行判据（#45）
python -X utf8 scripts/pead_check_closure.py

# 8) 六个账本闸
python -X utf8 -m pytest -v tests/test_ledger_cell_counts.py tests/test_no_wrongly_closed_items.py \
  tests/test_closed_rows_have_evidence.py tests/test_ledger_status_marks_are_ambiguous.py \
  tests/test_backlog_no_duplicate_ids_within_section.py tests/test_backlog_uid_is_unique.py
```

**本笔新增/修改的文件（全部在 `logs/tmp/` 与本文档）：**
- `docs/research/marathon-20261103/AUDIT-BACKLOG-CLOSING-20261105.md`（本文）
- `logs/tmp/_open_baseline_20261105.txt`、`_gates_baseline_20261105.txt`
- `logs/tmp/_list_open_20261105.py`、`_list_open_tails_20261105.py`、`_uid_lines_20261105.py`、`_gate_intersect_20261105.py`、`_probe_db3_20261105.py`、`_row106.txt`

**未修改**：`docs/backlog-master-20260917.md`、`tests/**`、`src/**`、`scripts/**`、任何冻结件。

---

## 7. 共享工作树说明（防止把别人的在飞改动读成本笔的）

`git status --porcelain` 在本仓**现在**会列出多项 `M`（含 `docs/backlog-master-20260917.md`、`.githooks/pre-commit`、`evals/run.py`、`scripts/_ledger_edit.py` 等）。
**这些都不是本笔改的。** 判据是时间戳，不是自述：

| 文件 | mtime | 本笔第一个写盘动作 |
|---|---|---|
| `docs/backlog-master-20260917.md` | **2026-11-05 13:11:48** | `logs/tmp/_open_baseline_20261105.txt` = **13:40:18** |
| `.githooks/pre-commit` | 2026-11-01 13:22 | 同上 |
| `evals/run.py` | 2026-10-23 13:01 | 同上 |
| `scripts/_ledger_edit.py` | 2026-10-31 03:03 | 同上 |

⇒ 账本的 mtime **早于**本笔任何写盘动作 28 分钟；且本笔开工与收工两次跑 `--open` 的头部**逐字相同**（`已收口 461 / 未收口 37 / 无状态格 132`，`覆盖闭合 ✓`）。
⇒ 本笔**没有**改账本、没有 `git add`、没有 commit。
