# 14 条未收口条目 · 四栏补齐（2026-11-04）

> 只读产出。⛔ 未改账本、⛔ 未改代码、⛔ 未改其它任何文件。
> 域 = `check_pending.py` 的区块域（顶部 `## 🚧 活动挂起项` 内，`_state_of ∉ {done, not_todo}`）。
> 所有数字均为 2026-11-04 本次实测；复跑命令见 §5。⛔ 本文件不含「已核实」这类无锚措辞。

## 0. 三个分母都对（⛔ 不许相减）

| 来源 | 数 | 域 |
|---|---:|---|
| `python -X utf8 scripts/backlog_status.py --open` | **56** | 全账本未收口（293 行输出，`rc=0`，`^\s*❗` 逐行数 = 56） |
| 同一命令第 22 行 `【🚧 活动挂起项】未收口 13/134` | **13** | 该块内 `_state_of == open` |
| `python -X utf8 scripts/check_pending.py` | **14** | 该块内 `_state_of ∉ {done, not_todo}` = open 13 + **unknown 1** |

⚠ 那 1 条是 **A17**：状态格首字符为 `🔁`（非 ⛔/✅/⏳/📝/🧊）⇒ `backlog_status._state_of()` 返回 `unknown` ⇒ 它**既不计 open 也不计 not_todo**。
⚠ `⏳ 12` 的来源：A137 首字为 `本`、A17 首字为 `🔁`，其余 12 条首字为 `⏳`。

## 1. 原行（逐字；⛔ 未改写、⛔ 未合并）

⚠ 长行**已标截断**并给出原文字数；被截掉的尾部**不含**§2 任何结论的依据（依据全部来自点名的文件/行）。

1. **A135**（794 字）：⭐ `A8`/`#128` 的【残留三条】 —— ⚠ **与 `A8` 的区别（另立依据，⛔ 不是重复）**：`A8`/`#128` 的对象 = 「周/月度全量备份**有没有跑过**」（2026-10-31 判【假】并收口，见 `A8` 末格）；**本条的对象 = 「跑过的备份【覆盖到哪些东西】」** —— 前者是**执行**，后者是**覆盖面**，两者可以一真一假。 ⛔ **已截断**（原文 794 字，此处逐字引前 175 字；⛔ 未改写）
2. **A109**（507 字）：⚠ **本仓【没有】一道「提交前必须全套绿」的强制** —— ⚠ 2026-09-26 一晚**两个会话都撞上**（各自提交时是绿的，之后被**别人的改动**弄红；⭐ 我这边实测：`_ledger_edit.py` 加 `--col` 后 3 条测试红，⚠ 而我提交它在先）。 ⛔ **已截断**（原文 507 字，此处逐字引前 151 字；⛔ 未改写）
3. **A56**（1655 字）：📌 **`verify-honest-eval` 核验判决（2026-09-23 22:0x）—— ⚠ 半句属实、半句是断言未列表** —— 论文 = **arXiv 2608.27734**（*What survives honest evaluation?*，单作者 Eray Gençay，**纯预印本**：OpenAlex `type=repository`、无期刊/会议）。报告 `docs/_digest/verify-honest-eval.md`。 ⛔ **已截断**（原文 1655 字，此处逐字引前 190 字；⛔ 未改写）
4. **A20**（402 字）：⚠ **`defect_claim_gate`（约束我"下缺陷断言"的那道 Stop 钩子）的三个盲区**（09-23 实测）：①**无 pytest 回归锁**（只有喂靶脚本 `_feed_freeze_gate.py`）—— 🔁 **2026-09-23 12:2x 订正：已不成立**，当晚已建 `tests/test_defect_claim_gate.py`。 ⛔ **已截断**（原文 402 字，此处逐字引前 168 字；⛔ 未改写）
5. **A38**（84 字，全文）：⚠ **架构建议：「把 LLM 从决策后移到决策前」**（`ai-agent-structure-audit-20260923.md:151-159`，明写需用户点头）
6. **A26**（481 字）：🔴 **`ai_select`（唯一由 LLM 产生信号的通道）默认关闭 —— 从没进过总账**（用户 09-23 问过，我称它"待裁"，⚠ **但只在对话与 `docs/ai-agent-structure-audit-20260923.md` 里，总账 grep `ai_select`/`AI_SELECT` 双零**） ⛔ **已截断**（原文 481 字，此处逐字引前 145 字；⛔ 未改写）
7. **A27**（156 字，全文）：⚠ **词表闸分不清「断言」与「引用/自省」** —— 09-23 一天内被这类闸拦 **3 次**，而**每次都拦在措辞上、不在实质上**（例：我引用历史事故「ETF 只有 baostock 一条路」被唯一性闸拦；我说「我写的判据有缺陷」被缺陷闸拦）。⚠ **而我今晚新建的「存在性否定闸」有同一个结构弱点**
8. **A137**（1281 字）：⭐ **`/goal` 指令1 的落实载体：A 股线【否定结论】逐项复核（⛔ 与 MC-4 线判决无关）** —— 该项在 `docs/mc4-negative-result-audit-20261028.md` §二.3 第2条被**明确列为未审**（「只有 MC-4 线被审过，A 股线的否定结论未审」）。 ⛔ **已截断**（原文 1281 字，此处逐字引前 156 字；⛔ 未改写）
9. **A17**（133 字，全文）：⚠ **`freshness_sentinel` 对 `itick_daily` 的容差 = 3【日历日】**（`CALENDAR_RULES`，注释「全球市场, 交易日也开」）⚠⚠ **本行原写「实测 `lag=3日` 被判 ✅」+「不擅改」—— 两处都已过期**
10. **A134**（1209 字）：⏳ **MFAST `#11`「退市收益回填」（delisting returns included）—— 立项条**（⭐ 2026-10-16 用户逐字点名新建：「为 #11（退市收益回填）新建一条账本行（会令未收口分母 +1）」；⭐ 上位决定见 `A36` 那句「只挂 `#11`」） ⛔ **已截断**（原文 1209 字，此处逐字引前 132 字；⛔ 未改写）
11. **A62**（1028 字）：📌 **`sigma_eta` 为何「不可点识别」—— 2026-09-24 凌晨我独立复核，理由比转述更硬**：**① ✅ D5 核验的结论成立**：`exec_account`/`exec_orders`/`exec_repos` 全部是 **REPO/GC001**（`exec_orders` 26 行，前 3 行实测均为 `REPO`/`REPO_REDEEM` + `GC001`）⇒ **执行轨没有股票成交** ✔ ⛔ **已截断**（原文 1028 字，此处逐字引前 174 字；⛔ 未改写）
12. **A80**（813 字）：⏰ **到期核查：N2 覆盖率地板的【审查条款】**（用户 2026-09-24 22:4x 裁决时指定）**背景**：`COVERAGE_SPARSE_MIN` 5%→3%（已改，见 `src/agent/factor_backtester.py` 常量处注释 + `docs/decision-coverage-floor-20260919.md` 末尾「裁决已下」节）。**核对日（先到者）**：**2027-03-31** ⛔ **已截断**（原文 813 字，此处逐字引前 158 字；⛔ 未改写）
13. **A95**（885 字）：⚠⚠ **`factor_env_map.run()` 的生产者【跑不完】—— 而 `N5` 的处方正是「跑它」**（2026-09-26 我实测，⛔ 非推断）。**两条一手测量**：**(a)** `python -m src.agent.factor_env_map run`：**9 分钟内 RSS 涨到 ~5 GB 且仍在涨** ⛔ **已截断**（原文 885 字，此处逐字引前 122 字；⛔ 未改写）
14. **A87**（669 字）：⏰ **到期核查：时间门禁的 `466 交易日` 到期点** —— ⚠ **它的原登记处是 `A57`，而 A57 一旦被收口这个提醒就没了**（`K4` 的性质逐字是「**关掉 = 销毁提醒**」；同族先例 = 本节的 `A80`）。 ⛔ **已截断**（原文 669 字，此处逐字引前 93 字；⛔ 未改写）

## 2. 四栏表（14 条，⛔ 无空栏）

> ⚠ **边界（A26 专用）**：`src/agent/orchestrator.py:88 AI_SELECT_ENABLED = True` 只**判该不该做**，⛔ 不动生产/交易相关代码、⛔ 不提议补 key 上线。


| # | 条目 | 结论 | 证据（文件 / 行 / 命令） | 补救方案 | 部署方式 |
|---|---|---|---|---|---|
| 1 | **A135** | ① **已落地**：`docs`/`scripts`/`src` 已进 `BACKUP_ITEMS`（2026-11-02 用户裁决＝甲）。残留两项：`.env` 的加密与权限（另一条）、**还原演练**。`minute_bars` 周五窗口另设核对点 2026-11-06 16:10。 | `backup_data.py:34` `BACKUP_ITEMS = [`；`:52-54` 逐行为 `(PROJECT_DIR / "docs", True, "项目文档/研究/锚点", "docs")`、同形 `scripts`、`src`；`:45` 注释逐字「2026-11-02（账本 `A135`，用户裁决 = **甲**，`.env` 单列）」。本次实读该文件。 | 11-06 16:10 后跑 `grep -c "=== 全量备份" backup_log.txt` 与 `ls -la <EXCLUDED_DATA_ROOT>/backups/<最新批次>/minute_bars.db`；`.env` 须用户先定加密与权限，再补一次还原演练。 | **观察池** |
| 2 | **A109** | 前提**成立**（本仓没有提交前「全套绿」的强制）。但「该不该建」＝ **判不了** —— 本条自己的工作三分自判为「判不了」（缺陷未被否证，只是今天没有可数的活实例载体）。 | `ls .git/hooks/` 输出仅 `applypatch-msg.sample` / `commit-msg.sample` / `pre-commit.sample` 等 `*.sample`，**无 `pre-commit`**；`C:/Users/<USER>/.claude/settings.json` 的 `hooks` 键仅 `SessionStart`/`Stop`/`UserPromptSubmit`，无 git 侧闸。账本格尾逐字：「本条在三分为 **判不了**」。 | **缺的工件 = 一个可数的「提交时绿、之后被他人改红」的活实例载体**（当前计数 ＝ 0）。处置：不建闸（推荐＝新鲜度警告，⛔ 不阻断）。 | **判不了** |
| 3 | **A56** | 技术面**已完成**（方向件在盘）；剩余只是「解除 ⏳ 保留显示」的一句显示决定，⛔ 不是技术待办。 | `docs/decision-ai-agent-direction-20261004.md` ＝ **44,942 B**（`python` 扫 `docs/**/*.md` 按字节数精确命中）；`docs/_digest/verify-honest-eval.md` ＝ 23,113 B（2026-09-23 22:01）。账本格尾逐字：「本条仍不收口：首标记的 ⏳ 是用户 2026-09-26『修④保⑤』裁决后故意保留的显示」。 | 用户一句话解除保留显示即可收口。可复制短句：「A56：是否解除『修④保⑤』的保留显示，让本行收口？」 | **观察池** |
| 4 | **A20** | 盲区 ① 已闭（回归锁在盘）；②③ 都要动钩子 ＝ 解冻机制 ⇒ 卡在用户点头。 | `tests/test_defect_claim_gate.py` 30,416 B，`grep -c "def test_"` ＝ **15**；`scripts/defect_claim_gate.py` 在盘。账本格尾逐字：「**当前实测（2026-11-03 13:57 现跑）**：rc=0 :: 测试文件数= 3」。 | 三盲区各一条会变红的 pytest（① 已有）；②③ 须用户先授权解冻机制。复验：`python -m pytest tests/test_defect_claim_gate.py tests/test_defect_gate_negation.py tests/test_defect_gate_records_allowed_samples.py -q`。 | **观察池** |
| 5 | **A38** | 方向**已裁**（LLM 出因子表达式 ＋ 保留共同选股）；**口径未定**，归用户。 | `docs/audit-20261009/ask-sheet-20261009.md:80` 逐字「`A38：LLM 前移按哪个口径落地？`」（本次 `sed -n '78,82p'` 实读该行）。 | 用户逐字定口径；⛔ 我不替选。 | **观察池** |
| 6 | **A26** | ⚠ **前提已翻**：常量现在是 `True`（原行写「默认关闭」、格内写「`orchestrator.py:1269-1271` 默认 False」，两处都过期）⇒ 实际状态 = **已开但走空**（`.env` 无 `IWENCAI_API_KEY`）⇒ **表面 enabled、实际零信号**。⚠ **本条属「只判该不该做、⛔ 不动」那一类。** | `grep -n "^AI_SELECT_ENABLED" src/agent/orchestrator.py` → `88:AI_SELECT_ENABLED = True`；`.env` 的 `IWENCAI_API_KEY` presence ＝ **False**（只打布尔，⛔ 未读值）；`src/agent/orchestrator.py:1445` 注释仍写「（**默认 False**，见文件顶部常量注释）」＝ 过期注释。 | ⛔ **不改 `orchestrator.py` 任何一行；⛔ 不提议补 key 上线** —— 补 key 属用户侧采购/部署决定，不在本线。仅作**设计建议（⛔ 不落生产代码）**记录：Step 2 的分数 schema 应先于任何启用动作定义，否则候选带 `0.5` 兜底 ⇒ 形状不是信号。 | **观察池** |
| 7 | **A27** | 6/6 绿、16 passed，但**一般解未解**（换个说法照样漏）⇒ 本体保持待办。 | 账本格尾逐字：「④ 现在 **6/6** 绿 · `tests/test_defect_claim_gate.py` **16 passed** · 反控 C1/C2 **仍红**」。 | 只在出现新的绕过写法时再动；⛔ 不扩词表。 | **观察池** |
| 8 | **A137** | 第 1 批（8 条）完成；第 2 批 37 条、第 3 层（真引擎 `cov`）、第 4 层（收益侧）**未跑**。 | `DEAD_EVIDENCE` 实测 `len` ＝ **45**（py3.11 导入 `src.agent.factor_registry` 后 `len(fr.DEAD_EVIDENCE)`）；8 已做 ＋ 37 未做 ＝ 45 ✓；冻结预注册 `logs/tmp/_dead7_prereg_20261031.md` ＝ 4,554 B（2026-10-31 05:55）。 | 第 2 批逐条复核（只读，可立即开工）；第 3 层要真引擎；第 4 层一个数都没有，⛔ 不许写「因子复活」。 | **观察池** |
| 9 | **A17** | 容差 3 日历日看不见 Fri→Mon 缺口；itick 源已到期 ⇒ 该容差对它暂时无意义。⚠ 本条首字 `🔁` ⇒ `_state_of` ＝ `unknown`，**这就是 13 与 14 的差**。 | `scripts/freshness_sentinel.py:319` ＝ `("itick_daily", "trade_date", 3, "itick_daily 09:20 每日（含节假日, 故意不进 _TRADING_DAY_EVENTS）")`；`:317` 注释「日历日口径（全球市场, **交易日也开**）」。`backlog_status._state_of('🔁 …')` 实测返回 `unknown`。 | **缺的工件 = 一个「每交易日都该有」且未到期的源**；等它进来时才校准容差。 | **观察池** |
| 10 | **A134** | 判据在现有数据上**代码改不出来**（四元组 439/123/316/0）；不合成出场价、不改判据 ⇒ 降级观察池。 | 只读 SQL（`<EXCLUDED_DATA_ROOT>/database/market_data.db`，`mode=ro`）：`SELECT COUNT(*) FROM stocks WHERE delist_date IS NOT NULL AND TRIM(delist_date)<>''` → **439**，与格内四元组 (439,123,316,0) 一致。 | 等外部退市收益源；到手后重跑四元组 SQL，当 `last_on_or_after = delisted` 时重立判据。 | **观察池** |
| 11 | **A62** | 原判「不可点识别」**仍成立**（纸面价无冲击信息）；但原行「`exec_orders` 26 行、前 3 行全 REPO/GC001」**已过期**（现 80 行、非 REPO 21 行）。 | 只读 SQL：`exec_orders` 共 **80** 行且 `account_id` 全部 ＝ 1（`execution_track`，纸面）；`symbol GLOB 'GC0*'` ＝ 59，非 REPO ＝ **21**（IPO 9 / BUY 10 / DIVIDEND 2，BUY 均为 2026-09-30~10-15）；`live_track`(account 7) ＝ **0** 行；`sim_orders` ＝ **924** 行。 | 常驻可证伪判据：`src/` 生产代码传 `sigma_eta` 命中 ＝ 0 ⇒ 一旦非测试代码开始传，本条即变假。 | **观察池** |
| 12 | **A80** | 到期日 **2027-03-31 未到**；触发点 ② 本轮已结清。 | `src/agent/factor_backtester.py:154` ＝ `COVERAGE_SPARSE_MIN = 0.03`；`:1390` 有 `if cov is not None and COVERAGE_SPARSE_MIN <= cov < COVERAGE_MIN`。账本格尾：「触发点① 是日历日 2027-03-31（未到）；② 本轮结清」。 | 到期日跑 `scripts/_probe_coverage_distribution.py`；`#6` 数据侧解冻时重核 ②（AST import 图 / `%shadow%` 表 / `factor_hypotheses` 行数）。 | **观察池** |
| 13 | **A95** | 代码侧**已修**，余下是运行条件（需 > 5 GB 可用内存）；用户 2026-11-03 判「不修」⇒ 本条作为待办淘汰。 | `grep -n "_bt_for" src/agent/param_tuner.py` → `192:def _bt_for(h: int) -> "FactorBacktester":`、`232: bt = _bt_for(h)`；对照 `src/agent/factor_env_map.py:184 def env_map_one` / `:251 def run`（账本写的 `:210` 已漂）。 | 无（用户已判不修）。复验：`grep -n "_bt_for" src/agent/param_tuner.py`。 | **淘汰** |
| 14 | **A87** | 到期 **2028-08 未到**；且 466 个交易日用本仓日历（上界 2026-12-31）**算不出来** ⇒ 到期算法这一子项 **判不了**（缺延伸日历）。 | `docs/design-llm-factor-5layer-20260923.md:208` 逐字 `"未来交易日 < 466(main) ⇒ 只记录不判定"`（`:322` 同句）；文件 30,693 B。本仓日历上界 2026-12-31 见账本格尾 ④。 | **缺的工件 = 覆盖到 2028-08 的交易日历**；或按现上界先重算 466 的含义。 | **观察池** |

**状态分布**：观察池 12 · 淘汰 1（A95）· 判不了 1（A109）· 影子 0 · 已收口 0。

⚠ **0 条「已收口」、0 条「影子」** —— 与「未收口 14」一致；⛔ 未把任何未过闸项包装为通过。
⚠ **四值口径的代价（如实记）**：本次允许的四个值（已收口/观察池/影子/淘汰）**分不出三种完全不同的状态** —— 「卡在用户点头」（A20/A38/A26）、「等日历日」（A80/A87）、「常驻可证伪判据」（A27/A62）都被压进「观察池」。⇒ ⛔ 「部署方式」列**不承担**「下一步做什么」的信息，那要看「补救方案」列。

## 3. 附录：8 条「状态矛盾」（⛔ 不计入 14；首字标为非待办、正文却在喊「等你」）

证据口径：`scripts/check_pending.py:896-897` 的 `ASK` / `COND` 正则**从源文件逐字抽出后重跑**，命中片段如下。

| 条目 | 命中片段（实测） | 判决：改格 还是 改正文 |
|---|---|---|
| **A54** | `待裁`×3 ＋ `用户点头`×1：3 处在「W39 ✅·W40 ✅·W41 ⏳·W42 ⏳」历史叙述里；1 处是正文「**E. 待裁（我无法自行决定）**：`_digest/` 处置 · Step 3.5 口径…」 | **改正文**：E 段四件已全部拆成 W39–W42 独立行 ⇒ 给 E 标「已拆行」；格保持 📝 |
| **A41** | 唯一命中 ＝ 「用户点头」在「（F 类，**用户点头**的『改格即可』）」引文里 | **都不改**：格 📝 正确；是词表对历史引文的假阳性 |
| **A28** | 唯一命中 ＝ 同句 F 类引文 | **都不改**，同上 |
| **A53** | `归用户` 是**真的**：「是否把 `Prob[OOS<0]` 落成显式量 ⇒ 那是一个【去留/口径决定】，**归用户点名**」 | **改格**：首字 🧊 ⇒ `not_todo`，而残留是真待裁；且格内自述「首标记仍是 `🚧`」与实读 🧊 矛盾 ⇒ 改 ⏳ 或把残留拆独立行 |
| **A78** | `需用户`：「停守护 ＝ 摘掉活系统的守护 ⇒ 按授权第三档 **需用户点名**」 | **都不改**：是**条件**不是当前请求（没人在请求停守护）；真要动 `watchdog.bat` 须先单独立一行 ⏳ |
| **A70** | `用户点头`×3，全在 F 类引文；本行自己写着「入桶靠的词只有『用户点头』1 次…是**历史叙述** ⇒ 词对了、理由不是本条的」 | **都不改**（自证假阳性） |
| **A128** | `归用户`：两条改法（回报点名最危险一句 / 3 次改按危险分级）「⇒ ⛔ **归用户点名**」 | **改正文**：两条已被 2026-09-28 15:2x「两边都不做」裁决取代，正文自己写「原文的下一步…已被取代」⇒ 给 ④ 标「已被取代」；格 📝 正确 |
| **A118** | `等用户` / `需用户` / `待裁`×5 | **都不改**：本条主题**就是**「拿首标记当『是否在等用户』的锚，两个方向都错」——它是这个假阳性的登记处 |

⭐ 净结果：8 条里 **6 条是词表假阳性**（A41/A28/A78/A70/A118 ＋ A54 的 3/4 处），**2 条要动**（A53 改格、A128 改正文）。

## 4. 顺带查出的过期文本（⛔ 本次未改，只登记）

1. `src/agent/orchestrator.py:1445` 注释仍写「**默认 False**」，而 `:88` 是 `True`。
2. A26 正文引的 `orchestrator.py:1269-1271` 已漂 —— 常量实际在 `:88`。
3. A62 正文「`exec_orders` 26 行、全部 REPO/GC001」已过期 —— 现 80 行、非 REPO 21 行（仍全在纸面账户，故结论不变）。

## 5. 复跑命令（本次全部只读）

```bash
python -X utf8 scripts/backlog_status.py --open            # 56 条；第 22 行块内 13/134
python -X utf8 scripts/check_pending.py                    # 14 条 / ⏳12 / 矛盾 8
grep -n "^AI_SELECT_ENABLED" src/agent/orchestrator.py     # 88:AI_SELECT_ENABLED = True
grep -n "_bt_for" src/agent/param_tuner.py                 # 192 / 232
ls .git/hooks/                                             # 只有 *.sample，无 pre-commit
python -X utf8 -c "import sys;sys.path.insert(0,'scripts');import backlog_status as bs;print(bs._state_of('🔁 ...'))"   # unknown
"C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe" -X utf8 -c "import sys;sys.path.insert(0,'.');from src.agent import factor_registry as fr;print(len(fr.DEAD_EVIDENCE))"  # 45
python -X utf8 -c "import pathlib;print([p for p in pathlib.Path('docs').rglob('*.md') if p.stat().st_size==44942])"     # decision-ai-agent-direction-20261004.md
# SQLite（只读 URI）：exec_orders 80 行全部 account_id=1；非 REPO 21；live_track=0；sim_orders=924；delist_date 非空 439
```

---
generated_at: 2026-11-04（本次只读审计；⛔ 未重跑任何评测、⛔ 未改任何冻结件）
