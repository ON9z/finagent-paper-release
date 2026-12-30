# EV-tqsdk — tqsdk 补抢「具体合约/期权」决策级侦察（独立分片）

2026-09-25 · 工作目录 `C:/Users/<USER>\finagent` · **全程只读**（未改任何文件、未跑任何拉取、未写库、未 git 写）

---

## 0. 一句话判（先给结论）

**建议：不做**（至少不在 09-28 前做）。
`futures_minute` **零因子消费者已核实坐实**（三条通路）；补 5,098 个具体合约 ≈ 给一张无人读的表加 **1.68 亿行 / ≈3× 现有表体积**，
而**唯一能定代价的那个探针（单合约 `duration=60`）此刻还没跑过** —— 仓内所有「行/秒」数字都是**另一个端点**（`query_symbol_ranking`）的量，⛔ 不是 K 线。
窗口只有 **3 天**（09-28，见 §6）⇒ 这 3 天更该花在有明确消费者的 `futures_daily` 增量上（`overseas_macro` 真的读它，见 §3-C）。

---

## 1. 两个脚本的真实 CLI（逐字抄 `argparse`，非转述）

### 1.1 `scripts/pull_all_futures_minute.py` — 写 `futures_minute`

`main()` 在 `:203-207`，**逐字**：

```python
def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="")
    ap.add_argument("--list", action="store_true")
    args = ap.parse_args()
```

- **只有 `--only` / `--list`，两者都没有 `help=` 文本。** ⇒ §7d 那句**逐字正确**。
- 写哪张表：`DB = r"<EXCLUDED_DATA_ROOT>\minute_bars.db"`（`:39`），`INSERT OR REPLACE INTO futures_minute`（`:195`）。
- 合约形态：`discover()` 在 `:123` 构造 `f"KQ.m@{ex}.{m.group(1)}"`，其中 `m.group(1)` = **品种码**（`rb`/`cu`/`IF`…，来自 `query_quotes(ins_class="FUTURE")` 用 `^([A-Za-z]+)` 截出的字母前缀）。
  ⇒ **只拉主连 `KQ.m@<交易所>.<品种>`；没有任何具体合约 / 期权代码路径。** ✅ §7d 结论成立。
- 落库符号 = 品种码（跨所同名时加交易所前缀，`:126-127`）。

### 1.2 `scripts/pull_all_futures.py` — 写 `futures_daily`

`:175-178`，**逐字**：

```python
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="全量重拉(默认只补缺失)")
    ap.add_argument("--only", default="", help="只拉指定品种码, 逗号分隔")
    ap.add_argument("--end", default=str(_dt.date.today()))
```

- 写哪张表：`DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"`（`:44`），`INSERT OR REPLACE INTO futures_daily`（`:166`）。
- 合约形态：同一套 `KQ.m@{ex}.{p}` 主连（`:113`）。

### 1.3 ⚠ 我发现的转述之外的一处缺陷：docstring 声明了一个**不存在**的 CLI 选项

`scripts/pull_all_futures.py:20` 的用法块写着：

```
    python scripts/pull_all_futures.py --daily-only    # (默认即只日线)
```

而 `argparse` **只有 `--force` / `--only` / `--end`**（`grep -n "daily.only" scripts/pull_all_futures.py` 只命中 `:20` 这一行 docstring，argparse 里 0 命中）
⇒ 照它自己的文档跑 `--daily-only` 会 `unrecognized arguments` 直接退出。
判据：`grep -n "daily.only\|daily_only" scripts/pull_all_futures.py` → 唯一命中 `:20`（docstring 行，非代码）。

---

## 2. `futures_minute` 现状实测（只读连接）

**SQL / 命令**（`python -c`，`file:...?mode=ro` + `uri=True` + `timeout=30`）：

```python
c = sqlite3.connect('file:<EXCLUDED_DATA_ROOT>/minute_bars.db?mode=ro', uri=True, timeout=30)
c.execute('SELECT COUNT(*) FROM futures_minute')                                          # 40.7s
c.execute('SELECT COUNT(DISTINCT symbol) FROM futures_minute')
c.execute('SELECT MIN(ts), MAX(ts) FROM futures_minute')
```

| 量 | 实测 | §7d 转述 | 判定 |
|---|---|---|---|
| 总行数 | **56,632,579** | 56,632,579 | ✅ 一致 |
| distinct symbol | **88** | 88 | ✅ 一致 |
| MIN(ts) / MAX(ts) | **2016-01-04 21:00:00 → 2026-09-18 15:14:00** | 2016-01-04 → 2026-09-18 | ✅ 一致 |
| 每 symbol 均行数 | 643,552（56,632,579/88） | 643,552 | ✅ 一致（转述算术也对） |
| 表结构 | `PRIMARY KEY (symbol, ts)`；列 `symbol,exchange,name,ts,open,high,low,close,volume,open_oi,close_oi,collected_at` | — | 无索引区：`collected_at` **无索引**（`longrun_sentinel.py:201` 已记） |

**⚠ 我顺手核到的一处小口径差（不是缺陷，但会骗人）**：
`write_min()` 返回 `len(rows)`（**写入请求数**），日志末行写 `完成: 56633983 根`；DB 实际 **56,632,579**。
差 **1,404 行（0.0025%）** = 批次内重复 `(symbol, ts)` 被 `INSERT OR REPLACE` 合并。
⇒ **日志数 ≠ 库内数**；`longrun_sentinel` 的 `done` marker 正是读这行日志（`:101`）。量级无害，但两者不可互替。

**⚠ 我自己起过一次疑、又亲手推翻（记下来，因为它看着像缺陷）**：
`GROUP BY symbol` 出现 10 组**完全相同的行数**（`910245 × 8` 个品种、`905235 × 7`、`790185 × 5`…），
第一眼像「多个品种写进了同一条序列」。**实测推翻**：

```
CF (910245, SUM(close)=13747950985.0)   FG (910245, 1334383090.0)
OI (910245, 7721533331.0)               RM (910245, 2345536901.0)   …
```
⇒ 行数相同、**SUM(close) 全不同** ⇒ 只是**同一交易时段表**（郑商所同段品种 bar 数必然相同），⛔ **不是数据污染**。
（教训对上了 `work-style-guard-wrong-missing-value` 的反面：**代理量看着一样，直接量就该否掉这个猜测**。）

---

## 3. ⭐「零因子消费者」复核 —— **证实**（三条独立通路）

判据按记忆 `work-style-grep-three-positions`：**定义处 / 别名处 / 消费者处三个位置都 grep**。

### 通路 A — 全仓 grep（**不含 `head`，防管道把不完整包装成完整**）
`grep -rl "futures_minute" . 2>/dev/null | wc -l` → **49 个文件**（含 docs/logs/pycache/.git index）。
其中 **`.py` 全部命中如下（穷举）**：

| 文件:行 | 角色 | 读/写 | 进因子/回测/推荐路径？ |
|---|---|---|---|
| `src/data/market/futures_minute.py:41,127` | **写**（10 主连采集器，`CREATE TABLE` + `INSERT`） | 写 | ❌ |
| `scripts/pull_all_futures_minute.py:146,162,195` | **写**（88 品种抢拉，`INSERT OR REPLACE`） | 写 | ❌ |
| `scripts/longrun_sentinel.py:97-101` | **存活哨兵**（`MAX(collected_at)`，`kind="cal"`） | 读（仅时间戳） | ❌ **非数据消费** |
| `scripts/data_source_registry.py:36` | 元数据（源→脚本登记） | — | ❌ |
| `scripts/_scan_series_dup.py:23` | 仅 docstring 提及（「大表用，如 futures_minute」） | ❌ 不读 | ❌ |
| `scripts/_verify_longrun_sentinel_0919.py:81-122` | 事故复现校验（喂坏样本） | 构造坏样本 | ❌ |
| `tests/test_longrun_sentinel.py:91-196,475-481` | 测试夹具 | 建/删表 | ❌ |
| `scripts/pull_all_futures_minute.py:4,7,15`+`futures_minute.py:14` | 仅 docstring 互引 | — | ❌ |

### 通路 B — 从**库那一侧**反查（换通路，不靠 grep）
```
sqlite_master WHERE type IN ('view','trigger') AND sql LIKE '%futures_minute%'   → 0 命中
```
- `minute_bars.db` **零 view / 零 trigger**；`market_data.db` 有 `feat_view/feat_view2/feat_view3` 但**均不引用它**。
- `minute_bars.db` 全部 9 张表枚举过：`minute_bars, daily_bars_compacted, daily_factor, market_state_daily, _backfill_progress, minute_bars_hist, minute_bars_5m, _tushare_min5_progress, futures_minute`
  ⇒ **没有别名表**（`minute_bars_hist` 的 code 是 `000001/000002/…` 六位 A 股码；`minute_bars_5m` 同理）。
- `daily_factor` 7,569 个 symbol **全是 A 股代码**（`000001,000002,…`）⇒ 期货分钟线没有以因子形态落过任何表。

### 通路 C — **对照**（最有说服力的一条）：兄弟表 `futures_daily` **有**消费者
| 消费者 | 位置 | 形态 |
|---|---|---|
| `src/data/overseas_macro.py:143-160` | `SELECT trade_date, close FROM futures_daily WHERE symbol IN ('au','ag')` → 写 `observation_overseas_macro` 的 `au_futures_close/ag_futures_close` | **真因子/观察层消费者** |
| `src/agent/scheduler.py:54-58,145` | 每日 16:00 定时刷新（`("futures_daily", time(16,0), …)`，容差 60 分钟） | 生产调度 |
| `src/web_server.py:2145-2167` | 事件 + **A16 产出声明**（`"target": "futures_daily 落库行数"`） | 生产接线 |

⇒ **期货这条线是接通的，但只经由日线表**；**分钟线表是死端**。

### 结论
**「`futures_minute` 零因子消费者」= 证实。** 唯一读者是 `longrun_sentinel` 的存活时间戳。
⛔ 未发现任何因子 / 回测 / 推荐 / 训练路径读它。
⚠ 唯一残留不确定性：**仓外消费者**（用户自己拿 sqlite GUI 看、或未提交的 WIP）我看不到 —— 标 **未核**。

---

## 4. `docs/tqsdk-minute-line-feasibility-20260916.md` 自述的「下游用途」逐字

`:60-63`「诚实标注」第一条，**逐字**：

> - **下游用途待确认**：期现基差/宏观避险是**日频**信号（已有 21994 行日线，不需要分钟线）。
>   「抢分钟线」的消费方是**期货日内时序因子**（尚未立项）还是别的？执行前须明确，否则拉回
>   664 万根分钟线可能无人消费。

第二条（同一节）逐字：

> - **trial 到期后**：09-28 后 `get_kline_data_series` 是否仍可用未知（专业版付费接口）。抢拉必须
>   在到期前完成，之后无免费历史分钟线来源（akshare/baostock 期货分钟线历史更浅）。

⇒ **它自己写着「尚未立项」**，与 §3 的实测完全一致。**「谁消费」这个问题从 09-16 悬到 09-25，九天没人回答。**

---

## 5. 单合约探针的可行性（**具体到函数名，未执行**）

### 5.1 ⛔ 先纠正一个会致命的代理量陷阱（我自己差点踩）
`logs/tmp/diag_universe.log` 里那串「行/秒」看起来像 K 线成本，**不是**。逐个核到源码：
`scripts/_diag_tqsdk_ranking_universe.py:96,109,129` 全部调的是 **`api.query_symbol_ranking(...)`** —— **席位排名**端点。
其 Q3/Q4 的「`days=600` → 3669 行 / 194.7s」是**排名行**（≈20 行/交易日 = ~20 家会员），⛔ **不是 bar**，也**不是 1 分钟线成本**。

⚠ 同理 `diag_universe.log` Q5「`CFFEX.IF2409`/`INE.sc2409`/`GFEX.*` → 0 行」是**排名数据不可用**，
⛔ **不能读成「这些交易所的具体合约 K 线不可用」**。（这正是 `work-style-guard-wrong-missing-value` / 「代理量当锚点」那个类。）

⇒ **仓内对「具体合约 1 分钟线」从未有过任何实测**；唯一的具体合约 K 线实测是**日线**：
`docs/evidence-20260919-capped-sources.md:199` — `get_kline_data_series("SHFE.cu1603", 86400, 2016-01-04, 2016-06-30)` → **47 行，亚秒级**。

### 5.2 最省的实现路径（复用现有函数，不写新文件）
- **解释器**：`C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe`（`import tqsdk` → **3.10.2** ✓）
  ⚠ **默认 `python`（3.14）没有 tqsdk**（`ModuleNotFoundError`）—— 这是最容易白跑一次的坑。
- **复用函数**：`scripts/pull_all_futures_minute.py:166` 的 **`fetch_block(api, kq_code, s, e)`**
  - 签名：`(api, kq_code: str, s: date, e: date) -> list[tuple]`，内部 `api.get_kline_data_series(kq_code, 60, s, e)`（**60 秒 = 1 分钟线**）。
  - **纯函数、不碰 DB、不写日志**（`_log` 只在 `main()` 里调）。
  - 可安全 import：模块级代码只定义常量 + `END = _default_end()`（走 `TradingCalendar` 本地缓存，只读）。所有 I/O 在 `main()` 内（`if __name__ == "__main__"` 守卫 ✓）。
- **会触发登录吗**：**会，且无法避免** —— 任何 tqsdk 调用都需要 `TqAuth`。但这就是现有探针同一个登录，**不新增风险**。
- **限流风险**：现有实测容忍度 —— 排名探针 `logs/tmp/probe_out.log` 做到 **0.38 s/次调用**（5098 次 / 32.6 min）；`capped-sources:199` 记「首轮 `TqTimeoutError`，次轮单发成功 ⇒ 是并发/限频的偶发超时，**非不可用**」⇒ **探针必须串行单发**，仓内约定是块间 `sleep 1s`（`pull_all_futures_minute.py:255`）。
- **⚠ 存储**:探针务必只 `print`，⛔ 不开 `sqlite3.connect(DB)`（该库 10.5 GB 且正被 A 股分钟采集写）。

### 5.3 最小探针（形态，⛔ 不要执行 —— 这里只描述）
复用 `scripts/_probe_tqsdk_remaining2.py` 的 B 段（已在 `:57-66` 做过 `get_kline_data_series(symbol="SHFE.cu1603", duration_seconds=86400, …)`），
**把 `duration_seconds` 由 `86400` 改成 `60`、区间改成该合约的活跃期**即可，**无需新文件**。
产出 = **1 个真实合约的 1 分钟 bar 数 + 秒数** ⇒ 这是唯一能把 §7 那个 3 h↔20 h 的 3–6× 区间收成一个数的量。

---

## 6. tqsdk 账号/许可到期日 —— **查到了，且发现「单一事实源」有 off-by-one**

**观测到的原始 banner（不是推断）**：`grep -rn "剩余.*天到期" logs/ docs/` →

```
logs/tmp/calib_cost.log:2     2026-09-20 14:45:08 - INFO - TqSdk trial 版剩余 8 天到期，…
logs/tmp/diag_universe.log:2  2026-09-20 14:36:42 - INFO - TqSdk trial 版剩余 8 天到期，…
logs/tmp/probe_out.log:1      2026-09-20 15:06:34 - INFO - TqSdk trial 版剩余 8 天到期，…
logs/tmp/pull_out.log:1       2026-09-20 15:57:45 - INFO - TqSdk trial 版剩余 8 天到期，…
```

| 出处 | 值 | 判定 |
|---|---|---|
| `logs/tmp/*.log` 四条 banner（**2026-09-20**，剩余 **8** 天） | ⇒ **2026-09-28** | **实测** |
| `docs/tqsdk-minute-line-feasibility-20260916.md:22`（09-16，剩余 **12** 天） | ⇒ **2026-09-28** | **实测**（与上独立吻合） |
| `scripts/_probe_tqsdk_remaining.py:3` docstring | `trial 到期 2026-09-28` | 转述，与实测一致 ✓ |
| `scripts/data_source_registry.py:33` `"expiry": "2026-09-29"` | **2026-09-29** | ⚠ **与两条独立实测差 1 天，且未给出出处** |

⚠ 而 `scripts/data_source_registry.py` **自称「单一事实源」**（`:3`：「所有『有期限/限额』的数据源在此登记」）
⇒ **这是写在单一事实源里的一个活 off-by-one**。§7d 那句「过 **09-29** 到期」直接继承了它。
⇒ **真实窗口 = 09-28；今天 09-25 ⇒ 只剩 ≈3 天（不是 4 天）。⚠ 比报告假设的更紧。**

**核对命令**（⛔ 我没跑，它要登录；只读、不写库）：
```
C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe scripts/_probe_tqsdk_remaining.py 2>&1 | head -3
```
第 1 行即 banner。（⚠ `head` 在此**只截 banner 用**，负结论不依赖它。）

---

## 7. ⭐ 一句话判：代价 / 收益 / 做不做

### 7.1 先订正 §7d 的三处（**转述有对有错，逐条给判据**）

| §7d 原文 | 我的复核 | 判定 |
|---|---|---|
| CLI 只有 `--only`/`--list`，只拉主连 `KQ.m@`，不支持具体合约/期权 | 逐字读 `:204-206` + `:123` | ✅ **对** |
| 56,632,579 行 / 88 symbol / 范围 | 只读 SQL 实测 | ✅ **对** |
| 「上界 5516 × 1.90 min = 175 h」 | 5516 **有出处**（见下），但 **1.90 min/symbol 是主连的钟** | ⚠ **单位错配** |
| 「下修 ≈29 h（推断，每合约≈主连的 1/6）」 | **1/6 有实测替代品：≈1/20**（见下） | ⚠ **推断偏保守** |

**5516 的出处（§7d 没引，但我找到了 —— 它是有实测的，别当成无源数）**：
```
logs/tmp/diag_universe.log  Q1: FUTURE {} 共 5516  按交易所: CFFEX=379 CZCE=1501 DCE=1589 GFEX=139 INE=361 KQD=66 SHFE=1481
logs/tmp/probe_out.log      [meta] query_symbol_info 取到 5450/5450 个合约的权威到期
                            [probe] 合约全集 5516 ⇒ 待探测 5098（剔除 418）
```
⇒ **5516 = 实测**（`query_quotes(ins_class="FUTURE")` 全集）。⚠ **但其中 4,580 已是过期合约**（`expired=True` 才有；默认只回 936）。

**1/6 → 我用实测换成了 ≈1/20**（新证据，非推断）：
```
SELECT symbol, COUNT(DISTINCT trade_date), MIN(trade_date), MAX(trade_date)
  FROM futures_member_ranking GROUP BY symbol          -- market_data.db（只读）
```
⇒ 2,038 个具体合约：活跃交易日 **median 126 / mean 133.2 / max 235**（区间 2020-07-20 → 2026-09-21）。
配合 `futures_minute` 每 symbol 均 643,552 行 ÷ 主连 ~2,616 交易日 ≈ **246 bar/日**：
⇒ 每合约 ≈ **133.2 × 246 ≈ 32,800 行**，而主连 **643,552 行** ⇒ **≈ 1/19.6 ≈ 1/20**，⛔ **不是 1/6**。

### 7.2 代价（把「行数」和「墙钟」分开 —— 这是 §7d 混掉的一步）
- **行数**：5,098 × 32,800 ≈ **1.68 亿行**（活跃 2,038 个则 ≈ **6,700 万行**）
  ⇒ **是现有表的 ≈3×（活跃子集则 ≈1.2×）**，⛔ **不是「更少」**。
- **墙钟 —— 两个模型差 6 倍，而能定它的量还没测**：
  - 模型 A（按行比例，用主连聚合率 56,633,983 行 / 167.6 min = **5,633 行/s**）：1.68 亿行 ⇒ **≈8.2 h**；活跃子集 ⇒ **≈3.3 h**。
  - 模型 B（按调用数，用主连 ≈10.4 s/次含 sleep）：5,098 × ~2 块 × 10.4 s ⇒ **≈29 h**（**与 §7d 的 29 h 撞上，但机制完全不同**）。
  - ⇒ **真实值落在 3–29 h 之间，而这正是 §5 那个单合约探针唯一能收窄的东西。**
- **存储**：≈1.68 亿行。⚠ 我没量到 bytes/row（`dbstat` 虚拟表在本机 SQLite 上**不存在**：`no such table: dbstat`，未装 `SQLITE_ENABLE_DBSTAT_VTAB`）⇒ **标未核**，只按 56.6M 行 ≈ 现表量级推「≈3×」。

### 7.3 收益：**≈0**（三条独立证据，不是一条）
1. `futures_minute` **零因子消费者**（§3，三通路核实）。
2. 可行性文档 **自己写「尚未立项」**（§4），09-16 悬到 09-25。
3. `capped-sources:342` 自记：`query_symbol_ranking`「价值**未经检验**」，且股票侧同类席位是**负向**的（A19/B15 `hot_north t=−5.49`）。

### 7.4 判：**不做**
1. **收益侧 = 0 且需求侧从未定义**；补 5,098 个合约 = 给无人读的表加 1.68 亿行（`买菜不做饭`）。
2. **代价下界（3.3 h）虽可承受，但上界（29 h）会吃掉全部窗口**，而**定这个数的探针还没跑** ⇒ 现在启动 = **拿 3 天窗口赌一个未量的数**。
3. **不对称**：做错的代价 = 3× 表体积 + 长跑进程抢写锁（该库 10.5 GB 且 A 股分钟采集在写，`busy_timeout` 已被踩过）+ **挤占 09-28 前最后的窗口**。
4. **窗口该花在哪**：`futures_daily` 增量**有真消费者**（`overseas_macro` 依赖 au/ag）⇒ **同样 09-28 断源，但那条线有人读**。
5. ⚠ 但「限时源独有、过期即无」**成立且真实** —— 只是它对 **期权（22 万张）** 与 **ranking** 同样成立，**且那两项的单位成本已经被量过**（`capped-sources:199,202,§3.5`）。**若只能在剩 3 天里抢一件，「具体合约分钟线」是性价比最低的那件。**

### 7.5 若用户仍要抢 —— **最小可逆的第一步**（≤10 分钟，不写库、不改文件、可丢弃）
```
C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe -c "
import importlib.util,datetime
from tqsdk import TqApi,TqAuth
spec=importlib.util.spec_from_file_location('pfm','scripts/pull_all_futures_minute.py')
m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m)   # 纯定义, 无副作用
env=m._load_env()
api=TqApi(auth=TqAuth(env['TQ_USER'],env['TQ_PASSWORD']))
import time; t=time.time()
rows=m.fetch_block(api,'SHFE.rb2410',datetime.date(2024,1,1),datetime.date(2024,10,31))
print('rows',len(rows),'sec',round(time.time()-t,1),rows[:1],rows[-1:])   # ⛔ 只打印, 不开 DB
api.close()"
```
判据：`rows` 的**条数**（每合约 1min 行数）+ **`sec`**（含网络）⇒ 代回 §7.2 即得单一墙钟数。
**不成立意味着什么**：若 `sec/合约 × 5,098 > 剩余小时数` ⇒ 上界坐实 ⇒ **坚决不做**；
若 `sec` 亚秒且行数 ≈3 万 ⇒ 全量 ≈1–2 h ⇒ **代价可承受 —— 但收益仍为 0，那时该问的不是「来不来得及」而是「谁读」。**

---

## 8. 未核清单（⛔ 不许当结论用）

1. ⚠ **具体合约 1 分钟线的速率/行数：从未实测**（仓内 0 条）。§7.2 的 3–29 h 是**两个模型**，不是观测。
2. ⚠ **`futures_member_ranking` 的 133 天活跃期是否代表全体**：那 2,038 个是**有排名数据**的合约（更活跃）⇒ 我算的 32,800 行/合约**偏高** ⇒ 时间是**上界**。**偏差方向已判，幅度未量。**
3. ⚠ **`bytes/row` 未量**（`dbstat` 不可用）⇒ 3× 表体积是**推的**。
4. ⚠ **期权**：`query_quotes(ins_class="OPTION")` = **222,706 张**（`capped-sources` 实测，**我未复算**）；期权 K 线历史深度**从未测**。本报告**未评估期权**，只指出它比具体合约分钟线「面大、单成本已量」。
5. ⚠ **仓外消费者**（用户手工查询 / 未提交 WIP / 别的机器）我看不到 ⇒ 「零消费者」限定在**本仓**。
6. ⚠ **09-28 vs 09-29 我未登录复核**（只读比对了两条独立实测 banner）⇒ 建议按 §6 命令现算一次。
7. ⚠ `logs/tmp/*.log` 我只读了**首尾若干行**（`probe_out.log` 全读）⇒ 未逐行穷举全部 probe 产物。

---

## 9. 我用的命令（可复跑）

```bash
# 1. CLI 逐字
grep -n "add_argument\|argparse\|prog=" scripts/pull_all_futures_minute.py
grep -n "add_argument\|argparse\|prog=" scripts/pull_all_futures.py
grep -n "daily.only\|daily_only" scripts/pull_all_futures.py          # → 只 :20(docstring)

# 2. 库实测（只读）
python -c "import sqlite3;c=sqlite3.connect('file:<EXCLUDED_DATA_ROOT>/minute_bars.db?mode=ro',uri=True,timeout=30);\
print(c.execute('SELECT COUNT(*) FROM futures_minute').fetchone())"

# 3. 消费者三通路
grep -rl "futures_minute" . 2>/dev/null | wc -l        # 49，无 head
grep -rn "futures_minute" --include="*.py" .
python -c "…sqlite_master WHERE type IN ('view','trigger') AND sql LIKE '%futures_minute%'…"   # 0

# 6. 到期 banner
grep -rn "剩余.*天到期" logs/ docs/

# 5. 单位错配的判据（读源码，不是看日志数字）
sed -n '60,175p' scripts/_diag_tqsdk_ranking_universe.py   # → 全是 query_symbol_ranking
sed -n '190,215p' docs/evidence-20260919-capped-sources.md # → 具体合约只有日线实测
```

## 10. 与既有分片的关系（不重复劳动）
- `docs/handoff-20260925/DIGEST/S12.md:75,163` 已指出「具体合约的 1 分钟线速率从未被实测」—— **我证实，并补上了它缺的那一步**：那串看着像 K 线成本的「行/秒」出自 `query_symbol_ranking`（**另一个端点**），⛔ 不能拿来当 K 线成本。
- `docs/handoff-20260925/DIGEST/S08.md:88` / `agent-avf-C-…:48` 已指出 5516 与「距今 4 天」的分歧 —— **我给出 5516 的实测出处**（`logs/tmp/diag_universe.log` Q1 / `probe_out.log`）**并指出「4 天」应订正为「3 天」**（§6）。
