# 分片报告：accrual-factor

> 队：session-36378bd5
> 描述：Backtest accrual factor honestly
> 分身文件：`agent-aaccrual-factor-48985b809a0b1cb2.jsonl`
> 来源：该 transcript 的最后一条 assistant 文本（未改动一字）

---

Verified: the fixture differs from my working copy in **exactly one functional line**. Here is the requested remainder.

---

# 补报（只补被截掉的部分）

## 1. §4 剩余：HLZ 引文核验（现拉现核，逐字）

**Crossref**（`curl -sS -A "FinAgent-research/1.0 (mailto:<EMAIL>)" https://api.crossref.org/works/10.1093/rfs/hhv059`）逐字字段：

```
status        : ok
DOI           : 10.1093/rfs/hhv059
title         : ["\u2026 and the Cross-Section of Expected Returns"]      ← \u2026 = U+2026「…」
container     : ["Review of Financial Studies"]   short: ["Rev. Financ. Stud."]
publisher     : Oxford University Press (OUP)
volume/issue/page : 29 / 1 / 5-68
published-online  : 2015-10-09
published-print   : 2016-01
author        : Harvey (Campbell R., first) / Liu (Yan) / Zhu (Heqing)
is-referenced-by-count : 2082        indexed: 2026-09-23
```
⚠ 标题首字符是 **U+2026 水平省略号**（这篇论文标题本身以「…」开头）。我的 GBK 控制台把它渲染成乱码 `��` —— 那是**终端显示问题，不是元数据问题**，JSON 里逐字是 `\u2026`。

**OpenAlex**（`https://api.openalex.org/works/doi:10.1093/rfs/hhv059`，退避 ≥8s）：
```
title: … and the Cross-Section of Expected Returns
publication_year: 2015    cited_by_count: 2165
```
`t>3.0` 这一句我**不是转述你**，是从摘要原文核到的，**逐字**：
> "A new factor needs to clear a much higher hurdle, with a **t-statistic greater than 3.0**."

**⇒ 你的引文（作者/期刊/年/DOI）我核为正确。** ⚠ Crossref 该记录**无 abstract 字段**（`'abstract' in d == False`）—— 单靠 Crossref **证不到** t>3.0 那句，是 OpenAlex 的摘要补上的。这个区分重要：只查 Crossref 的话，t>3.0 只能标「未核」。

---

## 2. §5 喂靶实测输出（关键行 + fixture 真的造出目标场景的证明）

### 靶A 噪声（应红）—— 实测行
```
[靶A 噪声] verdict=FAIL ex=-3.703250566515499e-05 t=-0.27119206420347486 net_t=-19.009949206461116 | 判据①=False 判据②=False
  ✅ 靶A 通过: 白噪声两条判据均不满足(判据会红)
```
**fixture 真的是噪声的证明**：① 构造 = `pd.Series(np.random.default_rng(20260924).standard_normal(n), index=df.index)`，与收益**按构造独立**；② 实测 `ex=-3.70e-05`（≈0）、`t=-0.271` —— 若 fixture 意外残留真信号，t 会大；③ ⭐ **最强证据是同一进程内的受控对比**：靶A 与靶B 用**同一个 loader、同一宇宙、同一窗口（since=2018-01-01, h=10）**，唯一差异是 fixture 的取值 ⇒ A 得 −0.27、B 得 +36.47。**A 的"零"是相对于 B 的量出来的，不是自称的。**

### 靶B 先知（应绿）—— 实测行
```
[靶B 先知] verdict=PASS ex=0.19125482748025266 t=36.47002155776528 net_t=35.975570074939036 | 判据①=True 判据②=True
  ✅ 靶B 通过: 真信号被抓住(判据会绿) ⇒ 双向夹逼成立
```
fixture = 引擎**自己**的标签：`fb._add_calendar_aligned_forward(df,h,1)` + `fb._sellable_exit_close(df,h)`，再 `fwd_close/entry_open-1`，即 `_backtest_series` 内部用的**同一对函数** ⇒「因子」恒等于「标签」。
**fixture 真的造出了目标场景的证明**：`t=+36.47` / `ex=+19.13%` 这个量级只有「因子就是标签」才可能出现。
⚠ **诚实边界（我自己标注的）**：靶B 用的是引擎自己的 helper ⇒ 它证明的是「**判据认得出『因子=标签』**」，⛔ **不是**「引擎别处没有泄漏」。另外 `t=36.47` 而非无穷大，是因为可买性闸/成本/并列 rank 会衰减 —— 这是**应有的行为**。副作用（正面）：靶B `verdict=PASS` ⇒ 全 11 闸门**能**返回 PASS，故 accrual_bs 的 FAIL **不是空满足**。

### 靶C PIT 口径（应产生不同数字）—— 实测行
```
[靶C] 已知坏版本(法定截止日口径)落于临时路径 C:/Users/<USER>\AppData\Local\Temp\accrual_pit_target_3immezof\fb_badpit.py
[靶C] 法定截止日口径(坏): ex=0.0003628348128782229 t=0.4760902093959248 net=-0.002186974301728792 net_t=-2.875865886439428 cov=0.9977900191866061
[靶C] 真实披露日口径(好): ex=0.00024489187950324086 t=0.3325870513903161 net=-0.0022930354546471625 net_t=-3.1219423267839854 cov=0.997916569952672
  ✅ 靶C 通过: 换 PIT 口径确实改变了结果 ⇒ pub_date 口径**真的在生效**
```
**fixture 真的造出了目标场景的证明**（`git show HEAD:src/agent/factor_backtester.py > 临时路径`，**未** `sed -i` 生产文件）：
- 改前对 HEAD blob **断言式**套补丁的试跑输出：`HEAD patch OK  len 74001 -> 73899  CRLF? False` / `PIT marker present: True` / `cols added: True`（HEAD~5 同样 OK，CRLF=False 说明 blob 是 LF，锚点匹配不靠猜）。
- 落地 fixture 逐字复核（刚读的）：
  ```
  526:        fund["avail_date"] = fund["report_date"].map(_report_avail)  # ← 已知坏口径(喂靶)
  523:        "deducted_net_profit, total_assets, cfo_to_assets "
  parses OK
  ```
- ⭐ **可归因性证明**：fixture 与我的工作副本**只差这一行功能代码**（列已补齐，`pub_date` 虽仍在 SELECT/注释/drop 里但**已不参与可得日计算**）⇒ 观测到的数字差异**只能**来自 PIT 口径。
- 方向自洽：坏口径 t=0.476 > 好口径 t=0.333，**与 09-12 机理同向**（法定截止日口径虚增 long 侧）。

---

## 3. §6 未核清单 + 卡点

**未核（明确标注）**
1. `登记进 FACTORS` 的副作用是**代码阅读 + 推断**，**未实跑**：「`DSR_N_TRIALS` 44→45 会改动其余 44 因子 DSR」「`factor_registry` 会多一条 orphan」**均非实测**。
2. 反向 `high` 只跑了同窗口同参数三档；「排除/回避」形态**未测**（§4 说形状不支持，我**没有**绕过）。
3. 中性化后 |t|>2 判为多重比较产物，**未**做独立预注册复验 ⇒ 仅观察。
4. `cfo_to_assets` 单位我按实测认定「小数」；作业单未提单位，若你坚持应按「(%)」读，算式差 100 倍 —— 但**两条独立通路都指向小数**。

**卡点**
- ⚠ `MEMORY.md` 触发 harness 压缩提醒（162 行 / 近 200 行读限）。**我没有动它**：`mem-audit-f` / `mem-audit-w` 正在审计记忆，此刻重构共享文件会撞车，**请裁决**。（另：该文件末尾计数行由 `scripts/gen_memory_index.py` 每次重算回写，**不该手改**。）
- 单次全量 `_load_qfq` ≈10 min、单次回测 ≈4 min（11.18M×53 列，与在跑的 `web_server` 争 CPU）。重活按仓里既定做法用 **PowerShell 分离**跑，未用 harness 后台（`finagent-bg-task-kill-gotcha`）。
- 一次**我自己的**测量乌龙（已闭合，记录以免误导）：我曾把 smoke 的 `50 列` 与 runner 的 `53 列` 当成矛盾。实为**两个不同对象**——`_load_qfq` 返回 50（原 47+我 3），`_data()` 再加 `is_st/delist/industry` = 53。**不是 stale import**，实测已排除。

---

## 4. §7

### 4a. ⭐ 不登记进 `FACTORS` 的理由（照抄进账本用）

> **`accrual_bs` 未登记进 `factor_library.FACTORS`。** 理由：`factor_backtester.DSR_N_TRIALS` 的自身注释（`factor_backtester.py:192-216`）写明「**该值必须与 `factor_library.FACTORS` 同步**……改库不改进来会挂测试」，且「**必须同步重跑受影响的判决定论**」⇒ 登记会把该常量 44→45，从而**改动库内其余 44 个因子的 DSR 判决**（判决非确定性风险，2026-09-17 修 #8 正是为此把全局单调计数器改成固定族大小）。连带还需同步：`tests/test_dsr_trial_count.py::test_constant_matches_library`、`tests/test_summary_consistency_guard.py`（维度桶加总 == `len(FACTORS)`）、`tests/test_factor_units_count_guard.py`（成功消息里的因子数）、`scripts/check_summary_consistency.py:65` 的 `DIMENSIONS` 表、`factor_library.FACTOR_DIRECTION`。另：`factor_registry` 表不同步就会再添一条 W-7 级 orphan，而本分片**禁止写生产库**。
> **⇒ 改采既有先例**：09-19 那 11 个研究轨因子正是「**先经 `run_researched_factors.py` → `backtest_generated` 全闸门跑，存活后才单独登记**」。今日 16 个守卫测试全绿（`16 passed`），`DSR_N_TRIALS == len(FACTORS) == 44` 不变量**未被破坏**。**登记是一个会波及其余 44 因子的独立动作，应由 lead 裁决后单独执行。**

### 4b. 其余小节

- **§7.1 算式有代数冗余 + 单位标度与写者声明相反**：`(dnp − cfo_to_assets×ta)/ta ≡ dnp/ta − cfo_to_assets`（乘法项精确抵消）。写者 `scripts/backfill_fundamental_indicators.py:72` 声明 `cfo_to_assets` 为「(%)」，**实际存小数**；同表 `roa/net_margin/roe_*` 却是百分数 ⇒ **同表混用、不可相加减**。⚠ **这类错不在任何闸射程内**：`_unit_scale_check` 四条不变量只覆盖价量市值，**完全不覆盖 `fundamental_indicators` 的任何比率列**（不同于 `volume 实为股非手`——那次至少落在 U1 内）。
- **§7.2 命名撞车**：`FACTORS['accrual_proxy']` 早已存在，口径 = `(eps_diluted − ocfps)/|bvps|`（每股/净资产），已有判决 h=20/dir=low/since=2018-01-01 **t=−0.69 / FAIL**（`docs/evidence-20260920-researched-factors-current.md:51`）。两条口径**定性不同**：每股口径 dir=low 得**负 t（"方向反"）**，资产负债表口径得**正 t（方向对但不足）**。⚠ ⛔ **不是「翻转」**——窗口/口径都不同（`work-style-flip-same-caliber`），且该文档自述 v2 又被追过 ⇒ 只能叫**口径变化**。
- **§7.4 唯一「有利」的反向线索，我按多重比较处理**：**中性化后 6 格 |t| 全 >2**（low: +2.232/+2.288/+2.266；high: −2.045/−2.402/−2.203），而无中性化 |t| ≤ 1.07。**但不作发现**：中性化在本项目只是**报告项不改判决**；这是 {3 horizon × 2 方向 × 2 口径} = 12 格里挑出的有利子集；且**净额处处显著为负**（成本吃掉）。该做的是独立预注册复验。

---

## 5. ⭐ 我认为你（lead）给的判断有错的地方 —— 直接说 + 附实测

1. **§1 的 `× total_assets` 是空操作** ⇒ 你把「CFO 反解」当成一个有实体意义的口径步骤，实际它**代数上被约掉**；下一个人会以为少了它就不是你的定义了。**实测**：该式恒等于 `dnp/ta − cfo_to_assets`；且我用独立通路（`ocfps×股数`，股数由 `total_mv/close` 反解）量出该前提**只到 ~5% 精度**（比值中位 **0.949**，非 1.000）⇒ 反解值**不是精确绝对额**。
2. **§1 把 `accrual_proxy` 当新因子** ⇒ 该名字**已被占用**且定义不同、早有 FAIL 判决（`factor_library.py:978`）。按你 §7 自认的 A59，这正是「说缺 X 前先枚举已有的 X」没做。
3. **§1 未提单位** ⇒ 若按写者声明的「(%)」理解，本因子差 100 倍。**实测两条独立通路均指向小数**（恒等式比值 0.980；外部反解比值 0.949 vs ÷100 口径 0.0095）。
4. ⚠ **§2 的「任一 vs 全部」在本案不构成二选一** —— 三档**全 FAIL**，两个口径**判决一致**，所以它不是一个会改变结论的岔口。（这条不是"你错"，是**结果恰好让该分歧失效**，值得记：下次若真出现分歧，才需要动用你 §2 的处置规则。）
5. ⚠ **§3「判据：超额>0 且 |t|>=2 与 net_t>=2」里没写 t 的口径** —— 而**裸 t 与 NW t 在这里给出相反结论**：h=20 裸 t=**3.550**（>HLZ 3.0）vs NW t=**1.065**（远不及）。**若作业单不指定 NW，按裸 t 读会得出「h20 过了 HLZ 门槛」的错误结论。**

---

## 6. 提交

**未提交任何内容。** 按你要求，以下全部留在工作区**一行未提交**，等复核：
- 改动：`C:/Users/<USER>\finagent\src\agent\factor_library.py`（`:566-608` 新增 `_accrual_bs`，纯追加）· `C:/Users/<USER>\finagent\src\agent\factor_backtester.py`（`:523-533` 追加 3 列 + 单位注释；**已保留另一 agent 未提交的 `embargo=h` PBO 改动于 `:1387`**）
- 新文件：`C:/Users/<USER>\finagent\scripts\run_accrual_bs.py` · `C:/Users/<USER>\finagent\scripts\_verify_accrual_bs_gates.py`
- 产出：`C:/Users/<USER>\finagent\logs\accrual_bs_20260924_163049.json` · `...\logs\accrual_bs_high_20260924_170831.json` · `...\logs\accrual_bs_gates_20260924_164310.log`
- 未推送、未 amend、未 `git add`。

**已停在这里，不再跑、不调参、不提交。**
