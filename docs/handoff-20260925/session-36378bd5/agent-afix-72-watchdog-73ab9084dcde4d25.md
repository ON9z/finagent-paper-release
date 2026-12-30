# 分片报告：fix-72-watchdog

> 队：session-36378bd5
> 描述：Wire watchdog.bat to watchdog_ctl
> 分身文件：`agent-afix-72-watchdog-73ab9084dcde4d25.jsonl`
> 来源：该 transcript 的最后一条 assistant 文本（未改动一字）

---

Verified each §8.6 claim against git ancestry **and** the guard tests (not transcribed). Here is the change list.

## 第 2 阶段完整改单

### A. §8.6 点名的 5 项 —— 逐项核过，**全在 HEAD**

| 项 | 文件:行号（符号） | 状态 | 归属 |
|---|---|---|---|
| #74 唯一创建点 + 退避 | `src/web_server.py:42` `_spawn_daemon()`；计数 `:37 _DAEMON_SPAWN_FAILS`；判定 `:60`/`:71` | ✅ **已在 HEAD** — `git merge-base --is-ancestor 9920292 HEAD` ✔；守卫 `tests/test_daemon_spawn_guard.py` 绿 | 无（已完成） |
| #76 单实例真锁 | `src/web_server.py:1618` `_acquire_instance_lock()`；`msvcrt.locking(fd, LK_NBLCK, 1)` @`:1644` | ✅ **已在 HEAD** — `55561b6` 祖先 ✔；`tests/test_single_instance_lock.py` 绿 | 无 |
| 守卫与生产锁路径解耦 | `22c963e` 触及 `src/web_server.py +11`、`tests/test_single_instance_lock.py +68/-17` | ✅ **已在 HEAD** — 祖先 ✔ + 上面那条测试绿 | 无 |
| #78 health 补查心跳 | `src/web_server.py:1252` `elif FinAgentAPI.get_liveness().get("frozen")`（**放 `elif` 链尾**防双重扣分；`:1242-1251` 注释写明复用 liveness 的 300s/600s + `_post_market_active()`，不另立阈值） | ✅ **已在 HEAD** — `86ee1b2` 祖先 ✔ + 读码确认 | 无 |
| §3.5 硬规则（回收不了就拒绝重启） | `src/agent/trading_daemon.py:392` `_leaked_threads += 1` + 拒绝；`:404` `# last_tick 绝不在这里写`；`:375` `_restart_exhausted = True` | ✅ **已在 HEAD** — 读码确认（⚠ 文档记 `:352`，实测 `:392`/`:404`，**漂 +40/+52**） | 无 |

守卫合计 **9 passed**（两个测试文件 6040 B / 5755 B）。

### B. 真正要做的 —— **我实测全部【未做】**

| 项 | 文件:行号（符号） | 状态 | 归属 |
|---|---|---|---|
| ① probe 退出码 3（盘后避让） | `scripts/watchdog_probe.py:20-28` `main()`；现仅 `return 2`(:25)/`1`(:27)/`0`(:28) | ⛔ **未做**（`grep -c "return 3"` = **0**） | ⚠ **先要 lead/用户裁「3 做不做」**（设计决定） |
| ② `.runtime_state.json` 写者 | 全仓无（`grep -rl runtime_state src/ scripts/` = **0**） | ⛔ **未做** | 与 ① 同批 |
| ③ `_daemon_frozen` 缺 `grace_until`，且**不认** `_restart_exhausted` | `src/web_server.py:1358` | ⛔ **未做**（函数内 `_restart_exhausted`=False、`grace`=False；全仓 `grace_until` 无） | 与 ④ 同批 |
| ④ `get_liveness` 口径统一（`_daemon_frozen` 那支**没有** `_post_market_active()`，只有 `_daemon_stopped_stale` 有） | `src/web_server.py:1007`，判定 `:1021-1022` | ⛔ **未做** | 与 ③ 同批；⚠ 返回字段是 probe 的**契约** ⇒ 必须与 ① 同批 |
| ⑤ `allow_reuse_address = False` | `src/web_server.py`（唯一命中 = `:1657` 的**注释**；另一命中是 `.pyc`） | ⛔ **未做** | 与 ⑥⑦ **强制同批**（§4-6 自称最高风险耦合） |
| ⑥ `server.server_close()` | 全仓 `--include="*.py"` **0 命中**（与你那 850 文件的实测一致） | ⛔ **未做** | 同⑤ |
| ⑦ 删 `:3073` 假注释 | `src/web_server.py:3073`（§8.3 记 `:2886` ⇒ **漂 +187**） | ⛔ **未做**（`grep -c "释放旧 socket"` = 1） | 同⑤（§8.3 逐字要求） |
| ⑧ 写清「两个预算」 | `docs/fix-plan-guardian.md` §3 / 或就地 `src/web_server.py:37` 旁注释 | ⛔ **未做** | 与 ③④ 同批 |
| ⑨ `watchdog.bat` 接线（pace×5 + prestart×2） | `scripts/_watchdog_bat_v2.bat.prep`（预备件） | ✅ **我的补丁已覆盖**（未落地） | **我** |
| ⑩ `watchdog.bat` 补 code 3 分支 | 同上；现 errorlevel 路由只有 0/1/2 + `:pace` 内的 pacefail | ⛔ **未覆盖**（**我故意没做**：probe 现在没有 3，加了就是一条永远不成立的分支 = 死代码且注释会说谎） | 与 ① **必须同批**，否则语义倒置 |

**⑧ 的实质（回答你「是否需要同批写清」= 要，且有个逻辑后果必须落成文字）**：
- `_DAEMON_SPAWN_FAILS`（`web_server.py:37`）是**进程内**全局 ⇒ 被 watchdog **进程级 kill 后归零** ⇒ **健康监控侧的退避挡不住进程级 kill 循环**。
- `budget`（`.watchdog_state.json`）是**跨进程**的 ⇒ 只有它挡得住。
- ⇒ **不写清**会让人以为「装了 budget = 重启已有预算」—— 实际只有**进程级那一半**有；daemon 重建退避那一半每次 kill 后从零开始。我上一封说我的 `:prestart` 「只解决跨进程那一半、是对的一半」，这条**我坚持**，建议原文写进文档。

## 归属与批次（我建议的切法）

- **批 A（我，已备）**：⑨。只换 `.bat`，**不需要停 `web_server`**，空窗 <10s。
- **批 B（另一轮，原子）**：①②⑩ + ③④。probe 契约 + liveness 口径必须同批（`get_liveness` 的字段就是 probe 的输入）。
- **批 C（另一轮，原子）**：⑤⑥⑦⑧。socket 层 + 假注释 + 两预算文档。
- ⚠ **§8.2 的硬警告**：**绝不能**先落 ③/④ 的任何一半而不落 daemon 重建路径 —— 「单独落 (h) liveness 诚实化」会让 probe 0→1 ⇒ `.bat :killrestart` 杀进程，而 `_DAEMON_SPAWN_FAILS` 随进程死亡归零 ⇒ **无界 kill 风暴**。⇒ **批 B 与批 C 必须合进同一个停机窗口**（= §8.6 的「一次性」）。
- ⚠ **我不适合独任批 B/C**：我只做了 targeted grep，**没有通读 `web_server.py`**（3700+ 行）⇒ 我说「完整」只能到「我核过的这些」，到不了「全部」。

## 窗口：补一个第 2 阶段的数据点

```
src/agent/scheduler.py:45   ("post_market", time(15, 5), "收盘全流程")
src/agent/scheduler.py:128  「post_market  09-08 实测 15:05→17:14 = 129min，取 240」
```
⇒ **post_market 的调度上界 = 15:05 + 240min = 19:05**（实测 129min）。且 `_post_market_active()` 的兜底硬窗口只到 **16:00**（`web_server.py:1411`），16:00 之后只靠 `_post_market_running` 标志。

- **批 A**：**≥19:30 或周末**，空窗 <10s，`web_server` 不受影响。
- **批 B/C**：同时段，但**空窗 = 停 `web_server` 的时间**，而 `web_server` 承载 `TradingDaemon` ⇒ **涉交易路径** ⇒ ⚠ **我仍未算这个窗口**。要算得先定「批 B/C 具体几处改动、每处是否需要重启验证」—— 这一步依赖上面的「3 做不做」裁决。

## 未核

- ⚠ **改单可能不全**：§8.5 说 `(d)-(j)` 编号全仓无定义，我这份是从 §3 统一设计 + §4 第 2–7 步 + §8.3/§8.4 **反推**的，不是从原始设计清单来的；我只核了**被点名的那几个机制**，没通读 `web_server.py`。
- **未核**：`_post_market_active()` 兜底只到 16:00 而 post_market 可到 17:14 ⇒ 「这正是 ② 存在的理由（进程挂起时读不到标志、只有文件可读）」是**我读码的推断**，未核。
- **未核**：`_daemon_stopped_stale` 的 600s 与 §3 的「宽限 120s」是两套阈值，是否统一我没查。
- 你那条新记忆 `work-style-ignored-is-not-persisted` 的「报『已落盘』必须附**复查时刻**」我接受 —— 我那份清单的复查时刻是 **16:1x**（发现已丢）与 **16:2x**（重落后 `cmp` 通过）。⛔ 我**不再**复述「已落盘」而不带时刻。

⛔ 未提交、未碰 `watchdog.bat`（与 HEAD 逐字节相同：`6fa6dbb1f8506a18`）。改单到此，等你拿去要窗口。
