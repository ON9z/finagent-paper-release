# 分片报告：a29-listdate

> 队：session-36378bd5
> 描述：Measure list_date type mixing (A29)
> 分身文件：`agent-aa29-listdate-1dc5a0b176791363.jsonl`
> 来源：该 transcript 的最后一条 assistant 文本（未改动一字）

---

A29 核对完成。报告：`C:/Users/<USER>\finagent\docs\_digest\A29-listdate-types.md`

## 结论：真缺陷 —— 但总账 A29 的**机制与方向都写错了**

**现状实测**（COUNT 库，不看注释）：`list_date` = text 5892 / null 2155 / **integer 562**，总 8609。总账引用的「536/1212/5892」已过期（三者相加只 7640，与全表差 969 行）。顺带实测 `delist_date` = null 8170 / text 339 / **integer 100**，这 100 行总账完全没提。

**方向是反的（三条硬证据）**：

1. 同一条 `get_universe` SQL，**只规范化 `list_date` ⇒ 8074 → 8074，差 0 行**。「`list_date <= ?` 静默漏行」是假的。
2. 机制上它只可能**多返回**：`INTEGER < TEXT` 恒真 ⇒ 整数行永远满足 `<=`。直证：`20260820 <= '2016-01-01'` = 1 且 `20260820 >= '2016-01-01'` = 0（存储类序，不是日期运算）。
3. **真漏的 100 行出在 `delist_date >= ?`**：`INTEGER >= TEXT` 恒假，`COALESCE(delist_date,'')=''` 对非空整数行也为假 ⇒ 两分支全假 ⇒ 整行被丢。集合逐行恒等（`norm−raw` 100 行 == 整数 delist_date 集合，True），丢失代码 `159522/159683/159789/…`。

NULL 那半句同样不成立：`COALESCE(list_date,'')=''` 对 NULL 为真 ⇒ NULL 行 2053/2153 通过；整数 `list_date` **562/562 全通过，滤掉 0**。

**反向（多返回）真实存在**：asof 换成历史日期（2016/2018/2020 三档一致）现状 6375 vs 规范化 5913，**多收 562 行**（逐行 = 整数 `list_date` 集合）。现行 `get_universe` 边界是 `today`，那 562 只 2026-08/09 ETF 真实日期恰好 ≤ today ⇒ 错误被巧合掩盖，属**潜伏**。仓库已有触发点：`_diag_univ.py:22` 用了 `list_date <= '2018-01-01'`，该脚本输出偏高 562。

**射程**：4 个 `get_universe()` 只有 2 个碰 `list_date`（`backfill_stock_daily_2016.py:51`，SQL 在 `:59-60`；`backfill_valuation_universe.py:65`，SQL 在 `:74-75`，逐字复制）。**`src/` 生产链路没有任何 SQL 比较 `list_date`** —— 全是被 Python 读出来用，`_norm_date` 能正确处理整数。

**诚实边界**：只查了 `stocks` 两列，别的表没查；没跑回补脚本（只跑 SQL 谓词，未跟踪写入后的最终状态）；那 100 行是 `159xxx` ETF 且 `list_date` 全 NULL，**它们是否本就不该在宇宙里我没核实**；`factor_backtester._load_delist` 的 `str(d)[:10]` 邻域问题标为**推断**（只单独验过字符串序，没跑本体）。全程 `mode=ro`，`<EXCLUDED_DATA_ROOT>/` 下未写任何文件。

**修法建议（未实施）**：两列**一起**规范化去比 —— 只改一处是半个修复，会把看得见的漏换成看不见的错收；单点修法是在写入侧统一（那个 ETF 采集器写 `YYYYMMDD` 整数是唯一来源）。
