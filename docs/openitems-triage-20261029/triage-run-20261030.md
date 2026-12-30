# 未收口条 · 全量盘点 2026-10-30（支线①）

> 只读盘点。本文件之外**只**动了三处，其余⛔未改：① 新增 `patches-20261030/`（T4.diff + PATCHES-INDEX.md，未落地）；② 修 `logs/tmp/_ct/tr_probe_fs_20261030.py` 的两处路径；③ 本文件自身的分类/读数订正。
> ⛔未改账本、⛔未改 `src/**`、⛔未写库、⛔未碰期货、⛔未开 GPU、⛔未 commit。账本编辑未发生 ⇒ 6 道账本闸本轮不需要跑。

## 0. 分母与口径

| 项 | 值 | 怎么得到 |
|---|---|---|
| 总项 | 578 | `python -X utf8 scripts/backlog_status.py --open` 首行；另经 `backlog_status.parse()` 复算 total=578 |
| 未收口 | 93 | 同上；parse() 复算 open=93（= `not it['done']`） |
| 其中唯一 ID | 92 | `#163` 在「十七」「十八」两节各登记一行，parse() 计 2 行 |
| 无状态格 | 132 | parse() 复算 no_status_cell=132（A93 待裁的语义面） |
| 本轮实测覆盖 | 92 / 93 | 缺 `14`：期货内容，红线①不碰，未测（⛔不把「未测」写成「已闭」） |

- 「仍开着」判据：账本仍列在 93 内 **且** 只读实测其自身判据仍不成立（或该条自述无判据）。
- 「已收口」判据：只读实测其判据成立 **且** 审计否决面不拦。本轮该数 = **0**（见 §2）。
- 原始输出（可复跑）：`logs/tmp/_ct/out_db_20261030.txt`、`out_probe2_20261030.txt`、`out_probe3_20261030.txt`、`out_fs_20261030.txt`、`out_audit_20261030.txt`；条目状态格快照 `logs/tmp/_ct/tr_cells_20261030.json`（93 行）。
- 解释器：pytest 两处用 Python 3.11（3.14 无 pytest 模块，rc=1 `No module named pytest`）；其余用 3.14.6。
- 审计覆盖：`tr_audit_scan` 实测 74 / 93 条在审计 JSON 里出现过，`action` 只出现 `None / keep / update_cell`，**无一条 action=close**。

## 1. 逐条（93 行）

| ID | 一句话 | 还开着吗（实测命令 + 关键输出） | 类 | 根因（一句） | 最小修复 | 风险 | 谁该动 |
|---|---|---|---|---|---|---|---|
| 6 | 前向影子实现 | `ls src/agent/*shadow*`→仅 forward_shadow_gate.py；`SELECT name FROM sqlite_master WHERE name LIKE '%shadow%'`→0 表；src 消费者 grep→0；格尾自述「⛔ 不主张本行可闭」 | B | 只有闸，没有影子表与写者，前向样本从未产生 | 建 shadow 表+每交易日写 1 条；判据=连续 5 交易日行数>0 且 1 处生产消费 | 中：新增表与写者 | 主线 |
| A3 | #103 接线步骤 3 未做 | 格内实测 payload_json：`json_valid` 严格口径失败 400,074 / 759,976（52.6%），Python `json.loads` 失败 0；步骤 3「重跑基本面因子」无产物 | C | NaN 口径未裁，且步骤 3 属改因子口径的研究决定 | 先三选一裁口径（allow_nan=False / 只接 Python 解析 / 维持现状），再跑步骤 3 | 高：改因子结论 | 用户 |
| A8 | #62/#63+6 项（已授权 3 前置） | schtasks FinAgent_Backup 10-30 15:30 rc=0；backup_task.bat 只有 1 处 PT2H 注释、无分钟备份实现；审计 verdict 同时含 ALREADY_DONE 与 STILL_OPEN | C | 授权对象是运维序列（dry-run→重启分钟抢拉），序列未执行 | 按格内 3 前置顺序执行 dry-run 并留输出；⛔ 不动在跑进程 | 高：涉及重启采集 | 用户 |
| A109 | 无「提交前必须全套绿」强制 | `.githooks/pre-commit` 实测只有分组 pytest（:242 `$_grtests`）与 6 道账本闸（:481-486）；无全家桶入口 | C | 流程决定，且新增强制门=新机制（MECH_FROZEN） | 方案 A 扩 pre-commit；方案 B 仅文档约定+人工 checklist | 中：拖慢提交 | 用户 |
| A56 | verify-honest-eval 核验判决 | 格内 closed_signal 6 处但均指子结论；无到期复跑输出 | C | 外部论文核验结论待采纳 | 出「可采纳/不采纳」两栏供打钩 | 低 | 用户 |
| A57 | 时间门禁核验 | 格内「待裁」4 处；设计档 v7 §4.3 三值定稿在案 | C | 是否按 v7 三值落地未裁 | 二选一裁决后写预注册 | 中 | 用户 |
| A20 | defect_claim_gate 三盲区 | 格内①自述「无 pytest 回归锁」，但实测 `pytest tests/test_defect_claim_gate.py test_defect_gate_negation.py test_defect_gate_records_allowed_samples.py -q`→**34 passed**（①已不再成立） | C | 三个盲区中②③仍需改钩子 | 把②③各写成失败夹具，再谈改钩子 | 中 | 用户 |
| A43 | master 落后/169 提交在侧枝 | `git branch`→`* develop` + `master`；`git rev-list master..nightly/20260922-fixes`→rc=128 分支不存在；HEAD=develop | C | 账本写的分支名与现仓不符；迁移/合分支是共享树写操作 | 先重定权威分支，再决定迁不迁 | 高：共享工作树 | 用户 |
| A41 | 性质断言缺复验日 | `scripts/_scan_nature_claims.py` 存在；格内自述精度 25%；今日 github.com 200 / 2.34s（与 09-23、09-29 三个读数） | B | 记忆/文档里的性质断言无复验日 | 给扫描命中行加（复验日+判据）；写入面在 memory/ 需授权 | 低 | 主线 |
| A134 | MFAST #11 立项条 | 格 len=71，只有「⏳ 立项条」，无判据 | C | 立项请求未裁 | 用户裁是否立项（会令分母 +1） | 低 | 用户 |
| A38 | LLM 从决策后移到决策前 | 格内「待裁」3 处；相关开关在 `orchestrator.py:88` | C | 架构建议待裁 | 给 A/B 两案成本与风险表 | 中 | 用户 |
| A26 | ai_select 默认关闭 | 实测 `orchestrator.py:88 AI_SELECT_ENABLED = True`（与「默认关闭」描述相反）；格内 user 7 处 | C | 开关现状与账本描述冲突，先确认哪份是真相 | 读 kill switch 注释+运行时配置，确认后改格或改码 | 中 | 用户 |
| A27 | 词表闸分不清断言/引用 | `ls tests`→无词表闸测试文件；格内判据 15 处 | C | 闸的语义边界未定义 | 造 20 条已标注样本量 precision | 低 | 主线 |
| A31 | 记忆库孤儿 | 记忆目录 657 文件；MEMORY.md 18,688 B；按文件名比对孤儿 450 | C | 无索引/无回收，孤儿单调累积（准则 13） | 建「名字→索引」对账，只报不删 | 中：删不可逆 | 用户 |
| A24 | selfcheck 只查 tag 不查 Release | `gh auth status`→`You are not logged into any GitHub hosts`（与原条同因：无凭证） | C | 需要 PAT（外部/凭证动作） | 登录 gh 后跑 selfcheck[6] | 中：凭证 | 用户 |
| A62 | sigma_eta 不可点识别 | `grep -rn sigma_eta`→src 赋值 0 处、tests 4 处 | C | 因子只在测试里，无生产入口 | 明确去留（删或接） | 中 | 用户 |
| A52 | A38/A26 裁决材料 | 格 len=13,071、判据 30 处；格内自述①②已复核、③④⑤未复拉 | C | 外部材料未收敛 | 先复拉③④⑤，再裁 | 低 | 用户 |
| A53 | #354/#352 外部学习答案 | 格内 closed_signal 2 处、判据 13 处，无落地记录 | C | 采纳与否未裁 | 逐条打钩 | 低 | 用户 |
| A80 | N2 覆盖率地板审查条款到期 | 格内判据 16 处；无到期复跑输出 | C | 审查条款到期需人裁是否续期 | 跑一次地板并出数，附续期选项 | 低 | 用户 |
| A79 | 「全集」为假 + 漏页 | 格内「待裁」6 处 | C | 筛选口径被叫成全集，口径未定 | 先定义「全集」= 哪个 glob/表，再重跑 | 低 | 用户 |
| A93 | 出处格写字会翻转收口判定 | parse() 实测 no_status_cell=132 / 578；格内「待裁」2 处 | C | 「无状态格」对 open 的含义未裁 | 裁四值语义（unknown 是否算 open） | 高：影响全部计数 | 用户 |
| A95 | factor_env_map.run() 跑不完 | 格内静态定位：`_backtest_factor` 每因子新建 FactorBacktester、`_data` 缓存挂实例⇒44 次全表载入；本笔未复跑 | B | 缓存实例级，冷启动 44 次全表载入 | 把 `_data` 缓存提为模块级/跨实例 | 中：7-8GB 内存 | 主线 |
| A132 | 998 行无 amount 分母 | DB 实测 amount>0 缺失 998 行；五列全空 996 行；格 len=183 无判据 | C | 处置口径未裁（删/补/排除） | 三选一裁决 | 中：写库 | 用户 |
| A107 | 守卫看的量≠被除的数 | `sim_trades` 342 行；`SUM(amount IS NULL)/SUM(quantity IS NULL)`=0/0；schema NOT NULL 结构性排除 | C | 唯一张开通路=换列/换表；与 #127 同批裁 | 改守卫为显式 NULL 分支（一行） | 低 | 用户 |
| A88 | MinBTL 输入端无实现 | 设计档 395 行；§五（≥:251）实测无 DSR 输入端判据，MinBTL 仅 :318 一处 | C | 档内⑥「§五缺口径⇒关」与用户选的 (b) 冲突 | 用户裁：按 (b) 关，或补口径 | 中 | 用户 |
| A87 | 466 交易日到期点 | 格内判据 17 处；到期提醒寄居 A57 | C | 到期核查需人执行 | 到期日跑一次并留输出 | 低 | 用户 |
| A86 | 教训落到机制（id 形状） | 账本实测 578 行 / 484 唯一 id / 44 个重复 id / 138 重复行 | C | 无自动检查 id 形状的机制 | 6 闸可加一条 dup 检查（=新机制，冻结中） | 中 | 用户 |
| A71 | accrual_bs 三栏增量与边界 | `generated_factors/accrual_neut.json` 存在，mtime 2026-10-06 11:20、2,542 B；审计 action=keep、k_rules=[K8] | C | 复核结论在案但账本继续跟踪（审计 veto） | 用户裁定结案并加 EXCEPTIONS | 中：翻 done 会被闸拦 | 用户 |
| A70 | accrual_bs 三栏分析 | 10-16 用户已解冻两件设计项；机制未改（weights 仍 {-1,0,1} 契约、`_backtest_series` 单支） | C | 解冻≠实现，两件各需预注册 | 立预注册后实现权重格/做空形态 | 中 | 用户 |
| A68 | 单因子 FAIL 写成 dead | 格内逐字「⛔ 本条不收口」，无实质完成陈述 | C | 只有待办登记+复核指针，无完成判据 | 补一条可复跑判据（禁止把 FAIL 写成 dead） | 低 | 主线 |
| A66 | 09-24 未挂项汇总 | 格 len=829，closed_signal 2 处（均指汇总动作本身） | C | 汇总完成，但其中未挂项未逐条建行 | 列未挂项并逐条建档 | 低 | 主线 |
| A114 | 自查：作用域在对话里写宽 | 格 len=1,925、判据 7 处；格内自述「没有外部来源能挡住」 | C | 写作纪律，非代码 | 结论加「作用域」字段模板 | 低 | 主线 |
| A118 | 09-27 定期自查两条违反 | 格 len=9,497、判据 20 处、「待裁」3 处 | C | 两条违反的处置未裁 | 逐条给处置（已改/待改） | 低 | 用户 |
| N5 | factor-environment-map 停更+零消费者 | `ls -l docs/factor-environment-map.json`→mtime 2026-10-17 14:33、297,989 B；`grep 文件名/JSON_PATH` 在生产者之外 **0 命中** | B | 生产者跑不完（A95）+零消费者 | 先修 A95 缓存；再裁产物去留（删/接消费） | 低 | 主线 |
| N6 | `or 0` 家族 597 处 | `grep -c "\bor 0\b"` src 293 处（原条 597 为含 tests 口径） | B | 缺省 0 把缺失当合法值 | 逐文件标允许/禁止，先做 pipeline.py:281-286 | 低 | 主线 |
| U4 | 资金流通道（原「全死」） | money_flow 日更约 5,193 行（10-30）；`get_flow_by_codes` 定义 1 处+判据脚本 1 处、daemon 调用 0 | B | 批量 ulist.np/get 已实现但未接 daemon | 接进 tick；判据 `verify_money_flow_scaling` | 中 | 主线 |
| U8 | announcement_parser 空响应 | `apocdata_announcements` 8,597 行；解析器 60 处引用；2/37 空响应无重试 | C | 空响应被当失败终态 | 加一次重试+空响应单列计数 | 低 | 用户 |
| H2 | web_server.py:1191 守护未扫描（**已落地**） | 实测 :1298 `TRADING_SCAN_GRACE_S=600` / :1301 `daemon_unscanned_is_abnormal` / :1496 `score -= 15`；`trading_daemon.py:538` 注释逐字点名 `T-5/H2/#35` | C | 代码已按符号重写并接线；剩账本状态格未改（审计 veto 面见 §2） | 用户/主线改格 | 低 | 用户 |
| O4 | ConceptBoard 打断记 rc=0 | schtasks 10-29 23:30 rc=0；`_concept_board_progress` MAX(updated_at)=2026-09-13（36 天未更新） | B | rc 不代表业务完成，进度表停更 | 把「进度表已更新」作为完成判据 | 中：改计划任务 | 主线 |
| T4 | `pf._session.commit()` 在 sqlite 路径 AttributeError | `portfolio.py:88-131` sqlite 分支 :131 return，:133 才建 `_session`；`trading_daemon.py:2211` 仍调用 `pf._session.commit()` | B | sqlite 分支不建 `_session` | 调用前判 `_use_sqlite3`/hasattr，或统一走 sqlite commit | 低 | 主线 |
| T7 | 宽度恐慌恒触发并锁存 | `pytest tests/test_t7_*.py -q`→21 passed；10-30 日志 `panic_mode=True n_days=3 up_ratio=0.183`（当日合法）；10-26..10-29 均 False | C | 机制已修+测试绿，结案动作 `close_admit.py --probe` 归用户 | 用户执行该 probe 后改格 | 低 | 用户 |
| 1 | factor_pnl 活/复发 | factor_pnl 10-30=10 行、10-29=12 行（近日稳定）；09-24 整场失败无新收口证据 | B | 互斥覆盖/整场失败根因未收口 | 复跑 09-24 同参失败样本并留输出 | 中 | 主线 |
| 2 | #352 挖矿第 0 层输入扩充 | 格 len=755，user 1 处，无清单 | C | 研究方向待裁 | 先定义第 0 层输入清单 | 中 | 用户 |
| 4 | factor_registry seed 自动同步 | `seed()` 仅 `factor_registry.py:617` CLI 调用；scheduler 无 seed 接线 | B | 只有 CLI，无自动同步 | 加每日 seed 或在 scheduler 调 | 低 | 主线 |
| 14 | 期货分钟线无人消费 | ⛔ 未测：红线①（不碰期货相关内容） | — | 未测 | 转期货线 owner | — | 期货线 |
| 16 | 观察表 cadence | 14 张观察表最新日期：policy_events 2026-10-19、plate_boom 10-28、其余 10-30 | B | cadence 未逐表定义 | 逐表写 cadence 并加 freshness 判据 | 低 | 主线 |
| 17 | pre_gate_signals 量骤降 | 末个有数据日 10-29=701 行（原条判据当日≥40）；09-16=67 已过期 | C | 常驻哨兵，不因一次恢复而闭 | 保持哨兵，按到期日复量 | 低 | 用户 |
| 24 | 成本口径 B/C 未重跑 | `reverify_cost.py` 与 `_cost_rerun_results.json` 都在；`downstream_gate_W59` 仍 False | C | 卡 W59 前置 C13（容量阈值被证伪） | 等 C13 重估 | 中 | 用户 |
| 27 | `_fix_366_split_field` 教训未沉淀 | 格内「待裁」4 处；无代码签名校验工具 | C | 长跑脚本无签名机制 | 设计签名格式（=新机制，冻结） | 中 | 用户 |
| 35 | 守护未扫描（开盘固定 −15）（**已落地**） | 同 H2：`trading_daemon.py:538` 注释点名 `T-5/H2/#35`、`:550` 维护 `status_since`；回归 `tests/test_daemon_unscanned_has_a_duration_dimension.py` 在 | C | 同 H2（代码已落，剩账本格） | 同 H2 | 低 | 用户 |
| 40 | 概念采集打断记 rc=0 | 同 O4：进度表 09-13 停更、任务 rc=0 | B | 同 O4 | 同 O4 | 中 | 主线 |
| 42 | valuation 回补 | 相关表 10-30=50 行，10-23..10-30 每日 50 行 | B | 回补在跑但覆盖未验收 | 出覆盖率报表（分母=stock_daily） | 低 | 主线 |
| 45 | PEAD 补 ann_date 后重测 | finance_pit 有 pub_date（rows=759,976、NULL=0）无 ann_date；Q3d 覆盖 15,540/86,984=17.87% | C | 等覆盖增长（毫秒发布时刻自 2025-07-01 才可得） | 到期复量覆盖率 | 低 | 用户 |
| 52 | 挂单无过期机制 | `sim_orders` status 仅 FILLED 336 / REJECTED 588、0 pending；无 expire 列；visibility test 2 passed | C | 隐患被 FAST_TRACK_READ_ONLY 默认挡着；作废策略改交易行为 | 用户裁「有年龄上限的保留策略」 | 中 | 用户 |
| 53 | sim_trades 净额≠0 但无持仓 | sim_trades 342 行、83 符号、按符号净额非零 0、无持仓 0（原条「26 只」今日不复现） | C | 原描述与今日数据不符；审计 UNDECIDABLE | 复核 26 只名单或作废旧结论 | 低 | 用户 |
| 55 | 新闻无实体映射 | `news_articles` 列里无实体列；`entity_tables`=0 | C | 词典缺口，需建映射层（新机制） | 轻量词典+落表 | 中 | 用户 |
| 56 | 鳄鱼 5 笔 BUY 未回测次日收益 | portfolio_2 BUY 合计 82 笔，最近 2026-08-26 | C | 研究任务未排期 | 取 5 笔（或全 82 笔）跑次日收益 | 低 | 用户 |
| 57 | 猎豹全宇宙扫描未测（**已落地**） | `src/replay/universe.py:16` 逐字「2026-10-06 —— 补轮转【已实现】（账本 57）」；`:210/:215/:220/:334` 四函数在；`tests/test_replay_rotation_parity.py` 在；缺的是跑 replay 产物 | C | 代码已补轮转（默认关闭，显式传 `decision_time` 才启用）；缺跑数与账本格 | 跑一轮 replay 并留产物 | 高：回测口径 | 用户 |
| 60 | gh CLI 未认证 | `gh auth status`→not logged in | C | 无 PAT | 用户提供/登录 | 中：凭证 | 用户 |
| 77 | 盘后窗口无上界（**已落地**） | `watchdog.bat:65/78/87` 三处调 `:post_market_guard`（`:179` 定义）；`web_server.py:1735 _post_market_running_since`、`:1760 POST_MARKET_TTL`（2026-09-27 #150） | C | 标志已有上界 + 三条重启路都检查；剩账本格 | 改格；并写明 `_post_market_running_since is None` 时仍保守返回 True | 低 | 用户 |
| 95 | 交易路中低 7 项 | 复算（status+evidence）：len=3,716 / 判据 9 处；7 个子项无逐项回归 | B | 多项 fail-open/docstring 反 | 逐项最小修法+回归 | 中 | 主线 |
| 127 | 读状态失败⇒静默默认值（类级） | 复算：`json.loads` src **81** 行（含 `json.load(` 时 124）/ scripts 970 行；只修 2 处 | B | 类级缺陷未普查 | 先跑普查脚本列候选，再逐条修 | 高 | 主线 |
| 103 | fund_holdings 无公告日 | 表列实测无 ann_date（只有 quarter/created_at） | C | 设计约束，共识池用法定截止日 | 裁口径（法定截止日/unknown） | 中 | 用户 |
| 106 | 数据路中低 6 项 | 复算（status+evidence）：len=53,495 / 判据 60 处；6 子项 | B | 6 个独立缺陷 | 逐项最小修法 | 中 | 主线 |
| 115 | 阈值漂移需回归样例 | `pytest tests/test_threshold_drift_guard.py -q`→10 passed；首标记=⬜（语义未定义） | C | ⬜ 标记语义未定义，无法判完成 | 先裁 ⬜ 语义，再决定是否关 | 低 | 用户 |
| 123 | 死/重复脚本 | 实测 `ls scripts/*backfill*.py` 计数 = **33**、money_flow 11 个写入方、readiness 0 个 | B | 脚本重复无回收 | 列清单+标 owner+删/合 | 中：删除 | 主线 |
| #163 | 简报路径 LLM 失败 33%（十七节） | daily_briefings 近 12 条中正文<200 字 = 4 条 | B | 空响应无重试/降级 | 加重试+失败落表 | 中 | 主线 |
| A131 | LLM 调用点缺 task= | llm 调用近 500 条 task IS NULL=166（33%）；全表 7,172/10,183（70%） | B | 调用点未传 task | 客户端入口补默认 task=caller | 低 | 主线 |
| A133 | MC-4 四端未收口 | 格内 4 端未收口；训练/评测需 GPU（红线⑤） | C | 需 GPU，当前串行训练中 | 冻结至 GPU 空闲后再评 | 高：GPU | 用户 |
| #163 | 同一对象在十八节重复登记 | 账本中以 #163 开头的表格行实测 = 2 | C | 同一 id 两节各记一次 | 合并两行或标重复 | 低 | 用户 |
| #80 | scheduler 缺存活探针（**已落地**） | `web_server.py:1369` 消费 `loop_stuck`、`:1374` 消费 `missing_today`（来源 `scheduler.py:1185/1187`；`is_loop_stuck` 定义 :1001） | C | 健康面已接线；剩「是否要独立告警」待裁 | 用户裁是否加独立告警（=新机制，冻结） | 低 | 用户 |
| #199 | 多 watchdog 并存 | Python 3.11 + psutil 实测 watchdog 进程=1（cmd /c watchdog.bat，19.62h） | B | PID 归属修法未做（防的是并存，今日恰好=1） | 按格内修法实现 PID 归属+喂靶 | 中 | 主线 |
| #201 | is_st 从不填充 | `stocks.is_st` 分布 NULL 939 / 0 7,724 / 1 = 0 | C | 列从不填充，多处 ST 判定为死闸 | 填列或改用 ST 名单 | 高：写数据 | 用户 |
| #202 | minute_bars.timestamp 两种格式 | 16 位 9,363,464 行 / 19 位 11,704,432 行；同分钟双格式 778,222 | C | 活写者写无秒形 | 统一格式+迁移（写生产库） | 高 | 用户 |
| #207 | 自查：时刻写没量过 | 格 len=4,176、判据 26 处（记录类） | C | 写作纪律 | 落到「时刻同命令读」模板 | 低 | 主线 |
| #208 | 自查：重复写 2055 passed | 格 len=2,330、判据 10 处 | C | 汇报口径 | 汇报前复跑 | 低 | 主线 |
| #209 | 自查：文本进 shell | 格 len=224，仅提醒 | C | 操作纪律 | 无代码动作 | 低 | 主线 |
| #210 | 机制优化无做完判据 | 格 len=3,900、判据 14 处 | C | 优化类缺 stop_when | 写 stop_when（准则 30） | 低 | 用户 |
| #211 | 会话注入机制量 | check_pending 92,465 + backlog_status 42,751 + MECH-FROZEN 29,861 = 165,077 B | C | 注入面无预算 | 裁注入预算与分层 | 中 | 用户 |
| #170 | resurrection registry 键漂移 | JSON factors 32 键；DEAD_EVIDENCE 28；差集 JSON−DEAD=5、DEAD−JSON=1 | C | 键集漂移，需写库/迁移 | 给 `dead_factors()` 只读变体 | 中 | 用户 |
| K3 | 滚动优选+众数投票 | `src/agent/rolling_selection.py` 存在（4 处自述），无回测结果落表 | C | 候选待检验 | 跑横截面增量检验 | 中 | 用户 |
| W59 | 成本/容量附条件 | `composite_definer._PREMISES_OK = False`（:55）；`conditions_of` 恒 deployable False | C | 前提 C13 容量阈值被证伪 | 等 C13 重估 | 中 | 用户 |
| W9 | is_analyzed 写者坏 | news_articles is_analyzed=1 仅 1,739 行；`mark_analyzed` 定义 1 处、零调用者 | C | 列冗余，真身=EXISTS(news_sentiments)；归属 #160 | 等 #160 裁 DROP | 中 | 用户 |
| W10 | git clean -X 会删 .env | `.gitignore:61 .env`；`git rev-list --all --objects` 查 `.env` = 0 命中 | B | 无保护路径，clean -X 可删 | .env 移仓外或加保护+备份 | 中 | 主线 |
| W29 | stock_daily_qfq 静默缺行 | `_check_qfq_completeness.py --days 3` rc=0：10-30 5,985/6,932=0.8634 FAIL 1/3；10-29、10-28 均 1.0000 | B | 当日 qfq 行缺约 947 只 | 查当日 qfq 写入路径并补 | 中 | 主线 |
| W26 | W24 三条补正 | 格 len=2,814、判据 4 处 | C | 记录类补正 | 逐条确认已改 | 低 | 主线 |
| W41 | A54 E-1 Step 3.5 口径 | 审计 verdict=needs_user | C | 需用户点名 | 用户裁 | 中 | 用户 |
| W42 | A54 E-2 #352 29 条字段 | 审计 verdict=needs_user | C | 需用户点名 | 用户裁 | 中 | 用户 |
| W45 | A72 子项 16:25 无 daemon 线程 | 格 len=9,258、判据 18 处 | C | A72 已改判记录，子项未标 | 复核子项并标 ✅/开 | 低 | 主线 |
| W50 | attrs source/adjust 少人读 | 写 5 处；`.attrs.get(` 实测 **4** 处（baostock:707 / sina:1568,1602 / source_chain:132 在 docstring）⇒ 原「读 0 处」不成立 | B | 标记回读只在写入方内部，下游消费者 0 | 用户裁：消费点显式读 vs 删标记 | 低 | 用户 |
| W57 | P3 普查 48/212 已证伪 | 格内自标「转述、未独立复算」 | C | 普查结论未复算 | 抽 10 条复算 | 低 | 用户 |
| W62 | 自查：时刻超前 15–25 分 | 格 len=786、判据 2 处 | C | 记录类 | 无 | 低 | 主线 |
| W72 | llm-distill 四条预测到期 | `TCP 127.0.0.1:11434`→CLOSED TimeoutError（ollama 未运行） | C | 3/4 预测卡在同一前提 | 启动 ollama 后复跑 | 中：服务启动 | 用户 |

## 2. 已收口但没标（白捡的分母）

**整条可白捡 = 0 条。** 下列 6 条是「有一半实测已闭、另一半仍开」的部分态，⛔ 不许当整条已闭（准则 29：判据粒度不得粗于事实粒度）：

| ID | 已实测闭掉的那一半 | 仍开的那一半 | 为什么不直接改格 |
|---|---|---|---|
| A71 | 三栏复核已完成（accrual_neut.json 2026-10-06 11:20、2,542 B；格内 10-06 记复核完成） | 审计 `action=keep`、`k_rules=[K8]`，继续跟踪 | 翻 done 会被 `test_no_wrongly_closed_items.py` 的 veto/EXCEPTIONS 面拦（读码结论，未喂靶）；审计自述仍在跟踪 ⇒ 归用户 |
| T7 | 宽度窗口机制已修、21 tests passed、10-30 日志行在 | 结案动作 `close_admit.py --probe` 归用户 | 格内逐字把该动作归用户 ⇒ 不是零风险记录动作 |
| A20 | ①「无 pytest 回归锁」已不成立：3 个测试文件 34 passed | ②③ 两个盲区仍在 | 只有 1/3 闭 |
| #199 | 「并存」半：今日实测 watchdog=1（19.62h） | 「把心跳启发式换成 PID 归属」未做 | 修法未落地；今日=1 可能只是默认态挡着（准则 20） |
| 17 | 「骤降」半：10-29=701 行 > 判据 40；09-16=67 已过期 | 常驻哨兵，格内逐字「不因一次恢复而闭」 | 格自己禁止因一次恢复而闭 |
| N5 | 「停更」半：json 已更新到 2026-10-17 14:33 | 零消费者（生产者外 grep 0 命中）+ 生产者跑不完 | 只剩半条 |
| H2 | 「守护扫错目标」半：已按符号重写并接线（`web_server.py:1298/1301/1496`） | 账本状态格未改 | 代码已落；改格是账本动作 |
| 35 | 同 H2：`trading_daemon.py:538` 注释点名 `T-5/H2/#35`、`:550` 维护 `status_since` | 账本状态格未改 | 代码已落 |
| 57 | 「固定池」半：`universe.py:16` 逐字「2026-10-06 补轮转已实现」，四函数 + parity 测试在 | 未跑 replay 产物 | 机制已落，缺跑数 |
| 77 | 「无上界」半：`POST_MARKET_TTL`（09-27 #150）+ watchdog 三处 guard 都在 | 账本状态格未改；`running_since is None` 时仍保守返回 True | 代码已落 |
| #80 | 「心跳没被消费」半：`web_server.py:1369/1374` 已消费 `loop_stuck`/`missing_today` | 是否要独立告警未裁 | 健康面已接线 |

另有一条**不是收口**的重复登记：`#163` 在「十七」「十八」两节各一行（账本实测 2 行）⇒ 并成一行会让总数 578→577，但那是**账本结构动作**，需用户点头。

## 3. 分类计数（与 §1 表逐行对齐）

- A 类（零风险记录订正）：**0** 条 —— 理由：74/93 有审计记录，`action` 只出现 keep/update_cell，**无一条 close**；有 keep 的条目翻 done 会被账本闸否决面拦；其余条目均带「待裁/等条件/需授权」或本身就是研究/机制决定。
- B 类（代码改动，可只读验证）：**23** 条。
- C 类（需用户裁决或不可逆）：**69** 条。
- 未测（红线①）：**1** 条（`14` 期货）。
- 合计 23 + 69 + 1 = 93。
- ⚠ 本轮订正：H2 / 35 / 57 / 77 / #80 原记 B，复核为**代码已落地** ⇒ 移入 C（改格动作）。原报 `B=28` 保留在 §4 标题与补丁索引里作分母，⛔ 不混用两个数。

## 4. B 类清单与最值得先做的 3 条

**上一轮** B 类 28 条（当时从 §1 表逐行数出，名单原样保留作补丁索引的分母）：`6, A41, A95, N5, N6, U4, H2, O4, T4, 1, 4, 16, 35, 40, 42, 57, 77, 95, 127, 106, 123, #163, A131, #80, #199, W10, W29, W50`。
⚠ 其中 5 条已落地（H2 / 35 / 57 / 77 / #80）⇒ 见 §3，实际仍需补丁 = **23**。补丁件索引：`patches-20261030/PATCHES-INDEX.md`（分母仍打 28）。

最值得先做（判据：有确定根因 + 修法一行级 + 有现成可复跑验证）：

1. **T4** —— 根因确定（sqlite 分支 :131 return，:133 才建 `_session`），补丁已备（`patches-20261030/T4.diff`，`git apply --check` rc=0），验证 = 3.11 下同命令不再抛 AttributeError。⛔ 冻结态，未落地。
2. **W29** —— 有现成判据脚本且今天就在红（10-30 0.8634，FAIL 1/3），但根因未定位 ⇒ 先查当日 qfq 写入路径，再谈补丁。
3. **A95** —— 根因有静态定位（缓存挂实例 ⇒ 44 次全表载入），但复现要 7–8 GB ⇒ 补丁前先解决「怎么在不起 daemon 的前提下量到」。

## 5. 复跑命令（原样）

```
python -X utf8 scripts/backlog_status.py --open
python -X utf8 logs/tmp/_ct/tr_probe_db_20261030.py
python -X utf8 logs/tmp/_ct/tr_probe2_20261030.py
python -X utf8 logs/tmp/_ct/tr_probe3_20261030.py
python -X utf8 logs/tmp/_ct/tr_probe_fs_20261030.py
python -X utf8 logs/tmp/_ct/tr_audit_scan_20261030.py
"C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe" -m pytest tests/test_t7_breadth_window_is_trading_days.py tests/test_t7_panic_gate_wiring.py -q
"C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe" -m pytest tests/test_threshold_drift_guard.py -q
"C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe" -m pytest tests/test_defect_claim_gate.py tests/test_defect_gate_negation.py tests/test_defect_gate_records_allowed_samples.py -q
```

⚠ 探针缺陷**已修 + 已重跑**（2026-10-30）：`tr_probe_fs_20261030.py` 里 `[211]` 与 `[80]` 原用错误相对路径（`check_pending.py`、`src/scheduler.py`），改为 `scripts/check_pending.py`、`src/agent/scheduler.py`（含 `ROOT / ...` 三处）。修完重跑的那两行现在是 **OK**：

```
[211] scripts/check_pending.py=92465 scripts/backlog_status.py=42751 docs/anchor/MECH-FROZEN.md=29861
[80] scheduler_exists=True hits_liveness=8 hits_probe=3
```
