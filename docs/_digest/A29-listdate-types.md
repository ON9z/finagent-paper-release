# A29 stocks.list_date 类型混用核对

**核对人**：只读诊断器（agent）　**核对日**：2026-09-23
**库**：`<EXCLUDED_DATA_ROOT>/database/market_data.db`（14.84 GB，**全程 `mode=ro` 只读 URI，未写生产库**）
**SQLite**：3.50.4（`python -c "import sqlite3; print(sqlite3.sqlite_version)"`）
**总账出处**：`docs/backlog-master-20260917.md:88`

---

## 一、现状实测（typeof 分布 + COUNT 总数）

**怎么算的**：`SELECT typeof(list_date), COUNT(*) FROM stocks GROUP BY typeof(list_date)`，只读 URI 连接。

### list_date

| typeof | n | 说明 |
|---|---:|---|
| `text` | **5892** | 全部 10 字符 `'YYYY-MM-DD'`（实测 `GROUP BY length(list_date)` ⇒ `len=10 n=5892`，无例外），范围 `1990-12-01` ~ `2026-09-01` |
| `null` | **2155** | 真 NULL |
| `integer` | **562** | 8 位 `YYYYMMDD`，范围 `20260820` ~ `20260921`，**全部 ETF 代码**（`158xxx`/`159xxx`/`515xxx`），市场 SH 105 / SZ 457 |
| **合计** | **8609** | |

### delist_date（总账没提，我一并量了）

| typeof | n |
|---|---:|
| `null` | 8170 |
| `text` | 339 |
| `integer` | **100** |

全部 100 行的 `list_date` **都是 NULL**，全部 `159xxx`，全部 market=SZ，整数范围 `20260820` ~ `20260910`。

### ⚠ 与总账注释对不上

总账引用的是「**536 int / 1212 null / 5892 text**」（和 `backfill_valuation_universe.py:55` 的注释同源）。三者相加 = 7640，与当前全表 8609 差 969 行。

| | 总账注释 | 本次实测 | 漂移 |
|---|---:|---:|---:|
| text | 5892 | 5892 | 0 |
| null | 1212 | 2155 | **+943** |
| integer | 536 | 562 | **+26** |
| 合计 | 7640 | 8609 | **+969** |

⇒ **注释里的数字已过期**（text 数恰好没变，是巧合）。凡是引用那行注释的场合都应重取。

### 根因（为什么混）

`PRAGMA table_info(stocks)` ⇒ `list_date` 声明类型是 **`DATE`**。SQLite 亲和性规则里 `DATE` 不含 INT/CHAR/CLOB/TEXT/BLOB/REAL/FLOA/DOUB 任一关键字 ⇒ 落到 **NUMERIC 亲和**。于是：`20260820`（整数）原样存为 INTEGER；`'1991-04-03'` 不是「良构数字」⇒ 保留为 TEXT。**同一个收集器写 ISO 文本、另一个（ETF 采集器）写 `YYYYMMDD` 整数**，两形态并存。

---

## 二、消费者与它的比较表达式

**怎么找的**：`grep -rn "def get_universe"`（定义处）→ 命中 4 个；再 `grep -rn "get_universe"`（消费者处）→ 每个各 1 个 `__main__` 调用；再 `grep -rn "list_date *<\|list_date *>\|list_date *=\|list_date BETWEEN\|list_date IN"` + `grep -rn COALESCE\(list_date`（别名/变体）全仓复查。

### 4 个 `get_universe()` 里只有 2 个碰 `list_date`

**① `backfill_stock_daily_2016.py:51`**（SQL 在 `:59-60`，调用处 `:110`）

```python
def get_universe() -> list[dict]:
    conn = sqlite3.connect(DB, timeout=30)
    today = date.today().isoformat()
    rows = conn.execute(
        """
        SELECT code, list_date, delist_date
        FROM stocks
        WHERE market IN ('SH','SZ')
          AND (COALESCE(list_date,'')='' OR list_date <= ?)
          AND (COALESCE(delist_date,'')='' OR delist_date >= ?)
        ORDER BY code
        """,
        (today, SINCE),
    ).fetchall()
```

**② `backfill_valuation_universe.py:65`**（SQL 在 `:74-75`，调用处 `:108`）—— 同一段 SQL 逐字复制，只有 docstring 不同。

绑定参数：`today = date.today().isoformat()` = `'2026-09-23'`（**字符串**），`SINCE = '2016-01-01'`（字符串）。

### 另 2 个不碰 list_date（**不受影响**）

- `backfill_etf_daily_2016.py:48` —— `WHERE length(code)=6 AND (code LIKE '1%' OR code LIKE '5%')`，无日期谓词，Python 侧 `l or ""` 兜底。
- `backfill_minute_tushare.py:117` —— `WHERE market IN ('SH','SZ')`，无日期谓词。

### ⚠ `src/`（生产代码）里 **没有任何 SQL 比较 `list_date`**

`grep -rn "list_date" src/` 全部命中都是**读出来给 Python 用**：`execution_pipeline.py:412,507`（日志展示）、`ipo_exit.py:58 _ipo_list_date`（**走 tushare `new_share`，不读 stocks 表**）、`src/data/pipeline.py:41`（注释，说 `list_date` 对 752 只 ETF 全 NULL）。`src/agent/factor_backtester.py` 的时点宇宙**只用 `delist_date`**，不用 `list_date`。

⇒ **本缺陷的射程 = 回补脚本，不在生产链路**。

---

## 三、对照实验（现状 vs 规范化）—— 行数差 = 漏行实测大小

**怎么算的**：`/tmp/a29_probe.py`（只读 URI）。同一条 SQL，把 `list_date`/`delist_date` 用
`CASE typeof(c) WHEN 'integer' THEN substr(printf('%08d',c),1,4)||'-'||… ELSE c END` 规范化后重跑，比 `set(code)`。
参数一律 `today='2026-09-23'`、`SINCE='2016-01-01'`（与 `get_universe` 原样一致）。

| 变体 | 返回行数 | Δ vs 现状 |
|---|---:|---:|
| **A 现状（原样）** | **8074** | — |
| B 两者都规范化 | 8174 | +100 |
| **C 只规范化 `list_date`** | **8074** | **0** ← 关键 |
| **D 只规范化 `delist_date`** | **8174** | **+100** ← 关键 |

**集合恒等（`/tmp/a29_probe3.py`）**：

```
norm - raw (被现行 SQL 静默丢掉的) = 100
is (norm-raw) EXACTLY the integer-delist_date set?  True
raw - norm (多留的) = 0
丢失代码前 6 个: ['159522','159683','159789','159823','159846','159897']
```

### ⚠ 总账那句话的方向是**反的**

总账说：「`list_date <= ?` 比较**可能静默漏行**（int 与 text 比较恒为 int<text）」。

实测三点反驳：

1. **`list_date` 规范化前后差 0 行**（C−A = 0）⇒ 现行 `list_date <= ?` **不漏任何行**。
2. **机制上它只能「多返回」，不可能「漏」**：`INTEGER < TEXT` 恒真 ⇒ 整数行**永远满足** `list_date <= ?`。方向被搞反了。
3. **真漏的那 100 行出在 `delist_date >= ?`**：那里 `INTEGER >= TEXT` 恒**假**，且 `COALESCE(delist_date,'')=''` 对非空整数行也是假 ⇒ **两个分支全假 ⇒ 整行被丢**。100 行 = 整数 `delist_date` 集合，**逐行恒等**。

### 机制直证（`/tmp/a29_probe2.py` P1）

```
int 20260820 <= text '2016-01-01'      = 1
int 20260820 >= text '2016-01-01'      = 0     ← 同一条比较两个方向都为「int 更小」
text '2026-08-20' <= text '2016-01-01' = 0
text '2026-08-20' >= text '2016-01-01' = 1
```

⇒ 这是**存储类序**（SQLite 规定 INTEGER < TEXT），不是日期运算。

### NULL 行没被扔（总账那半句也不成立）

`COALESCE(list_date,'')=''` 对 NULL 求值为 `''=''` = 真 ⇒ NULL 行**走第一分支通过**。实测（P3）：`typeof(list_date)='null'` 2153 输入 → **2053 通过**，被滤的 100 正好是上面那 100 行整数 `delist_date`（与 list_date 无关）。`typeof='integer'` 562 输入 → **562 全部通过，滤掉 0**。

---

## 四、反向（会不会多返回）

**会，而且是 562 行。** 但**只在边界是历史日期时触发**。

**怎么算的**：把边界换成历史 asof，两分支都用 asof（`list_date<=asof AND (delist 空 OR delist>=asof)`），比现状 vs 规范化。

| asof | 现状 | 规范化 | Δ | 仅现状有 | 仅规范化有 |
|---|---:|---:|---:|---:|---:|
| 2016-01-01 | 5423 | 4961 | −462 | **562** | 100 |
| 2018-01-01 | 6082 | 5620 | −462 | **562** | 100 |
| 2020-01-01 | 6375 | 5913 | −462 | **562** | 100 |

净差 −462 = **+562 多收 −100 漏掉**，两个方向同时出现。

**集合恒等**：`asof=2020-01-01` 的多收集合 == 整数 `list_date` 集合，**逐行恒等（True）**。含义：2026 年 8~9 月上市的 562 只 ETF，被塞进了 2016/2018/2020 的「当时 universe」。

**为什么现行 `get_universe()` 今天没炸**：它的 `list_date` 边界是 `today`（`'2026-09-23'`），而现存整数 `list_date` 范围是 `20260820`~`20260921`，**真实日期全部 ≤ today** ⇒ 多收的 562 行**恰好也是应该收的**，错误被巧合掩盖。**这是潜伏缺陷**：只要边界早于某整数 `list_date` 的真实日期，562 行立刻错收。

**仓库里已有这个触发点**：`_diag_univ.py:22`

```python
r = c.execute("SELECT COUNT(*) FROM stocks WHERE list_date <= '2018-01-01' AND (delist_date IS NULL OR delist_date >= '2018-01-01')").fetchone()
```

它算 2018 时点存量股数，现状会把这 562 只 2026 年 ETF 算进去 ⇒ **该脚本输出的数字偏高 562**。

---

## 五、结论：**真缺陷**（但总账把机制与方向都写错了）

| 项 | 总账 A29 说法 | 实测 |
|---|---|---|
| 缺陷位置 | `list_date <= ?` | ❌ 应在 **`delist_date >= ?`** |
| 方向 | **漏行** | ❌ `list_date` 侧是**多收**；`delist_date` 侧才是漏 |
| `list_date` 侧后果 | 静默漏行 | **假**：规范化前后差 **0** 行（C−A=0） |
| 真实后果 | 未量化 | **① 静默漏 100 行**（整数 `delist_date`，`get_universe` 现网即发生）<br>**② 潜伏多收 562 行**（整数 `list_date`，仅历史 asof 触发；`_diag_univ.py:22` 已触发） |
| 射程 | 未说 | 仅 2 个回补脚本（`backfill_stock_daily_2016.py`、`backfill_valuation_universe.py`）+ 1 个诊断脚本；**`src/` 生产链路无 `list_date` SQL 比较** |

**修法（未实施，仅建议）**：谓词不要直接比裸列，改成对规范化后的表达式比较，两处（`list_date` + `delist_date`）**一起改**——只改一处会把「看得见的漏」换成「看不见的错收」（半个修复）。等价单点修法是**在写入侧统一**：那个 ETF 采集器写 `YYYYMMDD` 整数是唯一来源，让它写 ISO 文本即可同时消掉 562 与 100 两侧。

---

## 六、⚠ 诚实边界

1. **我只查了 A 股 `stocks` 表的 `list_date` / `delist_date` 两列。别的表有没有同病我没查。**
   （`src/data/storage/models.py:57` 自称做过全库扫描「只有 `stocks` 这两列有整数形态」——**这是引用，不是我复核的**。）
2. **我没有运行任何回补脚本**，只跑了它们的 SQL 谓词。行数差是 SQL 级实测，不等于「脚本实际丢了这些数据」——脚本跑完后写入的最终状态我没跟踪。
3. **那 100 行「漏掉」的是 `159xxx` ETF，且 `list_date` 全为 NULL。** 它们的 `delist_date` 真实值（2026-08-20~09-10）确实 ≥ 2016-01-01，**按 SQL 语义该被收进来**。但这两个脚本的 docstring 都写「A 股」/「全宇宙 A 股（排除北交所）」，而 `factor_backtester.py:11` 明说 ETF 应按 5%/1% 前缀剔除 ⇒ **这 100 行是否「本就不该在宇宙里」我没核实**。若本不该收，则实际业务危害低——但丢失是**静默且无条件**的，同类行今后照样被丢。
4. **`today` 我取 `'2026-09-23'` 做实验值**（= 今日），与 `date.today().isoformat()` 一致；若跨日运行，只影响 `list_date` 边界那一侧，而该侧实测差异为 0，结论不变。
5. **`_norm_date`（Python 侧）能正确处理整数**（`len==8 and isdigit` → 插 `-`）⇒ **通过 SQL 的行，返回的 `list_date` 是对的**；问题只在 SQL 过滤，不在返回值。
6. **邻域观察，不属 A29，且未执行验证（属"推断"）**：`src/agent/factor_backtester.py:600` `_load_delist` 做 `str(d)[:10]`，整数 `20260820` 变 `'20260820'`；随后 `:1110` `df[df["date"] < df["delist"]]` 是字符串比较，`'-'(0x2D) < '0'(0x30)` ⇒ `'2026-09-21' < '20260820'` 恒真 ⇒ 这类行会被**保留**而非剔除。我用 `python -c` 单独验过那两条字符串序（`True` / `'20260820'`），**但没跑过 `factor_backtester` 本体**，故标为推断。且该 100 行是 ETF，很可能在更早的前缀过滤里已被剔掉——**未核**。
7. 全程 **`mode=ro`**；`/tmp/a29_probe*.py` 三个探针脚本写在 `/tmp`，`<EXCLUDED_DATA_ROOT>/` 下**未写任何文件**。
