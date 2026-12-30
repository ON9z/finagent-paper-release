# ② 证据：`mc4-magnet-verdict.py --selftest` **已跑通**（判据 A 的量具在数据落盘前自证）

> **产出者**：Agent ｜ **写入时刻（进程自取，⛔ 非手写）**：`2026-10-15 02:15:28 +0800`
> **性质**：**只读**复核 + **沙箱内**自证。⛔ 未改 `src/` · ⛔ 未改任何冻结件 · ⛔ 未写任何生产物 · ⛔ 未提交。
> **命令**：`python -X utf8 docs/audit-20261014/mc4-magnet-verdict.py --selftest`

## §0 为什么跑它（触发）

用户裁决 **丙**（2026-10-14）逐字：「两臂各加第 5 个 seed（n=5 ⇒ 地板 1/32=0.03125 < α）…
且须改一份冻结合同。**确保最优**」｜附则 A2 §7 逐字：「可执行判据（`--selftest` · 拿**已知坏样本**
喂一遍证明会红 · 准则 10）」。
⇒ ⭐ 数据（ctrl8 5 seed + 磁铁 5 seed，约数小时 GPU）**尚未就绪** ⇒ **此刻正是**在数据之前
把**判决机器**喂靶自证的最佳时机（⛔ 不是等出数了再验量具）。

## §1 沙箱性（⛔ 澄清「13 个写点 ⇒ 不可盲跑」这条自身规矩的适用边界）

`mc4-magnet-verdict.py` 实测有 13 处写盘调用 ⇒ 默认**不可盲跑**。⚠ 但 **`--selftest` 是沙箱的**：
- `:52  RULER_ORIG = RULER   # ⚠ 只给 selftest 临时改 `RULER` 用（finally 还原）`
- `:680 tmp = pathlib.Path(tempfile.mkdtemp(prefix="magnet_verdict_selftest_"))`
- `:225` 逐字「主分析（selftest 也走同一条路 ⇒ 准则 10 的「喂靶」是同一段代码）」

⇒ 全部写点落在 `mkdtemp()` 里，`finally` 还原 `RULER` ⇒ ⛔ **不触真件**。
⭐ 且「selftest 与主分析走同一条路」是本证据**成立的前提** —— 否则喂靶证明的是另一段代码。

## §2 ⭐ 已跑输出（逐行引用，⛔ 非概括）

```
[parser] ✓ fail 分支未被误读成 '白酒'（实取 None）
[analyze] ✓ 同分（坏样本⇒必须不 WIN 且 F1 命中）        verdict=UNRESOLVED F_hits=['F1'] 期望=('not_win','F1')
[analyze] ✓ 磁铁全赢（好样本⇒必须 WIN）                 verdict=WIN F_hits=[] 期望=('WIN',None)
[analyze] ✓ 单 seed 翻转（⇒F7 降级 UNRESOLVED）        verdict=UNRESOLVED F_hits=['F7'] 期望=('UNRESOLVED','F7')
[report]  ✓ 7 个 F 键全在 · 未核态不渲染成绿（41 行）
[sign_p]  ✓ nw=4 n=4 ⇒ 0.0625（seed 地板报告值 0.0625）
[sign_p]  ✓ nw=5 n=5 ⇒ 0.0312（seed 地板报告值 0.0312）
[alpha]   ✓ 端到端 5/5 WIN ⇒ verdict=WIN p=0.03125 · b_line 披露**未出现**=True
[alpha]   ✓ 4/5 逐 seed 赢 ⇒ 判据 A=UNRESOLVED（符号检验 4/5 · R=0.125）—— 5/5-only 硬要求
[alpha]   ✓ 缺第 5 个 seed（4/5 就位）⇒ 判据 A=数据未到（未核）（⛔ 不是 WIN）
[g_clus]  ✓ A WIN + G[A]未核 ⇒ ⛔ **ISSUED = NO** —— G-clus[A] vs ctrl8 **未核**（⛔「没跑」≠「通过」）
[g_clus]  ✓ 超越老师: 两关全过 ⇒ ✅ **ISSUED = YES**；⚠⚠ 判据 A 的符号检验 p=0.0625 ≥ α=0.05 ⇒ 种子级单独不足以支撑
[entry]   ✓ 喂别尺的 run ⇒ bad_runs=5 · verdict=数据未到（未核）（⛔ 不是静默 UNRESOLVED）

selftest: ✅ 全部通过
```

## §3 ⭐ 它**证到**了什么 / ⛔ **没**证到什么（准则 08）

**证到了（附则 A2 的三条预期逐条命中）**：
1. n=5 的**入口闸真的会拦**：`4/5 就位 ⇒ 数据未到（未核）`，⛔ 不是 WIN —— 即「**没跑 ≠ 通过**」在**判据 A** 上成立。
2. **5/5-only 硬要求**成立：`4/5 逐 seed 赢 ⇒ UNRESOLVED`（⛔ 不是「微胜」）。
3. **α 地板**成立：`nw=5 n=5 ⇒ p=0.0312 < α=0.05`；对照 `nw=4 n=4 ⇒ 0.0625 ≥ α`。
4. **披露双向**：5/5 WIN ⇒ 披露**不出现**；4/4 WIN ⇒ **强制披露**（防「n=4 裸报」）。
5. **G-clus 前提链**：`A 未 WIN` 或 `G[A] 未核/未过` ⇒ 「超越老师」**ISSUED=NO**（⛔ 不能被 G[B] 单独解锁）。
6. **入口校验**：喂**别尺**的 run ⇒ `bad_runs=5` ⇒ 未核（⛔ 不是静默当 UNRESOLVED 混过去）。

⇒ ⭐ **两条推论**：(a) 判据 A 的量具在**数据之前**已被证明**会红、会绿、会判「未核」**；
(b) 「写死 `N_REQUIRED=5`」**不是缺陷** —— 它经 `:225` 同一条主分析路被**端到端喂过**，⛔ 非闲置常量。

**⛔ 没证到（必须写下来）**：
- ⛔ **未**证任何**真实** seed 的产出正确性（本件全是**合成坏/好样本**）⇒ 判据 A 的**真值**仍等 GPU。
- ⛔ **未**跑 `mc4-ctrl8-null.py`（F8 / p_upper 那条）—— 那是**另一把尺**，本件不覆盖。
- ⛔ **未**动、⛔ **未**评测 `mc4-magnet-verdict.py` 的**13 个真写点**路径。

## §3b 附：**第二把尺** `mc4-ctrl8-null.py --selftest` 也喂靶了（同一准则 10）

⭐ 与判据 A 的判决器是**两把不同的尺** ⇒ 单验一把不够。该脚本自己 docstring 末尾逐字
「⛔ **只读**：不写任何臂 / 不改账本 / 不用 GPU / 不产生自动动作」，且 `:4-5` 自陈与
`mc4-seed-floor.py` **共用同一份折叠口径**（「准则 32：量到的那一份必须就是写下的那一份，⛔ 不另写一把尺子」）。

```
$ python -X utf8 docs/audit-20261014/mc4-ctrl8-null.py --selftest   ; rc=$?
[FATAL] 入口条件不成立 ⇒ ⛔ 非零退出（「没跑」≠「通过」）     ← ⑤ 缺文件探针（见下）
        缺文件 24: ['s20261011/cf5', … 's20261013/cf6']
 ① 8 seed 全等 [100 ×8] ⇒ F8=0   (期望 0)              ✓
 ② 一个 seed 偏 +37 ⇒ F8=37      (期望 37)             ✓
 ③ 两个 seed 各 +20 ⇒ F8=40      (期望 40)             ✓
 ④ p_upper 单调性: p(400)=1.0000 > p(460)=0.0000        ✓
 ⑤ 缺文件探针：✓ SystemExit(2) —— 入口闸生效            ✓
 自证结论: PASS
rc=0
```
⚠ **`rc=0` 已核**（准则 10 后半）：顶上那行 `[FATAL]` **是 ⑤ 的探针**经 `2>&1` 交错到首部，
⛔ 不是它自己失败 —— 否则 rc 不会是 0。⇒ **F8 / p_upper 这把尺也已证明会红、会绿、入口不成立时会 FATAL。**

## §3c ⭐ 合并结论（数据落盘前的 ② 状态）

| 非-GPU 前置 | 状态 |
|---|---|
| 判据 A 判决器 `mc4-magnet-verdict.py` | ✅ `--selftest` 全绿（三态可分 · n=5 闸会拦 · α 地板对） |
| 判据 B 老师参照 `hard_ruler_v1/META.json` | ✅ 在盘（5101 B · 10-14 22:26）+ teacher v1–v5 + tasks.jsonl |
| ctrl8 零分布尺 `mc4-ctrl8-null.py` | ✅ `--selftest` PASS（rc=0） |
| 链/waiter/cron | ✅ ctrl8 跑 s1017 · ⭐ **waiter 进程活着**（⛔ 非「文件在」）· 两 cron 在 |
| **⇒ 剩余阻塞** | ⛔ **纯 GPU**（ctrl8 5 adapter + eval、磁铁 5 adapter + eval）⇒ 无可非-GPU 捷径（⛔ 不并 GPU） |

⭐ **「waiter 在」升级为「waiter 活着」（准则 14：读【跑着的那份】，⛔ 不读文件系统）**：
`logs/tmp/_mc4/_magnet_waiter.log` 逐字 `[waiter 10-15 00:48:46] START v2 (pid 7060)` ·
末行 `[waiter 10-15 01:43:48] [尝试 1] 轮询 #12：GPU used=7562 MiB ⇒ 继续等`；
`ps -W` 实见 **pid 7060**（ppid 7049，同为 `00:48:46` 起）⇒ 与日志**同 pid 同刻**吻合。
⚠ 末次日志距查证约 34 min **不等于停摆**：`:27 [ $((i % 12)) -eq 0 ]` ⇒ 每 **12 轮**（≈60 min）才记一次 ⇒ 下一次 ≈02:43。
⇒ ⛔ **无「空转」**：GPU 一空（`USED ≤ 2000`，与链同门）⇒ waiter 起 `_chain_magnet.sh` ⇒ 5 seed+eval ⇒ ⑤ 跑判决器 ⇒ 判据 A。

## §3d ⭐ 直接量「训练在推进吗」（⛔ 不用代理）

```
T0  02:18:04 | _chain_ctrl8.log mtime=02:17:09 | ep0 opt_step 37/163 loss=0.5482 t=1901s
T1  02:18:34 | _chain_ctrl8.log mtime=02:18:21 | ep0 opt_step 38/163 loss=0.0260 t=1973s
```
⇒ **30 s 墙钟内前进 1 个 opt_step 且 mtime 前移** ⇒ ⭐ 训练**活着且在推进**（GPU 7589 MiB / 100%）。

⭐ **训练器恰有一条**（⛔ 无重复训练撞目录）：`ps -ef | grep train7b_student` ⇒ 唯一真进程 `pid 8518 · ppid 1965`（**1965 = `_chain_ctrl8.sh`**）；
`--out …/s20261017` 与 `--seed 20261017` 各 `uniq -c = 1`。

⚠ **量具教训（准则 16 · 两个量具互相矛盾时以直接量为准）**：同一时刻 `wmic` 把 s20261017 的训练器列了 **两条**（venv-python 8518 + project-python 3024），
而 MSYS `ps -ef` 只见 **一条** ⇒ ⚠ 我一度判「**重复训练撞同一 `--out`**」（会静默毁产物）。⭐ 定案靠**直接量**（单一 `--out` + 日志推进 + `ppid=链`），
⛔ 不是靠选一个 pid 工具相信它。⚠ 另：一条 `wmic … /value | grep -c` 的探针对**已知活着的** 1965/7060 也报 `gone` ⇒ ⚠ **该探针本身是坏的**（全 gone = 假阴性），已弃用。

## §4 复跑判据

```bash
python -X utf8 docs/audit-20261014/mc4-magnet-verdict.py --selftest   # 应打印「selftest: ✅ 全部通过」
python -X utf8 docs/audit-20261014/mc4-ctrl8-null.py --selftest; echo rc=$?   # 应「自证结论: PASS」且 rc=0
sed -n '52p;225p;680p' docs/audit-20261014/mc4-magnet-verdict.py      # §1 沙箱性的三条逐字
sed -n '1,18p' docs/audit-20261014/mc4-ctrl8-null.py                  # §3b「只读」自陈 + 共用口径
```

## §5 局限

- ⚠ 本件**只**记一次 selftest 运行；⛔ 未对 `--selftest` 自身做独立性复核（它自证自己，同 `_spike_dead_symmetry` 家族）。
- ✅ 「沙箱性」**已实证**（⛔ 不只手读注释）：跑完 `--selftest` 后**真件 mtime 未动** ——
  `docs/audit-20261014/mc4-magnet-verdict.py` 仍 `2026-10-14 23:28:34` · `logs/tmp/_mc4/hard_ruler_v1/META.json` 仍 `2026-10-14 22:26:02`（跑前跑后同一值）。
- ⛔ 未改任何文件（本件与其写入器除外）· ⛔ 未进待裁 · ⛔ 未提交 · ⛔ 期货不碰。
