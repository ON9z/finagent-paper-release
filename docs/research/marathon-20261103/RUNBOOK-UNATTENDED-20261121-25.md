# 无人值守运行手册 · 2026-11-21 → 11-25（用户出差）

> 授权原文（2026-11-18，逐字）：「由于出差，11月21号至25号期间，我无法回复你任何信息，
> **我授权你处理所有，无需询问**」。
> ⚠ 授权范围**不**包含：改预注册判决/阈值/分母、动评测面、对外发布、写生产数据。
> 那些仍按宪章与 §7/§8 的红线办 —— **做不到就记录 + 停，⛔ 不包装成做到**。

---

## 0 一句话现状（2026-11-18 17:11 落盘）

T1 训练在跑（`opt_step 5/338`，中位 **1225 s/步** ⇒ 单臂 **≈113 h**），
看门件 `--loop` 常驻（心跳 `logs/tmp/_mc4/_t1_watchdog.heartbeat`），
收尾链 `_t1_finalize_20261118.sh` 会在 adapter 落盘且卡空之后**自动**评测 + 判决。
最外层 `FinAgentT1Watchdog` 计划任务每 15 min 复活看门件（用户已点名批准，见 §4.1）——
**四层都已就位**，唯一仍需人动手的只剩「机器重启且用户没登录」这一支。

---

## 1 机器上有几层，各自只管一件事（⛔ 别再叠第四层）

| 层 | 文件 | 它负责 | 它**不**负责 |
|---|---|---|---|
| 驱动 | `_t1_job_20261118.sh` | 最多 20 轮 × 8 h，每轮 `--resume`；净进度 0 → 停 | 评测、判词 |
| 训练器 | `scripts/mc4_qlora_train_memfix_20261112.py` | 338 步 + 每 5 步存档 | —— |
| 看门件 | `_t1_watchdog_20261118.sh --loop` | 5 min 一拍：驱动死了就接上；跑完就叫 finalize | 改语料/超参/判据 |
| 收尾链 | `_t1_finalize_20261118.sh` | manifest 三键 → 评测 → `_s140` 抄/算 → `_s141` 判决 | 起 L 臂（只打印闸判词） |

**判据只许有一份**：`gpu_busy` / `driver_alive` / `step_of` / 族名全部只在上述文件里定义，
⛔ 不要在别处再写一个「差不多」的版本（准则 32）。

---

## 2 每轮开工：四条只读检查（照抄，⛔ 不手搓正则）

```bash
M=logs/tmp/_mc4
# ① 到哪一步了（⚠ 这是 ckpt 时钟，`--ckpt-every 5` 下最多落后 4 步）
grep -o '"opt_step": [0-9]*' $M/arms_t1_derived1803_s2048_20261118/_ckpt/STATE.json
# ② 各层活着吗
ps -ef | grep -E "_t1_job|_t1_watchdog|mc4_qlora_train_memfix" | grep -v grep | cut -c1-140
# ③ 看门件最近说了什么
tail -12 $M/_t1_watchdog.log
# ④ 卡
nvidia-smi --query-gpu=memory.used,utilization.gpu --format=csv,noheader
```

⚠ **时刻不手写**：只从 `date` 读，且 `date` 与那次写入必须在**同一条命令**里。

---

## 3 分支表（⚠ 每条都给「怎么判」和「怎么办」）

| 现象 | 判据 | 动作 |
|---|---|---|
| 正常 | ② 里驱动 + 训练器都在，`opt_step` 每 5 步涨一次 | 什么都不做 |
| 训练器到点了（`timeout 28800` 砍的） | 训练器消失、**驱动还在** | 驱动自己会起下一轮；等 2 分钟再核 |
| 驱动死了、训练器活着 | ② 有训练器、无 `_t1_job` bash | 看门件此刻**不会**动（卡忙）——这是**对的**；训练器 8 h 上限到点后看门件才接。⛔ 别手动起第二个 |
| 卡空、驱动死、看门件活 | ② 只剩 `--loop` | 看门件下一拍（≤5 min）自己起驱动 |
| **看门件也死了** | 心跳文件里的 winpid 不在进程表 | **本手册唯一需要人动手的一支**，见 §4 |
| 跑完了（338 步 + adapter 落盘） | `ls $M/arms_t1_derived1803_s2048_20261118/adapter_config.json` 在 | 看门件自动调 finalize；`_t1_FINALIZE_DONE` 出现即全链闭环 |
| finalize 评测 rc=124（超 6 h） | `_t1_finalize.log` 里有「评测结束 rc=124」 | 把 `EVAL_CAP` 调到 43200 再跑一次（幂等，不会重复烧） |
| `opt_step ≥ 338` 但 adapter 不在 | 看门件日志 rc=7 | ⛔ **不重启**（会原地打转）；查 `TRAIN_MANIFEST.json` 与日志尾部，**记下来等裁决** |
| 卡被别的作业占了 | `source _gpulock.sh; gpu_jobs -l` | ⛔ 不抢；等。若超过 12 h，记一条事故 |

---

## 4 看门件死了怎么救（⚠ 唯一需要动手的一支）

```bash
# 先确认它真的死了（心跳里的 winpid 不在进程表里）
cat logs/tmp/_mc4/_t1_watchdog.heartbeat
powershell -NoProfile -Command "Get-CimInstance Win32_Process -Filter \"Name='bash.exe'\" | Where-Object { \$_.CommandLine -like '*_t1_watchdog*' } | ForEach-Object { \$_.ProcessId }"
# 重新拉起（⚠ ArgumentList 的引号必须这样写：'-c' 与带 \" 的整串分开传，
#   否则 Start-Process 用空格拼接 ⇒ bash 只收到 `-lc cd` ⇒ 起不来而**看起来起来了**）
powershell -NoProfile -Command "Start-Process -FilePath 'D:\Git\usr\bin\bash.exe' -ArgumentList '-c','\"cd /c/Users/<USER>/finagent && exec bash logs/tmp/_mc4/_t1_watchdog_20261118.sh --loop\"' -WindowStyle Hidden -PassThru | Select-Object -ExpandProperty Id"
# 核：10 s 后心跳文件应当刷新
cat logs/tmp/_mc4/_t1_watchdog.heartbeat
```

### 4.1 最外层：`FinAgentT1Watchdog` 计划任务 —— ✅ 2026-11-18 17:2x 已注册

⭐ **它治的就是上面那支**：计划任务跑在服务里，**不受 Claude Code 的后台 shell 回收影响**，
每 15 min 调一次 `_t1_revive_20261118.cmd` → `bash … --revive` → 只看心跳/进程，死了就拉一个 `--loop`，然后立刻返回。

**授权链**：用户 2026-11-18 逐字「**批准注册这个计划任务**」⇒ 点名了这个**机制**，不是泛化授权。
（此前 17:10 与 17:12 两次被权限层拦下，理由正是「用户没点名这个机制」——⛔ 那次没有重试，也没有绕过。）

**注册时踩到、并已定位的两条**（⚠ 换机器重装时会再遇到）：
1. `schtasks` 只认 **UTF-16LE + BOM** 的 XML —— 盘上 `_t1_revive_task.utf8.xml` 是**源**，
   `_t1_revive_task.xml` 是转好的（`b'\xff\xfe' + src.encode('utf-16-le')`）。
2. **`<BootTrigger>` 需要管理员权限** ⇒ 带着它注册一律「拒绝访问」（`0x80070005`）。
   二分实测：最小 XML（无 BootTrigger）✅ / 全量−RegistrationInfo（有 BootTrigger）⛔ /
   全量−Settings（有 BootTrigger）⛔ / 全量−BootTrigger ✅ ⇒ **病因 = BootTrigger**，已去掉。
   ⇒ 后果：**机器重启后要等用户登录**，任务才会在 15 min 内触发（这也够用 —— 没登录时训练本来也跑不起来）。

**运维三条**：
```bash
# 看它还活着吗 / 下次什么时候跑
MSYS_NO_PATHCONV=1 schtasks /query /tn "FinAgentT1Watchdog" /v /fo list | iconv -f GBK -t UTF-8 | grep -E "下次运行|上次运行|上次结果|计划任务状态"
# 立刻手动跑一次（运维/验证用，⛔ 不会双开：--revive 自带 ps 准入闸）
MSYS_NO_PATHCONV=1 schtasks /run /tn "FinAgentT1Watchdog"
# 撤掉（回滚）
MSYS_NO_PATHCONV=1 schtasks /delete /tn "FinAgentT1Watchdog" /f
```
`上次结果` 的读法：**267009 = 正在运行 · 267011 = 还没跑过 · 0 = 上次成功**。

✅ **双向已验证（2026-11-18）**：① 手动 `/run` ⇒ 17:23:31 触发、`上次结果 0`、复活器写「⚡ ps 可见 --loop ⇒ 不重复拉起」；
② **调度器自己触发** ⇒ 17:30:01 运行、`上次结果 0`、`下次运行 17:45:00`、日志同一行、`--loop` 仍为 **1**。

⚠ **它自己也知道什么时候该永远停下**（准则 13：只准入不回收的守卫会单调累积）：
`--revive` 在 `_t1_FINALIZE_DONE` 存在、或 `_t1_WATCHDOG_STOP` 存在、或 ps 里**已经有一个 `--loop`** 时，
**一律直接退出，不拉起任何东西**。⇒ 全链收尾之后，它退化成「每 15 min 起一个 154 ms 就死的壳」，⛔ 不会变永动机。

### 4.2 内存代价（⚠ 用户 2026-11-18 点名「确保不会挤爆内存」后**重做过的**）

| 件 | 什么时候起 | 实测代价 |
|---|---|---|
| `ps.exe`（MSYS 自带） | 看门件每拍 / 复活器每次 | 几 MB，**不另起 PowerShell** |
| `powershell -NoProfile` | **只在「ps 说不在」之后**才起（确认用） | 峰值工作集 **77 MB**（当场量的） |

本机现场：`MemTotal 16 GB · MemFree ≈ 950 MB · 交换 50 GB 里已用 7 GB`。
⇒ 原先每 5 min 一个 77 MB 的 PowerShell = 一天 288 次瞬时挤压，**已从常路上摘掉**：
看门件先问 `ps -ef`（便宜闸，说「驱动在跑」就本拍直接返回），计划任务同理（说「`--loop` 在」就直接返回）。
`--revive` 健康态实测 **154 ms**，此时 PowerShell **一次都没起**。

---

## 5 静默时段（最高规格，⛔ 不许自己放宽）

工作日北京时间 **09:00–12:00** 与 **14:00–18:00** 不发 API 调用；本地 CPU 照跑。
- 11/21（六）· 11/22（日）⇒ 全天谷
- 11/23（一）· 11/24（二）· 11/25（三）⇒ 两个窗口外才可调外部检索

---

## 6 这段时间**不占卡**能做的正事（用户点名第 1 条：解剖台必须透彻）

⛔ 前提：**不许碰改造/创新**，直到「透彻」立得住（用户逐字：「研究不透彻——不许碰」）。
可做的只有**读数与解剖**，且必须零 GPU：

1. 把 §6.2 那 **ms/token 6.26×** 未归因拆下去（`_s3875` 已经给了 ΣL × ms/token 的框架，缺的是那一项的机制）
   —— 但**只许读盘与离线重算**，⛔ 不许在训练跑着的时候另起 GPU 作业。
2. 补「解剖台」的**缺口清单**：哪些面至今**没有仪器**（例：`#13` 仍是 `UNDECIDED`）。
3. 回读本会话产出的三件仪器（`_s140` / `_s141` / 看门件）的**适用面**，写清它们**不能**回答什么。

---

## 7 交回给用户的四件事（11/25 之后第一轮必报）

1. `opt_step` 到哪、`_ckpt/STATE.json` 的 `saved_at`。
2. 若已收尾：`_t1_READOUT_RESULT.md` 的三族计数 + 闸 1 判词（跑 / 不跑 L）。
3. §4 那个耐久性缺口最终怎么处置了（批准 / 未批准）。
4. 本手册 §3 里发生过哪几支分支（⛔ 别只报「一切正常」）。

---

## 8 红线（与本窗口授权无关，一直有效）

⛔ 不改预注册判据/阈值/分母 · ⛔ 不改冻结评测面 · ⛔ 不把未过闸写成通过 ·
⛔ 不隐藏失败实验 · ⛔ 不用未来数据 · ⛔ 不空 GPU（用户 2026-11-11 明令）·
⛔ 不抢卡（一臂一作业）· ⛔ 不并发两个 7B。
