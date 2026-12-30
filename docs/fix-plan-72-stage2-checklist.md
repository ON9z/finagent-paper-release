# A7 第 2 阶段 —— 最小完整改单（2026-09-24，`fix-72-watchdog` 产出）

> **为什么有这份文件**：§8.6 逐字「**A7 的剩余 = §8.2 的第 2 阶段（`watchdog.bat` 接线 + 上述各项），且必须一次性完成**」。
> 而这份改单**原本只活在队员的上下文里** ⇒ 它一结束就丢（我的规矩：跨轮框架必落盘）。
> ⚠ **前置声明（队员原话）**：§8.5 说 `(d)-(j)` 编号**全仓无定义**（它复核 `grep` 不到任何清单）⇒
> **不是按那套编号列的**，是按 §3 统一设计 + §4 第 2–7 步 + §8.3/§8.4 列，再**减去 §8.6 说已落地的**（逐条抽查）。
> ⚠ **这是可复核的起点，不是穷尽清单**（它没有通读 `web_server.py`）。

## 一、改单（8 项，每项带**现状实测判据**）

| # | 文件 | 改什么 | 现状实测 | 不落它哪个目标不成立 |
|---|---|---|---|---|
| **A** | `scripts/watchdog_probe.py` | 新增退出码 **3** = 盘后避让「现在别动我」；前置 = 读 `.runtime_state.json`（HTTP 挂起时也要能读） | `grep -c "return 3"` = **0** ⇒ **不存在** | 没有 3 ⇒ 盘后中途被杀变频繁（§4-7 记 09-15 15:46 `sim_daily_snapshots=0`） |
| **B** | `src/web_server.py` | 写 `.runtime_state.json`（post_market 落盘标志），**进入/退出两处都写** | `grep -rl runtime_state src/ scripts/` = **0 命中** ⇒ **完全不存在** | 同上（A 的前置） |
| **C1** | `src/web_server.py` `_daemon_frozen()` `:1358` | 加 `grace_until`（宽限 120s 内不报 frozen，**不与 watchdog 抢**）+ 让 `_restart_exhausted` ⇒ **永久 frozen** | 该函数里 `_restart_exhausted` = **False**、`grace` = **False**；全仓 `grace_until` = **False** ⇒ ⚠ **真实缺口：线程级预算耗尽后 liveness 可能报「不 frozen」⇒ 进程级永不接手** | ①「线程级与进程级**互相抢**」（§3 逐字「不与 watchdog 抢」）② 耗尽后**无人接手** |
| **C2** | `src/web_server.py` `get_liveness()` `:1007` | 与 C1 口径统一（现在只对 `_daemon_stopped_stale` 用了 `_post_market_active()`，**`_daemon_frozen` 那一支没有**） | 读码确认；⚠ **返回字段是契约**（probe 读 `data.get("frozen")`）⇒ **必须与 A 同批** | 同上 |
| **D1** | `src/web_server.py` | `ThreadedHTTPServer.allow_reuse_address = False` | `src/` 里唯一命中 = `:1657` 的**注释** ⇒ **未实现** | ⚠ **D1+D2 必须同批**（§4-6 自称「最高风险耦合」）：单改会**让既有的崩溃恢复 rebind 路径失效**（旧 socket 未关 ⇒ rebind 抛错） |
| **D2** | `src/web_server.py` | `server.server_close()` 调用 | `grep -rn server_close src/ scripts/` = **0 命中**（我另用 Python 走树复核 850 个 `.py`：仍 0） | 同上 |
| **D3** | `src/web_server.py` **`:3073`** | 删掉假注释（§8.3：`socketserver.BaseServer` **没有 `__del__`**，丢引用**不关 socket**） | `grep -c "释放旧 socket"` = **1**（还在）⚠ **§8.3 记的是 `:2886` ⇒ 已漂 +187** | 与 D1/D2 同批（§8.3 逐字要求）—— 否则那句注释继续宣称一个**不存在的机制** |
| **E** | `watchdog.bat` | 队员本轮的预备件（4×`pace` + 2×`prestart`）**＋ 补 code 3 的分支** | 新 `.bat` 的 errorlevel 分支实测**只有** 0/1/2 + `pacefail` ⇒ **code 3 那一支缺** | 没有 3 的分支 ⇒ A 一落地就**语义倒置**（§4-4） |
| **F** | `src/agent/trading_daemon.py` | **本阶段无改动** | §3.5 已落且它复核确实在：`:392 _leaked_threads += 1` · `:404 # last_tick 绝不在这里写` · `:359` docstring | — |

## 二、已落、不必重排（§8.6 + 队员逐条抽查过）

`_spawn_daemon()`+退避 @ `web_server.py:42` · `#76` 真锁 `_acquire_instance_lock()` @ `:1618`（`msvcrt.LK_NBLCK` @ `:1644`）· `_restart_exhausted`/`_leaked_threads` @ `trading_daemon.py:304-305` · `last_tick`/`last_restart` 分离

## 三、⏰ 一个**设计决定**（不是既有事实）—— 需用户定

> ⚠ **「退出码 3 要不要做」是设计决定** —— §4-4/§4-7 **假设**了它，而 `watchdog_probe.py` **现在没有 3**。
> · **若做 3** ⇒ A / E 两项在改单里
> · **若不做 3** ⇒ **A / E 两项消失**，§4-7 的风险改由 `_post_market_active()` 兜
>   —— ⚠ **而它现在只兜了 `_daemon_stopped_stale` 那一支，`_daemon_frozen` 那一支没兜**（= C2）

## 四、窗口（队员实测）

```
无看护空窗（disable 计划任务 → taskkill → apply → 静态复验 → 起新实例）≈ <10 秒
确认 + 回退余量 ≈ 70 秒   ⇒ 建议预留 3 分钟，硬上界 5 分钟（= 计划任务周期）
⛔ web_server 全程不受影响（watchdog 不拥有它，8888 不会断）
⚠ 限界：「新内容【生效】」在窗口内无法直接证实 —— 只有下一次真实重启、
   watchdog_ctl.py budget 被调用、.watchdog_state.json 出现时才算
```
⇒ ⚠ **窗口本身不是障碍**；⛔ **障碍是：改单跨 `web_server.py` + `watchdog_probe.py` + `watchdog.bat` 三个文件、7 项实质改动，且 `web_server.py` 是活系统的主文件。**

**出处**：`docs/fix-plan-guardian.md:143-187`（§8 更正块）· `:92-111`（§4）· 队员 `fix-72-watchdog` 的实测（每条带 `grep`/读码判据）· 我的独立复算（`server_close` 850 个 `.py` 走树 = 0 命中）

---

## 五、⚠ 2026-09-24 16:1x 复核更新（队员逐项核 `git` ancestry + 守卫测试，⛔ 非转述）

### 5.1 §8.6 点名的 5 项 —— **全在 HEAD**（判据：`git merge-base --is-ancestor` + 测试绿 + 读码）

| 项 | 位置 | 判据 |
|---|---|---|
| `#74` 唯一创建点 + 退避 | `web_server.py:42` `_spawn_daemon()`；计数 `:37`；判定 `:60`/`:71` | `9920292` 祖先 ✔ + `tests/test_daemon_spawn_guard.py` **绿** |
| `#76` 单实例真锁 | `:1618` `_acquire_instance_lock()`；`msvcrt.locking(LK_NBLCK,1)` @`:1644` | `55561b6` 祖先 ✔ + `tests/test_single_instance_lock.py` **绿** |
| 守卫与生产锁路径解耦 | `22c963e`（`web_server.py +11` / 测试 `+68/-17`） | 祖先 ✔ + 上条测试绿 |
| `#78` health 补查心跳 | `:1252` `elif …get_liveness().get("frozen")`（**放 `elif` 链尾**防双重扣分；`:1242-1251` 注释写明复用 300s/600s + `_post_market_active()`） | `86ee1b2` 祖先 ✔ + 读码 |
| §3.5 硬规则 | `trading_daemon.py:392` `_leaked_threads += 1` + 拒绝；`:404` `# last_tick 绝不在这里写`；`:375` `_restart_exhausted = True` | 读码 ✔ ⚠ **文档记 `:352` ⇒ 实测漂 +40/+52** |

**守卫合计 9 passed** ✔

### 5.2 ⭐ 三批切法（**窗口决策的单位**）

| 批 | 内容 | 需要什么 | 窗口 |
|---|---|---|---|
| **批 A** | ⑨ `watchdog.bat` 接线（pace×5 + prestart×2） | ⚠ **不需要停 `web_server`**；只换 `.bat` | **≥19:30 或周末**；空窗 **<10s** |
| **批 B** | ① probe 退出码 3 · ② `.runtime_state.json` · ⑩ `.bat` 补 code 3 分支 · ③ `_daemon_frozen` `grace_until` · ④ `get_liveness` 口径统一 | **原子**（`get_liveness` 的返回字段就是 probe 的输入） | ⚠ **必须与批 C 合进【同一个停机窗口】** |
| **批 C** | ⑤ `allow_reuse_address=False` · ⑥ `server_close()` · ⑦ 删 `:3073` 假注释 · ⑧ 写清「两个预算」 | **原子**（§4-6 自称最高风险耦合） | 同上 |

⚠⚠ **§8.2 的硬警告（决定 B/C 不能分批的原因）**：**绝不能**先落 ③/④ 的任何一半而不落 daemon 重建路径 —— 「单独落 (h) liveness 诚实化」⇒ **probe 0→1** ⇒ `.bat :killrestart` 杀进程，而 **`_DAEMON_SPAWN_FAILS` 是进程内全局、随进程死亡归零** ⇒ **无界 kill 风暴**。

### 5.3 窗口补充（第 2 阶段的数据点）

```
src/agent/scheduler.py:45   ("post_market", time(15,5), "收盘全流程")
src/agent/scheduler.py:128  「post_market 09-08 实测 15:05→17:14 = 129min，取 240」
⇒ post_market 调度上界 = 15:05 + 240min = 19:05（实测 129min）
⚠ _post_market_active() 的兜底硬窗口只到 16:00（web_server.py:1411）；16:00 之后只靠 _post_market_running 标志
```

### 5.4 ⚠ 队员自报的**作用域上限**（照录，⛔ 不代它扩大）

> 「**我不适合独任批 B/C**：我只做了 targeted grep，**没有通读 `web_server.py`（3700+ 行）** ⇒ 我说『完整』只能到『我核过的这些』，到不了『全部』。」

⇒ ⭐ **这份改单是「我核过的这些」，不是「全部」** ⇒ 措辞强度 = 证据强度。

### 5.5 ⭐ 它拒绝做 ⑩ 的理由（值得记）

> 「⑩ **我故意没做**：probe 现在没有 3，加了就是一条**永远不成立的分支** = 死代码且注释会说谎」

⇒ 与 `work-style-guard-must-fail-on-known-bad`（守「类别」非「形状」；零消费者 = 死代码且注释会说谎）**逐字同构** ✔
