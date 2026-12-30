# FACT_STILL_OPEN 切片复核 —— S4 的 11 条 + S8 的 6 条

**只读复核。** ⛔ 未改任何被跟踪文件（含账本）· ⛔ 未写生产库（SQLite 一律 `file:...?mode=ro`）· ⛔ 未跑 git 写命令 · ⛔ 未跑任何采集/回补脚本 · ⛔ 未打印任何凭据值。

- 分母与出处：`docs/keep-reason-taxonomy-20260926/README.md`（112 条 keep 的分类快照，**2026-09-25**）。
- 审计原件：`docs/audit-staleness-20260925/AUDIT-S4.json` / `AUDIT-S8.json`（按 `(id, rec_idx)` 定位）。
- 解释器：`C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe -X utf8`（下文记作 `PY`）。
  ⚠ 本机默认 python 是 `pythoncore-3.14`，**无 sqlalchemy/pytest** ⇒ 必须用 Python311。
- 账本取态口径：跑 `scripts.backlog_status.parse()` 取该行的 **首标记**（`_lead_mark`），并**同时**记下格内文字。

## 0. 三个必须先说的对账发现

1. **17 条里 6 条已被闭**（`99` `102` `64` `70` `117` `122`），其中 **5 条**在我复核前就已写进账本首标记 `✅`。
   ⇒ 若照 09-25 那份分类直接开工，**这 6 条会被重做一遍**。
2. ⚠ **`117` / `122` 的格内文字与首标记不同步**：两格首标记都是 `✅`，而格内**前半段**逐字写着
   「**⚠ 首标记未动、⛔ 未收口**」「**⛔ 本条仍 ⏳ 开（⛔ 未收口）**」，**后半段**才是
   「【收口 2026-09-27 …… 提交 `b29eda6`】」/「【收口 2026-09-27 …… 提交 `52ebce0`】」。
   ⇒ 一条格子里**同时存在「未收口」与「已收口」两句**。**首标记（✅）与后半段一致**，我按首标记判。
3. **`S4/87 ≡ S8/T4`、`S4/91 ≡ S8/T9` 是同一对象两份编号**（账本自己已交叉引用：`E2` 行逐字
   「与 82 是【同一个对象、两份编号】」，`T4` 行逐字「⚠ 根因同 #84」+ `82` 行逐字「与 E2 是【同一个
   对象、两份编号】」）⇒ 17 条实际只有 **13 个不同对象**。⛔ 我按编号逐条给判决，⛔ 未合并。

## 1. 判决表

> 「账本首标记」= `backlog_status._lead_mark(status)` 的第一个字符（已剥 `*`/`~`/`<br>`）。

| 条目 | 账本当前首标记 | 判决 | 证据（命令 → 输出，详见 §2） | 修法（改哪个符号） | 做完判据 |
|---|---|---|---|---|---|
| `S4/87` | `开` | **仍开** | 隔离实跑：`hasattr(_session)=False` / `commit raised AttributeError` | `src/simulation/portfolio.py::PaperPortfolio.__init__` 的 `if use_sqlite3:` 分支（`:88-131` 的 `return` 早于 `:133` 的 `self._session=`）；或把 `src/agent/trading_daemon.py::_auto_prune_positions` 的 `pf._session.commit()`（`:2034`）改成 `getattr(pf,"_session",None)` 守卫 | 下面那条隔离实跑脚本**不再抛 `AttributeError`**；且新增 AST 闸：`trading_daemon.py` 里不许出现**无守卫**的 `pf._session`（`pf` 来自 `use_sqlite3=True`）。当前量出：抛异常 |
| `S4/91` | `开` | **仍开** | `trading_daemon.py:1669` `is_t0_etf = is_etf and symbol[:3] in ("511","513","518")` ＋ `:1672 if not is_t0_etf:` vs `portfolio.py:642` 无条件 `if not pos or float(pos["available_qty"]) < quantity:` | `src/simulation/portfolio.py::PaperPortfolio.sell` 的 sqlite 分支（`:642`）：对 `symbol[:3] in ("511","513","518")` 改用 `total_qty` 而不是 `available_qty` | 新测：隔离 sqlite 账户上 `buy("511010",...)` 后**同日** `sell("511010",...)` 必须 `success=True`。当前量出：`success=False`（`Insufficient shares`） |
| `S4/95` | `开` | **仍开** | 子项逐条读码：b `goal_ledger.py:83` `chg = float(m.group(1)) if m else 0.0`；c `trading_daemon.py:2773` SQL 无 `created_at` 过滤；e `execution_ledger.py:301` `qty % lot != 0`（`lot=_lot_size` 对 688 恒 200）vs `constraints.py:294` `(200,1)`；f `trading_daemon.py:2275` `int(pos.available_qty or pos.total_qty or 0)`；g `:3643/:3645` 改 `conf` 而 `:3671 a_grade.append(sig)` 前**无** `sig["confidence"]=conf` | 逐子项（⛔ 不要整篇重写）：b 取不到 % ⇒ 不静默 `0.0` 放行而是留痕；c `_has_pending_buy` 的 SQL 加 `created_at` 年龄上界（列**已存在**，见 §2.3）；e `_lot_size` 改为委托 `constraints.get_board_lot_rule`；f `:2275` 改成 `int(pos.available_qty or 0)`；g `:3671` 前补 `sig["confidence"] = conf` | 每子项一条可复跑断言：c = 插一条 `created_at` 为 30 天前的 pending 单，`_has_pending_buy` 必须 `False`；e = `qty=201` 在 `688017` 上必须**被接受**（当前被拒）；g = `control_score<0.4` 时 `a_grade` 里那条的 `confidence` 必须等于**降权后**的值（当前是原值） |
| `S4/127` | `⏳` | **仍开** | `src/agent/frequency_engine.py:329-331` `except Exception: pass` ⇒ `return 0.02`；`:343-345` 同形 ⇒ `return 0.5`；消费者 `:134 if 0.4 <= adv_ratio <= 0.6` ⇒ **fail-open 落进「中性」档** | `src/agent/frequency_engine.py::_get_market_volatility`（`:329-331`）与 `::_get_advance_ratio`（`:343-345`）：把「读失败」与「算出来就是 0.02/0.5」分开（返回 `None` + `logger.warning`），由 `:126/:134` 的消费点显式处理「未知」 | 新测：把 `minute_db` 指到坏路径 ⇒ 两个函数的返回值必须是 `None`（⛔ 不是 `0.02`/`0.5`）；反向：喂真实数据 ⇒ 必须是真实值（双向夹逼）。当前量出：返回 `0.02` / `0.5` |
| `S4/128` | `⏳` | **仍开**（缺陷在代码里，闸在测试里） | `PY -m pytest tests/test_t10_check_price_eq_order_price.py -q` → `6 passed in 1.24s`；登记集恰 3 键（`backtester.py::run` · `paper_broker.py::_validate_order_for_execution` · `orchestrator.py::_stage_act`） | 逐个把阻塞闸的 `abs(价-限额) < tol` 改成越界即拒；每改一处**同步**从 `tests/test_t10_check_price_eq_order_price.py::_KNOWN_TOLERANCE_GATES` 摘掉对应键 | 就是那个测试本身：`枚举集 == 登记集`。⚠ 当前 **6 passed = 8 个阻塞闸一个都没改**（若被改对，集合会变小 ⇒ 必红）。⚠ **本条不是「改一个符号」能收口的**，它是「8 处逐个改」的打包行 |
| `S4/99` | `✅`（格内「【收口 2026-09-26】」） | **已闭（实证）** | 提交 `e05f1c6` ∈ HEAD；`sina_client.py:458 self._last_request_time: float = time.monotonic()`（原 `0.0`）；`stocks.py:30 def _get_fallback_sina_client()` 惰性单例、`:165 sc = _get_fallback_sina_client()`（原「每 symbol 新建」）；`PY -m pytest tests/test_sina_rate_limit_not_bypassed.py -q` 通过（四文件合跑 `35 passed`） | — | — |
| `S4/102` | `✅`（格内「【收口 2026-09-26】」） | **已闭（实证）** | 提交 `683c3a8` ∈ HEAD；`money_flow.py:548` `_parse_pct` 里 `abs(v) > 1` 分支**已不在**，函数体恒为 `round(v/100, 2)` + 非整数告警；`PY -m pytest tests/test_parse_pct_contract.py -q` 通过 | — | — |
| `S4/106` | `开` | **仍开**（⚠ 但理由已有一条失效） | ⑤ 在：`baostock_client.py:297` docstring 逐字「5/6/9 沪市, 其余深市」，`_market_symbol` 无 `bj.` 分支；① `sina_client.py:235 _SINA_KLINE_DATALEN_DEFAULT = 500` 默认未改（生产调用点已走推算）；② **已修**（`sqlite_cache.py::evict_by_size` 现为 `keep_rows` / `to_delete = max(1, count - keep_rows)`） | ⑤ `src/data/sources/baostock_client.py::_market_symbol`：补 `bj.` 前缀（北交所 `4`/`8` 开头） | `_market_symbol("830799") == "bj.830799"` 且 `_market_symbol("688017")=="sh.688017"` 且 `_market_symbol("000001")=="sz.000001"`。⚠ ③④⑥ 三个子项**我未找到原审计的逐条证据**（见 §3 没把握） |
| `S4/64` | `✅`（格内「【收口 2026-09-26（脚本侧加固）】」） | **已闭（实证）** | 提交 `1d2b6b8` ∈ HEAD；`rollback_300438.py:66` `--apply`（默认 dry-run）· `:82` 幂等闸「都已不存在 ⇒ 视为已回滚过」· 硬编码 `19832.67` **只剩 docstring/注释**（`:5/:7/:83`，无代码引用）· `:117` `UPDATE sim_portfolios SET cash=cash+? WHERE name=?` 走真算出的 `amount`；`PY -m pytest tests/test_rollback_300438_idempotent.py -q` 通过 | — | — |
| `S4/70` | `开`（⚠ 格内自写「本条仍 ⏳ 开」，且末段逐字「理由……A101 仍在待裁」） | **已闭（实证）** —— ⚠ 但**格未同步**，见 §3 | ① `review_system.py:112-119` 改为 `SELECT code, close … ORDER BY code, timestamp` + 每 code ≥30 点 + 截面中位数（原缺 `code` 分组）；② `:53` `eco["advance_ratio_n"] = total`（分母已暴露）；③ `memory_auditor.py` 的 `check_accuracy_metric` 判据已补；④ 阈值 `_VOL_LOW=0.018 / _VOL_HIGH=0.072` 已按 p10/p90 重校 + `REGIME_CALIB_VER="2026-09-27-p10p90"`；`tests/test_market_ecology_vol_grouped_by_code.py` 在。**其阻挡项 `A101` 在账本的首标记已是 `✅`** | —（若维持「开」，则本条被开的理由**只剩「账本格未改」**） | — |
| `S4/71` | `开` | **仍开** | AST 枚举 `trading_daemon.py` 的 `_record_trade_memory` 调用点：**9 处**，其中只有 `:1937` `/ :2293` 带 `portfolio_name` ⇒ **7 处不带**；只读库 `agent_memory.db`：总 660 行 · `[main_paper]=21` · **`[portfolio_2]=0`** · **`[execution_track]=0`** · `trade_decision=85` | `src/agent/trading_daemon.py` 的 7 个调用点各补 `portfolio_name=`（`_record_trade_memory` 签名 `:2432-2433` 第 7 参 `portfolio_name=""`）—— 账本已复核「7 处作用域里都有可用账户变量」 | AST 断言**所有 9 处**都传了 `portfolio_name`；⚠ 且**不**用「出现了两个标签」当判据（账本已记它单向失明：`[main_paper]` 未改时本就 >0）。当前量出：7/9 不带 |
| `S8/E2` | `未`（格内「未修」） | **仍开** | `grep -n _generation src/agent/trading_daemon.py` → 自增 `:345/:353/:391`、循环条件 `:420`、进 tick 快照 `:446`、**唯一一次校验 `:571`**（在采集块之后）；`:571` 之后到下单路径**再无**代际/`_stop_evt` 检查（`_stop_evt` 只在 `:420` 循环顶被观察） | `src/agent/trading_daemon.py::_execute_trading_cycle` 的**下单派发前**补一次 `if gen_at_entry != self._generation or self._stop_evt.is_set(): return`（复用 `:571` 那对符号） | 新测：tick 中途把 `self._generation` 自增（或 set `_stop_evt`）⇒ 该 tick **必须一单不下**。当前量出：仍会下 |
| `S8/T4` | `未`（格内「未修」+ 09-26 判 `later`） | **仍开**（＝ `S4/87` 同一对象） | 同 `S4/87`（隔离实跑复现 `AttributeError`）；另 `grep -rn "._session" src/` 的该类外部访问共 3 处，`paper_broker.py:62-66` 有 `getattr` 守卫、`orchestrator.py:1576` 走 ORM 路径 ⇒ **本条是唯一无守卫实例** | 同 `S4/87`。⚠ 账本已把处置定为 **`later`**，理由（09-26 已订正过一版）逐字为「**上游闸门恒假 ⇒ 修了也观测不到差别**」 | 同 `S4/87` |
| `S8/T7` | `未`（格内「未修」） | **仍开** | `risk_manager.py:369 d = (today - timedelta(days=offset)).strftime("%Y%m%d")`，而 `:370-373` 拿它去比 `stock_daily.date`；只读 SQL：`WHERE date='20260924'` → **0 行**、`WHERE date='2026-09-24'` → **7069 行**；`Stock_daily.date` 实测值形如 `2026-09-24` ⇒ `ratio = up/max(total,1) = 0` ⇒ `days_below=3` ⇒ `panic=True`；`global_state.panic_mode` **无复位路径**（全仓 `panic_mode = False` 只在 `global_state.py:35` 构造器与 `scripts/_test_lastmile.py:40`）；生产消费者 **0 个**（唯一调用方 `scripts/_test_lastmile.py:35`） | `src/agent/risk_manager.py::check_market_breadth`：① `:369` 格式改 `strftime("%Y-%m-%d")`；② **同日** `total==0` 的日子**不参与** `days_below` 计数（否则非交易日/停更仍会判恐慌）—— 这两处缺一不可 | 新测：喂「某日 0 行」⇒ `panic` 必须为 `False`（当前为 `True`）；反向：喂真实 up/total ⇒ `ratio` 与手算一致。只读复算命令见 §2.4 |
| `S8/T9` | `未`（格内「未修」） | **仍开**（＝ `S4/91` 同一对象） | 同 `S4/91` | 同 `S4/91` | 同 `S4/91` |
| `S8/117` | `✅`（⚠ 格内前半段却写「⛔ 未收口」） | **已闭（实证）** | 提交 `b29eda6` ∈ HEAD（`git merge-base --is-ancestor b29eda6 HEAD` 通过）；`weekend_pipeline.py:45 WATCH_ALERT_H = 6` · `:49 WATCH_POLL_SEC = 60` · `:50 HEARTBEAT = …` · `:143-146` 超时**只告警不杀** · `:184-201` `taskkill` **查 `returncode`** 并分开报 `killed`/`failed` · `:178` `netstat … timeout=60`；测试 `tests/test_weekend_pipeline_no_silent_success.py` 在（⚠ `_run`/backfill **故意仍无 timeout**，取舍已写进测试） | — | — |
| `S8/122` | `✅`（⚠ 格内前半段却写「⛔ 未收口」） | **已闭（实证）** | 提交 `52ebce0` ∈ HEAD；`check_fetch_status.py:27 c = sqlite3.connect("file:%s?mode=ro" % …, uri=True)`（主连接只读）· `:121 _w = sqlite3.connect(_DB)` + `:123 _w.execute("BEGIN IMMEDIATE")` 独立建/独立关、缩到 3 行；`tests/test_check_fetch_status_is_readonly.py` 在（AST：不许写语句 · 主连接必须 `mode=ro` · 可写连接恰好 1 处）；四文件合跑 `35 passed` | — | — |

**判决计数：已闭 6 · 仍开 11 · 判不了 0。**
（已闭 = `S4/99` `S4/102` `S4/64` `S4/70` `S8/117` `S8/122`；其余 11 条见上表。）

## 2. 复现命令与逐字输出

### 2.1 `S4/87 ≡ S8/T4`（隔离实跑，⛔ 未碰生产库）

```bash
PY="C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe"
$PY -X utf8 -c "
import tempfile,os,sqlite3,sys
d=tempfile.mkdtemp(); db=os.path.join(d,'t.db')
c=sqlite3.connect(db)
c.execute('CREATE TABLE sim_portfolios(id INTEGER PRIMARY KEY, name TEXT, cash REAL, initial_capital REAL, commission_rate REAL, min_commission REAL, stamp_tax_rate REAL, is_active INTEGER)')
c.execute('CREATE TABLE sim_daily_snapshots(id INTEGER PRIMARY KEY, portfolio_id INTEGER, date TEXT, total_value REAL)')
c.commit(); c.close()
sys.path.insert(0,'.')
from src.simulation.portfolio import PaperPortfolio
pf=PaperPortfolio(use_sqlite3=True, db_path=db, name='probe')
print('use_sqlite3 mode: hasattr(_session) =', hasattr(pf,'_session'))
try: pf._session.commit()
except Exception as e: print('commit raised:',type(e).__name__,':', e)
"
```
输出（逐字）：
```
use_sqlite3 mode: hasattr(_session) = False
commit raised: AttributeError : 'PaperPortfolio' object has no attribute '_session'
```
代码侧对应：`src/simulation/portfolio.py:88` `if use_sqlite3:` → `:131` `return`（该 `return` 在块内），`:133` `self._session: Session = get_session()`（在块外）；
`src/agent/trading_daemon.py::_auto_prune_positions` `:1970 with PaperPortfolio(use_sqlite3=True, name=pf_name) as pf` → `:2034 pf._session.commit()` → `:2039 self._redeploy_cash(pf, pf_name, cash_freed)` → `:2042-2043 except Exception as e: logger.debug("Auto-prune %s: %s", pf_name, e)`（debug 级吞掉）。

> ⚠ 本条的处置账本已判 **`later`**（`T4` 行 2026-09-26），理由经一次自我订正后为「上游闸门恒假 ⇒ 修了也观测不到差别」。**我未复核那条上游闸门**（不在本片范围）⇒ 该理由**未核**。

### 2.2 `S4/91 ≡ S8/T9`

```bash
grep -n "is_t0_etf" src/agent/trading_daemon.py
sed -n '640,645p' src/simulation/portfolio.py
```
输出（逐字）：
```
1669:                    is_t0_etf = is_etf and symbol[:3] in ("511", "513", "518")
1672:                        if not is_t0_etf:
```
```python
            if not pos or float(pos["available_qty"]) < quantity:
                # 超卖: 返回失败而非抛异常, 避免单个超卖单中断整个 trading cycle 的信号循环
                # (多卖出路径竞争时 available_qty 已被其它路径减到不足, 只应跳过这一单)
                return {"success": False, "order_id": 0, "symbol": symbol,
```
⇒ 两侧判据相反，**逐字仍在**。买入侧 `available_qty=0`（T+1）⇒ 当日买入的 511/513/518 当日卖出 100% 被拒。

### 2.3 `S4/95`（子项 b/c/e/f/g 的当前码 + `pending_orders` 列清单）

```bash
grep -n "if m else 0.0" src/agent/goal_ledger.py                       # b
sed -n '2773,2776p' src/agent/trading_daemon.py                        # c
sed -n '58,60p;301,304p' src/simulation/execution_ledger.py            # e
sed -n '294,296p' src/simulation/constraints.py                        # e（对照）
sed -n '2275p' src/agent/trading_daemon.py                             # f
sed -n '3643,3645p;3671p' src/agent/trading_daemon.py                  # g
$PY -X utf8 -c "import sqlite3;c=sqlite3.connect('file:<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro',uri=True);print([r[1] for r in c.execute('PRAGMA table_info(pending_orders)')])"
```
输出要点（逐字）：
- b：`chg = float(m.group(1)) if m else 0.0` ⇒ **取不到 % ⇒ 0.0 ⇒ 一律放行**（fail-open 仍在）
- c：SQL 逐字 `"SELECT COUNT(*) FROM pending_orders WHERE symbol=? AND portfolio=? AND status='pending' AND direction='BUY'"` ⇒ **无 `created_at` 年龄过滤**
- e：`_lot_size` = `200 if str(symbol).strip().startswith("688") else 100`；`:301 if qty % lot != 0:` 拒非整倍数 vs `constraints.get_board_lot_rule` 为 688 返回 **`(200, 1)`**（「最低 200 股, 之后 1 股递增」）⇒ **冲突仍在**
- f：`:2275 qty = int(pos.available_qty or pos.total_qty or 0)` ⇒ **仍在**（`available_qty=0` 时回落 `total_qty`，绕过 T+1 钳制）
- g：`:3643 conf -= 0.10` / `:3645 conf += 0.05`，而 `:3671 a_grade.append(sig)` 前**无** `sig["confidence"] = conf` ⇒ **仍在**
- `pending_orders` 的列清单（只读）：`['id','symbol','direction','quantity','limit_price','order_type','status','portfolio','confidence','created_at','execute_at','parent_id','notes','signal_id','strategy_name']` ⇒ **`created_at` 存在** ⇒ c 的最小修法有落点

⚠ 另：子项 **a**（stop-loss docstring 与代码相反）的**文案**已于 2026-09-26 改成与代码一致（`trading_daemon.py:70-77` 逐字自述「代码没动，只把文案改成它实际做的事」，并写明「若**想要**『取更紧』那是另一个决定，属 `#95` 的正题」）⇒ 我按「a 的缺陷=文案与代码相反」判它**已解决**；若按「行为该取更紧」判则**仍在**（见 §3）。子项 **d**（`redeem_repos` 双记）原审计即已判「✅ 已修」。

### 2.4 `S8/T7`（只读 SQL，⛔ 未写）

```bash
$PY -X utf8 -c "
import sqlite3
c=sqlite3.connect('file:<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro',uri=True)
for q in [\"SELECT COUNT(*) FROM stock_daily WHERE date='20260924'\",
          \"SELECT COUNT(*) FROM stock_daily WHERE date='2026-09-24'\",
          \"SELECT date FROM stock_daily ORDER BY date DESC LIMIT 3\"]:
    print(q,'->',c.execute(q).fetchall())"
```
输出（逐字）：
```
SELECT COUNT(*) FROM stock_daily WHERE date='20260924' -> [(0,)]
SELECT COUNT(*) FROM stock_daily WHERE date='2026-09-24' -> [(7069,)]
SELECT date FROM stock_daily ORDER BY date DESC LIMIT 3 -> [('2026-09-24',), ('2026-09-24',), ('2026-09-24',)]
```
⇒ 格式错配**逐字复现**（7069 vs 0）；配合 `:376 ratio = up / max(total, 1)` ⇒ `0/1 = 0` ⇒ `:380 days_below = 3` ⇒ `:381 panic = True`。
`grep -rn "_check_market_breadth\|check_market_breadth" --include=*.py` ⇒ 生产消费者 **0 个**（唯一外部调用方 `scripts/_test_lastmile.py:35` —— 与审计 09-25 的结论一致，未变）。
`grep -rn "panic_mode = False" --include=*.py src/ scripts/` ⇒ 只有 `global_state.py:35`（构造器）与 `scripts/_test_lastmile.py:40` ⇒ **无运行时复位路径**，未变。

### 2.5 `S8/E2`

```bash
grep -n "_generation\|_stop_evt" src/agent/trading_daemon.py
```
输出要点：`_generation` 出现在 `:291`(init) `:345/:353/:391`(自增) `:420`(循环条件) `:446`(进 tick 快照) **`:571`(唯一校验)**；`_stop_evt` 出现在 `:309`(创建) `:368`(docstring) `:394`(set) `:404`(clear) **`:420`(唯一观察点)**。
⇒ 与审计 09-25 的 `probe_out` **逐字一致**：校验点确实只有一个，残余（同一交易时段内 `force_restart` 后旧线程跑完扫描并用旧价下单）**未堵**。

### 2.6 `S4/71`

```bash
$PY -X utf8 -c "
import ast
src=open('src/agent/trading_daemon.py',encoding='utf-8').read()
for n in ast.walk(ast.parse(src)):
    if isinstance(n,ast.Call) and getattr(n.func,'attr',None)=='_record_trade_memory':
        print(n.lineno,'kw=',[k.arg for k in n.keywords])"
```
输出（逐字，9 行）：
```
2989 kw= []
3222 kw= []
1937 kw= ['portfolio_name', 'order_id']
2855 kw= []
2885 kw= []
2916 kw= []
2293 kw= ['portfolio_name', 'order_id']
2029 kw= []
788 kw= []
```
⇒ **9 处，7 处不带 `portfolio_name`**（与账本 09-26 的「实测 9 个调用点 / 7 个不传」逐位吻合）。
只读库：
```
total (660,)   %[main_paper]% 21   %[portfolio_2]% 0   %[execution_track]% 0   trade_decision (85,)
```
⇒ 「整个学习栈对鳄鱼账户盲」**仍真**。（审计 09-25 记的 656 行 / [main_paper]=21，现 660 行 / 仍是 21 ⇒ 期间没有新的带标签写入。）

### 2.7 `S4/99` `S4/102` `S4/64` `S8/117` `S8/122`（已闭组的验收）

```bash
for c in e05f1c6 683c3a8 1d2b6b8 b29eda6 52ebce0; do echo "--- $c ---"; git log --oneline -1 $c; git merge-base --is-ancestor $c HEAD && echo "IN HEAD: yes"; done
$PY -X utf8 -m pytest tests/test_parse_pct_contract.py tests/test_sina_rate_limit_not_bypassed.py \
    tests/test_rollback_300438_idempotent.py tests/test_check_fetch_status_is_readonly.py -q
```
输出（逐字）：
```
--- e05f1c6 ---  e05f1c6 fix(#99/D4′): Sina 限流不再被绕过（新实例首条也等 + fallback 改惰性单例）· 并纠正处方的喂靶     IN HEAD: yes
--- 683c3a8 ---  683c3a8 fix(#102): _parse_pct 删掉 abs(v)>1 启发式（raw ±1 被放过 ⇒ 100 倍错）· 并量出 47 万行历史污染   IN HEAD: yes
--- 1d2b6b8 ---  1d2b6b8 fix(#64)+incident: rollback_300438.py 幂等化（已喂坏样本证明）· ⛔ 但自证过程我误写生产库 3 次   IN HEAD: yes
--- b29eda6 ---  b29eda6 修 117 的残余: 长跑子进程【不加上界, 但要可见】(心跳/pid/只告警不杀)                        IN HEAD: yes
--- 52ebce0 ---  52ebce0 修 122: 只读检查脚本【不再持可写句柄】—— 按 DeepSeek 的顺序 b+c 一起做                          IN HEAD: yes
...............................                                          [100%]
35 passed in 2.40s
```
⚠ `117`/`122` 的 `weekend_pipeline.py`（mtime `Sep 27 14:09`）与 `check_fetch_status.py`（`Sep 27 13:52`）**晚于**各自提交时间 ⇒ 之后还有别的改动落在同一文件上（⛔ 我未逐笔追）。

## 3. 最有把握 3 条 / 最没把握 3 条

### 最有把握（证据一手、方向双向）
1. **`S4/87 ≡ S8/T4` 仍开** —— 隔离实跑**当场复现** `AttributeError`，且代码里 `:131 return` 早于 `:133 self._session=` 是**读出来的相邻两行**，不是推断；异常被 `:2042` 的 `logger.debug` 吞掉也是逐行读到的。（⚠ 唯一未核的是账本 `later` 所依据的「上游闸门恒假」。）
2. **`S8/T7` 仍开** —— 只读 SQL 双向（`'20260924'`=0 / `'2026-09-24'`=7069）**两个方向都量了**；`panic_mode` 无复位路径、生产消费者 0 个也都 grep 过。这是一颗「无人触碰即不响」的雷，修法是**一行格式**。
3. **`S4/99` `S4/102` 已闭** —— 两条都有**提交 + 验收测试**，且我把 4 个验收文件合跑过（`35 passed`）；引用的是**符号名**（`_throttle` / `_parse_pct`）而⛔ 不是行号，`abs(v)>1` 的**不在场**是 grep 出来的。

### 最没把握（我判了，但依据有一处是判断而非实测）
1. **`S4/70` 我判「已闭」** —— 三个子项在代码里**我都读到了落点**，但「`A101` 的裁决是否已正式下达」我**只看了账本首标记 `✅`**（`A101` 格内文字是「⭐ 2026-09-26 独立复算……」= 复算记录，⛔ **不是一份裁决书**）⇒ 若 `A101` 的 `✅` 只表示「已立案」而非「已裁决」，那本条应维持**仍开**。⚠ 且本条格内自写「本条仍 ⏳ 开」与首标记 `开` 一致 ⇒ **与我判的相反的那一方是账本自己**。请以「谁有裁决权」为准。
2. **`S4/95` 的子项 a** —— 我把「a 的缺陷 = docstring 与代码相反」判成**已解决**（文案 09-26 已改），但审计原文把 a 记成「docstring『whichever is tighter』vs `max(...)` = 取更松 ⇒ **仍在**」，即它可能指的是**行为**该取更紧。⇒ **同一句话两种读法会给出相反判决**，我选了「文案」那种（因为代码注释自己说「代码没动，只把文案改成它实际做的事」）。⛔ 若按行为读，则 a **仍在**，本条仍是 6 宗在。
3. **`S4/106` 的子项 ③④⑥** —— 我只复核了 ②（已修）与 ⑤（仍在）；审计原件里 ③（itick `min(t)`）/④（残 bar 缓存）/⑥（akshare 列契约）**只有名字、没有逐条证据**，我**没有找到它们各自的可复跑判据** ⇒ 我无法判断它们现在是何状态（⛔ 不写成「仍在」也不写成「已修」）。**本条之所以仍开，我依据的是 ⑤ 一条**（够判方向，但不足以说明整条的规模）。

## 4. 与账本对照后发现的 4 个「格本身」的问题（⛔ 我未改格）

1. `117` / `122`：**同一格内「未收口」与「已收口」两句并存**，首标记 `✅` 只与后半段一致（见 §0.2）。
2. `S4/87` `S4/91` `S4/95` `S4/106`：格内**只有「开」一个字**（无 09-25/09-26 的复核注记），而它们的兄弟行（如 `89`/`98`/`103`）都带了
   「【⚠ 2026-09-25 复核：本格与实测不符，详见 `docs/audit-staleness-20260925/AUDIT-S4.json#NN`】」的指针 ⇒ 这 4 行**缺那条指针**。
3. `S4/70`：格内末段自写「本条仍 ⏳ 开 …… 理由 …… `A101` 仍在待裁」，而**同一账本**里 `A101` 的首标记已是 `✅` ⇒ 两句**互相矛盾**（这也是我判本条「已闭」的唯一障碍）。
4. `E2` / `T4` / `T7` / `T9`：四条格内都只有「未修」，**没有** 09-25 之后任何复核注记；而它们的正身（`82` / `87` / — / `91`）里 `87`/`91` 同样只有「开」⇒ **同一对象两份编号、两处都空**。
