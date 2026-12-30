# ② 判据机器**已自证可用**（2026-10-15 · M=1/5 时预验 · 0 GPU）

> **动机**：判据 A 要等磁铁臂第 5 个 seed 训完（ETA 10-16 04:30–06:50）才能跑。
> ⚠ 若那时才发现判官坏了，**11 小时 GPU 已经花掉且不可重来** ⇒ ⭐ 在 CPU 侧**先证明它可用**（准则 10）。
> **边界**：⛔ 未跑训练 · ⛔ 未并 GPU · ⛔ 未改任何 `src/` / 冻结件 / 闸 / 尺 · ⛔ 未写生产库 · ⛔ 未提交。

## 1. 两次预验（都可复跑）

```bash
cd /c/Users/<USER>/finagent
ls logs/tmp/_mc4/hard_ruler_v1/deepseek-flash_teacher_v5.json                    # ⇒ 存在（见 §2）
python -X utf8 -m py_compile docs/audit-20261014/mc4-magnet-verdict.py           # ⇒ rc=0
python -X utf8 docs/audit-20261014/mc4-magnet-verdict.py --selftest              # ⇒ selftest: ✅ 全部通过 · rc=0
```

⚠ `--selftest` 是**纯夹具**（`tempfile.mkdtemp()` + 合成 JSON + 直调 `analyze()`）——
⛔ 不载模型 · ⛔ 不读真实产物 · ⛔ 不写仓内任何路径 ⇒ **可在训练占 GPU 时安全运行**。
⭐ 脚本 `:225` 自陈：「主分析（selftest 也走**同一条**路 ⇒ 准则 10 的「喂靶」是同一段代码）」
⇒ ⭐ **自检过的正是明天要跑的那段代码**，⛔ 不是它的影子。

## 2. ⭐ 关键前置：**老师件存在** ⇒ 「超越老师」不结构性封死

- `logs/tmp/_mc4/hard_ruler_v1/deepseek-flash_teacher_v5.json` **在盘** ✓
- ⚠ 脚本 `:440` 自陈风险：「文件缺 ⇒ `{}` ⇒ G-clus[B] 记「**未核**」，⛔ **不是「通过」**」
  ⇒ ⭐ 若它缺，**链再跑多久也无法宣称「超越老师」** —— 本轮**已排除**这一条死路。

## 3. ⭐ 自检**逐条证明了用户点名的每一道规矩**（原文摘录 · ⛔ 非我的概括）

| 规矩 | 自检输出逐字 |
|---|---|
| **5/5-only 硬要求** | 「`[alpha] ✓ 4/5 逐 seed 赢 ⇒ 判据 A=UNRESOLVED（符号检验 4/5 · R=0.125）—— 5/5-only 硬要求`」 |
| **n=5 seed 地板清 α**（丙 的第五 seed 真接上了） | 「`[sign_p] ✓ nw=5 n=5 ⇒ 0.0312`」（< α=0.05 ✓；对照 `nw=4 n=4 ⇒ 0.0625` **≥ α**） |
| **未核 ≠ 通过**（准则 10 后半） | 「`A WIN + G[A]未核 ⇒ ⛔ ISSUED = NO —— ⛔「没跑」≠「通过」`」 |
| **缺文件 = 未核 = 不解锁** | 「`A: … 缺文件 ⇒ 未核(True)`」·「`B(vs 老师): … 老师文件缺 ⇒ 未核(True)`」 |
| **G-clus 不能单独解锁**（附则 A1 §3） | 「`A未WIN + G[A]过 ⇒ ⛔ ISSUED = NO —— 依附则 A1 §3，G-clus 不能单独解锁任何宣称`」 |
| **「超越老师」的两关前提** | 「`G[B]过而G[A]未过 ⇒ ⛔ ISSUED = NO —— 要求 A WIN 且 G-clus[A] 过`」 |
| **跨引擎混淆强制披露** | 「`[alpha] ✓ 4/4 WIN ⇒ 强制披露(True) · 5/5 WIN ⇒ 不告警(True) · 未 WIN ⇒ 封存(True)`」 |
| **入口闸：喂别尺的 run 不许静默** | 「`[entry] ✓ 喂别尺的 run ⇒ bad_runs=5 · verdict=数据未到（未核）（⛔ 不是静默 UNRESOLVED）`」 |

⇒ ⭐ **判据 A / 判据 B / G-clus[A] / G-clus[B] / 宣称闸，全部按已裁的口径工作** ⇒ 明天 M==5 时**可望直接出判决**。

## 4. ⚠ 诚实的一半（⛔ 不夸大）

- ⛔ **未跑真实判决**（M 仅 1/5）⇒ 本条**只证「机器可用」**，⛔ **不证「结果会 WIN」**。
- ⛔ 未验证真实产物（`distill_v2_magnet_arm_7b/s*/…ruler_*.json`）的**形态**是否与自检夹具同构
  —— ⚠ 若真实产物字段名/路径与夹具不同，仍可能「量具接错」（脚本 `:246` 有该闸，但**未用真数据喂过**）。
- ⛔ 老师件的**内容**未读（只证存在）⇒ G-clus[B] 的 `n_clusters` / 逐题 ok 是否齐备，**未核**。

## 5. 顺带（准则 07 换通路复核）

`Get-CimInstance Win32_Process` 按 `CommandLine -match '_train7b_student'` **会把执行该命令的自身进程树也算进去**
（本轮匹配到 6 个 PID，其中 4 个 = 本命令的 bash→bash→bash→powershell 链，`ExecutablePath` 为 bash/powershell ⇒ ⛔ 非训练）
⇒ ⭐ **真训练 = `3460 → 12872`**（`python.exe` · `distill_v2_magnet_arm_7b` · CreationDate 14:32:51）⇒ **无 GPU 争用** ✓
⚠ 判据：**数训练进程时必须同时看 `ExecutablePath` 或提取 `--out` 里的 arm 名**，⛔ 别只数匹配行数（假警报的最高代价形态：看起来像 J2 契约被违反）。


---

## §6 ⭐ 判据 A 的**输入链**核验 + J2 契约订正（2026-10-15 17:13 · **追加** · ⛔ 未删原文）

> 触发：§4 自陈「⛔ 未验证真实产物的**形态**」。本轮**换通路量它** —— 不读形态，**读生产者**（准则 09/32）。

### §6.1 ⭐ 结论：**输入不会缺** —— 两臂 ruler 产物全出自磁铁链

| 产物 | 生产者（逐字） | 落点 |
|---|---|---|
| 磁铁臂 ruler | `_chain_magnet.sh` **②**：`_eval_magnet_arm.py --seed $s` | `_ruler_runs/s{seed}_ruler_distill_v2_magnet_arm_7b.json` |
| ctrl8 臂 ruler | `_chain_magnet.sh` **④**：`_eval_magnet_arm.py --seed $s --arm "$CTRL_ARM" --corpus "$R/hard_ruler_v1" --tag ruler` | `_ruler_runs/s{seed}_ruler_distill_v2_scale71_arm_7b_s15_18.json` |

- ⭐ **命名三方对得上**（这是「量到的那一份 == 写下的那一份」的形态，准则 32）：
  eval `_eval_magnet_arm.py:52` `out = f"{outdir}/s{seed}_{tag}_{Path(arm).name}.json"`
  == verdict `mc4-magnet-verdict.py:133-134` `RUNS / f"s{seed}_ruler_{arm}.json"`
  （`RUNS` = `_ruler_runs/`；`Path(arm).name` 与 `:53-54` 的 `MAGNET_ARM`/`CTRL_ARM` 两个常量逐字相同）。
- ⭐ **脚本自陈了这个不对称的理由**（`:96-97` 逐字）：「ctrl8 自己的链只评 cf5/6/7（预注册 §1 表）⇒ ⛔ 它没有 ruler 数；**不补这一步 Δ 无从算**」
  ⇒ ⛔ **磁铁链是 ctrl8 臂 ruler 产物的【唯一】生产路径**（不是冗余）。
- ⚠ 实测（本轮 · 判据可复跑）：`ls -la logs/tmp/_mc4/_ruler_runs/` ⇒ **空** · `find logs/tmp/_mc4 -name 's*_ruler_*.json'` ⇒ **0 命中**
  ⇒ 此刻两臂都还没产，**符合预期**（M=1/5，评测段未起）。

### §6.2 ⚠ 一条**我差点下错的断言**（记下来，因为它长得像真缺陷）

- 我原拟引用 `_chain_magnet.sh:4`「⛔ 其余与对照臂 `_chain_ctrl8.sh` **逐项相同**」并断言**该声明为假**（magnet 有 ② ruler + ④ ctrl8-ruler，ctrl8 只有 cf 段）。
- ⭐ **读全那一行后撤回**：冒号后**逐字枚举了这句话自己的作用域** —— 「同脚本 `_train7b_student.py` · 同 config `full` · 同 5 个 seed」
  ⇒ ⭐ **它声明的是【那三样】相同，⛔ 不是【步骤序列】相同**（准则 19：先读对象自己声明的规矩；[[work-style-declaration-scope-is-its-author]]）。
- ⚠ **但真隐患仍在，只是形状不同（可读性 / 可发现性，⛔ 非假声明）**：两臂的 ruler 产物**同落 `_ruler_runs/`**、靠 **arm 名后缀**区分；
  ctrl8 **自己的**臂目录（`distill_v2_scale71_arm_7b_s15_18/`）里 `*ruler*` **命中 0**。
  ⇒ 后来者若只 `ls` 那个目录，会把它读成「**ctrl8 的 ruler 评测被漏了**」 ⇒ ⚠ 而有 J2 契约「⛔ 绝不并发起第二份」在，**误判会诱发重起 ctrl8 链 + GPU 争用**。
  ⇒ ⭐ 判据：**判「某评测漏了」时，必须去【产物落点】找（这里是 `_ruler_runs/`），⛔ 不去【执行体的目录】找。**

### §6.3 ⭐⭐ 真缺陷：J2 的 `stop_when` 把**【取数过早的未核】**当成了**【结论的未核】** ⇒ 会自杀、丢掉真判决

- 原文逐字（job `7a106088`，已取到全文）：`· M==5 ⇒ python -X utf8 docs/audit-20261014/mc4-magnet-verdict.py ⇒ 报【判据 A 一行 + 是否过 G-clus[A]/[B]】。`
  `stop_when: 判据 A 出结论（WIN/LOSE/UNRESOLVED/未核）⇒ 报一行并 CronDelete 本 job（⛔ 只删自己这一个）。`
- **两处叠加才致命**：① `M==5` 这一支**没有**「且链死」（另两支都有）；② `stop_when` **把「未核」逐字列为终态**。
- ⭐ **时序**：`M==5` 在**第 5 个 adapter 落地**时成立（= 训练段结束）；而 ruler 产物由 ②③④ **评测段**产，**在其后**。
  ⇒ 中间有一个窗口（5 个 adapter 齐、`_ruler_runs/` 仍空）⇒ J2 此刻跑判决，判官 `:287` 逐字给 `{"verdict": "数据未到（未核）", "why": "两臂的 ruler 产物未齐"}`
  ⇒ **一次误读即自删，真判决再无人报**。
- ⭐ **根因（这正是 ① 要的那类）**：`未核` 作为终态**是对的**（数据齐、而某 G-clus 真的判不了）—— 错在把**两种不同来源的未核**当同一件事：
  **① 取数过早 / 评测链中断 ⇒ 未核**（暂态）· **② 数据齐而判不了 ⇒ 未核**（终态）。⇒ 与 [[work-style-point-in-time-vs-state]] 同族（今日第 N 例）。
- **订正（已落）**：`CronDelete 7a106088` ⇒ `CronCreate` **`5deae105`**（同 `12,42 * * * *` · recurring · session-only）。三处改动：
  · 新增**判据 R**：`ls logs/tmp/_mc4/_ruler_runs/s*_ruler_distill_v2_*.json | wc -l`（两臂×5 seed 齐 = **10**；⚠ `_cf5/6/7_` 那些**不算**）；
  · `M==5` 支加「**且链死**」，另加「M==5 且链死 且 R<10 ⇒ 重跑 `_chain_magnet.sh`」**自愈支**（该脚本 ①②③④ 逐件 skip ⇒ 幂等，已读源码确认）；
  · `stop_when` 改成「**在 R==10 下**出结论」+ ⑤ 明写「`数据未到（未核）` 而 R<10 ⇒ ⛔ 不是结论 ⇒ 保持存活」。
- ⚠ **诚实的一半**：⛔ 未实测该窗口（要等 M==5，10-16 04:30–06:50）；本条是**读契约 + 读生产者的源码**推出的，**⛔ 不是观测到的故障**。

### §6.4 判据（可复跑 · 纯只读 · 0 GPU）

```bash
cd /c/Users/<USER>/finagent
ls logs/tmp/_mc4/_ruler_runs/ | wc -l                                        # 齐 = 20（10 ruler + 15 cf 中的已产部分）
ls logs/tmp/_mc4/_ruler_runs/s*_ruler_distill_v2_*.json 2>/dev/null | wc -l   # 齐 = 10 ⇒ J2 的 R
grep -n 'eval ctrl8 seed\|eval seed' logs/tmp/_mc4/_chain_magnet.sh          # ②与④两处生产者
```


### §6.5 ⭐ **生产者**也验过了（三向 + 一阳性对照）—— 顶掉 §4 那条自陈

> §4 逐字：「⛔ 未验证真实产物（…`ruler_*.json`）的**形态**是否与自检夹具同构」。⚠ `--selftest` 只证**判官**。
> 本轮换一条路：⛔ 不验形态，**验【生产者接通了没有】**（准则 09：接线 ≠ 生效 ⇒ 量它有没有产出通路）。

| # | 判据（可复跑） | 实测 |
|---|---|---|
| 1 | `grep -nE 'add_argument\("--(adapter\|arms\|corpus\|out)"' scripts/mc4_probe_eval.py` | `:203-206` **逐字就是这四个** == `_eval_magnet_arm.py:63-64` 传的 ⇒ **开关对得上** |
| 2 | `grep -n 'import mc4_probe_eval as M' logs/tmp/_mc4/_eval_scale71_arm_nf4.py` | `:32` ⇒ `m.M` **就是**引擎模块 ⇒ `:58` 的猴补 `m.M.SNAP=` 有落点 |
| 3 | ⭐ **阳性对照**：`stat -c%s logs/tmp/_mc4/distill_v2_scale71_arm_7b_s15_18/s*_evalcf[567].json` | **15 件 · 零字节 = 0** ⇒ ⭐ 同一手法（脚本自注「与 ctrl8 臂同一手法」）**端到端产出过** |
| 4 | 判官输入 | `hard_ruler_v1/tasks.jsonl` = **224 行**（== 硬尺题数）· 老师件 130,257 B ✓ |
| 5 | `cf_path` 对 ctrl8 的分支 | `:137-140` 「ctrl8 链自己的命名（⛔ 不改它）」⇒ 要的 15 件**全在盘且非空** ✓ |

- ⇒ ⭐ **「11 小时 GPU 花掉、`_ruler_runs/` 仍空」这条死路已排除**（三条独立通路 + 一条活动阳性对照）。
- ⚠ **诚实的一半（⛔ 不夸大）**：阳性对照来自 **ctrl8 臂**（`_eval_ctrl8_arm.py`），而磁铁臂走的是**另一个脚本** `_eval_magnet_arm.py`
  —— 两者**共用** `_eval_scale71_arm_nf4.py` 这条底座，但**磁铁臂自己 0 件产物**（M=1/5，评测段未起）
  ⇒ ⭐ 本条证的是「**通路接对了**」，⛔ 不是「磁铁臂一定产出」。
- ⚠ 另：我第一次找引擎时按 `logs/tmp/_mc4/mc4_probe_eval.py` **猜路径** ⇒ 空 ⇒ 差点读成「引擎缺」
  —— ⭐ 真路径 `scripts/mc4_probe_eval.py`（脚本 `:5` 逐字写着）⇒ **准则 24：先列名字再 grep**。


---

## §7 ⚠ 订正 §6.3 里我一直在引的 **ETA**（2026-10-15 17:19:18 · ⛔ 未删原文）

> 触发：本轮读链日志的**带时刻行**，发现我（及本文 §6.3）反复写的「判据 A ETA **10-16 04:30–06:50**」**偏早**。

**可直接测的那一个数（⛔ 非推算）**：日志两行逐字 ——
`① train seed 20261015 起（≈2.7h）…` @ **10:31:40** · `① train seed 20261015 rc=0` @ **14:32:51**
⇒ ⭐ **单个 seed 实测 4.02 h**（⚠ 脚本自报「≈2.7h」⇒ **低估 49%**）。

⇒ 修正后的估计：5 seed × 4.02 h，起点 10:31:40 ⇒ **训练段完 ≈ 2026-10-16 06:30**；
⭐ **判据 A 还要加评测段**（磁铁链 ②③④ = 10 件 ruler + 15 件 cf 评测），⚠ **该段耗时【未量】**（无历史读数）
⇒ **判据 A 一定晚于 06:30，具体时刻未核**（准则 08）。

⚠ **为什么必须写下这条**：ETA 是**时点量的预测**；若下一个窗口在 06:00 看到「什么都没发生」而本文还写着 04:30–06:50，
就会把**正常的训练**读成「**停了**」—— ⭐ 这正是我记忆里 [[work-style-point-in-time-vs-state]] 那个病的形状。
⇒ ⭐ **判据（可复跑）**：`grep -a '① train seed .* rc=' logs/tmp/_mc4/_chain_magnet.log | tail -3`（几个 seed 完 = 几行 rc=0）。

⚠ **边界**：⛔ 未改 §6.3 一个字 · ⛔ 未改任何冻结件 · ⛔ 未跑训练 · 期货不碰 · ⛔ 未提交。
