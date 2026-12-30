# 2026-10-18 用户裁决批（21 条）—— 权威记录

> **as-of**：2026-10-18（本文件写于当日午后窗口；⛔ 文中不写到分钟，精确时刻见各落点的文件 mtime / 提交）
> **授权来源**：用户把下面 21 条**逐字贴回**并写明「全部确保最优！goal和因子一定要成功！」。该段用户原话即授权本身（按 [[user-direct-request-is-authorization]]，⛔ 不再要求逐字点名）。
> **本文件的作用**：把「裁了什么 / 落到哪 / 哪些只是裁决不是代码」一次写清。
> ⛔ **存在的理由**：`docs/goal1-negverdict-audit-20261016.md §6.3` 仍把 H-1/H-2/H-6 列为「未办」，而它们早在 10-16/10-17 就已落地 ⇒ 后来者读到那一段会**重做一遍**（本轮差点发生）。⇒ 本文件是**判决源**；与它冲突的旧清单以本文件为准，并在旧清单处标注。

## 0. 读法（三类，⛔ 不许混读）

| 类别 | 含义 | 本批条数 |
|---|---|---|
| **已落地** | 文件/库已改，且有复跑读数 | 11（L-1 · L-2 · L-3 · **G-2 shadow** · G-3 · **G-6** · **G-7** · H-3 · H-4 · H-5 · H-7） |
| **已办·未改** | 逐条核过：**代码早就是裁决要的样子**，本批**一个字节都没动** | 3（H-1 · H-2 · H-6） |
| **只裁不做** | 裁决 = 不动，且**不该有代码落点** | 4（G-1 · G-8 · G-9 · G-10） |
| **装置已建·口径已定** | 装置已落地并有复跑读数；「几窗为正才算过 / 组合过不过」的**口径已于 2026-10-18 由用户逐字定**（见 §5.4 / §5.5） | 2（G-4 · G-5） |
| **口径记录** | 只补一条统计语义 | 1（A93） |

合计 **21**（10 G + 3 L + 7 H + 1 A93 = **21** ✓）。
⚠ 附：`B17 订正` 随 H-5 一并核过，但它**不在**这 21 条里（旧版 §0 把它算进分母，导致 7+4+10+1=22 而正文写 21 —— 2026-10-18 订正）。

---

## 1. 总表

| # | id | 裁决要点 | 类别 | 落点 | 状态 |
|---|---|---|---|---|---|
| 1 | L-1 | A5 §2.5.1f：`版本管理` 由「说不清」改记「未声明」 | 已落地 | `docs/marathon/A5-llm-instantiation.md:478` 及计数表 | ✅ |
| 2 | L-2 | 结构计数以 **5/16** 为准（按其自身定义），同处并列严格 GOAL §0 口径 **2/16**；旧 `3/16` 标历史⛔不删 | 已落地 | 同件 `:731-738` | ✅ |
| 3 | L-3 | `HAS*` 面计入结构计数分子，但⛔不与表内 ✅ 同权；星号保留、理由写进表头 | 已落地 | 同件 `:733-735` | ✅ |
| 4 | G-1 | 暂不解冻 11 道判决闸，等 A-1 诊断结果再定解冻范围 | 只裁不做 | 本文件 §4 | ✅（裁决有效） |
| 5 | G-2 | `INCONCLUSIVE_LOW_POWER` 先以 **shadow 模式**统计影响面（只记录、不改判决） | 已落地（shadow） | `scripts/g2_lowpower_shadow.py` · 本文件 §5.1 | ✅ |
| 6 | G-3 | DSR 试验数 T 改为每年 1 月按独立因子族重估并写 as-of，不再固定 45 | 已建 | `scripts/record_dsr_trials_asof.py` + `docs/dsr-trials-asof.jsonl` | ✅ |
| 7 | G-4 | h≥20 长周期族改用滚动窗口（walk-forward）检验 | 装置已建（判决口径待用户） | `scripts/g4_walkforward_feasibility.py` · `scripts/g4_walkforward.py` · 本文件 §5.4 | 🟡 |
| 8 | G-5 | 建组合层检验（族间相关 <0.5 且组合 IR > 单族最大 IR），先 shadow | 装置已建（**只出描述，⛔ 不改判决**） | `scripts/g5_portfolio_shadow.py` · 本文件 §5.5 | 🟡 |
| 9 | G-6 | 所有因子判决加 12 个月有效期，到期重判 | 已落地（**只对新判决生效**） | `src/agent/factor_registry.py::record_expiry` · `scripts/verdict_expiry_scan.py` · `tests/test_verdict_expiry.py` · 本文件 §5.3 | ✅ |
| 10 | G-7 | PASS/NARROW 自动写入 `factor_pnl_tracker` 观察名单（纸面账本、隔离执行轨） | 已落地 | `src/agent/factor_registry.py::record_verdict` · `tests/test_verdict_bridges_to_observation.py` · 本文件 §5.2 | ✅ |
| 11 | G-8 | 小周期族（h≤5）暂不立项（无分钟因子/低延迟通路） | 只裁不做 | 本文件 §4 | ✅ |
| 12 | G-9 | 覆盖率 20% 暂不改分市值档，先做分层诊断 | 只裁不做 | 本文件 §4 | ✅ |
| 13 | G-10 | 置换闸暂不降级，等 A-1 诊断证明与 DSR 重复后再议 | 只裁不做 | 本文件 §4 | ✅ |
| 14 | H-1 | 证伪清单为 direction 来自推断的行加「direction 未实测」 | 已办·未改 | `src/agent/factor_researcher.py:872-880` | ✅ |
| 15 | H-2 | `freshness_sentinel.py` 的 `etf_premium_nav_daily` 容差 0→1 | 已办·未改（**更强的第二支已落地**） | `scripts/freshness_sentinel.py:1329-1331` | ✅ |
| 16 | H-3 | P3-CENSUS 最硬 5 条 verdict 改「无消费者·上游族已死」 | 已落地 | `docs/audit-staleness-20260925/P3-CENSUS.md:123-126,195` | ✅ |
| 17 | H-4 | 用 qfq 重算回填 `market_state_daily` 缺的 22 个交易日；`#54` 保持 ⏳ 直到覆盖率 = 分母 | 已落地（**源侧换成 `stock_daily`，见 §2.4**） | `src/analysis/regime.py` · `src/analysis/market_breadth.py` · `<EXCLUDED_DATA_ROOT>/minute_bars.db` | ✅ 53/53 |
| 18 | H-5 | `debt_to_asset` dead → filter（写 `factor_registry`）+ B17 订正 | 已落地 | `market_data.db::factor_registry` · `FILTER-CANDIDATES.md:25` | ✅ |
| 19 | H-6 | `gate_rejections.reason` 标签改成闸门自称口径 | 已办·未改 | `src/agent/trading_daemon.py:1391-1398` | ✅ |
| 20 | H-7 | A5 的 C-M3 复活条件以 §3 行为准，处内两处改为逐字指向 | 已落地 | `A5-llm-instantiation.md:256,308` | ✅ |
| 21 | A93 | 「无状态格」不计入 open，但每次统计必须同时打出其条数 | 口径记录 | 本文件 §7 | ✅ |

---

## 2. 已落地明细（L/H 类 7 条；G 类见 §5.1 / §5.2 / §5.3）

### 2.1 L-1（`A5-llm-instantiation.md`）
§2.5.1f 计数表：`未声明` 行 = **4**（推理/解码 · 上下文/记忆 · 多模态 · **版本管理**）· `说不清` 行 = **7**（蒸馏 · 部署 · 对齐/RLHF · 量化/压缩 · 安全/护栏 · 服务化/观测 · 硬件/拓扑）。改动由脚本逐字断言前后态，⛔ 未改任何终判。
⭐ **两个口径不许混**：用户批准句里的「说不清 7」是**表内原始格计数**；该表底部早就有一行「蒸馏 → 可声明」的指针 ⇒ 指针之后 `说不清 = 6`、`可声明 = 3`。两处文字都已写明，⛔ 不要用一个去覆盖另一个。

### 2.2 L-2 / L-3（同件 `:731-738`）
`结构计数 = 5/16`：`评测/课程` · `持续学习/抗遗忘` · `蒸馏` · `量化/压缩` · `版本管理`。
`HAS*` 两行（后两者，来自表外小节 `§2.5.1k` / `§2.5.1l` 的补足）**计入分子，但不与表内 ✅ 同权**。
旧读数 `3/16` 保留并标「旧读数 · 作废」—— ⛔ 不删。
下游 `:759` / `:824` 两处历史断言已就地加注（「当时写作 2/16 / 3/16；2026-10-18 裁决 L-2 后 = 5/16」）。

### 2.3 H-7（同件 `:256` / `:308`）
两处 C-M3 复活条件改为**逐字引用** `§3` 收线台账那一行：
> 「L2 的界出现**方向**（单调性/上界）而非仅下界，**或**出现一档**不与 3B↔7B 同维**的新容量预测（⛔ 同维翻版不算，正撞 `GOAL R4`）」

### 2.4 H-4 —— 回填 + 一处**必须**的前视修复
- **前视缺陷（落地前发现并修）**：`write_market_state(day)` 回填历史日期时，原代码调 `compute_market_breadth()`（无参数）⇒ 拿到**今天**的宽度并赋权 1.0 写进历史 `market_trend`。
  ⇒ 给 `regime.compute_market_breadth` 加 `asof` 参数（`asof=None` 与旧行为**逐字节相同**，含缓存读写两处守卫），并由 `market_breadth.write_market_state` 传 `asof=day`。
  **点内测**：`2026-07-29 / 2026-08-19 / 2026-09-08` = `0.8676 / 0.4380 / 0.1648`（若仍取"今天"则三点应全等）。
- **口径订正（⚠ 与授权句不同，必须记）**：授权句写的是用 `stock_daily_qfq` 重算；实际回填走的是**该生产者自己的源** `stock_daily`（`compute_daily_breadth` 本来就只读它）。⛔ 这不是偷懒：换成 qfq 会让回填行与既有 31 行**两个数据源**，而 `up_down_ratio` 的语义是「当日涨跌家数」，除权日 qfq 与 raw 的涨跌方向可不同。⇒ **同表同列必须同源**。
- **结果**：`2026-07-28 → 2026-10-16` 交易日 **53** 个，表内 **53** 行，缺 **0**、多 **0**；`sh_ma20` 逐点复算与生产者公式一致（抽样 3 点逐位相等）。

### 2.5 H-3（`P3-CENSUS.md`）
5 条（A9 的 4 条 + A11 的 1 条）verdict：`已证伪` → `无消费者·上游族已死`。其余 26 条留档不改。脚本逐行断言前态 + 断言「恰好 5 处替换」。

### 2.6 H-5（`market_data.db::factor_registry`）
经 `factor_registry.register()`（唯一合法入口，同时写 `factor_interventions` 审计行）：
`debt_to_asset: dead -> filter`，`who = 用户裁决 H-5（2026-10-18）`；现态 `{'state': 'filter', 'since': '2026-10-18'}`。

---

## 3. 已办·未改（3 条 + B17 附带核对）—— 本轮**核实后一个字节都没动**

| id | 裁决 | 现场 | 为什么不再改 |
|---|---|---|---|
| H-1 | 加「direction 未实测」 | `factor_researcher.py:872-880` 已有 `⚠ **direction 未实测**（n/n_attempts …）`，由 `_ninf` 守卫 | 已生效 |
| H-2 | 容差 0→1 | 已落地的是**更强的第二支**：`SOURCE_EXPECT_LAG_TD = {"etf_premium_nav_daily": 1}`（`freshness_sentinel.py:1329`），消费处 `:1361` | ⚠ 若照字面把 `RULES` 的 tol 改 1，会**回退**已授权的修法并放宽「比期望更旧」那一侧 |
| H-6 | 改 `gate_rejections.reason` 措辞 | `trading_daemon.py:1391-1398` 已写 `因子闸门:扣费后无正边[...]`，注释逐字记着 10-16 订正与「历史行不改写」 | 已生效 |
| B17 | `FILTER-CANDIDATES.md` 的 MIS_KILL→CONSISTENT | `FILTER-CANDIDATES.md:25` 已于 2026-10-17 订正 | H-5 的文档半早已完成 |

⚠ **这一节的教训**：`docs/goal1-negverdict-audit-20261016.md §6.3` 的快照把这些列为「未办」。**判「办没办」不许读快照，必须读现场**（本轮每条都读了现场）。

---

## 4. 只裁不做（4 条，G-1 / G-8 / G-9 / G-10）

裁决 = **不动**。⛔ 「没做」不是「漏做」：

- **G-1**：11 道判决闸**暂不解冻**。解冻范围等 A-1 诊断（余量 AUC / 放松前沿）出来再定。
- **G-8**：小周期族（h≤5）**暂不立项** —— 系统无分钟因子、无低延迟通路。
- **G-9**：覆盖率 20% **暂不改分市值档** —— 先做分层诊断。
- **G-10**：置换闸**暂不降级** —— 等 A-1 诊断证明它与 DSR 重复后再议。

⇒ 这四条**没有代码落点，也不该有**。将来若有人把它们读成「待办」，以本节为准。

---

## 5. G 类机制（10 条：**已建 6** / 只裁不做 4；G-4 · G-5 的**判决口径已于 2026-10-18 由用户定**）

### 5.1 G-2（已建 · shadow）—— `scripts/g2_lowpower_shadow.py`

**只记录、⛔ 不改任何判决**：脚本读 `scripts/_nw_t_rerun_results.jsonl`，算
`SE = |net| / |t|` ⇒ `MDE80 = z · SE`（`docs/gate-layering-design-20261018.md` §12.3 的公式，
⛔ 不另估 `T_eff`），按顾问三态分类：`MDE80 > δ_econ` ⇒ 低功效 · `CI 上界 < δ` ⇒ 真·无 α ·
`CI 下界 > 0 且点估计 > δ` ⇒ PASS · 其余 ⇒ 判不了。

**复跑**（Python 3.14.6，`python -X utf8 scripts/g2_lowpower_shadow.py`，rc=0）：

- 分母 = **99**（33 族 × 3 horizon，**全部是 FAIL**）⇒ 只能说「在这 99 条 FAIL 里」，⛔ 不是全部因子。
- 主口径（双侧 `z=2.8016`，与闸① 的 `|t|>=2` 同口径）：

| δ_econ | 低功效 | 真·无 α | 判不了 | PASS 候选 |
|---|---|---|---|---|
| 0.1% | **99** | 0 | 0 | 0 |
| 0.2% | 91 | 8 | 0 | 0 |
| 0.3% | 79 | 20 | 0 | 0 |
| **0.5%** | **55** | 43 | 1 | 0 |
| 1.0% | 26 | 70 | 3 | 0 |

- 单侧更松（`z=2.4865`，δ=0.5% ⇒ 低功效 47 / 无 α 51）；⛔ 两版并列印出，不许挑好看的。
- 3 个 horizon **全低功效**的族（δ=0.5% 双侧）：`pcf_ncf · ps_ttm · rating_upgrade · sector_ret · size · smart_analyst`（6 个）。
- ⚠ **δ_econ 本仓没有标定值** ⇒ 本件给的是**曲面**，⛔ 不给「该用哪个 δ」的结论。
- 自证：`--selftest` 8/8 PASS（含 δ 扫描双向、全缺字段 ⇒ `UNDECIDABLE` 而⛔非 PASS）。

⇒ 结论只到这一层：**在现有 FAIL 里，低效样本的占比对 δ_econ 极度敏感**（0.1%→1.0% 之间从 99 掉到 26）。
「要不要引入第四态」仍是 §11 待裁项，本件不替它做决定。

### 5.2 G-7（已建）—— 判决 → 观察名单的桥

**落点**：`src/agent/factor_registry.py::record_verdict()`。选它是因为它是**唯一**的判决落库入口
（CLI `verdict` 也走它）⇒ 「自动」= 不再依赖人跑第二条命令，⛔ 不是在 backtester 里加钩子。

**行为**（四个方向都由 `tests/test_verdict_bridges_to_observation.py` 守着）：
1. `PASS` / `NARROW` **且**给了 `direction` ⇒ `factor_pnl_tracker.add_observation(...)`，
   `trigger` 取判决值（两源可分辨）、`is_context` 带 `verdict`；
2. `FAIL` ⇒ **不写**（反向夹逼，否则「自动进观察名单」会变成「所有判决都进」）；
3. `PASS/NARROW` **缺** `direction` ⇒ `observation = {ok: False, reason: "缺 direction ⇒ …"}`
   —— ⛔ 不猜方向（猜出来的条目会污染前向对账）、⛔ 也不静默跳过；
4. 观察层抛异常 ⇒ 记进返回值（`ok=False` + 异常类型），**判决本身仍然落库**（桥失败不连坐判决）。
⛔ 只写观察层，不碰 `execution_track` / 两个账户账本。
⚠ `expected` 缺省 `None` ⇒ 不占 `_MAX_EXPECTED_ENTRIES` 配额。

**实测**（Python **3.11.9**，`C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe -m pytest tests/test_verdict_bridges_to_observation.py -q`；⚠ 3.14.6 那条没装 pytest）：
- 真版 **6 passed**；
- 已知坏版（`PYTHONPATH=logs/tmp … -p _knownbad_g7`，把 `record_verdict` 换成不调桥的包装）⇒
  **4 failed, 2 passed**（红 = PASS/NARROW/缺 direction/异常四条；绿的两条本就不该触发桥）。
- CLI 冒烟（tmp 代理库 + 代理 config，⛔ 生产零写）：`--direction high --horizon 3` ⇒
  `观察名单: 已追加`，盘上条目 `trigger=PASS/direction=high/horizon=3`；缺 `direction` ⇒
  `观察名单: 未写 — 缺 direction …`，盘上 0 条。

### 5.3 G-6（已建）—— 判决 12 个月有效期

**落点**：`factor_registry.record_verdict()` 在每次判决后调 `record_expiry()`，追加一行到
`docs/verdict-expiry.jsonl`（append-only 旁挂）。

**为什么是旁挂而不是给 `factor_registry` 加列**：加列 = 对 **10.85 GB 生产库**做 DDL，
而本机制**只对新判决生效**（⛔ 不许事后改口径）；仓库已有同形状先例（`docs/dsr-trials-asof.jsonl` / 观察层 config）。
⇒ ⚠ **老判决一行都没有 —— 这是裁决的作用域，不是漏做**。扫描件把「日志里没有」单列成
`NO_RECORD`，⛔ 不并进 `EXPIRED`。

- **日历月加法**（⛔ 不是 365 天近似）：`_expiry_of(2026-10-18) = 2027-10-18`；月末夹逼
  `2026-01-31 + 1 月 = 2026-02-28`（闰年 `2028-01-31 + 1 月 = 2028-02-29`）。
- **同日同判决重复调用 = no-op**（重跑判决命令不堆重复行）。
- **写失败不连坐判决**：`expiry = {ok: False, reason}`，判决本身已落库。
- **扫描件** `scripts/verdict_expiry_scan.py`：三类 `EXPIRED / DUE_SOON(≤90 天) / ACTIVE` +
  一类 `NO_RECORD`；`--strict` 下有 `EXPIRED` ⇒ rc=1。「当天到期」= `DUE_SOON`（⛔ 不是 `EXPIRED`）。
- ⛔ 扫描件**不自动重判、不改判决、不写库** —— 到期只表示「该重跑一次」，重判权限不在脚本。

**实测**：`--selftest` **7/7 PASS**（Python 3.14.6，rc=0）；`tests/test_verdict_expiry.py`
**8 passed**（Python 3.11.9）。已知坏版（把 `expires_at < asof` 改成恒假 ⇒ `EXPIRED` 永不成立）
⇒ **2 failed, 6 passed**（边界用例 + NO_RECORD 分离用例变红），恢复后 sha256 逐位相同、8 passed。
CLI 冒烟（tmp 代理）：PASS/NARROW 均打印 `有效期: 至 2027-10-18（12 个月）`；
⚠ 生产 `docs/verdict-expiry.jsonl` **至今不存在**（G-6 之后还没有新判决），测试零写生产。

### 5.4 G-4（装置已建 · 判决口径待用户）

**落点**：`scripts/g4_walkforward_feasibility.py`（前置定量）+ `scripts/g4_walkforward.py`（runner）。

**做法**（⛔ 不新造估计量）：用回测器**自己的** `_backtest_series` 跑一遍全段，把逐日行 `r`
**按日期切片**，每窗调**同一个** `_summ` 重新汇总 ⇒ 净超额 / NW-t 公式与全段逐字相同，变的只有样本。
⚠ 不调 `_increment_trial_count()`（本件不是新搜索）⇒ 不污染 DSR 的 T。

**前置定量实测**（Python 3.14.6，rc=0）：全序列 **2618 交易日 / 12,811,501 行**；
切点 = **行数** 70% ⇒ **`2024-05-20`**，测试段 **585 个交易日 ≈ 2.42 个日历年**
（⚠ 设计件 §5 的「3.23 年」= **日历跨度的 30%**，两个口径不是一回事；本件用实测值）。

| 窗口 | 每窗交易日 | 完整窗数 | 每窗 n_eff(h=20) | MDE 放大 |
|---|---|---|---|---|
| 3 月 | 63 | 9 | 3.1 | ×3.00 |
| 6 月 | 126 | 4 | 6.3 | ×2.00 |
| 12 月 | 252 | 2 | 12.6 | ×1.41 |
| 24 月 | 504 | 1 | 25.2 | ×1.00 |

可判条数（每窗 MDE80 ≤ δ_econ）：δ=1% 时 **全段 14/33 · 6 月窗 3/33 · 12 月窗 8/33**。

**runner 实测**（Python 3.11.9，rc=0，`--scope test`，12 月窗，h=20）：

- `size (low)`：全段 net **+0.01755** t=+1.742 ⇒ 窗1 `2024-05-20→2025-06-03` **+0.04824** t=+2.794 /
  窗2 `2025-06-04→2026-06-16` **−0.01595** t=−2.635 ⇒ **两窗反号**。
- `moneyflow_surge (high)`：全段 −0.00564 t=−5.446 ⇒ 两窗 −0.00864 t=−6.022 / −0.00212 t=−2.140 ⇒ 同号。
- `--scope full`（2016→2026）10 窗：`moneyflow_surge` **0/10 窗为正、8/10 窗 |t|≥2**。

⚠ **已知不一致（不藏）**：runner 的全段读数与 `scripts/_nw_t_rerun_results.jsonl` 有 3%~24% 差异
（size 0.01755 vs 0.01813；moneyflow_surge −0.00564 vs −0.00453）⇒ 两个工件**不可互换**，
引用时必须说明取自哪一个。

⭐ **判决口径已由用户 2026-10-18 逐字定**（原「几窗为正才算过」不再是开口）：

> δ_econ=1%（与 G-2 共用同一个常数）；某窗 MDE80≤δ_econ 才算可判；≥2 个可判窗且每窗 net>0、
> net NW-t≥2 ⇒ 过；任一可判窗 net≤0 或 t<2 ⇒ 不过；可判窗<2 ⇒ 判不了（维持原判决并记
> WF_INCONCLUSIVE，不记不过）。主判用 12 个月窗，6/3 个月窗只作描述。

**落地**（`scripts/g4_walkforward.py`，2026-10-18）：
- `Z_TWO_SIDED=2.80159` / `DELTA_ECON=0.01` / `PRIMARY_WINDOW_MONTHS=12` / `NET_T_MIN=2.0` 四个常数**只定义一次**；
- `mde80(net,t)=Z×|net|/|t|` —— **与可行性脚本 `:143` 同一个公式**，⛔ 不另造尺；
- `judge_windows()` 出三值 `PASS / FAIL / INCONCLUSIVE`，并在输出里带 `orig_verdict` /
  `effective_verdict` / `WF_INCONCLUSIVE`（判不了 ⇒ **effective 仍取原判决**）；
- `--extra-windows 6,3`（默认）只算描述，⛔ 不参与判决；12 月窗是唯一主判。

**自证（都要能变红）**：
- `--selftest` **8/8 PASS**（新增 4 条：MDE 公式 / 可判边界**双向** / 三值**双向** / 判不了≠不过）；
- `tests/test_g4_walkforward.py`（已进 `.githooks/pre-commit` 白名单）**10 passed**；
- 已知坏版 A（可判判据 `≤` 改成 `<`）⇒ **1 failed**（正是边界那条），恢复后 sha256 逐位相同；
- 已知坏版 B（`INCONCLUSIVE` 改成 `FAIL`）⇒ **2 failed**（判不了≠不过 + 空窗不算过），恢复后逐位相同。

⚠ **复算与文档一致**：按 `MDE80=2.80159×|net|/|t|` 对 `_nw_t_rerun_results.jsonl` 的 h=20
**33 行**逐条重算「每窗可判条数」⇒ δ=1% 时全段 **14** / 6 月窗 **3** / 12 月窗 **8**，与前面那张表逐格相等。

**守卫**（在自动通路上）：`tests/test_g4_walkforward.py` **5 passed**（Python 3.11.9）；
已知坏版（`sign_consistent` 恒 True）⇒ **1 failed, 4 passed**，恢复后 sha256 `4fe44cec…` 逐位相同。

### 5.5 G-5（shadow 在建）

`scripts/g5_portfolio_shadow.py`：族划分**直接读** `scripts/backtest_factor_families.py` 自己声明的
`FAMILIES`（4 族）⇒ **分母就是这 4 族，⛔ 不声称覆盖全部因子族**。每族按该脚本 `:100-109` 的构造
（方向统一 + `pd.concat(axis=1).mean(skipna=True)`）合成，再用 `_backtest_series` 出逐日净超额。
条件：族间 **|ρ| < 0.5**（⛔ 负相关不许绕过阈值）**且** 组合 IR **严格大于**单族最大 IR。
`--selftest` **4/4 PASS**（相关双向 / |ρ| 阈值双向 / IR 边界（相等不算过）/ 空输入≠过）。
**守卫**：`tests/test_g5_portfolio_shadow.py` **8 passed**（3.11.9）；已知坏版（阈值去掉 `abs()`
⇒ 负相关绕过）⇒ **1 failed, 7 passed**，恢复后 sha256 `458a9048…` 逐位相同。

⚠ **还没有权威全量读数**：第一次全量跑（tail 截尾对齐版）出过一组数
（组合 IR −0.389 vs 单族最大 −0.170；`value_core×value_full` ρ=+0.844 ⇒ 两条都不过），
但它用的是**按长度截尾**对齐 ⇒ 已被判为口径不严，**⛔ 不得引用**；
改为按日期取交集后的重跑**被 harness 因内存压力杀掉**（2026-10-18 13:00，run2 日志只到「面板 …」之前一行，零结果）。

⭐ **量过「为什么现在跑不了」**：`_data()` 单帧面板的实测峰值 = **5,911 MB**（读数就记在
`src/agent/factor_backtester.py:1408-1409` 的注释里：带 `.copy()` 时 12.2 GB 被杀 / 去掉后 5,911 MB），
而 2026-10-18 13:10（`date` 与读数同一条命令）实测**空闲物理内存 3.87 GB / 15.69 GB** ⇒ **连把面板装进来都不够**，
⛔ 这不是「排期偏好」，是硬约束。
⇒ 用户 2026-10-18 定序：**G-5 全量重跑排到四臂第一轮出完整集之后**；
⚠ 同一条内存约束**也挡着** G-4 的 33 因子全量跑（§5.4），两件**同因**、⛔ 别当成两件独立排期。

✅ **两份守卫已进提交钩子白名单**（用户 2026-10-18 裁：「只加两行，不改任何判据」）：
`.githooks/pre-commit` 的常跑列表现在**解析出 34 项**（改前 32；另一会话的
`test_pending_waiting_group_caliber` 与本次两条并存 ⇒ ⛔ 没有覆盖别人的在飞改动）。
验证走的是**钩子自己的通路**：把列表原样交给 pytest ⇒ **183 collected / 183 passed**，
其中 `test_g4_walkforward` + `test_g5_portfolio_shadow` 贡献 **18** 条（`--collect-only | grep -c` 实测）。

⭐ **G-5 的去向已定**（用户 2026-10-18 逐字）：「G-5 长期保持 shadow，不升级为判决条件；
等因子族全集有独立来源定义后再议。」⇒ §0 的「口径未定」对 G-5 = **不升级**，不是「还没想好」。

### 5.6 三项 GPU 诊断的排期（用户 2026-10-18 逐字定）

> 「三项 GPU 诊断（底模单跑 4 个 prompt、那 10 行的 logit margin、删 10 行反事实重训）
> 排在四臂链第一轮完整集之后，做法是停在 run 边界再插，不打断正在训练的 run。」

- **对象**：`docs/negative-result-reaudit-20261018.md` §6 里那三条 **GPU=要** 的项（现在是 §3.2 的证伪实验 1/2 与 §5 第 4 条）。
- **插入点**：**run 边界** —— 一个 run = 一次 `_train7b_student.py` + 一次 `_eval_magnet_arm.py`
  （`_chain_four_arms.sh:87-90`）。⛔ **不在一个 run 中途停**：链本身是按 run 串行的，
  挡在它前面的是 GPU-idle 闸（连读 10 次 ≤2000 MiB / 30 s 间隔）。
- **为什么不能提前插**：提前插 = 要么跟正在训练的 run **抢同一张卡**（本机单卡，H 禁令：⛔ 不并 GPU），
  要么 kill 训练 ⇒ 那个 run 作废重训（≈3.8 h/run）。
- **完成判据**：三条各自有读数落盘（4 个 prompt 的底模回复 / 10 行的 logit margin 数值 / 反事实重训的前后对比），
  且**三条全部落盘后**才允许在 §3.2、§5 第 4 条上把「未证」改成判决。
- ⚠ 「四臂链第一轮完整集」= `_ruler_runs/` 里 **4 臂 × 6 seed = 24 件** `ruler1` 结果齐；
  **现状（2026-10-18 13:24 读数）只有 4 件**（seed `20261015` 全四臂）⇒ 还差 20 件。

⚠ `G-1 / G-8 / G-9 / G-10` 是**只裁不做**（§4），⛔ 不要在上面这几节里找它们。

---

## 6. G-3（已建）

`scripts/record_dsr_trials_asof.py`：只读 `factor_backtester.DSR_N_TRIALS` 与 `factor_library.independent_factor_count()`，**不写回、不改常量、不碰 `_verdict`**；落 `docs/dsr-trials-asof.jsonl`（一年一行，同年重复运行 = no-op）。
现有记录：`as_of 2026-10-18T00:31:56+08:00 · T=45 · independent=45 · n_factors=48 · n_non_independent=3 · factors_sha256_16=1da7ae3dd50c4a69`。
⇒ 从此「闸门变了」与「数据变了」可分。

---

## 7. A93（账本语义）

- 「**无状态格**」**不计入 `open`**（按首标记权威它不是待办），但**每次统计必须同时打出它的条数**。
- 现状（`scripts/backlog_status.py` 自己的输出）：**按表头点名的状态列取 446 条 / 回退末格 132 条（= 无状态格）**；另一行 **「格内无标记（unknown）= 128 条」**。
  ⚠ **128 与 132 不是同一个量**：128 = 「格内没有标记」的条目数（旧判据域），132 = 「连状态列都没有」的条目数。⛔ 不许互相替代、⛔ 不许相加。
- 本条**只报不改** —— 与仓里 `_body_done_ids` 的既有策略一致。

---

## 8. ⚠ 本轮新发现（✅ **已于 2026-10-18 授权修复**）：`market_state_daily.sh_close` 有 4 行是**平安银行**的价格

- **事实**：`2026-07-28 / 07-31 / 08-03 / 08-04` 四行 `sh_close` = `11.20 / 11.63 / 11.62 / 11.44`，**与 `stock_daily` 的 `000001`（平安银行，深市）逐位相等**，与 `index_daily` 的 `000001`（上证指数，同日 `3813.315 / 3832.262 / 3809.663 / 3822.285`）相差 **−99.7%**。
- **来源**：不是本次回填写的（这 4 天不在缺的 22 天里）。是**更早的写者**把 `000001` 解析到了股票表。另两行 `07-30 / 08-05` 偏差 −0.53%/−0.52%，性质不同（像旧快照），⛔ 不并入本条。
- **影响**：唯一自动消费者 `src/ml/trainer.py:258` 属 08-30 已收线的 ML 线 ⇒ **实盘影响 = 0**；但 `sh_close` 在表里就是**错的**。
- **为什么不顺手改**：这是**改写生产库里既有的 4 行**，H-4 的授权面是「回补缺的 22 天」，⛔ 不覆盖它。⇒ 需要你点名（可复制）：
  > 把 `minute_bars.db::market_state_daily` 里 `2026-07-28 / 07-31 / 08-03 / 08-04` 四行的 `sh_close`、`sh_ma20`、`market_trend` 用该表自己的生产者 `write_market_state(<date>)` 重算覆盖（理由：这 4 行的 `sh_close` 是平安银行价格，不是上证指数）。

✅ **已修（2026-10-18，用户逐字授权后执行）**：
- **before 快照**：`logs/tmp/_msd_before_20261018.json`（4 行 × 8 列全量 + 同日 `index_daily` 值）；
  **after**：`logs/tmp/_msd_after_20261018.json`。
- 执行 = 生产者本身 `write_market_state(d)` ×4 ⇒ 返回值 **True / True / True / True**（rc=0）。
- **校验**：四行 `sh_close` 现在与 `index_daily` 的 `000001` **逐位相等**
  （`11.20→3813.315` · `11.63→3832.262` · `11.62→3809.663` · `11.44→3822.285`）。
- ⚠ **副作用照实记**：该生产者 `INSERT OR REPLACE` **整行 8 列** ⇒ 同时把这 4 天的
  `sh_ma20 / up_down_ratio / limit_up_count / limit_down_count / total_turnover` 从 **NULL**
  填成实算值，`market_trend` 从 `RANGING` 变成实算 regime（3×STRONG_BEAR / 1×WEAK_BEAR）。
  ⇒ 这次修复**顺带补上了 4 天的宽度列**，⛔ 不是「只改了 3 列」。

---

## 9. ⛔ 不要重读成 open 的地方

| 文件 | 位置 | 它现在会说什么 | 以本文件为准 |
|---|---|---|---|
| `docs/goal1-negverdict-audit-20261016.md` | §6.3 | H-1/H-2/H-6「未办」 | 三条均已生效（§3） |
| 同上 | `:1464` ⑦ | 「H-4 二选一，待点名」 | H-4 已落地，53/53（§2.4） |
| `docs/anchor/handoff/001595.md` / `001599.md`…`001606.md` | next | 「⑭ 回填 · ⑮ debt_to_asset 仍等用户原话」 | ⑭⑮ 均已落地（§2.4 / §2.6） |
| `docs/marathon/A5-llm-instantiation.md` | 旧 `3/16` 行 | 结构计数 3/16 | 5/16（§2.2），旧值保留为历史 |
| `logs/tmp/_mc4/_chain_four_arms.sh` | `:10` | 「评测 = **冻结** `_eval_magnet_arm.py`（⛔ 一字不改）」 | ⚠ **这行注释现在是旧的**：用户 2026-10-18 裁「只改 `_eval_magnet_arm.py`」⇒ 它**已新增**旁挂 `patch_raw_capture()`。真正冻结的是 `scripts/mc4_probe_eval.py`（**确实一字未动**）。⛔ 该脚本**正在运行**（后台 `bf0uyoqb1`）⇒ **本轮不改这一行**（改运行中的 bash 脚本会按字节偏移静默错位）；等链停下再改注释，或直接以本行为准 |
