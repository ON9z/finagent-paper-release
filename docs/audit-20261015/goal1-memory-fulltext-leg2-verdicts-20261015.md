# ① 记忆全文腿 · 第二组（111 条 `inaudit=1`）裁决与订正

> 生成：2026-10-15 05:23 · 承接 `goal1-memory-fulltext-leg-verdicts-20261015.md`（第一组 213 条）。
> 域 = `memfulltext_candidates.tsv` 中 `inaudit=1`（旧审计域内）的 **111** 条。
> ⛔ 只读记忆 → 判 → 订正；⛔ 未重跑任何底层数据。

## 1. 方法与分工（同第一组协议）
- 输入切 3 片：`_memchunk1_00/01/02`（35 / 38 / 38 = 111）。
- 3 判官（4 值：非FN / FN候选 / 口径过强 / 不适用）⇒ `memjudg1_chunk10/11/12.tsv` ⇒ 合并 `memjudg1_ALL_111.tsv`。
- 9 条候选 ⇒ 2 复核官（A/B）终判 ⇒ `memrex1_A.tsv`（5 条）/ `memrex1_B.tsv`（4 条）。

## 2. 111 条裁决分布

| verdict | 条数 |
|---|---|
| 非FN | 77 |
| 不适用（非负判决） | 25 |
| FN候选 | 8 |
| 口径过强 | 1 |
| **合计** | **111** |

（其中 **50** 条自带 `·已自纠` —— 文件内已被自己订正/推翻。）

## 3. 9 条候选 · 终判

| 终判 | 条数 | stems |
|---|---|---|
| **真FN** | **4** | `industry-prosperity-dead` · `composite-no-increment-float32` · `pandaai-size-dominates` · `regime-override-no-signal` |
| **口径过强 · 召回面未改** | **3** | `garch-stop-loss-dead` · `fundamental-factor` · `5-strategies-data-triage` |
| **非FN**（一阶段误标） | 2 | `real-trading-gap` · `whatdoc-review` |

### 3.1 四条真FN（共形 = 单口径/单框架/单窗口 → 整类证伪；或未测就判死）

| stem | 越界逐字（改前） | 已测维度（真域） |
|---|---|---|
| `industry-prosperity-dead` | 「家族3行业景气度…**证伪**」（slug 亦 = 整族死） | 单品种(碳酸锂价)→单板块(锂电)·~1 年 `stock_daily`（4 年 qfq 未用） |
| `composite-no-increment-float32` | 「其余12因子全死… **组合空间已穷尽**」 | 1 对因子(size+analyst_upside) × 1 算子(等权 z-score) |
| `pandaai-size-dominates` | 「传统截面 A 股 5 年无 alpha：质量/成长/杠杆/量价全死」 | 单框架(PandaAI 27 因子库) × 单窗口(2021-2026) |
| `regime-override-no-signal` | 「**CPD 同理判死**——它要取代的急变探测器本身就无信号」 | short-Sharpe 覆盖器(上证 6 年)；**CPD 本体从未单独回测** |

## 4. 已落订正

### 4.A 四条真FN ⇒ frontmatter 后插 1 条 ⚠订正 横幅（⛔ 不删正文）
脚本 `logs/tmp/_goal1/_apply_memcorrections2.py`（幂等）：`industry-prosperity-dead`（1152→1369B）· `composite-no-increment-float32`（2017→2225）· `pandaai-size-dominates`（2006→2235）· `regime-override-no-signal`（2581→2728）。读回核对：横幅数各 = 1。

### 4.B 召回面 description 同步（4 处）
| stem | 改后要点 |
|---|---|
| `industry-prosperity-dead` | 收窄为「碳酸锂价→锂电股(单品种,~1年)无领先(⛔ 非整族行业景气度证伪; 4年qfq未测)」 |
| `pandaai-size-dominates` | 「换alpha类型结论」补域「(PandaAI 27因子库,2021-2026单窗口)」 |
| `garch-stop-loss-dead` | 「证伪」→「**证据不足**」(正文 2026-10-13 已降级，描述未同步) |
| `fundamental-factor` | 「质量/利润增速全证伪」→「质量腿=回避项仍可用(原写"全证伪"已订正; 只否定空腿)」 |
| `5-strategies-data-triage` | 「schema墙卡死(数据不存在)」→「schema墙(**本地表空·源存在**)」 |

### 4.C ⚠ 准则 17 补漏（半个修复比没有修复更误导）
213 腿那 4 条真FN 此前**只加了横幅、未同步 description**。复核发现：`research-fusion-backtest` 的 description **逐字写着**「坐实…**免费单因子搜索空间闭环**」且**落在召回面 110 字内**（`MEMORY-FULL-INDEX.md:148`）⇒ 本次补订正（脚本 `_apply_memcorrections3.py`）。其余 3 条 description 不含越界措辞（`crocodile-t1-violations` 描述无 −29.6%）。

### 4.D 索引重生成
`python -X utf8 scripts/gen_memory_index.py` ⇒ `MEMORY-FULL-INDEX.md` 115242→117188B · `MEMORY.md` 统计行刷新（+2B）。⚠ 索引件**自动生成**（`_desc()` 取 frontmatter）⇒ 只能改源再重生成，⛔ 手改会腐烂。这 7+1 条**不在** `MEMORY-INDEX-B.md` / `MEMORY.md`（属未点名 189 批）⇒ 无需改 B。

## 5. 判官纠错（一阶段误标）

- `real-trading-gap`（复核官 A 推翻一阶段）—— 通读全文后其「四信号全死/截面alpha≈0」宽度与证据宽度**相称**（每条死因带口径限定：dt_inst_net「当下regime」· size「β非α降级」· analyst_upside「集中化」· insider_net「净负」），综合句已 hedge 到「免费数据+截面方法论」⇒ **非FN**。
- `whatdoc-review`（复核官 B 推翻一阶段）—— 一阶段引的是它的「**真收获**」正段落（非越界负断言）；其负结论已多维（LSY 剔壳 t=8.93→1.42 · size 中性化 · 「定价模型≠可交易」区分），且文件**自己列出两条未测维度**（行业中性化 / PEAD）⇒ 是 FN 平反而非 FN。

## 6. ⚠ 附带发现

- `pandaai-size-dominates` 的越界措辞位于 description **第 110 字之后** ⇒ 该措辞**本就不在召回面**（索引 110 字截断）；来源点 = 正文 `:42`「换 alpha 类型最终结论」段 —— 横幅已收窄。⭐ 印证准则 9（接线≠生效）：**改描述 ≠ 改召回面**，须量「它真的出现在被消费的输出里吗」。
- 本组自纠率偏高（50/111）：这一批「负判决」大多已被文件自身事后订正过 —— 与「过证伪复核」机制（[[finagent-overfalsification-review]]）同源。

## 7. ① 全库闭合（两组合并）

| 腿 | 条数 | 非FN | 不适用 | 真FN | 口径过强 | 误标 |
|---|---|---|---|---|---|---|
| 第一组（`inaudit=0`） | 213 | 151 | 49 | 4 | 6 | 3 |
| 第二组（`inaudit=1`） | 111 | 77 | 25 | 4 | 3(+1 召回面未改) | 2 |
| **合计** | **324** | **228** | **74** | **8** | **9(+1)** | **5** |

⇒ ⭐ **① 记忆全文腿全程闭合**：324 条全库统一裁决 · **8 条真FN 已全部订正**（4+4）· 召回面已同步 · 索引已重生成。
