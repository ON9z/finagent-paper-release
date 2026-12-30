# 白名单审计 phase-1 —— 第 1 次核对（准则12，核对日 2026-10-08）

> durable cron `e5efcd43`（`37 9 8 10 *`）跑的就是本件。
> 下一站 = **2026-10-22**（决策日，cron `54cf6402` `43 9 22 10 *`）。

## 1. 核对命令与输出（唯一口径）

```
"C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe" -X utf8 scripts/wl_audit_metrics.py
```

| 要记的数 | v1 | v2 |
|---|---|---|
| **样本数** | **0** | **0** |
| **① 误杀率** | **测不出来**（0/0） | **测不出来**（0/0） |
| **② 拒绝率** | **测不出来**（0/0） | **测不出来**（0/0） |

审计文件 11 条；`v1/v2 判不了(None) = 0/0`；退出码 **1**（样本 <50 ⇒ 不决策）。
⛔ 未合并样本；⛔ 未做第二阶段决策；⛔ 未自行切换。

## 2. 与预写「不成立意味着什么」对照

预写第一支（「样本仍为 0」）：**方向一致** —— ✅ **不是「白名单没问题」，是【接线但永不累积】**。

⚠ **但具名成因不同，且预写的自然读法是错的**：
- 预写逐字：「真因**必是生成管线根本没被跑**（`scripts/run_factor_generation.py`）」
- 实测：**管线跑过** —— `generation_audit.jsonl` 有 **11 条**，全部在 **2026-09-12T22:07–22:57**。
  ⇒ 真因是**两个因叠加**：
  **(i) 那 11 条结构上不可能带 `wl_audit` 键** —— 审计模块建于 **09-24 01:29**
  （`sandbox_whitelist_audit.py` mtime `2026-09-24T01:29:17` · `wl_audit_metrics.py` `01:29:34`），
  而审计文件 mtime `2026-09-12T23:00:33` ⇒ **早 11 天**。实测 **0/11 条**含该键。
  **(ii) 09-24 之后管线未再产出** ⇒ 也**永远不会**有新记录填分母。
  ⇒ 「**排一次生成**」是对的动作（治 ii），但对 (i) **无需动作**（旧记录本就该被排除）。

⚠ 出处：这**两半都不是本轮发现** —— (i) 已记于 `docs/backlog-master-20260917.md:86`
（2026-09-25，原话含「**此点本轮未深查**」）；(ii) 已记于 `docs/plan-20260924-sleep-round.md`
（2026-09-24 08:2x 实测：「**白名单不在任何 daemon 路径上**」）。
⇒ ⭐ **本轮做的是把 09-25 那处「未深查」补上**（做了一次直接测量 + 一次机制自证），
⛔ 不是新发现（[[work-style-decided-verdict-as-discovery]]）。
⚠ 且预写这句**比账本自己 09-25 的记录更粗** —— 它丢掉了「早于审计模块建成」这半。

## 3. 机制自证（拿已知样本喂一遍，两侧都验）

脚本：`logs/tmp/_wlfix/probe_wl_live.py`（只读，⛔ 不写仓内文件）

| 验的是 | 做法 | 结果 |
|---|---|---|
| 埋点侧 | 拿 `generated_factors/rejected/a2e67cde1e094f20.py` 的真代码走 `FactorGenerator._wl_probe` | ✅ 返回 `{'v1': {…}, 'v2': {…}}`，两变体 `allowed=True` |
| 消费侧 | 把上面结果塞进一条合成记录，走消费方 `probe_of` | ✅ `probe_of(rec,'v1'/'v2')` 都取到值 |
| **归因** | 给合成记录问 ① ② 的分母 | ✅ **分母 0 → 1**（带键就有样本） |

⇒ ⭐ **两侧都对 ⇒ 0 样本只能来自【记录缺键】**，⛔ 不是消费方坏了、⛔ 不是埋点没接上。
（这正是 `wl_audit_metrics.py` 自己 docstring `:72-74` 逐字预言的那种「最坏的一种错：
看起来『没数据』」—— ⚠ 该规矩就在脚本文件头，预写说明没先读它。）

## 4. 与 MC-3 的合并（同一根因，两个症状）

**因子进度 0**（`generation_audit` 末行 09-12）与**白名单样本永不累积**是**同一个根因**：
生成循环**不在任何自动通路上**（实测 `scheduler.py`/`web_server.py`/`main.py` 里
`factor_generator` 命中 **0 次**）。
⇒ 这两条现在互为**独立证据**，共同支撑「给它排期」这一件事（待裁 `MC-3`）。

## 5. 复核用命令

```bash
"C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe" -X utf8 scripts/wl_audit_metrics.py
"C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe" -X utf8 logs/tmp/_wlfix/probe_wl_live.py
git log --diff-filter=A --date=iso --format="%h | %ad | %s" -- src/agent/sandbox_whitelist_audit.py
```
⚠ 上面第三条会给 `b42cce4a | 2026-09-24 12:44 | **dummy**` —— ⚠ 提交信息是「dummy」
⇒ ⛔ **不拿它当日期出处**；本件的日期锚是**两份文件的 mtime**（09-24 01:29）与**审计文件 mtime**（09-12），
两者互相独立。
