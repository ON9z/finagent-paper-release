# 因子侧缺陷 F1–F5 取证与修复（2026-09-19）

> 任务：审计并修复「因子侧」未处理缺陷（brief 清单 F1–F5）。
> ⛔ 全程未对 `market_data.db` / `minute_bars.db` 执行任何写操作；所有查询走 `file:...?mode=ro`。
> 探针的写副作用一律重定向到临时库（`persist_db=` / `monkeypatch DB`）。
> 标注约定：**【实测】** = 本次跑出的原始输出；**【转述】** = 仅引自记忆/文档，未独立复现。

---

## 0. 测试基线（前后带时刻）

| 时刻 | 命令 | 结果 |
|---|---|---|
| 2026-09-19 20:22:50 → 20:23:24 | `python -X utf8 -m pytest -q` | **556 passed** in 33.73s |
| 2026-09-19 20:30:34 → 20:31:10 | `python -X utf8 -m pytest -q` | **591 passed** in 34.20s, **0 failed** |

**+35 的完整分解**【实测，逐文件 collect 核对】：

| 来源 | 新增 | 说明 |
|---|---|---|
| `tests/test_factor_flip.py`（我） | +22 | F3 B/C 判据 |
| `tests/test_factor_registry_verdict.py`（我） | +11 | F2 判决→状态映射 |
| `tests/test_index_quote_clobber.py`（**其他 agent**，文件 mtime 20:25:42） | +2 | 非我改动；晚于我的基线时刻 |

⇒ **我的净增量 = +33，0 failed**。⚠ `tests/test_data_integrity_sentinel.py`（mtime 20:14:57）早于基线，其 7 条已含在 556 内。
⚠ **本会话有并行 agent 同时改测试集**，故任何「556→N」的对照都必须按文件 mtime 拆分，不能整体归因。

---

## 0.5 校准留痕 —— 本任务中我**两次差点得出相反结论**，均自查撤回

> 这不是「副产品」，而是本任务最有价值的一段：**三次都不是代码缺陷，是判据/参照物没校准**。
> 记录形态照 `work-style-instrument-calibration-first`（下结论前先校准判据）。
>
> ### 三次的**共同失效形状**（这才是要点）
>
> > **我拿一个判据去判别人，却没有先验证这个判据在「对方的数据形态」上是否成立。**
>
> | # | 谁 | 判据 | 没验证什么 | 差点得出 |
> |---|---|---|---|---|
> | ① | 我 | 复刻旧码的「反事实」写成扁平 `elif` | 没验证反事实**真的与现状不同** | 「F1 缺陷不成立」 |
> | ② | 我 | 用 109 行 jsonl 数出的率 | 没验证**是不是同一个总体** | 「l24 措辞过强」 |
> | ③ | team-lead | 小写子串 `'dsr'` 匹配闸门名 | 没验证**大小写/措辞**在对方数据里是否命中 | 「factor-defects 数错了」 |
>
> 三次都不是「算错数」，是**判据本身没在目标数据上试过一次**。
> 三处都是**被自己或对方复核时**抓到的 —— 说明「先跑一遍判据看它会不会响」比「仔细检查」有效。
> 落地建议：**任何跨来源的判据，先在一个已知答案的样本上跑一遍**；恒等/恒零/恒空的判据一律作废。

### 留痕 ①：反事实写成扁平 `elif` ⇒ OLD 列恒等于 NEW 列 ⇒ 差点判「F1 缺陷不成立」

**错法**：我要证明 F1 的旧码有 bug，于是写了个「反事实」函数复刻旧顺序 —— 但我写成了

```python
if code in signaled:      # ← 扁平版(错!)
    dim = "execution"
elif code in rejected:
    dim = "gate"
```

**为什么错**：扁平版里「在 rejected 但不在 signaled」的代码**仍然会被 `elif` 接住** → 判为 `gate`，
与修好的新码**行为完全相同**。于是探针 OLD 列与 NEW 列**逐格相同**，看着就像「F1 缺陷根本不存在」。

**真旧形态**（来自 `docs/fix-batch-0830.md` ① 的 diff）是**嵌套**：

```python
if code in signaled:
    ... 查 gate_rejections → gate
    else → execution
else:
    signal / 无信号          # ← 在 rejected 但不在 signaled 的单落到这里
```

**判别信号**：OLD 列若与 NEW 列**完全相同**，那不是「缺陷不存在」，而是**反事实没真的反**。
修成嵌套后 OLD gate=0 / NEW gate=1261，差异立刻显形（守恒 12108=12108）。
**教训：反事实的判据是「它必须与现状不同」**；恒等即无效探针，不得据此下任何结论。

### 留痕 ②：拿我的 109 行总体去否定 l24 的 42 行总体 ⇒ 差点错改他人结论

**错法**：我在 109 行 jsonl 上数出 net_t 105/109、DSR 108/109，就写「l24 说 100% 失败，绝对化过强」。
**为什么错**：l24 的总体是 `reverify_factors.json`（42 行），我的是 109 行 jsonl —— **两个不同总体**。
复现 l24 自己的总体：**42/42 · 42/42 · 42/42，100% 精确复现，l24 是对的**。
**判别信号**：要否定一个数字前，先确认「我和它数的是**同一个**总体？」（含字段名 ——
l24 的文件里字段叫 `failed`，jsonl 里叫 `failed_gates`，字段名不同也是总体不同的信号）。
**处置**：撤回我的「订正」，改为给 l24 加 **scope 注**（数字对，须标明总体），并在本文 §2b 留痕。

> 两次的共同根因：**判据/参照物没校准就拿来用**。两次都不是靠外部指正发现的，是**自查**发现的
> （①靠「OLD==NEW 不合理」这个异常；②靠「l24 的方法段写了总体是 42 行」这句读漏了的细节）。

### 留痕 ③（team-lead 记录，我转述）：小写子串匹配闸门名

**错法**：team-lead 独立复核我的撤回时，用小写子串 `'dsr'` 去匹配闸门名 **`'DSR>=0.95'`**
⇒ 数出 **0/42**，差一点判「factor-defects 数错了」。
**为什么错**：闸门名是**大写 `DSR`**，小写 `'dsr'` 在其中**不命中**（区分大小写的大小写敏感匹配）。
**实测订正**：用正确的 `'DSR'` 匹配 ⇒ **42/42**，与 l24 一致，与我的撤回一致。
**归入**：与 ①② 同族（`work-style-instrument-calibration-first` 第 ③ 例）——
判据的**大小写/措辞敏感度**也是「判据没校准」的一种。**本会话第 N 次**。

---

## 1. F1 —— 归因把「被闸门拦」误报成「无信号」

### 结论：**已修（09-18），本次为「验证 + 反事实验证」，不是「修」** 【实测】

**现状读码**：`src/agent/attribution.py:310` 已是先判顺序（文件 mtime 2026-09-18 23:57）：

```
310  if code in rejected:            # ← 先判
314  elif code in signaled:
318  else: dim = "signal"
```

brief 里写的 `attribution.py:294` 是 **09-17 总账成文时的旧行号/旧形态**；`docs/evidence-20260919-defect-census.md:246` 亦独立记为「已修」。

### 反事实探针（证明守卫有区分度）

命令：`python -X utf8 scripts/_probe_f1_attribution.py`

⚠ **第一版探针我写错了**：把旧形态写成**扁平 `elif`**，结果 OLD 列与 NEW 列完全相同，
差点据此得出「F1 缺陷不成立」的相反结论。真实旧形态来自 `docs/fix-batch-0830.md` ① 的 diff ——
`rejected` 查在 `signaled` **内部**（嵌套）。修正后重跑：

```
day         pf           n_missed | NEW gate NEW exec NEW sig | OLD gate OLD exec OLD sig | SQL rej SQL pre
2026-09-16  main_paper       1118 |      115        0    1003 |        0        0    1118 |     152       0
2026-09-18  portfolio_2      1321 |      182        0    1139 |        0        0    1321 |     338       0
------------------------------------------------------------------------------------------------
TOTAL                             |     1261        0   10847 |        0        0   12108 |
```

**读法（三条都用同一天同一批取数函数，唯一变量=判定顺序）**：

1. **已知坏版本 gate=0 / signal=12108**；**现行 gate=1261 / signal=10847** ⇒ 旧序确实把 1261 条
   「被闸门拦」塌进「无信号」。**F1 缺陷成立，且现行修复生效。**
2. **守恒校验**：1261+0+10847 = 12108 = 0+0+12108 ⇒ 差异纯粹是**分桶位移**，无对象增减。
3. **NEW `execution` = 0（10 天 × 2 账户全为 0）** ⇒ 修 F1 后，死的换成了 `execution` 分支。

### ⚠ F1 修复仍不足（新发现 A）【实测】

`pre_gate_signals` 的 **BUY 行停在 09-03**（main_paper），portfolio_2 仅 09-17 有 1 行：

```
== pre_gate_signals BUY only, by date (>=09-01) ==
   ('2026-09-01','main_paper',19,19) ('2026-09-03','main_paper',20,20)
   ('2026-09-17','portfolio_2', 1, 1)
== BUY total by portfolio ==
   ('main_paper', 190, '2026-08-27', '2026-09-03')
   ('portfolio_2', 482, '2026-08-27', '2026-09-17')
```

⇒ `execution` 维度（「信号未进前3执行(截断)」）**零对象**，且 `signal` 桶（10847 ≈ 90%）
**无法区分**「压根没信号」与「有信号但被 top-3 截断」。
**F1 把 `gate` 修活了，但学习层仍可能拿到「无信号」的错误结论** —— 这是 backlog #17（`pre_gate_signals` 量骤降）
的下游后果，**不属 F1 本身**，需单独接线修复。
（排除项：`FAST_TRACK_READ_ONLY` 不是原因 —— 它在 `paper_broker.py:167` 的下单路径，
晚于 `trading_daemon.py:1359` 的信号落库。）

### 1b. N1 根因（已定位到行）【实测】—— 断在「**快照点位于闸门之后**」

**零类别**：**零对象**（`pre_gate_signals` 的 BUY 对象在快照点之前就被上游闸门移除了）。
**不是** 零触发（闸门确实在触发，且写满 `gate_rejections`）、**不是**数学不可能。

**断点**：`src/agent/trading_daemon.py:1157`

```python
signals, _dead_buys = block_dead_buys(signals, portfolio_name)   # ← 移除 BUY, 并写 gate_rejections
```

它位于 **`_execute_trading_cycle`（def @ :752）**，而行 **1359** 的
`self._persist_pre_gate_signals(signals, portfolio_name)` 在**同一函数内、更靠后**。
⇒ 表名叫 `pre_gate_signals`（"闸门前"），但它对 BUY 而言**取在生死簿闸门之后**。
`factor_graveyard.FACTOR_GRAVEYARD_RECORD_ONLY = False` ⇒ 生死簿**真挡**（日志 `[生效]`）。

**为什么现在 0 行**：`DEAD_BUY_SOURCES = {momentum, anomaly, chart_math, ml_minute, ml_daily, ml_model}`
（`factor_graveyard.py:44-51`）—— 而守护进程的 BUY 信号源**恰好就是** momentum / anomaly / chart_math。
⇒ 每轮扫描的 BUY 被整批移除，只有**刻意不在死名单**的 `news_event` 能活。

**四路交叉印证（全部实测，互不依赖）**：

| 证据 | 内容 |
|---|---|
| `pre_gate_signals` BUY 行按 source | `anomaly` portfolio_2 479(→09-04) / main_paper 188(→09-03)；`momentum` 4(仅 08-27)；**`news_event` 1(09-17)** |
| `gate_rejections[factor_graveyard]` 按 source | `anomaly` 1656 + `momentum` 566 + `chart_math` 39 = **2261** |
| 日志 `[生效]` 行 | 09-16:58 / 09-17:49 / 09-18:65 次；单次最多「挡掉 **228** 个 dead BUY」 |
| 唯一幸存者 | `2026-09-17 / 603186 / strategy_name=news_event` —— 正是唯一不在 `DEAD_BUY_SOURCES` 的源 |

**后果（两条，均直接压 F1 的目标）**：

1. **`execution` 桶对 BUY 结构性恒为 0**（不是「当前没数据」）—— 归因读 `signaled` 取自
   `pre_gate_signals`，而该表 BUY 永空 ⇒ 「信号未进前3执行(截断)」「跨账户冲突」两个 detail
   **永不可达**。修 F1 后 gate 活了，但换来一个结构性死分支。
2. **`signal`/"无信号" 桶（10847 ≈ 90%）不可信** —— 见下条 N1b。

### 1c. N1b —— 第二处静默丢弃：「冲高未涨停尾巴过滤」不写 `gate_rejections`【实测】

`src/agent/trading_daemon.py:3018-3028`（在 `_scan_signals`，def @ :2946）：

```python
for s in signals:
    if s.get("direction") == "BUY":
        _c = s.get("chg"); _lim = limit_pct(str(s.get("code","")), 0)
        if _c is not None and _lim > 0 and _c >= _lim * 0.6:
            _removed += 1
            continue                 # ← 直接丢, **没有** _log_gate_rejection
```

只 `logger.info("…移除 %d 个…")` 一个计数，**不落任何 reject 记录** ⇒ 这些 BUY 对归因**完全不可见**
⇒ 落进 `signal`/"无信号" 桶。

**量级**（日志实测，`web_server.stdout.<day>.log`）：

| 日 | 触发次数 | 移除 BUY 合计 |
|---|---|---|
| 2026-09-16 | 58 | 426 |
| 2026-09-17 | 37 | 96 |
| 2026-09-18 | 42 | 215 |

（同一信号每轮扫描会被重复计入，故这是**量级**不是去重后只数。）

**附带核查（我怀疑过但证伪）**：`:3021` 读 `s.get("code")` 而信号字典其余处用 `symbol` ——
看似键名错。**实测证伪**：`_scan_signals` 的信号构造处（`:2983-2991`）**同时写了 `symbol` 和 `code`**，
且 `limit_pct("")` 回落 10.0（主板默认）。**故这不是 bug**，阈值按板块正确（创/科 12%、北交 18%）。

**建议修法（未实施 —— `trading_daemon.py` 属交易路径，须授权）**：

⚠ **本建议已被我修正过一次**：我最初写的是「调 `_log_gate_rejection(s, …)` 逐信号记录」。
`work-style-instrument-calibration-first` 的**第 8 例**（同日由另一成员实测）正好打在这一点上 ——
**在交易循环里逐次加 DB 调用 = 8.2 ms/次 × 426 次 = 3.5 s 阻塞**（且 426 次 WAL commit）；
**同连接批量 = 0.01 s（350×）**。我在写建议时只验了「幂等/不阻断交易」，**没量「单次代价 × 最坏次数」**。

⇒ **修正后的建议**：N1b 若要做，**必须批量**（单连接 + `executemany`，一次 commit），
**不得**逐信号调用 `_log_gate_rejection`。判据：先量「单次耗时 × 当日移除数上限」，
426 是实测上限。
即便批量，仍属**观测补丁**（不阻断交易、可逆）；而 N1（快照点位置）**改语义**：
把 `_persist_pre_gate_signals` 上移到 `block_dead_buys` 之前，会让 `docs/replay` 的
`reconcile.py:265`「重放对账真实基准」口径改变 ⇒ **须裁决，不宜擅动**。

---

## 2. F2 —— NARROW verdict 无映射进 `factor_registry.state`

### 2a. 已实现的修复【实测】

`src/agent/factor_registry.py` 新增统一映射 + `record_verdict()` + CLI `verdict`：

```
VERDICT_TO_STATE = {FAIL: dead, NARROW: observing, PASS: observing}   # PASS 未 approve 落观察层
VERDICT_PASS_APPROVED_STATE = live                                     # 仅 PASS + --approve
```

安全性质（契约 §1「死→活永不自动」）：`FAIL→dead` 自动；`NARROW→observing` 自动（窄而真不埋）；
`PASS→observing + 待人工`，升 `live` 必须 `approve=True`；`approve` 对 FAIL/NARROW **无效**（返回 `approve_ignored`）。
测试：`tests/test_factor_registry_verdict.py` **11 passed**（含 tmp_path 隔离，不碰生产库）。

### 2b. ⛔ 但真正的阻塞在上游：NARROW 是「零对象」【实测】

命令：`python -X utf8 scripts/_probe_f3_bc_offline.py` 的证据链 + 以下统计

```
总行数 109           (10 split + 99 NW-t)
verdict 分布: {'FAIL': 109}          NARROW 字面出现次数: 0
每条 failed_gates 门数: {1:1, 2:10, 3:31, 4:20, 5:14, 6:29, 7:1, 8:3}
「唯一失败门=覆盖门」行数 = 1        <- NARROW 必要条件

各闸门失败频次(归一化去掉括号内 T=):
   108/109  DSR>=0.95
   105/109  test动态成本后净超额显著为正
    97/109  test超额>0且|t|>=2
    58/109  置换p<0.05
    42/109  train/test同号
    35/109  子区间符号一致>=0.75
    18/109  覆盖>=20%
     6/109  缺失机制随机
```

**⚠ 我在此处先犯过一次「跨总体搬判据」的错，随后自查撤回 —— 留痕如下。**

- **我最初写的（错）**：「l24 说 net_t/capacity 闸 100% 失败 —— 实测 105/109、97/109，**绝对化过强**」。
- **错在哪**：l24 的总体是 `reverify_factors.json`（**42 行** = 14 因子 × h5/10/20），
  我的是 **109 行 jsonl**（10 split + 99 NW-t）。**两个不同总体**，我拿自己的数去否定别人的数 ——
  这正是 `work-style-instrument-calibration-first` 点名的「拿另一代的表当裁判」。
- **复现 l24 自己的总体**（`reverify_factors.json`，字段名是 `failed` 不是 `failed_gates`）：

```
42/42  100.0%  test动态成本后净超额显著为正
42/42  100.0%  DSR>=0.95
42/42  100.0%  容量闸门
verdict 分布: {'FAIL': 42}      NARROW 出现: 0
```

⇒ **l24 的数字在它自己的总体上 100% 复现，l24 是对的。我的「订正」是错的，已撤回。**
（已按 team-lead 指示去改措辞 —— 但改成的不是「削弱」，而是**加 scope 注**：数字对，须标明总体。）

**两个总体的真实差异**【实测，两者都成立，不矛盾】：

| 闸门 | l24 总体(42 行 `reverify_factors.json`) | 我的总体(109 行 jsonl) |
|---|---|---|
| net 显著 | 42/42 = 100% | 105/109 = 96.3% |
| DSR | 42/42 = 100% | 108/109 = 99.1% |
| **容量闸门** | **42/42 = 100%** | **0/109 = 0%** |

⇒ 「NARROW ≈ 不可达」在**两个总体上结论相同**，但**机制随总体不同**（老总体的容量闸恒失败；
新总体容量闸从不失败，改由 DSR 主导）。
⚠ 容量闸从「100% 失败」→「0% 失败」本身值得单独追（可能是宇宙/流动性变化，也可能是总体差异），
**本任务未查**，列为遗留。

**那唯一 1 行的详情**（`scripts/_nw_t_rerun_results.jsonl`）【实测】：

```
factor = smart_analyst  direction = high  h = 5
net_per_horizon = 0.00708   net_t_nw = 2.292   net_t_naive = 2.481
verdict = FAIL
failed_gates = ['覆盖>=20%(非覆盖子集因子)']      ← 唯一失败门
regime_worst = one_sided
```

**逻辑推断（无需重跑，且避免动 `factor_trial_count.json`）**：该行 `failed_gates` 里**没有**
「缺失机制随机」(gate9) 也**没有**「容量闸门」(gate11) ⇒ 二者**都通过**。
由 `factor_backtester.py:939-944`，`narrow_note` 为空的唯一剩余原因是 **`cov ∉ [5%,20%)`，即 `cov < 5%`**。

⇒ 这是一条**净 t=2.29、DSR 通过、覆盖子集无偏、容量达标**、却因 5% 覆盖地板被判 FAIL 的
**「窄而真」候选**，正是 `factor_backtester.py:945-952` 注释自认的「地板误杀」场景，
也正是本项目永久批评里的「窄而真被埋」。

**因此 F2 的修复顺序是**：① 先决策覆盖地板 `COVERAGE_SPARSE_MIN`（3% vs 5%）；
② 地板定了 NARROW 才会有对象；③ 映射（本次已就位）才可能被真实触发。
**若只做映射而不动地板，映射本身也是**零对象**的桥** —— 故我把映射作为**词汇桥**交付并如实标注
`NARROW_OBJECTS_OBSERVED = 0`，不谎称它产生了行为变化。

---

## 3. F3 —— B/C 维度未实现（`_flag()` 只测 A）

### 已实现【实测】

新增 `src/agent/factor_flip.py`（判据**单一事实源**，两个消费方共用，防判据漂移）：

- 契约 §4 边际带：`NET_BAND=±0.5%`（**开**区间）、`T_BAND=[1.5,2.5]`（**闭**区间）、`T_SIG=2.0`
- `same_caliber_flip()` —— **唯一**合法 B/C 入口；缺旧测点返回 `None` + `zero_object:no_same_caliber_baseline`
  （**不是 `False`** —— `False` 的含义是「测了没翻」）
- `gross_net_sign_change()` / `method_t_flip()` —— 口径变化 / 方法变化，**独立字段名**，落实契约 §7「两类翻转不混计」
- `flag_suffix()` —— 只有**真翻转**才出标记，零对象不出（不制造「看了没有」的假象）

接入点：`scripts/reverify_split_0.7.py`（`_bc_fields` + `_flag`）、`scripts/reverify_nw_t.py`（`one()`）、
`src/agent/factor_researcher.report()`（新增「⚠ 符号翻转 / ⚠ 显著性翻转 / 方法变化」三段）。

### 离线验证（契约 §5 要求「用已跑的 10 因子数据做离线验证」）【实测】

命令：`python -X utf8 scripts/_probe_f3_bc_offline.py`

```
净额出带(far)=6  净额噪声区(noise)=4  |t|边际带(marginal)=2
B 翻转=0  C 翻转=0  其中够格人审: B=0 C=0
① 零对象·无同口径旧测点 (ZERO_NO_BASELINE) = 10
② 零对象·行内缺净额字段 = 0    ③ 数学不可能 = 0    ④ 零触发 = 0
⇒ 真 §0 翻转 (same_caliber_flip) 对象数 = 0  [①零对象]
```

**口径消歧（关键，防跨表搬判据）**：上面 `far=6` 与 inventory §三 的「6 个边际因子」**数同集不同**——
前者 = `dt_inst_net/size/analyst_upside/smart_analyst/rating_upgrade/sector_rel_ret`，
后者 = `size/insider_net/smart_analyst/pe_ttm/pb/debt_to_asset`，**交集仅 2 个**。两个 6 是巧合，**不可互相引用**。

### 标定：复现 inventory 的「6」与「误报 8」（已知坏版本喂一遍）【实测】

判据必须与原文一致（原文用**并集**：净额∈[-0.5%,0.5%] **或** |t|∈[1.5,2.5]）：

```
扣费后 test_net/test_net_t (正确)   6  ['debt_to_asset','insider_net','pb','pe_ttm','size','smart_analyst']
扣费前 test_excess/test_excess_t(坏) 8  [... + 'analyst_upside','dt_inst_net']
  正确判据复现 inventory 的 6 个: ✅ 完全一致(含集合)
  坏判据复现 inventory 的误报 8 个: ✅ 一致
  坏版本多出的因子 = ['analyst_upside', 'dt_inst_net']  ← 正是 inventory 点名的两个
```

⇒ **零漂移标定通过**：本模块判据与 `docs/factor-33-inventory-20260916.md` §三 同源同集。
这也正是「守卫拿已知坏版本喂一遍会 FAIL」的可复现证据（坏判据给出 8，且多出的正是原文点名的因子）。

### 附带修复的两个**真 bug**（测试抓到，已加回归测试）【实测】

1. **零对象被误报成「已测」**：`report()` 首版对旧 schema 行（无 `bc_status`）因「没有 zero 标记」
   就**倒推成已测**，把 10 行**未测量**的行印成「已测 10」。修法 = `_row_bc_class()` 显式四分类，
   旧行归 `legacy_unlabeled`。
2. **方法变化被静默报成 0 条**：`_row_is_method_flip()` 只认新键 `method_t_flip`，
   而 09-19 前落盘的 99 行只有 `significance_flip` ⇒ 8 条真实方法变化全丢。
   修后输出 8 条，与契约文档 §7 表格 **逐条一致**（analyst_upside 4.954→1.413、
   block_premium 4.058→1.466、dt_inst_net 4.309→1.503、rating_upgrade 2.548→0.653、
   revenue_growth 3.117→0.853、size h10 4.273→1.534、size h20 7.605→1.913、smart_analyst 4.191→1.544）。

### 口径变化（非翻转，独立字段，不混计）【实测】

```
毛额→净额 符号变化 = 2 行(insider_net, debt_to_asset)   ← 成本口径, §6「决定 verdict 的是扣费后」
0.6→0.7 split pre-cost 符号变化 = 1 行(rating_upgrade)   ← split 口径
```

---

## 4. F4 —— `factor_pnl` 09-16 失败（database is locked）⇒ 12 观察项落后

### 急性症状：**已解除**（非我所修）【实测】

```
== observation_factor_pnl ==
   (31185, '2016-01-04', '2026-09-17', 12)      ← 12 个因子全部到 09-17
scheduler_state.json:
   factor_pnl : {'date':'2026-09-18','status':'ok','ts':'18:44:25','error':''}
   post_market: {'date':'2026-09-18','status':'ok','ts':'17:48:48','error':''}
   事件状态里 running/failed 数量 = 0
```

且 `factor_pnl_tracker.py:104` 已有 `PRAGMA busy_timeout`（`:167` 注释「修 #1: 26min 反复拿写锁，需要长 busy_timeout」）。

### 结构性缺口：**仍在**（latent，未改代码）【实测】

`src/agent/scheduler.py:455-458` —— **每个事件一个无上限线程**：

```python
threading.Thread(target=_dispatch, daemon=True, name=f"sched-{event_name}").start()
```

并发控制只有 `src/web_server.py` 里**手写的、针对特定两两组合**的旗标
（`_post_market_running:1332` / `_factor_pnl_running:1336`；轮询点 `:2403/:2493`）。
N 个写库事件需要 N²/2 个配对旗标才完备，当前只覆盖了 1 对。
**故「database is locked」的成因类别（并发写竞争）未被结构性消除**，只是被 busy_timeout 与单对旗标压住。

### F4 方案（**未实施**，team-lead 指定「先出方案不动手」）

**① 需要多少旗标** —— `SCHEDULE` 共 **11** 个事件（9 个交易日限定），其中**写库型 ≈ 10 个**
（`pre_market` / `itick_daily` / `auction_collect` / `post_market` / `futures_daily` / `factor_pnl` /
`qfq_daily` / `zzshare_semantic` / `mairui_ztgc` / `evening`）。

- 完备的两两互斥需要 **C(10,2) = 45** 个旗标对。
- 当前只有 **1** 对（`_post_market_running` / `_factor_pnl_running`）= **覆盖率 1/45 ≈ 2%**。
- 且这是 O(N²)：每加一个写库事件要补 N-1 个旗标 ⇒ **结构性不可维护**，必然漏。

**② 更结构性的做法（推荐）** —— 事件级**全局单写者**：

```python
_sched_write_sem = threading.Semaphore(1)     # module 级, 与 _state_lock 同层
def _dispatch(...):
    with _sched_write_sem:                    # 只在写库型事件外持锁
        self.on_event(ev, desc)
```

要点与取舍：
- **粒度必须是「事件级」而非「SQL 语句级」**：语句级仍会让两个事件的事务交错，
  SQLite 的 `database is locked` 正是事务级争用，不是单语句争用。事件级 = 把长任务整体串行。
- **只对写库型事件加锁**（`itick_daily` 等纯采集可标注为非写库或不加锁）——
  否则 16:05 `factor_pnl`(26min) 会把 16:30 `qfq_daily` 一路堵到 20:00，把「并发」换成「饿死」。
- **保留可观测**：取锁时 `logger.info("等待写锁: %s", ev)`，让「被排队」在日志里可见
  （否则会重演「卡住没人知道」的老病）。
- **判据（验收）**：新增第 3 个写库事件时，**不需要**再加任何旗标；且并发压测下
  `database is locked` 归零。

**③ 影响面**：`src/agent/scheduler.py`（派发点）+ 可选 `src/web_server.py`（`_dispatch` 定义处）。
**不改**：事件本身、`_last_run` 语义（「派发前标记」的既定权衡见 `:422-431`，不要碰）、交易路径。

**④ 回滚办法**：改动是**单点新增**（一个 Semaphore + 一层 `with`），回滚 = 删这两处；
既有旗标**保留不动**（双保险），不产生数据迁移 ⇒ 回滚无残留。

**⑤ 风险**：主要是「串行化变慢」。定标依据 = 各事件实际时长（`post_market` 09-08 实测 129min、
`factor_pnl` 基线 ~26min）。若串行后总时长超出盘后窗口，则退化为**「只对同表写者加锁」的
2-3 个锁组**（如 `market_data.db` 组 / `minute_bars.db` 组），而非全局单锁。

⚠ **归属冲突**：在场 agent 名单含 `p0-factorpnl-lock`，与本项同域。我**未改任何代码**，
`src/agent/scheduler.py` / `src/web_server.py` 在我会话期间（20:22–20:32）**无**我产生的写入。

---

## 5. F5 —— `check_multiaxis` 未接 `factor_backtester`

### 结论：**backlog 前提不成立（stale）**，真缺陷是另一件事【实测】

**链路实查**：`factor_env_map.py:82` → `constraint_judge._load_daily` →
`param_tuner._backtest_factor` → **`FactorBacktester._backtest_series`**（`param_tuner.py:184-189`）：

```
184  bt = FactorBacktester(horizon=h)
189  r, raw, audit, contract = bt._backtest_series(df, fv, since, direction, 0.10, h)
190  net = r["excess_net"].values if "excess_net" in r else r["excess"].values
```

`_backtest_series` 正是 `factor_backtester.backtest()` 自己调用的同一个引擎
（`factor_backtester.py:1355/1382/1412`）。**⇒ `check_multiaxis` 早就接在 factor_backtester 上了**，
只是经由 `param_tuner` 的 npz 缓存层（`selection=0.10` 硬编码，不走 verdict/闸门）。

### 真缺陷【实测】

```
docs/factor-environment-map.json  178931 字节  mtime 2026-09-11 15:31   ← 停更 8 天
factor_env_map 的调用方: 仅 src/agent/shift_audit.py（一份审计清单，非运行代码）
scheduler.py / web_server.py 命中: 0
读该 json 的消费者: 仅 factor_env_map.py 自身
```

⇒ 即项目元模式「**一次性产出 + 无每日接线 + 零消费者**」（与总账 A12 同型，第 3 次复发）。
**建议**：要么接进周度事件并指定消费者，要么明确标注为「按需人工诊断」并从 backlog 移出。
**我不建议**按 backlog 原文字去「把 check_multiaxis 接到 factor_backtester」—— 那是**重接一条已接好的线**。

---

## 6. 新发现的因子侧缺陷（本次实测）

| # | 缺陷 | 证据 | 影响 |
|---|---|---|---|
| N1 | `execution` 维度零对象 + `signal` 桶混淆「无信号」与「被截断」 | `pre_gate_signals` BUY 停 09-03；NEW exec=0 | F1 修了 gate，但学习层仍可能拿错结论 |
| N2 | **`smart_analyst` h5 是「窄而真」被 5% 覆盖地板误杀** | 净 t=2.292 / DSR 通过 / gate9+gate11 通过 / 唯一失败门=覆盖 | 正是「窄而真被埋」的永久批评；影响 F2 能否有对象 |
| N3 | **`_split07_rerun_results.jsonl` 10 行缺口径签名** — **已收口**（见下） | 无 `cost_model`/`split`；`_fix_366_split_field.py` 只补了 NW-t 那个文件 | 该 jsonl 原**非续跑安全** |
| N4 | F3 落地前落盘的 109 行**无 B/C 字段** — **已定性：不可回填**（见下） | `_row_bc_class` → `legacy_unlabeled` | 须重跑才能拿到 B/C |
| N5 | **容量闸门「42/42 全失败」vs「0/109 从不失败」= producer 缺列伪影** | `reverify_factors.py` 的重实现缺 `sel_amount_med` 列 → `cap=None` → 闸门恒 FAIL | 跨总体比闸门失败率会得出错误机制（见 §6b） |

### 6b. N5 收口 —— 容量闸门的总体差异【实测，单变量实验】

**起因**：l24 总体容量闸 **42/42 = 100% 失败**；我的 109 行 jsonl 总体 **0/109 = 0% 失败**。
直觉解释是「宇宙/流动性变了」。**实测不是。**

**第一步（先确认比的是不是同一个对象）** —— 两边**闸门词表完全相同**：

```
reverify_factors.json 的 failed 串: ..., '容量闸门(选中股中位日成交额>=1000万)', ...
jsonl 的 failed_gates 串      : (归一化后) 无「容量」字样 —— 命中数 = 0
```

即：**不是词表差异**，是 jsonl 从未报该闸门失败。两侧都取自 `_verdict`
（`reverify_factors.py:171` `"failed": vd.get("failed_gates", [])`）⇒ **同一套闸门逻辑**。
⇒ 差异只能在**输入**。

**第二步（关键）** —— `reverify_factors.py` **不是**调用 `factor_backtester`，而是一份
**忠实重实现**（`:56` `backtest_column`，docstring 自述「faithful 复刻 _backtest_series 的逐日横截面选股循环」）。
它的行字典**不含 `sel_amount_med`**：

```python
rows.append({ "date": d, "excess": ..., "top_ret": top_ret, "bench_ret": bench_ret,
              "ic": ic, "n_sel": len(sel), "n_all": len(g),
              "cov": cov, "cost_top": cost_top, "excess_net": ... })   # ← 无 sel_amount_med
```

而容量闸门的输入在 `factor_backtester.py:1211-1212` 是**有守卫**的：

```python
if "sel_amount_med" in x and x["sel_amount_med"].notna().any():
    out["capacity_med_amount"] = float(x["sel_amount_med"].mean())
```

⇒ 列缺失时 `capacity_med_amount` **根本不进 dict** ⇒ `:931` `res["full"].get(...)` → `None`
⇒ `:932` `cap is not None and cap >= CAPACITY_MIN_AMOUNT` → **False** ⇒ **闸门恒 FAIL**。

**第三步（单变量实验，直接证明）**：

```
A) 用 reverify_factors.py 的精确列集 → capacity_med_amount 存在? False ; cap=None ; 闸门通过? False
B) 同一帧仅补 sel_amount_med=5e7    → cap=50000000.0          ; 闸门通过? True
⇒ 唯一变量 = 有没有 sel_amount_med 列; 结论随之从 FAIL 翻成 PASS。
```

**第四步（差异的形状 —— 只有容量闸是伪影）**：

| 闸门 | l24 总体(42, 09-12) | 我的总体(109, 09-16/17) | 判读 |
|---|---|---|---|
| DSR | 42/42 = 100% | 108/109 = 99.1% | **两边都实质失败**（真实信号弱） |
| net_t | 42/42 = 100% | 105/109 = 96.3% | **两边都实质失败** |
| **容量** | **42/42 = 100%** | **0/109 = 0%** | **只有这一条是伪影**（缺列），不是流动性变化 |

**⚠ 按 team-lead 指示，我**不**下「l24 那边错了」的结论**：l24 对**它自己的文件**读数**完全正确**
（我已复现 42/42）。准确的陈述是：
**两个总体的差异形状 = 「一个 producer 的重实现缺一列 ⇒ 该闸门在其中退化为恒 FAIL」**，
而非「流动性/宇宙变化」。**数字各自成立，机制不可跨总体套用。**

**连带**：`reverify_factors.py` 的 docstring 自己就写过同类教训
（「…会因**缺列**而恒 FAIL(空转)」，09-05 补了成本/覆盖/净额三列）——
**但后来新增的 Gate 11（容量）没被同步补进去** ⇒ 又一次「同一类 bug 只修了一半」
（与 `docs/evidence-20260919-factor-l24.md` F1c 的 `_N_INTERVENTIONS` 同型）。

### N3 收口 —— 给判据（不是补字段）【实测】

team-lead 定调：「不是补字段，是给个判据：缺签名时该文件不可续跑/不可跨期比，要有一个检查会响。」
实施（`scripts/reverify_split_0.7.py`）：

- 新增 `_caliber_key()` / `_row_caliber_key()`（与 `reverify_nw_t` **同构** 6 项签名）；
- 续跑判据从 `"error" not in r` 改为 **`"error" not in r and _row_caliber_key(r) == cur`** ——
  签名缺失 ⇒ `None ≠ cur` ⇒ **不跳过、强制重跑**（保守方向：宁可重跑，不可把不可确认的行混进基线）；
- 缺口径签名/异口径时**打印响亮告警**（不是静默跳过）。

**实测验证**（对真实 jsonl 复刻新判据，未跑回测）：

```
缺口径签名(强制重跑) = 10     异口径(强制重跑) = 0     确认同口径(跳过) = 0
todo = 10/10
判读: 原判据会跳过 10 行(把不可确认口径当已完成); 新判据 todo=10/10 强制重跑。
```

测试 `tests/test_reverify_caliber_guard.py` **6 passed**，含**已知坏版本对照**：
对 09-16 那 10 行的真实形状，旧判据 `"error" not in r` → `True`（跳过），新判据 → `False`（重跑），
断言二者**必须不同**（否则守卫无区分度）。

> 注记：l24 已独立观察到「全部存量产物**无口径签名** ⇒ 不可复核、不可比较」（其 §②）。
> 本项是把它**从观察落成守卫**，非首次发现。

### N4 收口 —— 不可回填（是「做不了」，不是「不做」）【实测】

按契约 §0/§7，B/C 翻转的定义就是「**同一口径下**旧值→新值跨阈值」。这 109 行是**单点测量**
（每个 `(factor, dir, h)` 只有一次），**没有旧测点可与之构成同口径对**
⇒ B/C 值在数学上不存在，不是「懒得回填」。

- 回填唯一能做的是补一个 **`zero_object` 标注**，而那需要**重跑该口径**（jsonl 是 append-only）。
- **永久事实（须记住）**：这 109 行**永远不会**有 B 或 C 维度值。任何「从这 109 行统计 B/C 翻转数」
  的做法都是错的。新的 B/C 字段**只对重跑之后落盘的行**有效。
- 已在 `factor_researcher.report()` 里把这类行显式标成
  「旧 schema 未跑判定（**不算已测**）」—— 既不冒充「测了没翻」，也不冒充「零对象」。

---

### 6c. N6 收口 —— `reverify_factors.py` 的**重实现漂移**（选 (a) 而非 (b)）

**背景**：team-lead 派单，二选一 —— (a) 让它调用真的 `FactorBacktester`（消除第二份实现）；
(b) 只补缺失列（改动小，但保留第二份实现 ⇒ 下次还会漂）。

**选 (a)。理由不是「更彻底」这种形容词，而是实测出来的漂移清单有 6 条，其中 3 条是正确性相关：**

| # | 漂移 | 性质 | 证据 |
|---|---|---|---|
| ① | 缺 `sel_amount_med` 列 ⇒ `capacity_med_amount` 不写 ⇒ **Gate 11 恒 FAIL** | 伪影 | §6b 单变量实验：同帧仅补该列，FAIL→PASS |
| ② | 可买性用 `entry_chg`（入场日**全日** change_pct） | **前视** | `_add_calendar_aligned_forward:557` 明写它是「全日 change_pct **未来函数**」；真引擎 09-10 S1 修复已改 `entry_gap` |
| ③ | 未做 `_sellable_exit_close`（缺陷 3a：出场日跌停顺延） | **正确性** | 真引擎 `:1077-1078`；本脚本直接用 `fwd_close` |
| ④ | 成本缺印花税分档（`STAMP_DUTY_CUTOFF`/`BASE_COST_PRE`） | **口径** | 真引擎 `:1105` 按日期分档；本脚本 `BASE_COST + ILLIQ_COST*(...)` |
| ⑤ | `_finalize(r, raw, meta)` 不传 `audit`/`contract` ⇒ **Gate 9/10 结构性恒 PASS** | 伪影 | `_missing_mechanism_ok` 的 `if not audit: return True`(`:744`) + `dc.get("all_pass", True)`(`:928`) |
| ⑥ | 无 `cost_scale` | 口径 | 真引擎 `_backtest_series` 参数 |

**为什么 (b) 不行**：09-05 那次就是 (b)（补了成本/覆盖率/净超额三列），其 docstring 自记
「否则…会因**缺列**而恒 FAIL(空转)」—— **同一条教训，补完三列，后来新增的 Gate 11 又没跟上**。
⇒ (b) 修 ① 的前身，②③④⑤⑥ 全在 ⇒ **下次必然再漂**。
（同型：`docs/evidence-20260919-factor-l24.md` F1c 的 `_N_INTERVENTIONS`「同一类 bug 只修了一半」。）

**实现**（关键约束）：**不调 `bt.backtest()`** —— 它在 `:1349` 会 `_increment_trial_count()`
写全局 `factor_trial_count.json`。本脚本文件头 `:10` 明确承诺「不 `_increment_trial_count`」
（重验旧假设非新搜索）。故复刻 `backtest()` 的组合方式但**去掉那一行**：

```python
r, raw, audit, contract = bt._backtest_series(df, fv, since, direction, SELECTION, h,
                                              entry_lag=1, neutralize=DEFAULT_NEUTRALIZE)
res = bt._finalize(r, raw, {...}, audit=audit, contract=contract)   # ← 补上 audit/contract
```

**零副作用的依据（读码，非推断）**：`trial_index` 仅作为 **meta 字段**进入返回 dict
（`:1363`），`_verdict`/`_finalize` **无任何消费方**（grep 全文件：只在 `:1349/:1379/:1406`
被赋值、`:1363/:1389/:1421` 写进 meta）；且 DSR 自 09-17 修 #8 起用**固定** `DSR_N_TRIALS`
（`:916`），不再用累计计数器 ⇒ 与「不写计数器」语义等价。

**另外**：`backtest_column` 改为**调用即抛 `RuntimeError`**（不是删除）——
删除会让后来者重写一份；保留 docstring 作漂移清单的历史记录 + `raise` 保证无人能误用。
（已实测：调用确实抛 ✓）

**A/B 对比**（要求 1/2/3）：
- 基线 = **改动前**脚本，输出 `scripts/_reverify_before_20260919.json`（42 条，22:22:48，耗时 ~54min）
- 改动后 = 真引擎，输出 `scripts/_reverify_after_20260919.json`
- ⚠ **既有证据文件 `reverify_factors.json`（09-12）全程未被触碰**（已核 mtime）
- 对比工具 `scripts/_compare_reverify_ab.py`

**基线（改动前）42 行的 `failed_gates` 全量分布**：

```
42/42  100.0%  test动态成本后净超额显著为正
42/42  100.0%  DSR>=0.95
42/42  100.0%  容量闸门                 ← 缺列伪影
38/42   90.5%  test超额>0且|t|>=2
27/42   64.3%  置换p<0.05
20/42   47.6%  子区间符号一致>=0.75
15/42   35.7%  train/test同号
（缺失机制 / 数据契约: **0 条** —— 与 ⑤「结构性恒 PASS」一致）
```

**改动后结果**（`scripts/_reverify_after_20260919.json`，42 条，**00:43:09**，耗时 ~2h13min —— 真引擎比原实现慢，
因为多了 `neutralize` + `audit`/`contract`）：

```
verdict:  before FAIL 42/42  →  after FAIL 42/42      ⇒ **0 翻**(测了没翻, 非零对象)
失败门:   有"去掉"的行 = 42 / 有"新增"的行 = 10 / 完全同 = 0

去掉失败门:  容量闸门 42 · train/test同号 2 · 置换p<0.05 1 · test超额>0且|t|>=2 1 · 子区间符号一致 1
新增失败门:  train/test同号 7 · 子区间符号一致>=0.75 3 · 置换p<0.05 1
```

**逐行定性（要求 2）—— 分两类，不得混说**：

**A 类 = 伪影修复（42 行）**：`容量闸门` 从 42/42 全部消失 ⇒ 证明 §6b 的缺列诊断正确，
且**修复生效**。（这是本次改动**唯一确定属于「只修伪影」**的部分。）

**B 类 = 真变化（10 行，逐行列出）** —— 由 ②前视移除 / ③sellable_exit / ④成本分档 / ⑤gate9,10 真算引起，
**不是伪影**：

| 行 | 新增失败门 |
|---|---|
| `analyst_rating low` h5 / h10 / h20 | 置换p / 子区间符号一致 / train-test同号 |
| `pb low` h5 | train/test同号 **+** 子区间符号一致 |
| `pb low` h10 / h20、`pe_ttm low` h20、`main_net_flow high` h10、`roa high` h5 | train/test同号 |
| `profit_growth high` h10 | 子区间符号一致 |

**读法**：新增失败**集中在 `train/test同号`(7) 与 `子区间符号一致`(3)** —— 两条都是**稳定性闸门**。
移除前视（`entry_chg`→`entry_gap`）+ 补上跌停顺延卖出后，收益序列**不再被人为抹平**，
稳定性自然变差。⇒ 方向与机制自洽：**原实现的前视在虚高「稳定性」**。

**是否属「真翻」？—— 按契约 §7，**不是**。**
无 verdict 翻转；门的变化源于**成本口径(④) + 可买性口径(②)** 同时变更 ⇒ 属**口径变化(caliber change)**，
**不得称「翻转」**，也**不得**与 same-caliber 翻转混计。

**对既有结论的影响**：**dead 结论对本次修正稳健** ——
42 行 verdict **全部仍为 FAIL**。与项目既有发现（「dead 对成本不敏感」，09-05 修正后 42 条 OOS 全 FAIL）**方向一致**。
⇒ **本次修复没有救活任何因子，也没有杀死任何因子**；它改的是**证据的质量**，不是**结论**。

---

## 7. 只写方案、**不动代码**的五项（需用户裁决）

| # | 若要做：改哪一行 / 判据 / 影响面 |
|---|---|
| **A3** | `#103 接线`：需新建 PIT 表 + 重跑基本面因子。**影响面**：新增表 schema 进 `market_data.db`；重跑会改 `factor_hypotheses` 与 registry 状态。**判据**：PIT 对齐（`AVALABLE_SINCE` vs 实际披露日）先于因子重跑。**未授权，未动。** |
| **A9** | `⑤A 拒绝标签`：写入侧 `@res:schema` vs 迁移侧 `@legacy`。两边分支**均 0 行**、无下游区分 ⇒ 当前无可观测差异。**判据**：先定「`rejected@res:schema` 是否应有消费者」；若无消费者，二选一不产生行为差异，**不应**为统一而改。 |
| **A10** | `_row_of` 无 `survived` 分支：存活候选被写成 `rejected@gen:unknown`（已实测可达：`factor_generator.py:489` 两支都调 `_audit`）。**推荐 B 响亮失败** —— 静默写错比崩掉更贵（本项目「写入成功但内容是错的」元模式）。**改动点**：`_row_of` 加 `survived` 分支或 `raise`。 |
| **A11** | `AVAILABLE_SINCE["valuation_baostock"]` 前提为错（声明 1 年，实测 2596 交易日/10.7 年）。**影响面**：`ps_ttm`/`pcf_ncf` 的「已死」建立在自设短窗口上 ⇒ 改声明会**动到死结论**。**建议先重跑再改声明**，勿跨口径借结论（契约 §0 铁律一）。 |
| **A13** | 竞赛池 4/5 因子不在 `FACTORS`（`v_bm_ttm`/`v_sp_ttm`/`v_ev_ebit_lyr`/`v_bm_lf`）。补进去会使 `len(FACTORS)` 33→37 ⇒ **连带改 `DSR_N_TRIALS` 全局口径**（grep 三位置：定义处 `factor_backtester` / 别名处 / 消费者 `family_wise`）。**必须单独立项**，不可顺手补。 |

---

## 8. 改动文件清单

**新增**
- `src/agent/factor_flip.py` —— B/C 判据单一事实源
- `tests/test_factor_flip.py`（22 条）
- `tests/test_factor_registry_verdict.py`（11 条）
- `tests/test_reverify_caliber_guard.py`（6 条，N3 口径签名守卫）
- `scripts/_probe_f1_attribution.py`、`scripts/_probe_f3_bc_offline.py`（取证探针）
- `scripts/_probe_coverage_readonly.py`（只读覆盖率复算，为 F2 决策页提供实测基线）
- `docs/decision-coverage-floor-20260919.md`（**决策页，待用户裁决**）
- 本文件

**修改**
- `src/agent/factor_registry.py` —— 加 `VERDICT_TO_STATE` / `record_verdict()` / CLI `verdict`（**纯新增**，未改既有函数）
- `src/agent/factor_researcher.py` —— `report()` 末尾追加 `_bc_sections()`（**纯新增**，未改既有段）
- `scripts/reverify_split_0.7.py` —— `_sign_flip`→`_caliber_sign_change`（改名 + 语义纠正）、加 `_bc_fields`、`_flag` 加后缀、**加口径签名 + 续跑守卫(N3)**
- `scripts/reverify_nw_t.py` —— `one()` 加 B/C 与方法变化字段（旧字段保留，语义标注）
- `docs/evidence-20260919-factor-l24.md` —— **只加 scope 注**（不改其任何数字；见 §0.5 留痕②）

**未改**（红线遵守）：`market_data.db` 及其任何表、`minute_bars.db`、交易路径
（`place_order`/`paper_broker`/`trading_daemon` 下单逻辑）、`scheduler.py`、`web_server.py`。

---

## 9. 未解决 / 待裁决（团队归属已于 20:35 澄清）

**归属澄清（team-lead 实测）**：21 个 teammate 全部 `idle`；`p0-naked-rejected` /
`p0-357-bridge` / `p0-factorpnl-lock` **19 小时前已收工**，且均不以「改 `scheduler.py`/`web_server.py`」
为交付 ⇒ 无写者冲突。（我 20:23 的询问属合理谨慎，但当前无冲突。）

| # | 事项 | 状态 |
|---|---|---|
| 1 | **覆盖地板决策**（`COVERAGE_SPARSE_MIN` 3% vs 5%） | **已建决策页** `docs/decision-coverage-floor-20260919.md`，**待用户裁决**。含：完整证据、**实测覆盖率 3.0818%**（只读复算，3 锚点标定通过）、受影响对象**恰好 1 个**、无全局连带、推荐「先不动地板」+ 反方意见。**未改一行代码。** |
| 2 | **N1 快照点位置**（`_persist_pre_gate_signals` 在生死簿之后） | **已定位到行**（§1b），**未改** —— 上移会改 `reconcile.py` 的重放基准口径，须裁决 |
| 3 | **N1b 冲高过滤静默丢弃** | **已定位到行 + 量化**（§1c），**未改** —— 在 `trading_daemon.py`（交易路径），须授权 |
| 4 | **F4 并发模型** | **已出方案**（含「45 vs 1 旗标」「单写者信号量」「回滚办法」），**未改代码** |
| 5 | **容量闸从 42/42 失败 → 0/109 失败** | **新遗留**。两个总体差异可能是宇宙/流动性变化或总体构成差异，**本任务未查** |
| 6 | 33 因子覆盖率的**全分布**（地板标定的真正依据） | **未测**，只测了 2 因子 × 3 horizon。决策页 §5 建议单独立项 |

**红线复核（收尾实测）**：`market_data.db` mtime `09-19 12:34:33`、`factor_trial_count.json`
mtime `09-19 01:02:37` —— 均**早于本会话开始（20:22）**，全程零写入 ✓
（`scripts/_probe_coverage_readonly.py` 刻意绕开 `bt.backtest()` 以避开后者。）

---

## 📋 D-B 交易路径改动效果复核（`d6311056` 定时任务，2026-09-21 16:07 触发）

> 被验对象：`f247eb8`（补两处静默丢弃的 BUY 写 `gate_rejections`）+ `00004c0`（改批量写，修 3.5s 阻塞）
> 红线遵守：只读生产库（`mode=ro`）· 归因 `persist_db` 指向临时库 · 不改源码 · 不碰交易路径

### 第 0 条 · 是否顺延
**`stock_daily` 最近交易日 = 2026-09-21（今日 2,502 行）⇒ 09-21 是交易日 ⇒ 不顺延。**

### 第 1 条 · 两个新闸门是否落库
| | 期望 | 实测 | 结论 |
|---|---|---|---|
| `chase_tail_filter` | 有、日期=最近交易日 | **2 行，2026-09-21 ~ 2026-09-21** | ✅ 落库 |
| `capacity_top3` | 有 | **不存在** | ❌ 期望未满足 |

**⚠️ 但 `capacity_top3` **在代码里存在**（`trading_daemon.py:1436`），且**有配置**；
它今天**没触发**（无 top3 截断）⇒ 按四类标注：这是「**零触发**」，**不是「未生效」**。
（同刻 `gate_rejections` 全表分布：`factor_graveyard` 2277 · `t1_no_position` 270 · `chase_filter` 3 · **`chase_tail_filter` 2**）

### 第 2 条 · 口径变化（**核心，未达期望**）
```
2026-09-21 main_paper:  by_dimension = {'signal': 447, 'gate': 3}    n_missed=450
09-16 基线:             by_dimension = {'signal': 1003, 'gate': 115}
⇒ gate   115 → 3    **未上升** ❌
⇒ signal 1003 → 447    下降 ✅
```
**⇒ 按任务书判据：「gate 桶没有上升 ⇒ 回报**未生效**」。** **本项报「未上升」。**

**⚠️ 同时如实摆出两处会混淆判读的事实（不是找理由，是判据本身的边界）：**
1. **`by_gate = {'factor_graveyard': 3}`** —— 而 `gate_rejections` 今日共 **21** 行
   （`factor_graveyard` 16 / `t1_no_position` 3 / `chase_tail_filter` 2）。
   **归因只统计「被丢且涨幅≥2%」的股** ⇒ 今日被 `chase_tail_filter` 丢的 2 只**都不是 ≥2% 的错失赢家**
   ⇒ **闸门触发了，但它没进入这个桶**。
2. **跨日比较混淆了「改动」与「当日行情」**：今天的 `n_missed=450`，基线日的**没有给**
   ⇒ **两个桶的绝对数不可直接相减。**

### 第 3 条 · 性能回归
| | 期望 | 实测 | 结论 |
|---|---|---|---|
| 日志里有没有异常长 cycle | 无 | **`logs/web_server.{out,err}.log` 均 0 字节** | **判据不适用**（无数据可查） |
| 今日 `gate_rejections` 是否与量级相符 | 未超 426 | **21 行** | ✅ 未超 |

**⚠️ 记录一个**独立**发现（与 `00004c0` 无关，但同一天）：**
`watchdog.log` 今天有 **10 次**重启，两簇：`09:32–09:59` 与 **`14:50 / 14:56 / 14:58`（交易时段内）**。
⇒ **盘中冻结确实发生过**，但机制不同（追到 `_tick` 里 `get_futures_basis` / `get_macro_monitor`
那两处**同步外部调用**）。⇒ **这是另一个待办，不要与本次 D-B 验证混为一谈。**

### ⚠️ 更正（同日 16:2x）：第 2 条的「未生效」**不成立** —— 那一天不可用作验证日

**上线一问（记忆里的固定第一步）：先广度扫描全局开关。** 补做后发现：
```
HunterStrategy.RECORD_ONLY_AGGRESSIVE = **True**
paper_broker.FAST_TRACK_READ_ONLY    = **True**  (FAST_TRACK_ACCOUNTS={'main_paper','portfolio_2'})
⇒ 两账户 READ_ONLY（**已知设计态**，见记忆"零BUY根因"）
```

**但真正的混淆项在别处 —— `pre_gate_signals`（**闸门之前**的快照，不受 READ_ONLY 影响）：**
| 日期 | pre_gate_signals | gate_rejections(factor_graveyard) | 归因 gate 桶 |
|---|---|---|---|
| 09-15 | 318 | 249 | 37 |
| 09-16 | 67 | 295 | 115 |
| 09-17 | 155 | 110 | 38 |
| 09-18 | 40 | 589 | 129 |
| **09-21** | **5** | **16** | **4** |

**⇒ 今天**信号本身几乎没产生**（5 条）⇒ **没有信号可被闸门拦** ⇒ gate 桶自然小。
**⇒ 而信号为什么没了 —— 今天 daemon 被 watchdog 重启 **10 次**
（`09:32–09:59` + `14:50–14:58`，后者**在交易时段内**）⇒ **扫描周期被打断**。**

**⇒ 结论改写：**
> **D-B 改动（`f247eb8` + `00004c0`）在 09-21 这一天**无法被验证** ——
> 因为这一天被 10 次冻结打断，信号产出塌到 1/8~1/60。
> **「gate 桶未上升」是**这一天的症状**，不是**改动的结果**。**
> **⇒ 需在一个**正常交易日**重跑本验证。**

**⚠️ 而我上一轮已经按任务书报了「未生效」** —— 那一报**基于一个未校准的比较**（跨日比、且基线日与当日都未做"信号量"归一）。
**⇒ 教训：任务书给了判据，也应先问「这个判据在这两天的**可比性**成立吗」。**
