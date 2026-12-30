# DeepSeek 咨询（2026-10-07）：无分母行的落地形状

- 时间：2026-10-07 20:29:10
- 模型：deepseek-flash
- 顾问回复 finish_reason=stop，3815 字符

---

## Q1：是，先做。二选一要回答的范围被问大了。

**裁决：把 `stock_daily.amount/turnover` 从源补齐排在那二选一之前。**

依据三条，都可验：

1. **这 5,001 行不是"缺口"，是"本地列为 NULL"**。事实 B 已把 5,999 拆开：83.4% 的行 `stock_daily` 有行、OHLC/volume 齐全，只缺 `amount`。补它不新增任何语义决策 —— 分母补上，这 5,001 行立即落回与其余 685,654 行**同一个计算式**。

2. **源是同一份数，不是新数据路**。`push2his fqt=0` 返回的是**不复权**日线的成交额 —— 复权只改价格量纲，不改成交额。它与 `stock_daily.amount` 想要的量纲（当日成交金额，元）一致。事实 D 里 `qfq` 不可用的理由（另一套数），在这里**不成立**，别把它迁移过来当挡箭牌。

3. **你那条反向理由（"是不是另一条路、会引口径风险"）只在一个点上站得住**：push2his 与 `stock_daily` 在**重叠日**是否逐值同口径。这不是挡箭牌，是一条断言该干的事：

```sql
-- 重叠日一致性：决定"能不能用 push2his 补 stock_daily.amount"
SELECT COUNT(*) FROM stock_daily s JOIN staging_push2his p
  ON s.symbol=p.symbol AND s.date=p.date
WHERE s.amount IS NOT NULL AND abs(s.amount - p.amount) > 0.001*p.amount;
-- 变红 ⇒ > 0：源不a同口径，禁止回填（回到 Q2 处理全部 5,999）
```
这条跑绿，Q1 成立；跑红，Q1 作废、全部进 Q2。**不要跳过它去"先调研"**，它就是调研。

⇒ **"补 stock_daily"是数据完整性修复，不是口径变更，先做。用户那个二选一只该管残余的 998 行。**

---

## Q2：（b）五列置 NULL + 加 MISSING 态。并且下游的保证必须落在代码路径上，不落在文档。

**裁决 (b)。** 理由：这套数据的下游是**每周重训的 ML 因子**。`fillna(0)` 会把"无分母"喂成"主力净流入 = 0"这个**确定性的伪标签/伪特征**，且 998 行不是均匀分布、是集中在特定 code/date（事实 C 的区间特征）—— 污染是结构性的、每周复现的。既然事实 E 明说**没有实时交易在读它**，让下游在遇到 NULL 时**崩**是零成本的；崩在重训脚本里，好过静默污染因子。

**"下游把 NULL 读成 0"靠什么保证真的改了 —— 不是文档，是代码路径强制：**

- 在 `_fetch_real_money_flow_values` 里**删掉 `fillna(0)`**，在**函数出口**加：
  ```python
  assert not df[FLOW_COLS].isna().any().any(), \
      "money_flow 出现 NULL：调用方必须显式选择 drop / 标记，禁止静默填 0"
  ```
- 这条断言位于**数据进入 ML 管线的必经路径**上。任何人重新引入 `fillna(0)`、或漏处理 MISSING，**重训脚本直接抛异常**，不可能静默通过。
- 再补一个 fixture 测试把门锁死（见 Q4 处 4）。

⇒ 这是"改机制"，正好就是你仓里 C 档缺口说的、需要用户签的那一步：**补 NULL 语义 = 让口径进入消费者视野**。

---

## Q3：两个态，判对。但第二态**不许叫 `ETF_SIGNATURE`**。

**裁决：两个态。** 判据是**可行动性**，不是"形状不同"：

- `MISSING`（无分母 / 无数据）→ **可行动**：去补数或标记不可用；
- `EXOTIC`（有分母，形状是"主力三列 0、中/小非 0"）→ **不可行动**：形状即真值，补不出东西，但消费者必须知道"这类标的的 main_net 不适合套通用因子"。

合成一个态的直接后果：要么把 EXOTIC 当 MISSING 去补（补不出来、白跑），要么把 MISSING 当 EXOTIC 放过（该补的漏补）。C 档结构缺口之所以"不可见"，正是因为这俩被压成了一个 `UNKNOWN`。

**但你倾向的命名 `ETF_SIGNATURE` 要改。** 那个纯函数的 docstring 逐字承诺"不声称来源"。用 `ETF_SIGNATURE` 会把**来源推断**塞进一个自称只看形状的函数里，自相矛盾，且这个函数会被复用到别处。命名用 **`EXOTIC`**（或 `OFF_PATTERN`）：只描述形状，不声称"这是 ETF"。

**判定顺序**（防止 EXOTIC 吞掉 MISSING）：
```
无分母/无数据         → MISSING   # 最高优先级
有分母 且 命中三列0形状 → EXOTIC
否则                  → DECIMAL / LEGACY / UNKNOWN（原逻辑不变）
```

---

## Q4：落地形状。四处，每处一条断言，双向。

**该做。** 不做的话，污染每周复现一次、且修复成本随时长单调上升。

| # | 改哪 | 改什么 | 正向断言（该写的写了） | 反向断言（该拦的拦了） |
|---|---|---|---|---|
| 1 | `stock_daily` | 用 push2his fqt=0 补 `amount`/`turnover` 的 NULL | `SELECT COUNT(*) FROM stock_daily WHERE date BETWEEN '2026-05-06' AND '2026-09-04' AND amount IS NULL;` 期望 0，>0 变红 | 上帖的重叠日一致性 SQL，>0 变红（源不同口径则**禁止**回填） |
| 2 | `money_flow_daily` | 残余行五列 `UPDATE ... SET NULL` | `SELECT COUNT(*) FROM money_flow_daily WHERE date>='2026-05-01' AND main_net IS NULL AND super_large IS NULL AND large IS NULL AND medium IS NULL AND small IS NULL;` 期望 = 残余数（≈998），≠变红 | `SELECT COUNT(*) FROM money_flow_daily m WHERE date>='2026-05-01' AND m.main_net=0 AND NOT EXISTS(SELECT 1 FROM stock_daily s WHERE s.symbol=m.symbol AND s.date=m.date AND s.amount>0);` 期望 0，>0 变红（还有"算不出却被写成0"） |
| 3 | 口径纯函数 | 加 `MISSING`、`EXOTIC` 两态 + 上述判定顺序 | `assert classify(无分母行)=='MISSING'` 且 `assert classify(三列0形状行)=='EXOTIC'` | 加态前后对 `date>='2026-05-01'` 做 `GROUP BY class` 计数 diff：`DECIMAL/LEGACY/UNKNOWN` 任一变化 >0 即变红（不许改动原有形状判定） |
| 4 | `_fetch_real_money_flow_values` | 删 `fillna(0)`；出口加 `assert not df[FLOW_COLS].isna().any().any()` | 正常区间 `_fetch(...)` 返回后 `assert not df[FLOW_COLS].isna().any().any()` 通过 | `with pytest.raises(AssertionError): _fetch(...五列 None 的 fixture...)` —— 喂 NULL 必崩，锁死"静默填 0 不可能复现" |

**边界（这四处之外不要动）**：不碰 `stock_daily_qfq`（事实 D 已判它是另一套数）；不改 `money_flow_daily` schema 加来源列（那不是本裁决范围，且 998+5001 的可见性已由 `MISSING`/`EXOTIC` 两态在下游解决）。

**顺序**：1 → 2 → 3 → 4。处 1 若重叠日断言变红，则 5,001 行并入处 2，残余变 5,999，其余不动。
