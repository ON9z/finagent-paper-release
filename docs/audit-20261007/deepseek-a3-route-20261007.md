# DeepSeek 咨询（2026-10-07）：A3 步骤 3「重跑基本面因子」的**接法形状**

> ⚠ 提问已**抽象化**（⛔ 不含凭据、⛔ 不含真实路径/标识符）。
> ⚠ 触发：本仓明规「我自己定的实现形状，动手前先问」。
> ⚠ 顾问意见 = **建议非裁决**；采纳与否由所有者裁（本仓明规）。

## 我的提问（全文）

> ⭐ 直接给结论 + 可执行形状。我会照着动手，所以请写清「动手条件 / 停手条件 / 什么观察算我错了」。
> ⚠ 并**明确指出你不同意我的地方**。
> 
> 【场景】单人-单机 A 股量化研究系统（未上线，paper trading）。SQLite。要做一个**财务因子重跑**。
> 
> 【现状 · 我一手实测的事实（⛔ 不是转述）】
> 1. 有一张本地表 T0（季频财务指标，按**报告期**索引）。它有一列「真实公告日 d1」，
>    **84.65%** 的行有值（179,330 / 211,842），**15.35%** 无值（32,512 行）。
> 2. 缺 d1 的那 32,512 行，我做了三层二分 + 直接对上游源取证（9 次只读调用 / 6 个季度）：
>    **「缺但源里有」= 0**。⇒ 缺的成因是**源覆盖边界**（未上市期的历史报表 / 退市后 / 某交易所整段
>    不提供），⛔ 不是回补失败、⛔ 不是工程缺陷。⇒ **补不出 d1，这是源的能力事实。**
> 3. 现有两处消费代码（同一模块内）：
>    · 季频块：`avail = d1 + 1 天`；**d1 为空时回退**到一个「法定披露截止日」函数 `f(report_date)`。
>      ⚠⭐⭐ 这个回退函数**在同一个文件里被两种相反的定性同时贴着**，而**两条我都是逐字读来的**：
>      · 它**自己的** docstring 说它是**安全的**：「点-in-time 铁律, 防用未来财报=泄露」；
>      · **同文件另一个函数**的 docstring 逐字记载它是「**被证伪的 look-ahead 源**」，
>        理由 = 逾期披露的坏公司会被法定截止日口径**提前**「知道」；
>      ⇒ 两者都在，**代码仍在用回退**，且**没有任何装置把这两条定性对上账**。
>    · 年报块：在 **SQL 层** `WHERE d1 IS NOT NULL` 直接排除整行（⛔ 不回退），代价 = 年报行非空率 ~83.6%。
>    ⚠ 两条路径**不是同一处逻辑的两种处理**（一处是后处理回退，一处是 SQL 层排除）。
> 4. 我新造了一张**真 PIT 表** T1：按 (表名, 代码, as-of 日) 存**每次公告的历史快照**（长表 + ingest_seq），
>    另有配套：覆盖表（每个 (表, as-of) 记 expected/present/missing）、一个 as-of 视图
>    （`ROW_NUMBER() OVER (PARTITION BY … ORDER BY as_of DESC)`）、以及一个 Python 助手
>    （在视图之上**额外断言 pubDate <= 查询日**，违反则抛）。
>    T1 已落地生产库（759,976 行 / 172 个 (表,as-of) / 视图 22,085 行），**非生产准备 100% 跑完**
>    （回放校验 100/100 一致、不变式 `pubDate > as_of` 违例 = 0、`--dry-run` rc=0）。
>    ⭐ 但 T1 在**消费侧（`src/`）消费者 = 0** —— 一行代码都还没接。
> 5. ⭐ **同一份 PIT 语义目前被【三处】各自手写实现**（⚠ 三条我都逐字读过，不是转述）：
>    · 甲处 = 前述季频块（T0.d1 + 1，缺则回退法定截止日）；
>    · 乙处 = 前述年报块（SQL 层排除，⛔ 不回退）；
>    · 丙处 = 同文件**另一条跨表路径**，其注释逐字写「跨表: 它逐条等于 T0(code, **下一 fiscal 年**
>      同期)的 d1」（并给出跨 12 个连续季度精确吻合的实例）⇒ 它**又自建了一套 as-of 锚**。
>    ⇒ ⭐ **三处、三套口径、零处走 T1**，而且**没有任何装置在对账这三处**。
>    ⚠ 另一条（我实测）：被指定为「该切过去」的那个**消费者文件里，零行实现代码** ——
>      它只有**描述**，其中一处逐字写着「可得日由**加载层**决定」⇒ 真正要改的代码**不在那个文件里**，
>      而在加载层。（这条与「三处手写」是同一件事的两个面：消费者不知道自己用的是哪一套。）
> 
> 【两条候选接法】
> · **甲**：把上面第 3 条那三处（含甲/乙/丙三套手写 PIT）**切到 T1**（改既有代码）。
> · **乙**：**另起**一个 T1 消费者，既有那三处**一个字不动**，新旧并存。
> 
> 【我倾向乙，理由】① 甲会**同时改动**正在被回测使用的路径，而它的输入口径会变
> （T1 是「每次公告的历史快照」，T0.d1 是「最后一次公告日」⇒ 两者在**重述/更正公告**上不等价）；
> ② 甲一旦改了，之前的回测结果与新的**不可比**，而这条系统的核心资产就是「已冻结的预注册 + 可比的历史判决」；
> ③ T1 的 as-of 视图 + 断言助手是**新增能力**，甲会把它和旧口径**混成一条路径**，之后分不清哪条在起作用；
> ④ ⭐ 甲要动的不是一个点而是**三处手写实现**，而它们**互不知情**（上面第 3/5 条）。
> 
> 【我担心乙的地方（请重点回答）】乙会不会造出一条**永不收敛的双路径**？
> 即：新路径接上后，旧路径**没有退役条件**，于是**三套**口径长期并存、且**没有任何装置在对账它们**
> （本系统已有一条实测教训：同一量被两处手算 ⇒ 静默分叉，且两处各自都看起来在正常工作）。
> 
> 请回答：
> 1. **甲/乙/第三条路**，你选哪个？给**判决 + 理由**。
> 2. 如果选乙，**旧路径的退役条件**该写成什么形状（要可判、可复跑）？
> 3. 如果选甲，**「新旧回测不可比」**这件事该怎么处置才不违反「判决可比较」？
> 4. 两个库表口径在**重述/更正公告**上的不等价，我该怎么**先量出来**再决定（给一条能跑的判据）？
> 5. ⭐⭐ 第 3 条那个**「同一函数被两种相反定性同时贴着、都在、而代码按其中一条在跑」**，
>    你会怎么处置？⚠ 特别是：**该由谁判定哪一条是对的**，以及**这个判定该留下什么可复跑的痕迹**？
>    （我怀疑这才是真正的病根，而甲/乙之争只是它的一个症状 —— 如果你同意/不同意，请直说。）
> 6. ⭐ 三处手写 PIT **互不知情**这件事，有没有一条**成本极低**的装置能长期把它们钉住
>    （⛔ 不是「加一道闸」，而是「让不一致自己浮出来」）？
> 7. **停手条件**：出现什么观察就该停、退回去问所有者？

## DeepSeek 的答复（原文照录，⛔ 未编辑）

## 结论先说

**选第三条路：丙 = 乙的隔离迁移 + 强制影子对账 + 旧路径退役门。**  
若硬要二选一：**短期选乙，但必须是“带审计的乙”；不选纯乙。长期目标分批甲，但不准先同时改三处。**  
你的病根判断我基本同意：**真正的问题不是甲/乙，而是 PIT 语义没有单一权威、三处手写、零对账。**甲/乙只是迁移策略。

我明确不同意你三点：

1. **不同意“乙 = 旧路径一个字不动”可以长期成立。**  
   旧逻辑可以不动，但必须冻结、打标签、跑影子对账、设退役条件。否则你担心的“永不收敛双路径”几乎必然发生。

2. **不同意“法定截止日回退安全”这条 docstring。**  
   除非你能证明：所有缺失 d1 且在可交易域内的行，真实公告日都 ≤ 法定截止日。否则它就是一个未证伪的 look-ahead 假设。默认应按 unsafe 处理。

3. **不同意把“缺 d1 补不出”当成继续用回退的理由。**  
   源缺失不等于可用性可以猜。缺失应显式 unknown / exclude / 等 T1，而不是自动回退到法定截止日。

---

## 1. 甲 / 乙 / 第三条路，选哪个？

**判：丙。**

形状：

```text
旧三处：冻结，不改计算逻辑，只允许加“输出来源标签 / 运行时计数”。
新 T1：另起消费者，先影子运行，不参与判决。
中间：建 PIT 对账探针，把三处旧口径和 T1 的可用日差异写表。
迁移：按 consumer 分批切，不一次切三处。
退役：旧 consumer 必须过退役门，才允许删。
```

理由：

- 甲第一步风险太大：T1 是“每次公告快照”，T0.d1 是“最后一次公告日”。重述/更正公告上语义不等价。
- 纯乙风险也大：三套旧口径 + 一套新口径，无对账，必然静默分叉。
- T1 非生产准备已经很完整，但它还没消费侧历史。应该先让它做影子真相，再决定谁替换谁。

---

## 2. 如果选乙，旧路径退役条件写成什么形状？

给每个旧 consumer 一个 ID：

```text
quarterly_d1_plus1_or_deadline
annual_where_d1_not_null
cross_table_next_fiscal_year_d1
```

退役门必须可复跑：

```bash
make pit-retire-check CONSUMER=quarterly_d1_plus1_or_deadline CONTRACT=T1_asof_v1
```

它返回 `rc=0` 才允许退役。条件：

1. **覆盖条件**  
   在回测窗口 + 可交易域内，该 consumer 用到的 `(table, code, report_date, as_of)`，T1 coverage 必须 100% present，或 missing 只落在旧路径本来也排除的域内。

2. **差异条件**  
   `pit_audit_diff` 中，该 consumer 的 `unexplained_diff = 0`，连续 K 次跑通过。  
   K 建议：季度数据用 4 个报告期；交易级回放用最近 100 次回测运行。

3. **调用条件**  
   全量回放一次旧回测，旧函数运行时计数 `legacy_call_count = 0`。  
   可以只加计数/警告，不改逻辑。

4. **输出版本条件**  
   所有新结果都带 `pit_contract = T1_asof_v1`。旧结果保留 `pit_contract = legacy_*`。

5. **所有者签字条件**  
   你作为数据契约所有者签字。没有签字，不退役。

退役门输出示例：

```text
consumer=quarterly
coverage_missing_tradable=0
unexplained_diff=0
legacy_call_count=0
new_results_tagged=100%
owner_signoff=2026-...
rc=0
```

---

## 3. 如果选甲，“新旧回测不可比”怎么处置？

不要试图让它们“可比”。改成**契约版本化**。

判决可比的前提元组：

```text
(hypothesis_id, code_hash, universe_hash, rebalance_hash, factor_formula_hash, data_contract_version)
```

旧回测：

```text
data_contract = legacy_T0_d1_last
```

新回测：

```text
data_contract = T1_asof_v1
```

规则：

- 旧判决不能删，不能覆盖。
- 新跑不是“修正旧结果”，而是“新契约下的新判决”。
- 如果新结果和旧结果不同，写 `judgment_supersession`，记录原因、差异报告、样例。
- 只有想比较时，做“PIT 迁移敏感性分析”：同一套参数，旧信号 vs 新信号，统计信号翻转、top/bottom decile 变化。  
  这不是新证据，是迁移成本。

如果非要宣布等价，必须在看到结果前预注册容差，例如：

```text
信号一致率 >= 99%
top/bottom decile 翻转 = 0
因子输入 sign flip = 0
```

否则一律算新实验。

---

## 4. 重述/更正公告的不等价，先怎么量？

先跑两个 SQL/脚本。表名、字段名按你实际替换。

### A. 重述覆盖与 d1 对齐

```sql
WITH t1_agg AS (
  SELECT table_name, code, report_date,
         COUNT(*) AS n_snap,
         COUNT(DISTINCT pubDate) AS n_pub,
         MIN(pubDate) AS first_pub,
         MAX(pubDate) AS last_pub
  FROM T1
  WHERE table_name = :table
  GROUP BY table_name, code, report_date
)
SELECT
  COUNT(*) AS joined,
  SUM(a.n_pub > 1) AS restated_rows,
  ROUND(100.0 * SUM(a.n_pub > 1) / COUNT(*), 2) AS pct_restated,
  SUM(t0.d1 = a.last_pub) AS d1_eq_last,
  SUM(t0.d1 = a.first_pub) AS d1_eq_first,
  SUM(t0.d1 IS NULL) AS d1_null,
  SUM(t0.d1 IS NOT NULL AND t0.d1 <> a.last_pub) AS d1_not_last
FROM t1_agg a
JOIN T0 t0
  ON t0.code = a.code
 AND t0.report_date = a.report_date;
```

判据：

- `pct_restated = 0` 且 `d1_eq_last` 很高：甲低风险。
- `pct_restated > 0`：先别切，继续量因子输入。

### B. 因子输入是否实质变化

对每个会用到的字段：

```sql
WITH t1_first AS (
  SELECT table_name, code, report_date, value,
         ROW_NUMBER() OVER (
           PARTITION BY table_name, code, report_date
           ORDER BY ingest_seq
         ) rn
  FROM T1
  WHERE table_name = :table AND field = :field
),
t1_last AS (
  SELECT table_name, code, report_date, value,
         ROW_NUMBER() OVER (
           PARTITION BY table_name, code, report_date
           ORDER BY ingest_seq DESC
         ) rn
  FROM T1
  WHERE table_name = :table AND field = :field
)
SELECT
  COUNT(*) AS n,
  SUM(f.value <> l.value) AS value_diff,
  SUM(ABS(f.value - l.value) / NULLIF(ABS(f.value), 0) > 0.01) AS diff_gt_1pct,
  SUM(SIGN(f.value) <> SIGN(l.value)) AS sign_flip
FROM t1_first f
JOIN t1_last l
  ON f.table_name = l.table_name
 AND f.code = l.code
 AND f.report_date = l.report_date
WHERE f.rn = 1 AND l.rn = 1;
```

再量横截面排名变化：

```sql
-- per report_date: old T0 final factor vs T1 earliest snapshot
-- 统计 top decile exit / bottom decile exit
```

判据：

- **任何因子输入 sign flip**，或 **top/bottom decile 翻转**，且发生在历史判决用过的期间：  
  ⇒ 不可比。必须契约版本化。
- 只有数值小差异，且覆盖完整：  
  ⇒ 甲可以做，但仍要版本化回测。

---

## 5. 同一函数被两种相反定性同时贴着，怎么处置？

我同意你的怀疑：**这是病根之一。更准确说，病根是缺少单一权威 PIT 契约和可执行证据链，docstring 冲突只是症状。**

处置：

1. **docstring 不是权威。**  
   两条 docstring 都只是 claim。必须建一个 `pit_decision` 表或 ADR。

2. **谁判定？**
   - PIT 安全性：数据契约所有者判定。单人系统里就是你，但你要戴“数据所有者”帽子。
   - 回测可比性：研究所有者判定。也是你，但戴另一顶帽子。
   - 代码不能自己判定。

3. **默认判法：法定截止日回退 unsafe，除非证明。**  
   先跑反例：

```sql
SELECT COUNT(*) AS late_vs_deadline
FROM T0
WHERE d1 IS NOT NULL
  AND d1 > f(report_date);
```

如果 `> 0`，说明“所有实际公告 ≤ 法定截止日”这个假设在全样本就假。  
缺失 d1 的行更不可能证明。

4. **留下可复跑痕迹。**

```text
pit_decision(
  decision_id,
  claim,
  status,              -- accepted / rejected / unsafe_unless_proven
  scope,               -- d1 IS NULL AND tradable = 1
  evidence_sql,
  counterexample_rows,
  decided_by,
  decided_at,
  commit_hash,
  supersedes
)
```

然后：

- 两个 docstring 都不再写“安全/不安全”，只留一句：  
  `PIT_DECISION: see decision_id=...`
- 代码仍用回退的地方，输出标签 `legacy_unsafe`。
- 新 T1 消费者禁止使用该回退。

---

## 6. 三处手写 PIT 互不知情，低成本装置怎么做？

不是加闸，是让它自己浮出来。

最低成本三件套：

1. **一张差异表**

```sql
CREATE TABLE pit_audit_diff (
  run_id TEXT,
  consumer_id TEXT,
  table_name TEXT,
  code TEXT,
  report_date TEXT,
  as_of TEXT,
  legacy_avail TEXT,
  t1_avail TEXT,
  diff_days INTEGER,
  diff_class TEXT,
  first_seen_at TEXT
);
```

2. **一个固定探针面板**  
   每次数据 ingest 后跑：

```text
- 所有 T1 中 n_pub > 1 的重述行
- 所有 T0.d1 IS NULL 的行
- 当前回测窗口内所有实际用到的行
- 固定随机种子 1% 抽样
```

3. **一个脚本**

```bash
python tools/pit_diff.py \
  --contract T1_asof_v1 \
  --consumers quarterly,annual,cross_table \
  --panel fixed \
  --out reports/pit_audit_diff.csv
```

它只写入差异，不阻断。你只看：

```sql
SELECT diff_class, COUNT(*)
FROM pit_audit_diff
WHERE run_id = :last
GROUP BY diff_class;
```

如果出现新 `diff_class` 或数量跳变，就浮出来了。

再加一个极便宜的东西：  
**因子输出表加一列 `pit_contract`。**  
以后任何结果都能知道它是走甲、乙、丙还是 T1。消费者文件没实现代码没关系，真正加载层打标签。

---

## 7. 动手条件 / 停手条件 / 什么观察算我错了

### 动手条件

满足才动手接 T1 影子消费者：

- T1 coverage 在目标可交易域内 missing 只落在旧路径也排除的域内。
- 重述/更正 SQL 已跑过，materiality 已量化。
- 法定截止日回退已有 `pit_decision`，默认标 `unsafe_unless_proven`。
- 旧三处已冻结并打 `legacy_*` 标签。

### 停手条件

出现任一就停，退回去问所有者：

- 目标可交易域内 T1 coverage 有未解释缺口。
- 旧路径和 T1 有 `unexplained_diff`。
- `pubDate > as_of` 违例 > 0。
- 重述导致因子输入 sign flip 或 top/bottom decile 翻转，且发生在历史判决用过的期间，但还没做契约版本化。
- 旧路径退役门连续 K 次跑不过。
- 新 T1 消费者还没过影子对账，就被用于因子筛选或判决。

### 什么观察算我错了

- 如果 T1 和旧三处在目标域内零差异，且重述对因子输入零实质影响，那我强调的“双路径长期风险”就过度了，你可以更激进走甲。
- 如果 T1 覆盖或重述完整性反而比旧口径差，那我把 T1 当真相源就是错的，应先修 T1 或暂缓迁移。
- 如果法定截止日回退能被证明在所有缺失且可交易的行上安全，那我默认它 unsafe 就错了。
- 如果做影子对账必须侵入旧回测路径，风险大于直接迁移，那丙的成本假设不成立，应退回纯乙或直接甲。
