> **ARCHIVED** — historical record; links are not maintained and some targets were not shipped.

# ⭐⭐⭐⭐⭐ 期货线 · 窗口交接书（W-WINDOW → 下一窗）· 2026-10-16 07:0x

> ⭐ **本件用途** ✗：⭐ 本对话窗口即将**归档** ✗ ⇒ ⭐ 本件是**新窗口的唯一入口** ✗ ⇒
>   ⭐ 它把「⭐ 接手三件套（`NOW.md` → `LATEST` → 那块）✗」＋「⭐ 本窗产出 ✗」＋
>   「⭐ 上一窗入口件（`H-WINDOW` ✗）✗」＋「⭐ 全部期货相关件清单 ✗」**收拢到一处** ✓
> ⛔ **权威仍是** ✗：⭐ `docs/anchor/NOW.md` → `docs/anchor/LATEST` → 那块 `docs/anchor/handoff/NNNNNN.md` ✗
>   ⇒ ⭐ 本件若与三件套冲突 ✗ ⇒ ⭐ **以三件套为准** ✗ ✓
> ⛔ ⭐ 本件 ⛔ 不改策略、⛔ 不下单、⛔ 不写生产库、⛔ 不改任何判据／判决 ✓

---

## 〇、⭐ 新窗口接手（⭐ 照做，⛔ 别跳 ✗）

```
⭐ 第 1 步（⭐ 一条命令 ✗）✗：
   python -X utf8 logs/tmp/_fcup_chain_check.py
   ⇒⭐⭐ 必须看到「⭐ ✅ 全通（⭐ 缺 0 项 ✗）」且 exit 0 ✗ ⇒ ⭐ 否则**先修链再干活** ✗ ✓
⭐ 第 2 步 ✗：读 **本件**（你正在读）⇒ ⭐ 得到全局 ＋ 优先级 ＋ 清单 ✓
⭐ 第 3 步 ✗：读 `docs/futures-cup-NEXT-WINDOW-ENTRY-20261016.md`（⭐ 上一窗写的 ✗ ·
   ⭐ 11 节 ✗ · ⭐ 它的 §三「⭐ 开工前 7 条自检 ✗」与 §八「⭐ 红线与口径 ✗」**必读** ✗）✓
⭐ 第 4 步 ✗：读 `docs/futures-cup-STATE-OF-LINE-20261016.md`（⭐ 一页现状 ✗ · ⭐ 本窗写 ✗）✓
⭐ 第 5 步 ✗：按需查 `docs/futures-cup-AUDIT-ROLLJUMP-20261016.md`（⭐ 十八节 ✗ · ⭐ 本窗全部实测 ✗）✓
⭐⭐ ⚠️ **优先级冲突的处理** ✗：⭐ 上一窗入口件 §六 把「⭐ H-SKEW 机制诊断 ✗」当候选 ✗ ⇒
   ⭐ **本窗已把它跑掉** ✗（⭐ 结论：⭐ 效应集中在**最不流动档** ✗ · ⭐ Q1 −0.0231 ≈ 7 倍于 Q5 −0.0033 ✗ · ⚠️ **非单调** ✗）✗
   ⇒⭐⭐ ⭐ 故**当前最优先是 `HOI`（⭐ 见 §三 ✗）** ✗、⛔ 不是 H-SKEW ✓
```

## 一、⭐⭐ 现在到底什么状态（⭐ 全部实测于 2026-10-16 07:0x ✗）

| 项 | 值 | 怎么核 |
|---|---|---|
| 接手链 | ✅ **15 项全通（缺 0 项）** | `_fcup_chain_check.py` |
| `NOW.md` | **4,024 B**（≤4096，余量 72） | — |
| `LATEST` | `handoff/001507.md`（**4,020 B**） | — |
| 账户 | **空仓** · 权益 **5,002,446.42** · 可用同额 · **保证金 0.00** · L1–L6+L8 全过 | `_fcup_trade_guard.py` |
| 定时器 | **11 逻辑 ＋ 我脚本 2 ＝ 13 PID** 全在位 | `_fcup_timer_table.py` |
| ⏳ **09:08 探针** | **PID 4756 仍在位**（⭐ 今日 09:08 才到点 ✗） | 同上 |
| ⏳ **明日 02:35 flatten** | **PID 11504 在位** | 同上 |
| 今日日盘 | 14:05 会话（PIDs 12876／23240）／14:57（24272）在位 | 同上 |
| journal | 35,107 B ｜ mtime **10-15 23:02:37** ｜ ⚠️ 无新增（⭐ ⛔ 不作反证 ✗） | `_fcup_postcheck_live.py` |
| ⚠️ 2 小时空档 | ⭐ 本线**无任何变化** ✗（⭐ `logs/tmp/*_magnet_*.json` 是 **A 股／磁铁线** ✗ · ⛔ 非本线 ✗） | 目录 mtime 扫描 |

⭐⭐ **结论一句话** ✗：⭐ **零确认边** ✗ —— ⭐ **组合层无一口径达到 |t| ≥ 3.2** ✗ ⇒ ⛔ **不得部署任何方向性仓位** ✗ ✓

## 二、⭐⭐⭐ 本窗（W-WINDOW）产出总账

```
⭐ 交付件 ✗（⭐ 全部可复核 ✗）✗：
   ⭐ `futures-cup-AUDIT-ROLLJUMP-20261016.md` ✗（⭐ **37,863 B · 18 节** ✗ · ⭐ 本窗全部实测 ✗）✗
   ⭐ `futures-cup-STATE-OF-LINE-20261016.md` ✗（⭐ 7,646 B · 5 节 ✗ · ⭐ 一页现状 ✗）✗
   ⭐ `futures-cup-LESSONS.md` ✗（⭐ **166 条** ✗ · ⭐ 本窗加 #136–#166 ✗ · **31 条** ✗）✗
   ⭐ `futures-cup-PREREG-HSLOWBAND.md` ✗（⭐ 8,091 B ✗ · ⭐ 本窗立 ✗）✗
   ⭐ `futures-cup-PREREG-HMOM120.md` ✗（⭐ 8,252 B ✗ · ⭐ 本窗立 ✗）✗
   ⭐ `futures-cup-PREREG-HMOM250.md` ✗（⭐ 8,895 B ✗ · ⭐ 本窗立 ✗）✗
   ⭐ `futures-cup-PREREG-HOI.md` ✗（⭐ 8,780 B ✗ · ⭐ 本窗立 ✗ · ⭐ **事前预注册、尚无数字** ✗）✗
   ⭐ `logs/tmp/_fcup_prereg_run.py` ✗（⭐ **四支验收器** ✗ · ⭐ 检验段 <60 日 ⇒ **rc=3、零统计量** ✗）✗
   ⭐ `logs/tmp/_fcup_block_precheck.py` ✗（⭐ 写块前验 ✗ · ⭐ 本窗拦下我 **6 次** ✗）✗
   ⭐ `logs/tmp/_fcup_timer_table.py` ✗（⭐ 定时器全表一条命令 ✗）✗
   ⭐ `logs/tmp/_fcup_chain_check.py` ✗（⭐ 既有 ✗ · ⭐ 接手第一命令 ✗）✗
   ⭐ `docs/anchor/MECH-FROZEN.md` ✗（⭐ 23,290 ⇒ **24,639 B** ✗ · ⭐ 本窗「⭐ 移出不删 ✗」的移出区 ✗）✗
```

## 三、⭐⭐⭐ 研究面：轴 → 判决 总表（⭐ 本窗后 ✗）

| 轴 | IC 层 t | 组合层 t | 换手 | Sharpe | 净10bps | 判决／状态 |
|---|---|---|---|---|---|---|
| **`slow`**（−z偏度＋z跳空）| **+3.65** ✅ | +2.41 | 0.17%/日 | **0.79** | **+6.68%** | ⭐ **探索期最强** ｜ ⚠️ **置换闸未过**（0.0370 ｖｓ <0.002）｜ 逐品种 64.7% |
| **`mom250`**（250 日动量）| **+4.02** | +2.09 | 0.13%/日 | 0.72 | **+8.12%** | ⭐ 三段全正（⭐ 无 2020–23 负段 ✗）｜ ⚠️ 逐品种 51.6% |
| `mom120` | +2.97 | +1.39 | 0.13%/日 | 0.43 | +4.91% | ⭐ **唯一过置换闸者**（p **0.0005**）｜ ⚠️ 逐品种 43.1% |
| **`HOI`**（持仓量类）| — | — | — | — | — | ⭐⭐ **事前预注册、尚无任何数字** ⇒ **下一窗最优先** |
| `leg_day`（日内腿）| −3.98 | +0.89 | 40%/日 | — | 负 | ⭐ **唯一时序型**；组合层不过 |
| H-SKEW（偏度 窗20）| −2.87 | +1.45 | 13%/日 | — | +1.87%(5bps) | ⭐ 效应**集中在最不流动档**（Q1 −0.0231 ≈ 7× Q5，⚠️ 非单调）|
| H-GAP | +1.62 | −1.28 | 39%/日 | — | 负 | 已关闭 |
| H-ONS（夜／日）| +0.12／+0.20 | — | — | — | — | ⭐ **注册口径：未检出 ⇒ 关闭** |
| H-CARRYW | — | — | — | — | — | 未检出 ⇒ 关闭 |
| carry（既有）| +0.0521 | — | 48% | 0.39 | +7.00%(5bps) | 既有线 |

⭐⭐ **共同根因（⭐ 本窗量化 ✗）** ✗：⭐ 各轴**毛年化只有 +3.7%~+5.0%** ✗ 而日换手 **13%~40%** ✗ ⇒ ⭐ 摩擦吃光 ✗；
   ⭐ 唯一的杠杆是 ⭐ **缓冲带** ✗（⭐ 换手 12.1%→0.2% ✗ · ⭐ 净10 −1.95%⇒**+3.03%** ✗）✗、
   ⭐ 但 ⭐ **对复合无效** ✗ ⇒ ⭐ 且 ⭐ **最优带宽是信号速度的函数** ✗（⭐ AC(1) sk20 +0.92 ｖｓ leg_day −0.008 ✗）✗

## 四、⭐ 六条可迁移方法论（⭐ 建议直接沿用到任何新轴 ✗）

```
⭐ ① ⭐ **IC 层 ≠ 策略层** ✗（⭐ 已 3 次实证 ✗：⭐ 合成的 IC t 升而净额降 ✗）✗
⭐ ② ⭐ **IC t ≠ 置换 p** ✗（⭐ `slow` IC t 3.65 但 p 0.0370 ✗ ／ ⭐ `mom120` IC t 2.97 但 p 0.0005 ✗）✗
⭐ ③ ⭐ **截面排序 ｖｓ 时序是两类效应** ✗ ⇒ ⭐ 三把尺子必须并排报 ✗（⭐ 池化 ／ 逐品种 ／ 去均值 ✗）✗
⭐ ④ ⭐ **尾部宽度决定多空符号** ✗（⭐ 同一数据：⭐ 十分位 +14.09%/年 ✗ ｖｓ 30% −9.44%/年 ✗）✗
⭐ ⑤ ⭐ **毛最强 ≠ 净最强** ✗（⭐ 5% 尾毛 +13.79% 但净 −27% ✗ ／ ⭐ 30%＋带宽 0.10 ⇒ 净 +2.50% ✗）✗
⭐ ⑥ ⭐ **「⭐ 外部维度 ✗」≠「⭐ 要买数据 ✗」** ✗（⭐ `oi` 就在 `contract_daily` ✗ · ⭐ 覆盖 99.5% ✗）✗
```

## 五、⭐⭐ 全部期货相关件清单（⭐ 按角色分类 ✗ · ⛔ 别漏 ✗）

```
⭐⭐ **A. 接手三件套（⭐ 权威 ✗）** ✗：
   ⭐ `docs/anchor/NOW.md` ✗ ｜ ⭐ `docs/anchor/LATEST` ✗ → ⭐ `docs/anchor/handoff/001507.md` ✗ ｜
   ⭐ `docs/anchor/INDEX*` ✗（⭐ 块索引 ✗）✗ ｜ ⭐ `docs/anchor/MECH-FROZEN.md` ✗（⭐ 冻结／移出区 ✗）✗
   ⭐ `docs/anchor/RESUME.md` ✗ ｜ ⭐ `docs/anchor/CLAUDE.md` ✗（⭐ 不读它时用 RESUME ✗）✗

⭐⭐ **B. 交接／入口／现状（⭐ 先读这批 ✗）** ✗：
   ⭐ `futures-cup-NEXT-WINDOW-ENTRY-20261016.md` ✗（⭐ 32 KB · 11 节 ✗ · ⭐ 上一窗 ✗）✗
   ⭐ `futures-cup-STATE-OF-LINE-20261016.md` ✗（⭐ 本窗 · 一页现状 ✗）✗
   ⭐ `futures-cup-WINDOW-STATUS.md` ✗（⭐ 31 KB ✗ · ⭐ §7Ⓔ 分钟表 `volume>0` ✗ · ⭐ §8／§9 ✗）✗
   ⭐ `futures-cup-APPENDIX-HWINDOW-20261016.md` ✗（⭐ 上一窗细节 ✗）✗
   ⭐ `futures-cup-APPENDIX-W2HE-20261015.md` ✗（⭐ **989 KB** ⚠️ 巨件 ✗ · ⭐ 按需 grep ✗）✗

⭐⭐ **C. 审计件（⭐ 实测细节 ✗）** ✗：
   ⭐ `futures-cup-AUDIT-ROLLJUMP-20261016.md` ✗（⭐ **本窗 · 18 节** ✗）✗
   ⭐ `futures-cup-AUDIT-COVERAGE-20261015.md` ✗（⭐ 31 KB ✗ · ⭐ 链上必指 ✗）✗
   ⭐ `docs/audit-20261007/gate-fp-mechfreeze-20261007.md` ✗（⭐ 尾红 ✗ · ⭐ 原文已移入 MECH-FROZEN ✗）✗

⭐⭐ **D. 预注册（⭐ 共 37 份 ✗ · ⭐ 本窗新立 4 份 ✗）** ✗：
   ⭐ 本窗 ✗：`PREREG-HSLOWBAND` ✗ ／ `PREREG-HMOM120` ✗ ／ `PREREG-HMOM250` ✗ ／ `PREREG-HOI` ✗
   ⭐ 近窗 ✗：`PREREG-HSKEW-ROBUST` ✗ ／ `PREREG-HONS` ✗ ／ `PREREG-HSEAT2` ✗ ／ `PREREG-HCARRYW` ✗ ／
   `PREREG-HGAP` ✗ ／ `PREREG-HSKEW` ✗ ／ `PREREG-HFMOM` ✗ ／ `PREREG-HRECEIPT` ✗
   ⭐ 其余 ✗：`docs/futures-cup-PREREG-*.md` 全 37 份（⭐ `Get-ChildItem docs -Filter 'futures-cup-PREREG*'` ✗）✗

⭐⭐ **E. 记忆／纪律／赛事（⭐ 常读 ✗）** ✗：
   ⭐ `futures-cup-LESSONS.md` ✗（⭐ **166 条** ✗ · ⭐ 本窗 +31 ✗）✗
   ⭐ `futures-cup-DAILY-REARM.md` ✗（⭐ 11.5 KB ✗ · ⭐ 每日重挂 ✗）✗
   ⭐ `futures-cup-RESEARCH-R4-CONTEST-STRUCTURE-20261009.md` ✗（⭐ 大赛结构 ✗ · ⚠️ 入口件 §十用缩写打不开 ✗）✗
   ⭐ `futures-cup-LIVE-TRADE-PREREG-20261014.md` ✗ ｜ ⭐ `futures-cup-RANKLINE-IMPL.md` ✗

⭐⭐ **F. 工具（⭐ `logs/tmp/_fcup_*.py` ✗ · ⭐ 全部只读 ✗）** ✗：
   ⭐ 接手／守卫 ✗：`_fcup_chain_check.py` ✗ ｜ `_fcup_block_precheck.py` ✗ ｜ `_fcup_trade_guard.py` ✗ ｜
   `_fcup_bt_guard.py` ✗ ｜ `_fcup_timer_table.py` ✗ ｜ `_fcup_postcheck_live.py` ✗ ｜
   `_fcup_flatten_postcheck.py` ✗ ｜ `_fcup_arm0905_postcheck.py` ✗ ｜ `_fcup_stale_sweep.py` ✗
   ⭐ 尺子／统计 ✗：`_fcup_carry_rollexact.py` ✗（⭐ `PANEL` ✗）✗ ｜ `_fcup_stats.py` ✗ ｜
   `_fcup_hons_legs.csv` ✗（⭐ 161,184 行 ✗）✗ ｜ `_fcup_direction_final.py` ✗（⭐ `build()` ✗）✗
   ⭐ 本窗新增 ✗：`_fcup_prereg_run.py` ✗ ｜ `_fcup_extdata_probe.py` ✗ ｜ `_fcup_capacity.py` ✗ ｜
   `_fcup_illiquid_probe.py` ✗ ｜ `_fcup_mom_sweep8.py` ✗ ｜ `_fcup_mom250_deep.py` ✗ ｜
   `_fcup_perm_three.py` ✗ ｜ `_fcup_slow_segments.py` ✗ ｜ `_fcup_slow_seg_tail.py` ✗ ｜
   `_fcup_slow_reconcile.py` ✗ ｜ `_fcup_cs_vs_ts.py` ✗ ｜ `_fcup_cs_combo.py` ✗ ｜
   `_fcup_dir_grid.py` ✗ ｜ `_fcup_leg_selftest.py` ✗ ｜ `_fcup_selfaudit_recheck.py` ✗ ｜
   `_fcup_lesson_append.py` ✗（⭐ 加教训只能用这个 ✗）✗ ｜ `_fcup_now_update_*.py` ✗
```

## 六、⭐⭐ 红线（⭐ 逐条照办 ✗ · ⛔ 违反即静默毁锚点 ✗）

```
⛔ ⭐ **不改策略／参数／定时器／下单逻辑** ✗（⭐ 研究结论 ≠ 授权 ✗）✗
⛔ ⭐ **不写生产库** ✗（⭐ 数据只读 ✗）✗ ｜ ⛔ ⭐ **不碰 MC-4** ✗ ｜ ⛔ ⭐ **不碰 A 股轨** ✗
⛔ ⭐ **不提交** ✗（⭐ `docs/backlog-master-20260917.md` 有未提交改动 ✗ ⇒ ⛔ 不经写面审计不提交 ✗）✗
⛔ ⭐ **不打印任何凭据** ✗ ｜ ⛔ ⭐ **不用 `git add -A`** ✗ ｜ ⛔ ⭐ **账本只走 `scripts/_ledger_edit.py append`** ✗
⛔ ⭐ **提交信息不许含反引号** ✗ ｜ ⛔ ⭐ **进 shell 的文本必须经 `.py` 文件** ✗（⭐ 本窗 heredoc 吃引号 5 次 ✗）✗
⛔ ⭐ **块 ≤ 4040 B（⭐ 脚本内部 4096 ✗）** ✗ ｜ ⛔ ⭐ `NOW.md` ≤ 4096 Ｂ **且必须净减** ✗ ｜
   ⛔ ⭐ **块＋NOW 改动必须是同一次动作** ✗ ｜ ⛔ ⭐ **写完块必须重跑链检** ✗
⛔ ⭐ **不得引用** `+15.11%／t 2.25` ✗ 或 ⭐ `docs/AUTOBRIEF-20260926.md` ✗
⚠️⭐ **仓内 `.md` 判行尾用 `splitlines()`** ✗（⭐ 混杂行尾会让按 `\r\n` 切行的检查**误报** ✗ ⇒ ⭐ 本窗踩过 ✗）✗
⚠️⭐ **写仓内 `.md` 用 `.py` ＋ `write_bytes` ＋ CRLF** ✗ ⇒ ⛔ 别用会转 LF 的编辑路径 ✗
⚠️⭐ **用带 pandas 的脚本必须显式调** ⭐ `C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe` ✗
   （⭐ `python` ⇒ WindowsApps 桩**无 pandas** ✗；⭐ `pythoncore-3.14` **无 pandas** ✗）✗
⚠️⭐ **分钟表一律加 `WHERE volume > 0`** ✗（⭐ `m120` 还**截断在 10k 根** ⇒ ⭐ 长历史用 `m60` ✗）✗
```

## 七、⏳ 在用户手里（⭐ ⛔ 未经点名不许动 ✗）

```
⭐ ① ⭐ **六项裁决 (a)~(f)** ✗（⭐ ⭐ **枚举在此固化，⛔ 别再去挖旧块** ✗）✗：
   ⭐ **(a) σ 口径** ✗ ｜ ⭐ **(b) 5 表接下游** ✗（⭐ `m5/m15/m30/m60/m120` · ⭐ 10.8 年 ✗）✗ ｜
   ⭐ **(c) 金融期货子线** ✗ ｜ ⭐ **(d) 修每日任务** ✗ ⇒ ⚠️⭐ **属 A 股轨 ⇒ ⛔ 本轨不碰** ✗ ｜
   ⭐ **(e) 回填 `m120`** ✗ ｜ ⭐ **(f) 是否预注册 RV 波动目标** ✗（⭐ 旧据：⭐ 若为冲门槛 ⇒ **不建议** ✗）✗
   ⭐ 用户 10-15 答复逐字 ✗：「⭐ **(a)~(f) 先都搁置** ✗」⇒ ⭐ 本轨**一项未动** ✓
⭐ ② ⭐ **RV 根因** ✗（⭐ ⛔ **不属于六项** ✗）✗：⭐ ⓐ `--minutes` ≤30 ／ ⭐ ⓑ 独立进程 ✗
   ⇒ ⭐ 源于结构 bug ✗：⭐ `timeout=1800` 砍在 `--minutes 75` 上 ✗（⭐ 影响夜盘定尺精度 ✗）✗
⭐ ③ ⭐ **H-SKEW 两条合法路径** ✗：⭐ 独立复核 ／ ⭐ 成本与可交易性检验 ✗
⭐ ④ ⭐ **四份本窗预注册** ✗：⭐ 到点后**是否按各自 §四 判据执行** ✗ ⇒ ⭐ 须用户认可 ✓
```

## 八、⭐⭐ 下一窗最优先（⭐ 我的建议，⛔ 供你裁 ✗）

```
⭐⭐⭐ ⭐ ⒈ **`oi`（持仓量）类信号** ✗ —— ⭐ **零采集成本的新维度** ✗：
   ⭐ 依据 ✗：⭐ `oi` 就在 `logs/tmp/_fut_contracts.db` 的 `contract_daily` ✗（⭐ **1,574,259 行** ✗）✗ ｜
      ⭐ `px` 面板 `oi > 0` ＝ **99.5%** ✗ ｜ ⭐ 覆盖 **20150105 ~ 20261009** ✗ ｜
      ⭐ 而 ⭐ 本线 **44 轮从未用过** ✗（⭐ 只用了 `close` ＋ `vol` ✗）✗
   ⭐ 预注册**已就绪** ✗：⭐ `docs/futures-cup-PREREG-HOI.md` ✗（⭐ 三个变体全跑 ✗ · ⭐ 8 条判据 ✗ ·
      ⭐ 含「⭐ 相对参照的增量 ✗」闸 ✗）✗ ｜ ⭐ 验收器分支已加 ✗：`--which hoi` ✗
   ⛔ ⭐ **但检验段＝2026-10-16 之后** ✗ ⇒ ⭐ 现状**只能等** ✗、⛔ **不得预演** ✗ ✓
⭐ ⒉ ⭐ **到点后验** ✗（⭐ 见 §九 ✗）✗
⭐ ⒊ ⭐ 若要**更快**验 `HOI` ✗ ⇒ ⭐ 唯一合法路径 ✗：⭐ 在一个**本线从未看过的市场／段**上跑 ✗（⭐ 须用户点名 ✗）✗
⚠️⭐ ⭐ ⒋ ⛔ **不无据开新轴** ✗ ⇒ ⭐ 任何新轴**先立预注册**再跑（⭐ 本仓纪律 ✗）✗
```

## 九、⏳ 到点清单（⭐ ⛔ 不得提前 ✗ · ⭐ 判据写死 ✗）

| 触发 | 动作 ／ 判据 |
|---|---|
| **今日 09:08**（PID 4756）| 读 `logs/tmp/_fcup_arm0905_postcheck.log` ⇒ ⭐ **23776（0905）应消失** ／ **23240（1405）／24272（1457）应仍在** ✗ ｜ ⛔ **不看日志有无条目** |
| **今日 14:05–14:57** | ⭐ 停研究，只盯盘（⭐ 用户第 6 条 ✗）|
| **今日 20:50 ／ 21:05 ／ 22:10** | ⭐ 增量刷新 ／ ⭐ RV 采集 ／ ⭐ 夜盘挂单 ⇒ ⭐ **须后验** ✗ |
| **今日 22:10–23:00** | ⭐ 停研究（⭐ 夜间盘走**降级 σ** ✗）|
| **明日 02:35**（PID 11504）| ⭐ 后验：⭐ **PID 消失** ＋ ⭐ **账户风控闸** ✗（⭐ ⛔ 别用日志／别用 `SESSION_*` 配对 ✗）✗ |
| 检验段 ≥60 交易日 | ⭐ **只跑** ✗：`C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe -X utf8 logs/tmp/_fcup_prereg_run.py --which slowband\|mom120\|mom250\|hoi` ⇒ ⭐ 现在**四支全部 rc=3、零统计量** ✗ |

⚠️⭐ ⭐ **判据只认「⭐ PID 消失 ／ ⭐ 账户风控闸 ✗」** ✗ —— ⭐ 本窗实证 ✗：⭐ w2dx 日志**连「到点」行都没有** ✗、
   ⭐ 空仓 no-op 看起来像没运行 ✗ ⇒ ⛔ 别拿日志当证据（⭐ 教训 **#140** ✗）✓

## 十、⚠️ 本窗最容易踩的三个坑（⭐ 亲历 ✗）

```
⭐ ① ⭐ **在未过滤的 Series 上算 `rank()`** ✗ ⇒ ⭐ numpy 掩码取**任意子集** ⇒ ⭐ **符号翻号而量级看似合理** ✗
   （⭐ 实证：⭐ 两实现 −3.75 ｖｓ +3.83 ✗ · ⭐ 分歧 **2570／2570** ✗ · ⭐ 最大差 **1068.62 bps** ✗）✗
   ⇒ ⭐ 处方 ✗：⭐ 一律 **`np.argsort` 位置排序** ✗ ＋ ⭐ **两条独立实现必须逐日恒等** ✗ ✓
⭐ ② ⭐ **块／NOW 硬帽** ✗：⭐ `NOW.md` 到 **4028／4096** ✗ 时**压自己的新内容** ⇒ ⭐ 我失败 **6 次** ✗
   ⇒⭐⭐ ⭐ 正解 ✗：⭐ **移出不删** ✗（⭐ 把细节原文移到 `MECH-FROZEN.md` ✗ · ⭐ NOW 留一行指针 ✗）✗ ✓
⭐ ③ ⭐ **heredoc 生成 Python** ✗ ⇒ ⭐ 引号被吃 ✗（⭐ 本窗 **5 次** ✗）✗ ⇒ ⭐ 一律 **write 落 `.py`** ✗ ✓
   ⚠️ 附带 ✗：⭐ `print` 里中文字符串含 `%）` ✗ ⇒ ⭐ **格式串 bug** ✗（⭐ 本窗 6 次 ✗）⇒ ⭐ 写 `%%` ✗ ✓
```

---

⭐ **出处** ✗：⭐ `anchor/LATEST` → `001507` ✗ ｜ ⭐ `futures-cup-AUDIT-ROLLJUMP-20261016.md`（⭐ 18 节 ✗）✗ ｜
   ⭐ `futures-cup-STATE-OF-LINE-20261016.md` ✗ ｜ ⭐ `futures-cup-NEXT-WINDOW-ENTRY-20261016.md` ✗ ｜
   ⭐ `futures-cup-LESSONS.md`（⭐ 166 条 ✗ · ⭐ 本窗 #136–#166 ✗）✗ ｜
   ⭐ 四份本窗预注册 ✗ ｜ ⭐ `logs/tmp/_fcup_*.py` ✗

⛔ 边界：⭐ 本件全程只读 ✓ ｜ ⛔ 未下单 ／ ⛔ 未写库 ／ ⛔ 未改交易链 ／ ⛔ 未改任何判据／判决 ✓
