> **ARCHIVED** — historical record; links are not maintained and some targets were not shipped.

# 附录 · 2026-10-16 02:0x 本窗细节（⭐ 供 `handoff/001500.md` 引用 · ⛔ 补 001499 的指针缺口）

## 1. ⭐ 为什么有本件

`handoff/001499.md` 由本窗写入，⭐ 写后**验链抓到它缺两个指针**（⭐ 第 134 条 ✗）：
`_fcup_chain_check.py` 报 `⛔ 块 → 审计件指针` ＋ `⛔ 块 → 入口件指针`。
⇒ ⭐ 根因 ✗：⭐ 我按 4040 B 硬帽压缩正文时，**把两个指针行删掉了** ✗（⭐ 压缩过头 ✗）。
⇒⭐⭐ ⭐ 处置 ✗：⛔ **不原地改 `001499.md`**（⭐ 那会让 `INDEX.jsonl` 登记的 `bytes`／`sha8` 与盘上失配 ✗）
   ⇒ ⭐ 另写 `001500.md` 补齐，⭐ 本件承接细节 ✓

## 2. ⚠️ 环境硬事实（⭐ 会静默毁掉"要 pandas"的件 ✗）

| 解释器 | pandas |
|---|---|
| `C:/Users/<USER>\AppData\Local\Microsoft\WindowsApps\python.exe`（⭐ `python` 解析到它 ✗） | ⛔ **无** |
| `C:/Users/<USER>\AppData\Local\Python\pythoncore-3.14-64\python.exe` | ⛔ **无** |
| `C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe` | ✅ **pandas 3.0.5 ／ numpy 2.4.6** |

⇒⭐⭐ ⭐ 凡用尺子（⭐ `_fcup_carry_rollexact.py` 等 ✗）**必须显式调 Python311** ✗。
⚠️ 而 `_fcup_w2dx_timer.py` 用 `sys.executable` 起子件 ⇒ ⭐ 挂探针时留意子进程落到哪个解释器。
⭐ 本窗两只探针只用标准库 ＋ `_fcup_trade_guard.py`（⭐ 实测在 3.14 下可跑 ✗）⇒ ⭐ 不受影响 ✓

## 3. ⭐ H-ONS 收口的完整证据

⭐ 工具 ✗：`logs/tmp/_fcup_hons_pools.py`（⭐ 单次尺子加载 ✗ · ⭐ 四路并排 ✗）
⭐ 命令 ✗：`& 'C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe' -X utf8 logs\tmp\_fcup_hons_pools.py`

| 路 | 池 | 月 | 夜 IC／t | 日 IC／t | 与原件 |
|---|---|---|---|---|---|
| **P0** | ⭐ **不预筛**（⭐ 原件法 ✗） | 127 | **−0.0422／−2.10** | **+0.0139／+0.58** | ⭐ **逐位一致** ✅ |
| P1 | ⭐ `has_night`（⭐ 56 品种 ✗） | 127 | −0.0477／−2.49 | +0.0021／+0.08 | ⛔ 不符 |
| P2 | ⭐ `leg_night` 非空 | 127 | −0.0422／−2.10 | +0.0139／+0.58 | ⭐ 一致 ✅ |
| P3 | ⭐ 无夜盘对照（⭐ 32 品种 ✗） | 31 | +0.0535／+0.95 | −0.0417／−0.94 | ⛔ 不符 |

⭐ 另有 ✗：`_fcup_hons_test.py` 的 `merge` 路径**交集实测 ＝ 0** ✗
  ⇒⭐⭐ ⭐ 即 ⭐ 本窗复算件与原件**走的不是同一条 join 路径** ✗ ⇒ ⭐ 这解释了「三次不同」✓
⭐ 原件数字出处 ✗：`logs/tmp/_fcup_hons_result.txt`（⭐ mtime 10-16 00:04:07 ✗ ·
  ⭐ `{'leg_night_20': {'月数': 127, 'IC': -0.0422, 'NW_t': -2.1}, 'leg_day_20': {…0.0139…0.58}}` ✗）
⭐ `rho_sig=-0.0076 rho_ret=-0.0584` ✗ ｜ ⭐ 截面 127 ✗ ✓

## 4. ⭐ 本窗新增的 5 个工具件（⭐ 全部只读 ✗）

| 件 | 作用 |
|---|---|
| `logs/tmp/_fcup_flatten_postcheck.py` | ⭐ 到点后验：⭐ PID 消失 ＋ ⭐ 账户闸 ＋ ⭐ journal 基线差 ✗ |
| `logs/tmp/_fcup_arm0905_postcheck.py` | ⭐ 09:05 到点 ＋ ⭐ 14:05／14:57 挂载后验 ✗ |
| `logs/tmp/_fcup_arm_postchecks_v2.py` | ⭐ 挂上面两只（⭐ 等号形式 ＋ ⭐ 分离启动 ＋ ⭐ 立即回读 ✗）✗ |
| `logs/tmp/_fcup_hons_diff.py` | ⭐ H-ONS 差异定位（⭐ A／B 两法并排 ✗）✗ |
| `logs/tmp/_fcup_hons_pools.py` | ⭐ H-ONS 池口径四路并排 ✗ |

⭐ 另 ✗：`logs/tmp/_fcup_hons_caliber_fix.py`（⭐ 改 `PREREG-HONS.md` line 56 描述 ✗）✓

## 5. ⭐ 本窗勘误（⭐ 逐条 ✗）

⭐ ① 竞赛结构件真名 ＝ `docs/futures-cup-RESEARCH-R4-CONTEST-STRUCTURE-20261009.md` ✗
   —— ⭐ 入口件 §十写的是**缩写**（⭐ `Test-Path` ＝ False ⇒ **打不开** ✗）⭐ 第 132 条同族 ✗
⭐ ② 入口件实为 **10 节** ＋ **开工前 7 条自检** ✗（⭐ 交接块写「11 节／8 条」✗ ⇒ ⭐ 以盘上为准 ✗）
⭐ ③ `docs/futures-cup-PREREG-H*.md` 实测 **29 件** ✗
⭐ ④ 记忆/状态类 **14 件逐个核过、全存在** ✗ ✅
⛔ 边界 ✗：⭐ 本件只读登记 ＋ ⭐ 工具清单 ✓ ｜ ⛔ 不改判据／判决 ｜ ⛔ 不下单 ｜ ⛔ 不写库 ✓
