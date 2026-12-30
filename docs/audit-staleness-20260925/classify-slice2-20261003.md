# 分片 2 分类表（2026-10-03）

> 口径 = `classify-criteria-20261003.md`（派片前冻结）。⛔ 本片只分类，不处置。
> 分片内容 = 27 条（A 系 15 / N 系 2 / U 系 8 / 数字 2）。

| id | class | 判据一句话（点名被引对象） | 置信 |
|---|---|---|---|
| A108 | OPEN | 对象=`<EXCLUDED_DATA_ROOT>/database/minute_bars.db` 那个假库（8192B）；索引已建 + cwd 已修，残余=删/改名该假库**需用户点名**，排除逻辑撞 `MECH_FROZEN` ⇒ 明确未完 | 转述 |
| A88 | OPEN | 对象=MinBTL/DSR bootstrap 下界（因子回测闸）；格内判「立」但无实现、无消费者 ⇒ 是「还没做」非「做坏了」 | 转述 |
| A87 | OPEN | 对象=因子到期核查（≈2028-08 到期）；属到期核查型，结构性不可提前闭 | 转述 |
| A86 | OPEN | 对象=`tests/test_new_ledger_rows_have_id_shape.py`（Gate G）已落地并接线，但重号那一半被拒 + 2026-10-02 盲区未修 ⇒ 格内「不闭的理由仍成立」 | 转述 |
| A71 | OPEN | 对象=复核脚本（OOM 中止未跑完）⇒ 活未干完 | 转述 |
| A70 | OPEN | 对象=两处设计侧残余需机制变更（撞 `MECH_FROZEN`）；格内「⛔ 本轮不据此闭它」 | 转述 |
| A68 | OPEN | 对象=该条自身；格内明写「⛔ 本条不收口」（提前闭已被回退） | 转述 |
| A66 | OPEN | 对象=25 项清单（多数未处置）；审计 action 明写「⛔ 不许 close」 | 转述 |
| A110 | OPEN | 对象=那 3 个 BUY 分支是否属动量（`factor_graveyard` 口径）；待裁，只落了零行为注释+TODO | 转述 |
| A112 | OPEN | 对象=`scripts/defect_claim_gate.py` 的 `:absence` 子闸（**已存在**：`_CLAIM_ABSENCE_RE` / 邻近绑定修）—— 但 2026-09-28 15:0x 自我重开「本笔把它闭早了」，⑦残余（"枚举"半）未做，执行指针对 `A128` | 一手 |
| A129 | OPEN | 对象=模型路由策略；待裁，首标记仍 ⏳ | 转述 |
| A114 | OPEN | 对象=`_check_block` 自审（对"未核"零区分力）；格内「病之真假本轮判不了」 | 转述 |
| A115 | OPEN | 对象=无超时网络调用（不在 tick 路径）；待裁，2026-10-02 关掉 2 条未核 | 转述 |
| A117 | CLOSEABLE | 对象=`src/agent/announcement_parser.py::parse_pending` 的 `--dry-run` 写路径（曾坏：dry-run 真写库）；**一手读码** `:161 if dry_run: return _dry_preview(...)` 在 `:163 _ensure_columns`/`:176 _mark_reparse_pending` 之前，`_dry_preview` 只读（`PRAGMA`+`SELECT`），commit `3664b6c` 在分支上 ⇒ 活已干完、格内首标记 `⏳` 落后于现实 ⚠ 格内自留一条「接线侧无回归」口径裁量未解码，你若判它是活则翻回 OPEN | 一手 |
| A118 | OPEN | 对象=自审日志型条目；格内「结构上关不掉」，非可闭项 | 转述 |
| N5 | REBUILD | 对象=`docs/factor-environment-map.md`（描述层产物）；**一手**：`.json` 已推进到 44/48（mtime 09-30 06:55）而 `.md` 停在 09-11 20:23，`factor_env_map.py:647-652` 的 MD 写只在 `run()` **返回之后** ⇒ 无入口从已落盘 JSON 重建该 `.md`；生产者 OOM（另立 `A95`）⇒ 要让那个产物重新工作 | 一手 |
| N6 | OPEN | 对象=`or 0` 家族（全仓 597 处）；2026-09-26 只修了 `stock_daily.pre_close` 2 个写点（`src/data/pipeline.py::_store_one` + `src/data/market/stocks.py::fetch_stock_daily`），本条 OBJECT 是那个家族 ⇒ 格内「⛔ 本条不闭」 | 转述 |
| U2 | OPEN | 🚧 部分处置；残余=把死配置移出生产命名空间需用户，第二半撞 `MECH_FROZEN` | 转述 |
| U3 | CLOSEABLE | 对象=`src/agent/factor_graveyard.py:30` 那句过度概括注释；**一手**：注释已收窄为「关的是 `DEAD_BUY_SOURCES` 那 6 个具名 source 的 BUY」，`tests/test_factor_graveyard_blocks_dead_buys.py` = **24 passed**，`git diff --numstat`=1/1 ⇒ 格内自记「已按代理裁决执行收口」，仅因与审计 `action=keep`/`test_no_wrongly_closed_items` 冲突而保留 🟡 ⇒ 活已干完 | 一手 |
| U4 | OPEN | 对象=`get_flow_by_codes`；格内已订正「全死」过强，真缺口=已实现但未接到 daemon ⇒ 未完 | 转述 |
| U7 | OPEN | 对象=`n_buy`（时点量，已漂 0→5→1）；🔴 待裁；2026-10-03 查出机制=`cleanup_noise` 删了挂起 BUY，事故侧已修但判决未动 | 转述 |
| U8 | OPEN | 🟡 待办，两个出口都不可用（机制卡住）；**一手旁证**=`llm_calls` 表 `task IS NULL`=228/517=44% | 一手 |
| U14 | OPEN | 🟡 待裁，「裁决面归你」；D7 已判为误报 | 转述 |
| U16 | REBUILD | 对象=`etf_premium_daily` 采集通道（`collect_etf_premium.py` → `fund_etf_spot_em`）；**一手**：`SELECT MAX(date)`=**2026-09-18**（今日 10-03，停约 10 个交易日）、24,016 行；端点被东财拒 ⇒ 只剩「响」半（09-28 已加 `sys.exit(2)`）未「接上」 | 一手 |
| U17 | OPEN | 对象=`limit_board_ladder` 下游（a/b/c 待裁）；**一手 `git grep`**：写者 `src/data/market/limit_board_ladder.py`、消费 `src/web_server.py:2383-2405` / `scripts/freshness_sentinel.py:144` / `scripts/post_deploy_verify.py` ⇒ 分析消费=0，另列于账本 1681 行「待用户裁决（仍未动）」 | 一手 |
| 3 | OPEN | 对象=iwencai 通道；原「未接线」前提被证伪，但「打开闸门的前置条件」仍未满足 | 转述 |
| 4 | OPEN | 对象=`macro_data`→regime 的接线；2026-10-02 查明是作者自述的未来步骤，「接法需先裁」 | 转述 |

**本片 27 条：REBUILD 2 / OPEN 23 / CLOSEABLE 2**

⚠ 口径备注：本表 `N5`/`N6` 取 `## 09-19 新发现的缺陷` 那两行（账本 450/451 行）；账本另有两行**同 id** 的 `N5`/`N6`（3445/3446 行，主题是 `observation_overseas_macro` 与 `longrun_sentinel`），⛔ 不在本片。格内自己有注记：首格为粗体 `N6` 的行有两条，短锚点会被 `_ledger_edit.py` 拒绝。

## 疑似新立项

以下 5 条**已逐字写在各自格内，但无独立 ID、不在任何清单里**（复现判据随附）：

1. **U16 副产 —— 「响亮失败」没有观测者**：`evening_collect.bat:13` 跑 `collect_etf_premium.py` 是**独立命令行、无 `&&`、无 `if errorlevel`** ⇒ 09-28 新加的 `⛔` 行与 `sys.exit(2)` 无人读（唯一顺带看到的 `08:00 restart_and_verify.py` 是纯 stdout 通道）。判据：读该 bat 第 13 行。**置信 一手**
2. **A87 副产 —— 日历静默 clamp**：`_Cal.elapsed()` 的 `trading_days_count` 越过日历上界（2026-12-31）**静默 clamp 而不 raise**（`add_trading_days` 会 raise）⇒ 466 交易日到期**可能永不触发**，触发点≈2027-01-01。
3. **A86 副产 —— 闸的盲区 + 单向断言**：7 行 / 5 个「已闭+已否决」的 id 对 Gate G **不可见**；`AMBIGUOUS` 只断言一个方向（`set(amb) >= set(AMBIGUOUS)`），且表外还有 31 个 id。
4. **U8 副产 —— 双账审计只落一半**：`llm_calls.task` = NULL **228/517 = 44%**（⚠ `llm_calls` 在 `market_data.db`，⛔ 不在 `agent_memory.db`）。**置信 一手**（本次实测）。
5. **N5 副产 —— 产物不可重建**：`factor_env_map.py` 的 MD 写只在 `run()` 返回后 ⇒ 「JSON 新鲜、MD 陈旧」可**长期并存而不报错**。

⚠ 另附一条**账本内部矛盾（非新立项，是 A117 格的隐患）**：A117 格内一条自称「判据（可复跑）」写着 `pytest tests/test_reparse_two_phase_keeps_summary.py -q ⇒ 33 passed`，而**该文件全部 git 历史只有 5 与 9 两个值**，实测 **9 passed** ⇒ 判据的**期望值**会把「没坏」显示成「坏了」（与「改红为绿」方向相反、代价同量级）。
