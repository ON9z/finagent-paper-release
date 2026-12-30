# `T-0` 实证（2026-10-02）：进程外 watchdog 的重启**确实落在盘后窗口里**

> ⭐ 来源 = `docs/PENDING_TRADING.md` 的 `T-0`。该条此前**只有「路存在」的形状证据**
> （`grep -c post_market watchdog.bat` = 0），⚠ **零「路开火」证据** ⇒ 用户 2026-10-02
> 点名「`77/T-0`（**本轮只供给它一条实证**）」。
> ⭐ 本文件 = 那一条实证，**只供给，⛔ 不改 T-0 的改法/判据/状态**。
> ⛔ 本笔**零行为变更**：不动 `.bat`、不动 `web_server.py`、不动任何阈值。

## 1 · 结论（一句话）

**`watchdog.bat` 的三条重启路在盘后兜底窗口 `[15:00,16:00)` 内实测开火 4 次
（其中 3 次在交易日）；最相关的一次是 `2026-09-04 15:01` 的 `Daemon FROZEN … killing and
restarting` —— 而 `2026-09-04` 正是 `T-0` 自己引用来举例 `database is locked` 的那一天。**
⇒ 盘后重启**不是理论风险**。

## 2 · 逐字证据（`watchdog.log`，⚠ 该文件被 gitignore ⇒ 在此留存）

口径 = `src/web_server.py::_post_market_active()` 的**兜底硬窗口** `[15:00,16:00)` **且仅交易日**。
交易日判定 = 本仓日历 `src/utils/calendar.py::get_calendar().is_trading_day()`（⭐ 同一事实源，
⛔ 不是我按星期手算）。

```
2026-09-04 15:01  交易日=True   Daemon FROZEN (stale last_tick) - killing and restarting web_server...
2026-09-12 15:03  交易日=False  Server DOWN - restarting...
2026-09-15 15:46  交易日=True   Server DOWN - restarting...
2026-09-16 15:04  交易日=True   Server DOWN - restarting...
```

全日志可解析行 = **311**；落在 `[15:00,16:00)` 的 = **4**（交易日 **3**）。
⚠ `09-12` 那天日历判**非交易日** ⇒ 它**不**计入手数 —— 这正是「先问今天是什么日子」要拦的那类。

## 3 · 更大窗口的分布（仅作背景，⛔ 不参与上面的计数）

同一份日志里，落在 **`[15:00,24:00)`** 的重启 = **47 / 311**。
其中密度最高的一段：**`2026-09-21 17:24 → 17:35`，11 分钟内 9 次重启**
（8 次 `Server DOWN` + 1 次 `HUNG`）—— ⚠ 那是**窗口外**（17:xx），记在这里只因它与 §4 同日。

## 4 · ⛔ 【未核】—— 别把本实证读大

本实证**只证「路会开火」**，⛔ **不证「已经造成过并发写库事故」**。
- ✅ 已实测：`logs/concept_fill_20260921.log:3` 确有 `OperationalError database is locked`；
- ✅ 已实测：同一日 `watchdog.log` 有 §3 那个 9 连击；
- ⛔ **但两者对齐不了时刻** —— 该日志**无逐行时刻**（`mtime = 2026-09-21 23:51` 只是**最后一次写**，
  起跑时刻未知）⇒ ⛔ **不构成因果证据**。
⇒ 正确的写法是「**危害通道已实测存在、后果未核**」，⛔ 不是「已发生过事故」。

## 5 · 复跑

```bash
"C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe" -X utf8 \
    scripts/probe_watchdog_postmarket.py
# ⇒ 可解析重启行 = 311 · 落在 [15:00,16:00) 的 = 4（交易日 3）· rc=0
```

⭐ 量具 `scripts/probe_watchdog_postmarket.py`（**跟踪件**，只读）已带**下界断言**：
`total` 或 `hits` 塌到 0 ⇒ **rc=3** 并明说「日志被轮转或格式变了，⛔ 不是『没有盘后重启』」
（⛔ 否则「数出来的闸」塌到 0 会**静默变哑**）。
⚠ **喂靶已跑**（合成日志，⛔ 不动真日志）：

| 靶 | 输入 | 期望 | 实测 |
|---|---|---|---|
| A | 2 行**全在盘前**(09:31/09:40) 的重启 | rc=3 | **rc=3** ✓ |
| B | 空文件 | rc=3 | **rc=3** ✓ |
| 真 | `watchdog.log` | rc=0 | **rc=0** ✓ |

## 6 · 与 `T-0` 的关系

`T-0` 的改法/做完判据**一个字未动**（`grep -c post_market watchdog.bat` 仍须 ≥1 + 双向喂靶）。
本文件只补上 `T-0` 表格里此前**空着的那一格：before 证据**。
