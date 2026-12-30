# 审计报告 —— 【连锁 / 半成品 / 隐性路径】类（2026-09-26 · 只读取证）

> 审计者 = 分片 `audit-cascade`。⛔ 未编辑任何被跟踪文件、⛔ 未 git 写、⛔ 未跑全套 pytest、⛔ 未打印任何凭据值、⛔ 未杀/未碰在跑进程。
> 唯一新增文件 = 本文件。Python = `C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe -X utf8`。
> ⚠ **与兄弟报告的去重**：`docs/handoff-20260926/audit-process.md` 已报 `is_fallback` 零消费者（其⑤）与 `.githooks/pre-commit` 的部分面。下面**凡与它重合的我点名标注**，只写我加的那一半（方向/后果）。
>
> ⭐ **订正记录（本报告发出后被推翻过一条，此处保留痕迹）**：
> **③ 的【归因】= 错，已作废**（原文：「`#102` 的 parser 修复让 `money_flow_daily` 变成混口径序列表」）。
> ⚠ 推翻者 = 分片 `fix-caliber`，**一手实测**（`mode=ro` 逐格 + 逐年 + 读到写入侧源码）。
> ⭐ **它保留了我这一条的另一半**：口径确实混、确实无标记、下游确实分不出来 —— 而且量化窗口
> **2016–2025 全 100%**（10,416,457 行 = 91.68%），远大于我写的「47 万行」。
> ⇒ 详见 §命中③ 的**叠层订正块**（⛔ 原文一字未删）。
>
> ⚠⚠ **另加一张【收口状态】表 —— ⛔ 它与上面的「被推翻」不是一回事**：
> **「被推翻」= 结论【不成立】；「已收口」= 结论成立，**之后**被别的提交修掉。**
> 加它的理由：本报告写在 14:15，而修复发生在**它之后（14:49–14:50）** ⇒
> ⛔ 下一个读者会照着一条已经做完的命中重新查一遍（`work-style-decided-but-still-flagged-pending`）。
>
> | 本报告的命中 | 状态 | 一手依据（提交名 + 它改的文件） |
> |---|---|---|
> | **① `is_fallback` 的消费者 `#79` 读不到它** | ✅ **已收口** | `412746f`（14:49）让 `src/web_server.py::data_freshness_stale` 真的读它（`:1420` `getattr(calendar, "is_fallback", False)`）⇒ ⭐ 本条记的「方向」也一并被封（兜底日历降级会被标注出来） |
> | **② 口径门×节流的新取数路径** | ⛔ **未核** | 本分片**没有**复核它是否已被处理 |
> | **③ 归因（`#102` ⇒ 混口径）** | ⛔⛔ **被推翻** | 见下方 §命中③ 的叠层订正块 |
> | ④ / ⑤ / ⑥ | ⛔ **未核** | 本分片**没有**复核这三条是否已被处理 |

## 我查了什么（范围 + 命令 + 覆盖面）

| # | 覆盖面 | 命令 / 通路 |
|---|---|---|
| 1 | 今天的改动面 | `git log --since='2026-09-26 00:00' --format='%h %ad %s'` = **149 条**；`--name-only` 去重后**代码面 60 个 `.py`** + 测试 29 个新文件 |
| 2 | 逐文件读 diff | `git log -p -- src/ scripts/ .githooks/ tests/`（⚠ 42KB 输出被工具截断 ⇒ 改为逐文件 `git log -p -U2 -- <path>`） |
| 3 | 编辑点名字是否存在 | 逐个 `grep -n '^logger\|getLogger'` · `grep -n '^import re'`（今天已发生过一次「模块里没有 `logger`」⇒ 只在失败路径抛 NameError） |
| 4 | 第三呼叫者 | `grep -rn '_load_prereg'` · `'_validate_content'` · `'preregister('` · `'pre_close *='` · `'SinaClient('` · `'evict_by_size'` · `'is_fallback'`（全仓 + tests） |
| 5 | 同类兄弟（同病未一起改） | `grep -rn 'abs(v) *> *1'` · `'min(b\["t"\]'` · `'_QUOTA_FILE'` · `'def evict_by_size'`（两个 cache 模块）· `'async_orders'` 孪生 |
| 6 | 共用常量/正则被别处以别的意图复用 | 全仓 `grep -rn 'SCAN_RE'`；`.githooks/pre-commit` 里**全部**扩展名门（`:85` `:128` `:163` `:207`）逐门对照它自己声明的 RULE |
| 7 | 跑着的进程 vs 今天改动 | `powershell Get-CimInstance Win32_Process`（只读）⇒ `weekend_pipeline.py` PID 15256 **09:00:00** · `-m src.web_server` PID 47332 **13:28:12**；再**读代码**判它们读不读我改的模块（⛔ 不用 mtime） |
| 8 | 新测试的共享状态 | 精读 `test_daily_cache_caliber_gate.py` · `test_sina_rate_limit_not_bypassed.py` · `test_trade_memory_failure_is_audible.py` · `test_dsr_trial_count.py` · `test_limitup_ths_pagination_guard.py` |
| 9 | 模块级「真路径常量」类的普查 | 一次性 AST 脚本（**未落盘**，走 stdin）：`src/`+`scripts/` 里模块级大写赋值 + 同文件存在 `open(NAME,"w")` / `NAME.write_text` / `json.dump` ⇒ **95 处**；再逐个判「测试会不会触达写点」 |
| 10 | 只读量化 | `sqlite3` **`mode=ro`** 连 `<EXCLUDED_DATA_ROOT>\database\market_data.db`：`money_flow_daily` 计数（⛔ 无写） |

---

## 命中的（逐条）

### ① [中] 同日两个修复【互相不知道】：`#127④` 点名的那个消费者（`#79`）读不到它的标志

- **在哪**：`src/utils/calendar.py::TradingCalendar._generate_fallback`（`is_fallback`/warning，`f589107`）⇄ `src/web_server.py::data_freshness_stale`（`acf3cd4`）。
- **一手证据**：`_generate_fallback` 自己的 docstring 逐字点名消费者 ——「⚠ 具体到本仓自己的用法：`src/web_server.py::data_freshness_stale`（`#79`）就是拿 `prev_trading_day` 判「上一个交易日」的」；而 `data_freshness_stale` 的函数体（`web_server.py::data_freshness_stale`）**只读 `calendar.prev_trading_day(...)`，⛔ 一个字节都没读 `calendar.is_fallback`**（全仓 `grep -rn is_fallback`：生产侧仅 `calendar.py` 3 处，其余全是新测试）。
- **违反**：准则 **[15]**（修好一个故障会移除/改变一条隐性路径）+ **[09]**（接线 ≠ 生效）。⚠ **与 `audit-process` ⑤ 同一对象** —— 它报的是「零消费者」；我加的是**方向**。
- **连锁的【方向】**：兜底日历把**节假日**当交易日 ⇒ `prev_trading_day(today−1)` 在节假日前返回一个**假交易日** `expect` ⇒ `latest < expect` 成立 ⇒ ⭐ **`/api/health` 在节假日上报「数据陈旧 −20」** —— 而 `#79` 这次修的本意正是**消灭「日历性误报」**（它灭掉了周一那一种）。⚠ 同一天 `#79` 的 docstring 把「正确锚点 × 形状 A（`days_old > 2`）」标成「**就是原缺陷**」，而它的 `except` 兜底**恰好走的就是那一格**（作者已披露）。
- **严重度：中**。理由：不是数据损坏，是**闸门在另一条路径上复活**；且它**没有告警**（兜底只 warn 一次、且 `#79` 侧不看）。⚠ **它是否会真的发生，取决于三级降级在生产里的触发频率 —— 那一半我未核**（见未核项）。

### ② [中] `#98` 口径门 × `#99` 节流：两个今日修复叠加出一条**新的取数路径**（原缺陷描述里没有它）

- **在哪**：`src/data/sources/sina_client.py::SinaClient.get_stock_daily`（口径门，`8ecf1b0`）⇄ `src/data/sources/sina_client.py::SinaClient.__init__`（`_last_request_time = time.monotonic()`，`e05f1c6`）。
- **一手证据（两段代码本身）**：口径门把 `elif close_vals is not None and not (close_vals > 0).any():` 之外的情形**都不写缓存** ⇒ 由**非主源**（`tencent_daily`/`akshare_daily` 等前复权源）应答的 frame **一律不落缓存**；而同日的 `#99` 让**新实例的第一条请求也要等**（`_min_interval`＝0.2s × 抖动）。
- **违反**：准则 **[17]**（半个修复：只改了「写不写」，没看「不写会带来什么」）+ **[15]**。
- **连锁的【方向】**：符号 A 若主源失败、由兜底源应答一次 ⇒ 该符号在**同一次运行内每次调用都要重取**（旧行为：24h 内命缓存）⇒ 请求量上升；而请求量上升**正好撞在今天刚收紧的节流上**（每条 ≤0.2s 抖动等待）。⚠ **量级我未核**（要 `source_chain.get_stats()` 的实测分布）。
- **⚠ 同一 hunk 里还有一处【行为收窄】（我判为无害但不该不知道）**：旧代码的 `else:` 涵盖 `close_vals is None`（frame 非空但没有 `close` 列）⇒ 会 `_cache_delete`；新代码那一支**不再触发**。实测 `src/utils/sqlite_cache.py::SQLiteCache.get` **对过期条目不删、只返回 None** ⇒ 若真有「过期但仍在」的条目走到这里，旧写法会顺手清掉、新写法不会（影响＝一条过期条目多留一段时间，读数本就当 miss）。⇒ ⛔ 不是缺陷，但**「不写也不删」这句注释的适用范围只被论证在「口径不一致」那一支上**。
- **严重度：中**。理由：不是错误结果（方向是**更正确**），是**没人算过的成本**，而它和当天的另一个修复**共用同一段代码**。

### ③ [中] `#102` 的 parser 修复让 `money_flow_daily` 变成【混口径序列表】而表内**没有口径标记**

> ⛔⛔ **【本条的归因已被推翻 —— 读之前先读本节末尾的叠层订正块】**（2026-09-26 夜 · 分片 `fix-caliber`）。
> ⭐ 保留下来的那半：**表内确有两种口径、且无口径标记、下游分不出来**（而且范围比原文大得多）。
> ⛔ 被推翻的那半：**它不是 `#102` 造成的，`±1.0` 也不是「100 倍错值」**。

- **在哪**：`src/data/money_flow.py::MoneyFlowFetcher._parse_pct`（`683c3a8`）。
- **一手证据（我今天 `mode=ro` 实量）**：
  ```
  SELECT COUNT(*) FROM money_flow_daily                                  -> 11,361,723
  WHERE main_net =  1.0 -> 231,807   WHERE main_net = -1.0 -> 238,662   （合计 470,469 = 4.1%）
  MIN/MAX(date) -> 2016-01-04 / 2026-09-24
  MAX(date) 那一日 7,057 行里 ABS(main_net)=1.0 的只有 5 行
  ```
  ⇒ 被污染的 47 万行是**历史段**（最新交易日几乎没有 `±1.0`）。
- **违反**：准则 **[17]** 的实质（修了写入侧、没修**已写进去的那些**）；记忆 `work-style-flip-same-caliber` 族（**跨口径不可相减**）。
- **连锁的【方向】**：修复后**新行是对的、旧行是 100 倍错** ⇒ 表本身**内部不自洽**，而**没有任何列/版本能区分二者**（`src/agent/data_version.py` 只按 `COUNT/MIN/MAX` 判结构变更，⛔ 不是口径标记）⇒ 下游 `src/analysis/chase_filters.py`（`main_net` 阈值）· `src/ml/trainer.py`（`main_net` 作特征）· `factor_library` 的 moneyflow 族 · `factor_backtester` 的 `money_flow_daily` 查询，**在回补落地之前都在用一条混口径序列**，且输出里**看不出来**。
- **严重度：中**（⚠ **不是「未披露」**：提交信息与账本 `#127` 都写了「历史行不回改、须用户点名」⇒ 它的问题不在隐瞒，在**下游审没做 + 缺口径边界标记**）。

> ## ⛔⛔ 叠层订正（2026-09-26 夜 · 分片 `fix-caliber` 实测推翻 · ⛔ 上文一字未删）
>
> ⭐ **本条【归因】被推翻，而它的【结论】以另一种形式成立。** 分两层说清。
>
> ### 被推翻的是这一句
>
> > 原文逐字：「`#102` 的 parser 修复让 `money_flow_daily` 变成【混口径序列表】」
> > 及「被污染的 47 万行」「修复后**新行是对的、旧行是 100 倍错**」。
>
> ⛔ **`#102` 与本表这些行【没有因果关系】**。两条一手证据：
>
> 1. **`_parse_pct` 不在这张表的写入通路上**（全仓 `grep -rn "_parse_pct"`：
>    调用点只有 `src/data/money_flow.py::get_flow` 里的 5 处 `f169..f173`；
>    而写 `money_flow_daily` 的 5 个 `INSERT` 分属 `collect_money_flow.py` /
>    `backfill_money_flow*.py` / `scripts/backfill_money_flow_sina.py`，
>    **无一调用 `_parse_pct`**）⇒ 改它**不可能**改到本表任何一行。
> 2. **`±1.0` 的高位分布【每年都有】**（`mode=ro` 实测）：
>
>    | 年 | 行数 | `main_net=1.0` | `=-1.0` | `=2.0` | `=-2.0` |
>    |---|---|---|---|---|---|
>    | 2016 | 703,688 | 16,120 | 16,982 | 16,065 | 16,968 |
>    | 2020 | 958,837 | 21,071 | 21,952 | 20,562 | 21,934 |
>    | 2025 | 1,255,361 | 31,294 | 31,767 | 30,446 | 32,340 |
>
>    ⇒ ⭐ **2016 年就有**，而 `#102` 的提交是 **2026-09-26 03:41**。
>
> ⭐ 而**本报告自己早写对了那一半**：第 53 行逐字「被污染的 47 万行是**历史段**」
> —— 历史段 + 十年跨度，本身就已经排除了当日提交这个成因。⛔ 我把它读成了「#102 留下的存量」。
>
> ### ⭐ 更重要的一条：`±1.0` 不是「被放大的异常格」，它就是「1 个百分点」
>
> 原推理只量了 `±1.0` **一格**，再与它的 `0.01` 邻居比。⚠ **同一测量若多做一格就会自破**：
> `main_net = 2.0` **227,058** 行 · `-2.0` **241,626** 行 —— **与 `±1.0` 一样高**。
> 若真是「raw `±1` 被原样放过」，`±2.0` **不可能同样高**。
> ⇒ 真相 = **表里有一个【整百分点】的窗口**，`1.0` 只是其中一个整数格。
> ⚠ 这与准则 **[18]** 同形：**照你看见过的那一次失败造的判据，对同一件事的另一半失明**。
>
> ### 现口径（⭐ 实测定量，⛔ 不是上一段的推断）
>
> 全表 11,361,723 行，按**行级口径签名**（`src/data/money_flow.py::money_flow_caliber`）分：
>
> | 口径 | 行数 | 占比 |
> |---|---|---|
> | `whole_pct_quantized`（整百分点，步长 1.0） | **10,416,457** | **91.68%** |
> | `decimal_pct`（0.01 精度，⛔ 但**不能**据此断言来源） | 923,420 | 8.13% |
> | `unknown`（两签名皆不符 ⇒ 默认拒绝） | 21,846 | 0.19% |
>
> ⭐ **逐年**：**2016–2025 全部 100.00% `whole`**；边界在 **2026**（2026-01 仍 100%，
> 2026-02 起 91%→21%→~3% 的**斜坡**，2026-04 后残留 <4%）。
> ⛔ **边界是斜坡不是直线** ⇒ 过渡窗内两种口径**混排**，**日期不能当判据**。
>
> ⭐ **根因（逐行读到代码，⛔ 不是拟合）**：`scripts/backfill_money_flow_sina.py::fetch_history` 逐字
> `main = _f(d.get("ratioamount")) * 100.0`，而 `_f = round(float(v), 2)`
> —— ⚠ **先 2 位小数舍入、再 ×100** ⇒ 结果**恒为 1.0 的整数倍**；
> 同处 `large = round(main - super_large, 2)` · `medium = small = 0.0`
> ⇒ ⭐ **三条结构特征同时出现**，正是签名判据的来历。
> ⚠ 该脚本**自己的文件头注释**写的是 `main_net(%) = ratioamount * 100`
> —— **漏写了 `_f()` 这一步** ⇒ 「量化」在文档里**看不见**。（⚠ 我只读到**当前**版本的这份脚本；
> 2016–2025 那次回补跑的是哪一版**我未核** —— 见本订正末的未核项。）
>
> ### ⇒ 本条【保留下来的那半】
>
> ⭐ 「**表里有多种口径 + 表内没有口径标记 + 下游分不出来**」**全部成立**，
> 而且比原文说的**更严重**：不是「47 万行」，是 **10,416,457 行（91.68%）**
> 的整百分点量化序列，被 `chase_filters` 阈值 / `ml/trainer` 特征 / `factor_backtester`
> 当作 0.01 精度连续量在用。⛔ 原文的三处下游点名与「无口径标记」的判据**一字不改地成立**。
> ⭐ **修法见**：`src/data/money_flow.py::money_flow_caliber`（行级口径签名，纯函数、默认拒绝）
> · 重算通路 `scripts/money_flow_caliber_audit.py`（只读 `mode=ro`）
> · 回归锁 `tests/test_money_flow_caliber_signature.py`（22 passed；含反向自证）。
>
> ### ⛔ 这条订正**到不了**的地方（⚠ 如实标）
>
> **账本 `A97` 与 `#102` 两行**记的是**被推翻的那个读法**（「约 469,784 行真值应为 ±0.01%」），
> 而账本**不属本分片的可写面** ⇒ ⛔ **我未改、也⛔ 未提议改法**。
> ⭐ 同理 `tests/test_parse_pct_contract.py` 的**模块 docstring** 也写着该读法
> （它的**断言本身**没问题 —— `_parse_pct` 契约确实该固定 ÷100；坏的是那段「生产影响」叙述）。
> ⇒ **请队长裁**：这两处是否补叠层订正。

### ④ [中低] 「模块级真路径常量 + 测试去写」这一类**只打了两处补丁，没有普查** —— 我做了普查，结论是**只有那两处**（负结果，附证据）

- **在哪**：`tests/conftest.py::_isolate_briefing_forward_risk_stamp`（`c918785` 加 `briefing.FORWARD_RISK_STAMP`；`c523c3f` 在同一条 fixture 里补 `freshness_sentinel.FAILSET_STATE`）。
- **一手证据（它的自述即是本条的成因）**：`conftest.py` 逐字「⭐ 这两例说明的是**一类**，不是两件偶发」——⚠ **但落地形态是两条 `monkeypatch.setattr`**，⛔ 没有枚举。我的 AST 普查：`src/`+`scripts/` 里「模块级大写常量 + 同文件有写点」共 **95 处**；对其中 **src/ 的 21 个候选**逐个查「测试是否触达写点」⇒ **触达的只有已修的那 2 个**（`briefing.FORWARD_RISK_STAMP` · `freshness_sentinel.FAILSET_STATE`）。
- **违反**：准则 **[13]/[17]**（准入式补丁会按「发现顺序」长，而不是按「类」长）；⚠ 这条**我最后判为【暂无缺陷】**，登记的是**风险形状**（下一个同类模块出现时，仍靠「被咬到才补」）。
- **⭐ 我的仪器第一版是坏的，照实记（准则 10）**：第一版正则**漏掉了已知正样本 `briefing.FORWARD_RISK_STAMP`**（它写作 `open(NAME, "w")`，而我的匹配只认「名字后面紧跟写点」）⇒ 我把改成 AST 版后**它才被抓住**。⚠ 同一版里「测试是否触达写点」用的是**名字子串**代理 ⇒ 报出 2 个**假阳性**：`factor_backtester._TRIAL_COUNT_PATH`（测试里只 `assert callable(fb._increment_trial_count)`，**不调用**）与 `limitup_pool.LOCK_FILE`（测试 `monkeypatch.setattr(m, "_acquire_lock", lambda: True)` **把锁函数整个桩掉**）⇒ **读测试后两条都被推翻**。⇒ ⭐ 本条的负结果**是**证据，⛔ 不是「我 grep 了」。
- **严重度：中低**（风险形状，非当前缺陷）。

### ⑤ [低] 今天那条被确立为 RULE 的判据，**只用在 3 道门里的 2 道**

- **在哪**：`.githooks/pre-commit` —— RULE 逐字「the hook's extension gate must be a SUPERSET of the scanner's read set」（`:199` 附近），今天被用来修 ⑧（`:207` `SCAN_RE`）与 ⑤（`:245` 减掉快照自己）。
- **一手证据**：该 hook 共 4 处扩展名门 —— `:85`（`\.md$` → `fence_check`）· `:128`（`\.(md|py)$` → `doc_consistency_check`）· `:163`（`^evals/`）· `:207`（`SCAN_RE`）。⭐ `doc_consistency_check` 的读集**不止**仓内 `.md`：`MEM = Path.home()/".claude"/"projects"/"C--Users-<USER>"/"memory"`（`:37`）并 `read_text` `MEMORY.md` / `MEMORY-INDEX-B.md` / `glob("work-style-*.md")` ⇒ ⛔ **这些文件永远不可能出现在 `git diff --cached` 里** ⇒ 那道门**不可能**成为它读集的超集。
- **违反**：准则 **[17]**（「这条逻辑作用在几个地方？我改了几个？」）+ **[06]**。
- **连锁的【方向】**：一批**只 stage 非 md/py**（例如只 stage 某个 `.json`/`.db` 产物）的提交，会**整支跳过**文档数字守卫与记忆索引守卫。⚠ **我判它为【低】**：① 本仓提交几乎总带 `.md`/`.py`；② 记忆索引过期会在**下一次** md/py 提交被拦（最终一致）；③ 该 hook 对这两道门**已如实写过 KNOWN LIMIT**（工作区 vs 索引）—— ⛔ 但那条 KNOWN LIMIT **不是这一条**。

### ⑥ [低] 「改了文件 ≠ 行为变了」：两个在跑进程 vs 今天的改动时刻表（逐条判了爆炸半径）

- **在哪**：`weekend_pipeline.py` PID 15256（启动 **09:00:00**，今天 = 周六 ⇒ `is_trading_day()` 为假 ⇒ **真的在跑**）· `-m src.web_server` PID 47332（启动 **13:28:12**）。
- **一手证据（读代码，⛔ 不用 mtime）**：
  - `weekend_pipeline.py::main` 第 184 行先调 `is_trading_day()` —— 它是**进程内唯一**用 `src/data/sources/sina_client.py` 的地方，而那句 import **在函数体内**（`weekend_pipeline.py:54`）⇒ ⭐ **它在 09:00 就已经把修复前的 `sina_client` 载入内存**；但重活（`step_money_flow_backfill` / `step_retrain` / `step_factor_symmetry`）**全部走 `_run()` → `subprocess.run`** ⇒ **新进程 = 新代码**。⇒ **爆炸半径 ≈ 0**（⚠ 唯一泄漏：`is_trading_day` 的判定用的是 09:00 那份，而它已执行完毕）。
  - `src/web_server.py` **模块级没有 `src.*` import**（只有 `json/os/re/socket/sys/threading/time`）⇒ `data_freshness_stale` 里那句 `from src.utils.calendar import get_calendar` 是**惰性**的 ⇒ ⭐ **该模块在活服务里是 13:28 那版还是 13:58 那版，取决于我第一次 `/api/health` 落在哪一侧** ⇒ `#127④` 的 `is_fallback` 与 warning **在活服务里可能根本不存在**。
- **违反**：准则 **[14]**（判据：从**跑着的那个进程**核对，⛔ 不是从文件系统）。⚠ **与 `audit-process` 的漏项 c 不同**：它说的是「对别人的分支是否变弱」，我说的是「当下正在跑的那份是旧的」。
- **严重度：低**。理由：① `weekend_pipeline` 的爆炸半径≈0（有证据）；② `web_server` 那一侧**只影响可观测性**（`#79` 与 `#98` 的实质修复都在 13:28 之前提交）；⛔ 但 **`sys.modules` 那一格我未核**（不 attach 进程）。

---

## ⭐ 我这一类的【漏项】（队长问：「没让你查的子形状还有哪些？」）

⛔ 不硬凑；每条给「为什么属本类」+「怎么查」。

| # | 子形状 | 为什么属本类 | 怎么查 |
|---|---|---|---|
| a | **改【返回形状】⇒ 老消费者解包会静默走错支** | 今天是三处 `[]`→`None` / `list`→`list|None` / `0`→`None`（`_load_prereg` · `fetch_sina_daily` · `resolve_pre_close`）。**我今天逐处核了调用点**（见「没问题」4）；⭐ 但**没有普查「全仓今天有没有别的返回形状变更」** —— 而这是「修一个东西」最典型的连锁面 | 对今天变更的函数逐个算 `ast` 返回字面量集合，与 `HEAD~N` 的做差集；差集非空 ⇒ 每个调用点问「它分得出 None/[]/{error} 三态吗」 |
| b | **撤回/回退（revert）之后的【残留物】** | 今天 `b4341f3` 撤回了「顺手改查询」⇒ ⭐ 库里那 **6027 个 `'empty'`** 仍被 `last_date >= ?` 当成「已完成」⇒ **撤回让缺陷回到原位**，而「写入侧已修」会让人以为这一条做完了（⚠ 提交信息与账本都写清了 ⇒ 属**已披露**，我登记的是**形状**） | 对每次 revert，问「它撤掉的那半，原本**解决过**什么？现在那件事谁在做」；`git log --grep=撤回 --grep=revert` |
| c | **修复改了【谁被叫】⇒ 调用方行为变** | ② 就是实例：口径门让兜底源的 frame 不落缓存 ⇒ **调用方（下一次调用）**从「命缓存」变成「再取一次」。⛔ 这类副作用**不在原缺陷描述里** | 对每个「新加了 `if` 不做事」的修复，问「不做事 ⇒ 下游那一步会多做什么」 |
| d | **修复的【顺序依赖】没有写下来** | 今天多对同日修复有隐含先后（`#98` 与 `#99` 改同一函数的两端；`#79` 与 `#127④` 互相引用；`#116①` 是 `#169` 的前置件——⚠ 后者**写下来了**，前者**没有**） | 对有引用关系的提交对，检查**有没有一处**写明「谁必须先落」；没有 ⇒ 下一个人可能只做一半 |
| e | **修 A 之后，B 的【校准】需要跟着换** | `#102` 改了量的口径 ⇒ 用它标定的阈值/分档（`chase_filters` 的 `main_net` 阈值、`ml/trainer` 的特征分布）是否还成立 ⇒ ⭐ 同族于今天立的 `A101`（「阈值未随之换」）⇒ **`A101` 只登记了一个因子，这是一类** | 对每个「改了数据但没改阈值」的修复，grep 该列的**消费方**，问「它有没有硬编码的分位/阈值」 |
| f | **同名的【孪生函数】只改一个** | 今天 `trading_daemon._record_trade_memory`（改了）⇄ `async_orders.AsyncOrderManager._record_trade_memory`（⛔ 不该改，其 docstring 逐字「失败静默不阻断撮合」，准则 23）⇒ ⭐ **这类要判的正是「意图相不相同」，⛔ 不是形状相不相同** —— 我今天核了，判**不改是对的**（见「没问题」7） | 对改名/同形函数对，**先读两边自己的 docstring**（准则 19），再决定 |
| g | **孤儿引用/孤儿产出（被推翻的处方还挂在别人的单子上）** | ⚠ **不重复** `audit-process` 漏项 b（推翻是否回传）—— 我加一句：**撤回后旧的账本行/旧的分片产出仍按旧结论被引用** | 同 b |
| h | **「修好了」的那一格【收口】是否与代码一致** | ⚠ 属 `audit-process` 的规程面，我不重复 | — |

---

## 未核项（+ 原因）

| 未核 | 原因 | 我能给的替代 |
|---|---|---|
| `weekend_pipeline` / `web_server` **进程内**实际持有的模块版本 | 需 attach/py-spy 或注入 ⇒ ⛔ 命令禁止碰在跑进程 | 我只给**静态**判定：`weekend_pipeline` 唯一 in-process 消费者已执行完（⇒爆炸半径≈0）；`web_server` 的 `calendar` 惰性导入**落在 13:58 哪一侧未知** |
| ② 的**请求量增量**（口径门不缓存 ⇒ 兜底源符号重取多少次） | 需跑采集或读 `source_chain.get_stats()` 的现网统计 | 方向已由代码确定（不落缓存）；量级待有数据的人现算 |
| ① 的三级降级**在生产里多久触发一次** | 要观测 `trading_calendar.json` 是否可读 + akshare 连通性；⛔ 我没触发过它 | `_load_cache` 的缓存文件实测**存在**（`<EXCLUDED_DATA_ROOT>\trading_calendar.json`，08-13）⇒ **当前不降级**；⚠ 「将来会不会降级」未核 |
| ② 里 `close_vals is None`（非空 frame 无 `close` 列）**是否可达** | 要逐源看列集，或加埋点 | 我已核 `SQLiteCache.get` 对过期条目**不删**（⇒ 收窄确实有语义），可达性未核 |
| `money_flow_daily` 那 47 万行在**日期/因子**上的分布 | 只量了总量与最新日；分日分布要更多只读查询 | 总量与最新日已量（见③）；「哪几天/哪个因子挨打最重」未核 |
| 全套 pytest 红/绿 | ⛔ 明令不跑（工作树共享 + 有重进程） | 我只**读**了 5 个新测试的共享状态面（见「没问题」9-10） |
| `#102` 的「口径边界标记」本仓是否有现成机制 | 只读了 `data_version.py` 的 docstring（它按 COUNT/MIN/MAX 判结构变更）⇒ 未普查别的机制 | 若无，则③的处方是「新造一个标记」，⚠ 需裁决 |

---

## 我认为【没问题】的（⚠ 也要写）

1. **编辑点的名字都存在（我今天连着查，因为昨天真栽过）**：`src/agent/trading_daemon.py:26` 有 `logger = get_logger(__name__)` · `src/data/money_flow.py:26` 有 · `src/data/sources/sina_client.py:38` 有 · `src/agent/memory_auditor.py:27` 有 `import re`（`memory_auditor` 用 `re.findall` 是安全的）· ⭐ `src/data/market/limitup_pool_mairui.py` **没有** `logger` ⇒ 所以 `_quota_used` 用 `print`（与它 `:174` 的惯例同形）—— **这是对的，不是漏**。
2. **`memory_auditor` 新增的 `WARN` 不改判决**：`src/agent/memory_auditor.py:369` 逐字 `"has_failure": any(c["status"] in (FAIL, "error") for c in checks.values())`，退出码也只据 `has_failure` ⇒ `THIN_N` 那条**只影响人读的报告**。✅ 双向核过（WARN 不在 `(FAIL,"error")` 里）。
3. **`_validate_content` 三个调用点全改了**：`src/agent/memory.py` 内 `_validate_content(content)` 计数 = 3（`remember` / trade-decision 侧 / 每日反思侧），且新测试 `tests/test_memory_reject_is_visible.py` 把这个计数**钉成断言**（`== 3`）⇒ 下次漏改会红。
4. **返回形状变更的三个调用点我都核了**：`preregister` 的 `{"error": ...}` 是**既有契约**（`constraint_judge.py` docstring 逐字「返回记录或 {error}」，且原有两条 `return {"error": ...}`）⇒ CLI 调用点 `constraint_judge.py` 已按 `if "error" in res` 处理 ✅；`fetch_sina_daily` 的三态（`None`/`[]`/list）在 `backfill_daily.py::main` 逐支处理 ✅；`resolve_pre_close` 的两条写路径（`stocks.py::fetch_stock_daily` 的 fallback 与 insert）都换成了它 ✅。
5. **两个 cache 实现的兄弟**：`src/utils/cache.py::FileCache.evict_by_size` **不是同一个缺陷**（它是「循环删到限额以下」，从未把「保留量」当「删除量」）⇒ 不改是对的；且生产侧 `cache.py::get_cache` 逐字 `from src.utils.sqlite_cache import get_sqlite_cache` ⇒ **修的那一处就是跑的那一处**（`sina_client`/`macro`/`fundamentals`/`shareholder` 全走 `get_cache`）。⚠ `FileCache` 仅 `data_lifecycle.py` 与测试直接用。
6. **`#106③`（itick 翻页）与它自己的三个抛点自洽**：`_ts = [b.get("t") ...]` + `if not _ts: break` 同时封住了 `KeyError`/`TypeError`/单元素 `min→None`；正常路径（全带 `t`）**逐字不变**。
7. **交易/守护侧的边界守住了（只报不改）**：`src/agent/trading_daemon.py::TradingDaemon._record_trade_memory` 今天**只加 `logger.warning`**（`exc_info=True`），⛔ 无 `raise`、⛔ 无 `return`、⛔ 不改判定，且有 `tests/test_trade_memory_failure_is_audible.py` 的**静态断言**钉住；它的孪生 `src/simulation/async_orders.py::AsyncOrderManager._record_trade_memory` 的 docstring 逐字「成交后写 trade_decision 记忆(原因 + 信号源)，**失败静默不阻断撮合**」⇒ ⭐ **同形但意图相反 ⇒ 不改是对的**（准则 23）；该 daemon 的注释也已把这个「为什么不改孪生」写下来了。
8. **新测试对共享状态是有交代的（我读到的部分）**：`test_daily_cache_caliber_gate.py` 的 `_clean_key` 逐字说明「本测试用的 cache 是**共享的** …… 单跑 4 passed，进全套就红 ⇒ 顺序依赖」⇒ 它**先删键再断言**；`test_sina_rate_limit_not_bypassed.py` 把 `FLOOR` 从 `0.14`（恰压 `0.2×0.7` 下界）降到 `0.05` 并给出实测分布与「未修时 = 0.0000」⇒ **两侧都有余量**；`test_trade_memory_failure_is_audible.py` 有**正对照**（先证明 `capsys` 看得见 structlog）且**弃用 `caplog`**（理由附实测表，且被分片订正过）。
9. **conftest 那一类：核实后【未找到第三个真实实例】**：21 个 src/ 候选里，两个「测试触达写点」的假阳性被读测试推翻（`_TRIAL_COUNT_PATH` 仅 `callable()`、`LOCK_FILE` 被整函数桩掉）；`src/utils/calendar.py::CALENDAR_CACHE_FILE` 的写点 `_save_cache` **不会被测试触达**（缓存文件实测**存在** ⇒ `load()` 在 `_load_cache` 就返回）。⚠ **但请读④的仪器自述** —— 这个负结果的强度来自「读测试」，⛔ 不是来自我的 grep。
10. **纪律面**：本报告全程 ⛔ 未编辑被跟踪文件、⛔ 未 git 写、⛔ 未跑全套 pytest、⛔ 未 attach 任何进程、⛔ 未打印任何凭据（DB 用 `mode=ro`，只 `COUNT`）。

---

## 一句话结论

今天「连锁/半成品」这一类的**真命中不是「有一处没改」，而是三对【同一天的两个修复互相不知道】**：① `#127④` 的 `is_fallback` 与它自己点名的消费者 `#79`（→ 节假日误报复活，无告警）；② `#98` 不落缓存 × `#99` 收紧节流（→ 兜底源符号的重取成本，没人算过）；③ `#102` 只修写入侧 ⇒ 表变**混口径且无边界标记**（→ 下游 4 个消费方在回补裁决前都在用不自洽的序列）。
⚠ 而**「派片期间不改分片要跑的工具」「另一个会话写同一账本」「单跑绿≠全套绿」「patch 的对象必须是被测读的那个」这四条今天各自都已有实例与处置** ⇒ 我这一类的下一层风险在**子形状 a–f**（改返回形状没普查、revert 残留、修复改了「谁被叫」、修复顺序依赖没写下、阈值没跟着口径换、孪生函数靠意图而非形状判）。
