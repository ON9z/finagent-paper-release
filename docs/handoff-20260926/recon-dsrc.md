# recon-dsrc —— `#106` 子项 ③④ 只读取证

范围：`src/data/sources/itick_client.py` 子项 ③、`src/data/sources/sina_client.py::_fetch_daily_akshare` 子项 ④。
未动任何文件（本报告除外）· 未 git 写 · 未打印任何凭据 · 未发网络请求 · 未跑整套 pytest。

---

## ③ itick `min(b["t"] ...)` 遇 `t=None`

### 现状：**仍在**（未修）

### 一手证据
`src/data/sources/itick_client.py::history`（`while` 循环体内，`:176-186`）原文：

```python
        page = [b for b in bars
                if b.get("t") is not None
                and (start_ms is None or b["t"] >= start_ms)]
        if page:
            yield page
        earliest = min(b["t"] for b in bars)          # ← A 抛出点
        if start_ms is not None and earliest <= start_ms:
            break
        et = earliest - 1                             # ← B 抛出点
```

- `:176-178` 建 `page` 的判据 = **`b.get("t") is not None`**（`dict.get`）⇒ 处方说「与建 `page` 同一判据」**成立**。
- 但 `earliest` 走的是 **`b["t"]`（下标）**、且遍历**全部** `bars` ⇒ 与 `page` 的判据**不同**，这正是缺口。

### 抛出点有**两个**（处方只点了第一个）—— 均为实测
喂桩 `itick_client.kline` 后逐条跑（不发网络、不落库）：

| 输入 bars | 现版结果（实测） |
|---|---|
| `[{"t":1000},{"t":None}]` | `TypeError: '<' not supported between instances of 'NoneType' and 'int'`（在 A） |
| `[{"t":None}]` | `TypeError: unsupported operand type(s) for -: 'NoneType' and 'int'`（在 **B**；`min` 对单元素**不比较**，直接返回 `None`） |

⚠ 另：若 bar **缺 `"t"` 键**（而非 `t=None`），A 处取的是 **`KeyError`**（`page` 因 `.get` 静默放行）⇒ 处方只写 `TypeError`，把异常类型写窄了。

### (c) 抛出后到底中断了什么（具体作用域）
1. 生成器 `history` 的 `while` 体内 → 2. `src/data/market/itick_daily.py::_fetch_symbol` 的
`for page in history(product, region, code, KTYPE_DAY, et=start_et)` —— **该函数内无 try/except** →
3. `src/data/market/itick_daily.py::update` 的 **per-symbol** `for attempt in range(2): try: … except Exception`（`:209-219`）
⇒ **只中断「这一个 symbol」**，其它 symbol 继续；重试 1 次后判失败、`result[code]=0`、打印 `[失败] code name: …`。

⚠ **但异常发生在 `yield` 之后** ⇒ 那一页已 `INSERT OR REPLACE` **落库、不丢**；丢的是**更早的历史**（翻页停止）。
⇒ 症状是**静默截断**（不是「一无所获」），且 `update()` 上报 `result[code]=0` 与「库里确实多了几行」**不一致**。
`history` 全仓**只有这一个消费者**（`src/data/market/itick_daily.py`）。

### (b) 可达性：**未核**（如实标未核 + 原因）
理由逐条（都做过）：
1. 无存盘原始响应：全仓 grep 无 itick 原始 bar JSON 样本（`{"t":…,"tu":…}`）。
2. 唯一消费者的唯一一次有落盘日志的运行 = `itick_backfill.log`（2026-09-16，9 标的，全部 `[OK]`，**0 次 `[失败]`/`[重试]`**）。
3. ⚠ **`scripts/_pull_itick.log` 里 810 次「中断」不能当作 ③ 的证据**：`scripts/pull_itick_all.py:324` 只 import `kline, symbol_list`，**根本不走 `history`**（它自带翻页循环）。那 810 次里 0 次 `TypeError` 与 ③ 无关 —— 这是一个「代理量」陷阱。
4. ⚠ **对象自己声明的契约与代码守卫互相矛盾**：文件头 `:14` 声明响应形态 `{t,o,h,l,c,v,tu}`（**t 恒在**）；而 `:176-178` 那句 `b.get("t") is not None` 守卫本身说明**作者认为 t 可能缺席/为 null**。⇒ 不联网无法判定上游给不给 `t=None`。
⇒ **结论：代码路径「若 payload 含 t=None 则必炸」可证；上游是否真给 `t=None` 不可证。**

### (d) 处方可执行性 + 判据能否区分
- **修法本身可执行、且对混合页有效**：实测 `min(b["t"] for b in bars if b.get("t") is not None)` 在
`[{"t":1000},{"t":None}]` 上 → `1000`，不抛。
- ⚠ **但处方的判据是单向的**：判据＝「断言不抛 `TypeError`」。它在**未修**版会红 ✓（实测红）；但修后在
**「整页全 None」**上会抛 **`ValueError: min() arg is an empty sequence`**（实测 D/E 两条）而**判据照过**。
⇒ 要双向：① 断言「不抛**任何**异常」；② 全 None 页也必须走通（如 `min(..., default=None)` + `if earliest is None: break`）。
- ⚠ **喂料需要打桩**：`history` **没有注入点**（唯一取数口是模块级 `kline`，`history` 直接引用它）
⇒ 必须 `ic.kline = fake` 才能喂 bars。本次即如此跑通（不发网络）。

### ⚠ 对象自己声明的规矩（在动手前读）
- 文件头 `:7-18` 契约：`:11` 单数 kline **尊重 et**、批量 klines **忽略 et**；`:12`；`:14` 响应形态；`:15` Free 套餐 limit 硬顶 10。**已核，与代码一致**。
- `history` 自己的 docstring（`:161-168`）**只写「翻页到空」**，**没有声明「遇畸形 bar 怎么办」** ⇒ 缺一条显式行为声明，这是它能长期带着这个缺口的原因。

### 未核项
- 上游 itick API 是否真会给出 `t=None` / 缺 `t` 的 bar（需网络或历史原始响应；本机无样本）。

---

## ④ `sina_client.py::_fetch_daily_akshare` 北交所前缀

### 现状：**仍在**（未修）。实测（打桩 `akshare.stock_zh_a_daily`，`self=None`，**不发网络**）：
`920001 -> sz920001` · `830799 -> sz830799` · `430047 -> sz430047` · `600519 -> sh600519` · `000001 -> sz000001` · `510300 -> sh510300`

### (a) 三处原文（符号名优先）
- **被核** `SinaClient._fetch_daily_akshare`（`src/data/sources/sina_client.py`，附注 `:1173`）：
  `prefix = "sh" if code[0] in ("5", "6") else "sz"`
- **参照1** `SinaClient._infer_market`（同文件，附注 `:533`）：
  `if first in ("6","5"): return "SH"` / `if first in ("0","3","1","2"): return "SZ"` / `if first in ("4","8"): return "BJ"` / `return "SH"`
- **参照2** `AKShareClient._infer_market`（`src/data/sources/akshare_client.py`，附注 `:120`，类名是 `AKShareClient` 不是 `AkShareClient`）：
  `if first in ("5","6"): return "SH"` / `if first in ("0","1","2","3"): return "SZ"` / `if first in ("4","8","9"): return "BJ"` / `return ""`

### (b) 参照点真的存在吗 → **部分存在，但处方引错了措辞与用途**
- 两个参照点**都存在**。
- ⚠ **处方写的判据 `code[:3] == "920"` 在全仓不存在**（实测 grep 无此字面量）。仓内等价写法是
  `code[:2] == "92"`（`src/agent/attribution.py::_is_bse_code` 附近，附注 `:132`）或
  `startswith(("8","4","92"))`（`src/analysis/limit_up.py:28`、`src/simulation/corporate_action.py:46`、`src/agent/ipo_reminder.py:76`）。
- ⚠⚠ **处方引的「sina 自己的 `first in ("4","8")`」不足以修好 920xxx**：实测 `SinaClient._infer_market("920001") == "SH"`
  ⇒ 若照「同仓已有判据」＝照着 sina 自己的 `_infer_market` 去改，**处方自己给的断言 `"920001" -> bj` 仍然会红**（得到 `sh920001`）。
  只有 `AKShareClient._infer_market`（**含 "9"**）能给出 BJ。
- ⚠ **更关键：「同仓已有判据」不是同用途先例**。`AKShareClient._infer_market` 在仓内**只被用于贴 DataFrame 标签**
  （`akshare_client.py:228`，`df["market"] = df["code"].apply(self._infer_market)`），返回**大写 "BJ"（市场名）而非 URL 前缀**；
  该类取数走 `ak.stock_zh_a_hist(symbol=norm)` —— **裸 6 位码，根本不用前缀**。
  全仓**没有任何一处生成过 `bj<code>` 前缀**：只有 `SinaClient._symbol_to_code`（`:925`）与
  `AKShareClient._normalize_symbol`（`:114`）两处 `for prefix in ("sh","sz","bj")` —— 那是**剥**前缀，不是**造**前缀。
- ⇒ `bj920001` 对 `ak.stock_zh_a_daily` 是否有效 = **未核**（需网络）。akshare 自带源码
  `stock/stock_zh_a_sina.py::stock_zh_a_daily` 的 docstring 示例只有 `sh600000`/`sh603843`，URL 形如
  `finance.sina.com.cn/realstock/company/{symbol}/…`。

### (c) 可达性 → **代码路径可达；生产主路径被上游 SQL 挡着**
- 入链位置：`SinaClient.get_stock_daily`（`:1449`）的 **else（非 ETF）分支**的**最后一源**
  `("akshare_daily", lambda: self._fetch_daily_akshare(code, start_date, end_date))`（`:1537`），
  前面还有 `sina_kline → baostock_daily → tencent_daily → zzshare_daily` 四源。
- **主采集路径进不来**：`src/data/pipeline.py` 的 `_all_codes` SQL 显式
  `code NOT LIKE '8%' AND code NOT LIKE '4%' AND code NOT LIKE '9%'`；`src/data/universe.py::_is_tradeable` 也排 `4/8/9/2`。
  **实测**：`stock_daily` 表代码首位只有 `{0,1,3,5,6}`，**4/8/9 各 0 行**。
- ⚠ 但 `stocks` 表**里有**北交所码（**实测**：`920000…920016+`、`market='BJ'`；另有 4 前缀 1 行、8 前缀 4 行）
  ⇒ 只要有一条**不做那句 SQL 过滤**地把 `stocks.code` 喂进 `get_stock_daily` 的路径，就可达
  （已知一条：`src/cli/benchmark_commands.py:61` 由用户显式给码；**未逐条穷举**所有调用方）。
- 且注意：对 `920xxx` 说前四源的 prefix **也全错**（见 (d)）⇒ `akshare_daily` 这一源**恰好是链里唯一可能被修好的那一个**。

### (d) 同族复查（修一类要全文复查）
- **形状完全同款**（`code[0] in ("5","6")` ⇒ sh 否则 sz）**只有 2 处，都在 `sina_client.py`**：
  1. `SinaClient._fetch_sina_kline`（附注 `:626`）— 股票链**第一源**，注释写「沪主板(6) + 沪市 ETF/基金(5)」
  2. `SinaClient._fetch_daily_akshare`（附注 `:1173`）— 本次被核
- **近亲形状** `code[0] == "5"` ⇒ sh 否则 sz：`SinaClient._fetch_daily_etf_sina`（附注 `:1215`）
  —— **仅从 ETF 分支进入**（`:1525`，该分支条件为 `code[0] in ("1","5")`）⇒ **按构造是对的，不是缺陷**。
- **另一族**（`("5","6","9")` ⇒ sh 否则 sz，把 9/920 也判成沪市）—— 修 `:1173` **不会**顺带修好它们：
  `baostock_client.py::_market_prefix`（`:246`）· `tencent_client.py::_market_prefix`（`:48`）·
  `zzshare_client.py`（`:57`）· `universe.py::_market_prefix`（`:51`）· `universe.py::_market_of`（`:69`，4/8→BJ、9→SH）。
  ⇒ 若目标是「北交所前缀」，这是一**类**、**五处**（外加 `SinaClient._infer_market` 一处），不是一处。
- 仓内**最完整**的判据是 `AKShareClient._infer_market`（含 "9"）。

### (e) 判据能区分吗
- 处方断言 `"920001" -> bj`（当前 `sz`）：**在未修版确实会红 ✓**（实测 `sz920001`）。
- ⚠ **但跑不了真函数**：`prefix` 是 `_fetch_daily_akshare` 内的**局部内联量**，无独立函数、无注入点；
  要观测它必须执行到 `ak.stock_zh_a_daily(...)` ⇒ **会联网**（任务禁）。
  **我没跑真函数**，改用**打桩**（`akshare.stock_zh_a_daily = fake` + `self=None`）在不联网下取到 `sz920001`。
  该函数体**不引用 `self`**，故 `self=None` 可行 —— 这本身就是「无注入点、只能 monkeypatch 观测」的证据。
- ⚠ 且该断言**对整类失明**：只测 920 一例；同一行对 `830799`/`430047` 同样错（实测 `sz830799`/`sz430047`），
  而处方断言不含这两例 ⇒ 只测 920 会漏掉「修了 9 却忘了 4/8」的那半个。

### ⚠ 对象自己声明的规矩（动手前读）
- `sina_client.py` 文件头 `:8` 与 `SinaClient.get_stock_daily` 的 docstring **逐字**写链序
  「股票: sina_kline → baostock → tencent → zzshare → akshare」——**已核，与代码一致 ✓**。
- `_fetch_daily_akshare` 自己的 docstring 只写「akshare 日线（兜底，含中文字段映射）」，
  **未声明任何市场前缀规则** ⇒ 前缀规则**没有声明处**，这正是它能与同文件 `_infer_market` 长期不一致的原因。

### 未核项
- `bj<code>` 对 `ak.stock_zh_a_daily` 是否真的可用（需网络；本机不跑）。
- 「有多少条路径会把 `stocks` 里的北交所码喂进 `get_stock_daily`」未穷举（已确认主采集路径被 SQL 挡住）。

---

## 我推翻的处方或描述

1. **③ 抛出点不全**：处方只点 `min`（附注 `:181`）；**实测第二个抛出点是 `et = earliest - 1`（附注 `:184`）**——整页全 None 时 `min` 单元素**不比较**、直接返回 `None`。
2. **③ 判据单向**：处方判据「断言不抛 `TypeError`」在**修后**仍会在「整页全 None」上抛 `ValueError`（实测）而**判据照过**。
3. **③ 异常类型写窄**：bar **缺 `"t"` 键**（非 `t=None`）时抛 **`KeyError`**（`page` 用 `.get` 静默放行）；处方只写 `TypeError`。
4. **③ 「中断整个 symbol 的回补」过程不全**：异常在 **`yield` 之后** ⇒ 已落库页**不丢**，丢的是**更早历史**（截断）；且 `update()` 上报 `result[code]=0` 与「库里确实落了行」不一致。
5. **③ 代理量陷阱**：`scripts/_pull_itick.log` 的 810 次「中断」**不能**当 ③ 的证据——`pull_itick_all.py:324` 只 import `kline, symbol_list`，**不走 `history`**。
6. **④ 参照点措辞错**：`code[:3] == "920"` 全仓**不存在**（等价写法是 `code[:2]=="92"` / `startswith(("8","4","92"))`）。
7. **④ 参照1 不足以修好 920xxx**：实测 `SinaClient._infer_market("920001")=="SH"` ⇒ 照它改，**处方自己的断言仍会红**。
8. **④「同仓已有判据」不是同用途先例**：`AKShareClient._infer_market` 只用于贴 `df["market"]` 标签（附注 `:228`）、返回大写 "BJ" 而非 URL 前缀；全仓**无一处生成过 `bj<code>`**；`bj` 前缀对 `stock_zh_a_daily` 是否有效**未核**。
9. **④ 处方断言只测 920 一例**，对 4/8 前缀失明（实测 `830799`/`430047` 同样错）。
