# 生命周期 7 个 GAP 面补齐**截至**：量 / 闸 / 代价 / 耦合 / stop_when

> 2026-10-31 · Lane B 第 4 轮 · **零 GPU（唯一例外 = 预检闸的 `--smoke` CPU 自证）· 只读 · 零训练 · 零冻结件改动 · 零台账写入 · 零 commit**。
> 本轮**只新增本文件**；`docs/research/lifecycle-marathon-formalization-20261031.md` 一个字节未动。
> 依据：该件 §10.2 / §10.2.1 的 7 个 **C 档**面 + `docs/llm-lifecycle-paper-20261029/LIFECYCLE-MAP.md` §2。
> 标签：`[实测]` = 本节点当场跑或读盘（命令与输出贴在本文件里）；`[转述]` = 来自上游文档/台账且本轮**未**重跑；`[推断]` = 由前两者推出、无独立读数。
> 解释器：`C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe`（下文所有 `rc` 均由此解释器完整跑完得出）。

---

## §0 一句话

**7 面里，1 面补齐 5/5（蒸馏）、1 面补齐 5/5 但闸的分母覆盖不到当前臂（上下文/记忆）、1 面补齐 5/5 但生产侧从未武装（硬件）、4 面缺「该面自己的量」的**生产者**（对齐、持续学习、安全、服务化）。**
⭐ 关键区别：**「闸能变红」与「量存在」是两件事** —— 硬件面的闸（预检）能红也能绿，但生产起臂记录里 `gpu_probe_rc` 两次都是 `null` 而 `verdict` 都写 `APPROVED`；服务化面的闸能红，但那是因为**根本没有任何一行计时字段**（0/1095）。这两面不是「没做闸」，是「**有闸、没武装 / 有对象、没量**」。

---

## §1 七面逐面契约

> 每面 5 项：**(a) 该面自己的量**（谁产出 · 落哪 · 字段名）· **(b) 能变红的闸 + 已知坏样本 + 实跑输出** · **(c) 代价** · **(d) 与冻结语料 / `four_arm_verdict.py` 的耦合** · **(e) `stop_when`**。
> ⛔ 优化类任务不写 `done_when`。

### 1.1 蒸馏

**(a) 量 = `teacher_verbatim_share`（教师逐字复制率）**

| 项 | 值 | 出处 |
|---|---|---|
| 生产者 | 教师抽取件 | `logs/tmp/_mc4/rationale_distill_full.jsonl`（1212 行 · 字段 `id/prompt/reasoning/answer/answer_ok/keep/n_reason_chars/why/err`）`[实测]` |
| 消费者 | 训练语料的 `y_hard.reasoning` | `logs/tmp/_mc4/arms_L0_rat/y_hard.jsonl`（1212 行）`[实测]` |
| 量的定义 | `|{id : y_hard.reasoning == teacher.reasoning}| / n`，逐字节相等；**分母 `n` = 教师给了文本的行 = 1195**（`1212 − 17`），⛔ 两侧都不含那 17 行空-空匹配 | 本轮定义（见下「订正」） |
| **实测值** | **rat 957/1195 = 0.8008 · nodist 610/1195 = 0.5105** | `[实测]` |
| 同一量的另一口径（备查） | 两侧都含 17 行空-空匹配：rat **974/1212 = 0.8036** · nodist **627/1212 = 0.5173**；两口径的**差值同为 347 行** | `[实测]` |

> ⭐ **订正（2026-10-31 15:4x，team-lead 指出并已由我复算复核）**：本文件初版写的是 **「957/1212 = 0.7896 / 610/1212 = 0.5033」—— 那是混口径**：分子剔掉了教师文本为空的 17 行（空-空恒真匹配），分母却仍含这 17 行，两个比值因此被同向压低 **1.4 pp**。
> 用 Python311 独立复算确认（不是转述）：教师 `reasoning` 为空的行 **17** 行（与 `n_reason_chars==0` 的 17 行是同一批）；两臂在这 17 行上都是空 `y_hard.reasoning` ⇒ 空-空命中各 **17/17**；非空教师行 **1195**，其中逐字命中 rat **957** / nodist **610**。
> **本文件从此只认「两侧都剔」这一种写法**；判决与阈值（0.70）两口径下完全相同。
> ⚠ 顺带一条独立佐证：`keep=True` 的行数 **= 957 = 非空教师行命中数**，而 `keep=True ∧ n_reason_chars==0` 的行 **= 0** ⇒ 「教师给了文本」与「可用」在这批数据里是同一个集合。

辅助读数（同一个教师件）`[实测]`：`keep=True` **957**（占**全部 1212 行**的 0.7896 —— ⚠ 这是 keep 率，分母与本面的 share 不同，⛔ 两者不可互引）· `answer_ok=True` **957** · `err` 非空 **0** · `n_reason_chars` 中位 **264** / 均值 263.7 / 最大 622 / 为 0 的 **17** 行 · **`keep=True` 且 `n_reason_chars==0` 的行 = 0**（结构矛盾不存在）。
⚠ 这两条臂的 `train_prompts.jsonl` 与 `tasks.jsonl` **逐字节相同**（sha 前 16 位 `beefec959203761d` / `2c612c945600572d`），差异全在 `y_hard.jsonl`（**347/1212 行不同**）`[实测]`。⇒ 「蒸馏臂 vs 非蒸馏臂」的差别**只可能**来自目标里的教师文本，这正是上面这个量能成立的原因。

**(b) 闸 G1：`share ≥ 0.70`，否则 `rc=6`**

```
rat      share 957/1195 = 0.8008  rc=0
nodist   share 610/1195 = 0.5105  rc=6
```

⭐ **坏样本不是编的**：`nodist` 是仓库里**真实存在的对照臂**（`arms_L0_rat_nodist`），它被喂进同一道闸就红。**双向**：同一闸对 `rat` 绿、对 `nodist` 红。
（`[实测]`：Python311 完整跑完，见 §4 C1。）

**(c) 代价**：读 2 × 1212 行 JSON，**< 2 s**，零 GPU，不需新语料 `[实测]`（整段脚本 6 道闸合计 < 5 s）。

**(d) 耦合**：
- 只读现有语料，**不改**冻结的 v3/v5/v6 语料；
- ⛔ 不改 `docs/marathon/four_arm_verdict.py` 的主判口径（它判 **L 臂**的 lenient/strict，本闸判**语料内容**，两者域不相交）；
- ⚠ 若把闸接进起臂器，`arms_L0_rat_nodist` 会被判红 —— 这是**设计意图**（它是反例臂）；必须在链里注明，否则会被读成"回归"。

**(e) `stop_when`**：当 **rat − nodist 的 share 差**在 **≥3 份独立语料**上稳定 ≥ 0.2，且闸已接进起臂器并连续 2 次起臂跑过 ⇒ **停**（不再加规则）。
> 当前只有 **1** 份语料对 ⇒ 第一半条件**未满足**，闸也不能算"已验证跨语料"。

**状态：5/5 补齐（闭合）** —— 但只在 1 份语料对上量过，跨语料未核。

---

### 1.2 对齐 / RLHF

**(a) 量 = 偏好对计数 + 奖励边际（`preference_pairs` / `reward_margin`）—— 无生产者**

`[实测]`：全仓 **129** 份 `TRAIN_MANIFEST.json`，**含 `preference_pairs` 字段的 = 0**；无 DPO / 无奖励模型 / 无 chosen-rejected 对。
⇒ **(a) 未闭合**：⛔ 不能写「试过但效果不好」——**没有试过**（与 `LIFECYCLE-MAP.md` §2.1 一致）。

**(b) 闸 G2：准入闸（claim-without-data）**

规则：任何产物只要写 `claim_alignment == true`，就必须同时有 `preference_pairs ≥ N`（N 由预注册定，⛔ 本轮不拍）与 `reward_margin`；缺 ⇒ `rc=3`（GAP，⛔ 不是 0，也⛔ 不是"通过"）。没有任何 claim ⇒ `rc=0`（N/A，⛔ 不是绿）。

```
G2 对齐       real-manifests      claim-with-pairs 0/129                                  0
G2 对齐       fake-claim(构造)      {"preference_pairs":0,"claim_alignment":true}           3
```

⭐ 方向：**今天 rc=0 是"N/A"不是"通过"** —— 它表示「没有人主张对齐」。构造一个 claim ⇒ 立刻 rc=3。

**(c) 代价**：闸本身 0（读 manifest，<1 s）。要**真产出量**：一次 DPO 训练（GPU，小时级）+ 偏好对语料（人工或教师标注，200–1000 对）——**本轮约束下不可做**。

**(d) 耦合**：真做 DPO 会新增语料与训练器分支 ⇒ **触及冻结面**（语料 sha、步数公式、训练器）；⛔ 本轮不做，⛔ 不得在论文里写成"计划内"。

**(e) `stop_when`**：当且仅当出现第一条对齐 claim 时，本闸必须在 1 次运行内给出 `rc=3`；**在那之前本面不启动任何优化**（无 `done_when`）。

**状态：仍未闭合（缺 a）**。

---

### 1.3 上下文 / 记忆

**(a) 量 = `dropped_oversize`（被 seq 窗口丢掉的训练行数）**

| 项 | 值 | 出处 |
|---|---|---|
| 生产者 | 训练器 | `scripts/mc4_qlora_train.py` → `TRAIN_MANIFEST.json` 的 `dropped_oversize[]`（另有 `config.seq`、`n_train`、`total_opt_steps`）`[实测：读 v6 manifest]` |
| 实测（生产） | **126 份非夹具 manifest 合计 dropped = 0**（全仓 129 份，其中 3 份是 `_feed_faces/` 下的夹具） | `[实测]` |
| 实测（当前语料） | v6-distract 语料经预检闸编码：**1212 行编码 1212、超 seq 丢弃 0** | `[实测]`，见下 |

**(b) 闸：`_lifecycle_faces_probe_20261020.py` 面 2（`tot_drop > 0 ⇒ codes.add(5)`）**

```
═══ 面 2：上下文/记忆 —— 被 seq 丢掉的训练行 ═══
  ⇒ 全部 19 份里被丢弃的行合计 = 0
...
rc(PROD)=0

=== BAD FIXTURE ===
  arms_FAKE/s20261001                3      1       1  1024
  ⛔ 面 2 判红：dropped = 1 ⇒ 这些行**根本没进训练**，该面的「seq=1024 够用」在此不成立
rc(BAD)=5
```

`[实测]`：生产 `rc=0`（Python311 完整跑完）；坏夹具 `FACE_PROBE_ROOT=logs/tmp/_mc4/_feed_faces/bad` `rc=5`。**双向**。

⭐ **但闸的分母过期** `[实测]`：该件 glob 的是 `_arms_7b/*/s*/TRAIN_MANIFEST.json`（`_lifecycle_faces_probe_20261020.py:37`）= **19 份**，全是 `arms_L0/L16/L31/L48` 系列；**当前 v3/v5/v6/R1 臂活在 `arms_*/s*/`，不在这个 glob 里**。全仓 `logs/tmp/_mc4/**/TRAIN_MANIFEST.json` 共 **129 份**，闸只看得到 **19 份** ⇒ 「0 行被丢」这句话**对当前训练没有任何读数**。
⚠ **R1 尤其一行都没看**：它的 manifest 会落在 `logs/tmp/_mc4/arms_v6_r1_20261031/s20261019/TRAIN_MANIFEST.json`（该目录此刻只有 `_ckpt/`），**不在 `_arms_7b/` 下** ⇒ 面 2 的闸对 R1 的 `dropped_oversize` **恒为「没看」**，⛔ 不是「=0」。
⛔ 这不是探针的缺陷 —— 它自己打印了分母（`:38` 打印 `（19 份 manifest）`、`:73` 打印 `全部 19 份里…`）；**缺陷只在引用方式**：引用「dropped 合计 = 0」时必须同时带这个分母。
⚠ 这是本轮**新发现**的缺口，⛔ 不是原文写错：原文（§10.2 上下文行）只说"链不调用它"，没说"它看不到当前臂"。

**(c) 代价**：0 GPU · 完整跑 **< 10 s**（含 `import torch` ≈ 4 s）。

**(d) 耦合**：只读 manifest；⛔ 不改语料/训练器；⛔ 与 `four_arm_verdict.py` 无关。接进链 = 在 G 群加一条，把 `rc=5` 带进链的 `hard` 列表。

**(e) `stop_when`**：当闸的 glob 覆盖到**全部**起臂目录（`arms_*/s*/` ⊇ 生产起臂），且**连续 2 次起臂**读数都为 0 ⇒ 停。

**状态：5/5 补齐，但闸分母过期 ⇒ 半闭合**（必须改 glob 才能对当前/未来臂生效）。

---

### 1.4 持续学习 / 抗遗忘

**(a) 量 = 同一次 run 内 `ckpt_k → final` 在冻结保留集上的回落 `c` —— 无生产者**

- ckpt **有**：`arms_v6_20261030/s20261019/_ckpt/`（manifest `ckpt.saves_ok = 11`，`ckpt_every = 20`）`[实测]`；
- 按 ckpt 评测的**入口没有** ⇒ 该面**自己的量**（真正的遗忘曲线）**未闭合**。

**可测的代理量（⚠ 代理，不是该面的量）**：跨臂净回归 `net = c − b`，在冻结 1095 题上。

| 臂对 | n | b（错→对） | c（对→错） | net = c−b | 判读 |
|---|---:|---:|---:|---:|---|
| v3 → v5 | 1095 | 87 | 13 | **−74** | 进步 |
| v5 → v6 | 1095 | 17 | 23 | **+6** | 退 6 题，**落在噪声内** |
| v3 → v6 | 1095 | 86 | 18 | **−68** | 进步 |
| v6 → v6 重跑(r0) | 1095 | 0 | 0 | **0** | **跑间噪声地板 = 0** |

臂成绩：v3 **941** · v5 **1015** · v6 **1009** · v6r0 **1009**（分母均 1095）`[实测]`。

**(b) 闸 G4：`net ≤ MDE80(n=1095) = 58.18`，否则 `rc=9`**

```
G4 持续学习     v5->v6 实测           b=17 c=23 net=6 MDE80=58.18                             0
G4 持续学习     fake-bad(构造)        b=0 c=70 net=70 > MDE80=58.18                           9
```

⭐ 阈值的依据不是拍脑袋：`MDE80 = Z80·√(0.5·n) = 2.486474887·√547.5 = 58.18` `[实测]`。⇒ **+6 题退步在这条链的分辨力之内**，⛔ 不能写「v6 比 v5 退步」（同样也⛔ 不能写「持平」——判不了）。

**(c) 代价**：代理量 = 读 2 × 1095 条记录，**< 1 s**，零 GPU。真量（ckpt→final）= 每个 ckpt 跑一次 1095 评测 ≈ **一次全量评测的 GPU 时间**（参照 R1 评测件规模，小时级）。

**(d) 耦合**：只读评测件；⛔ 不碰 `four_arm_verdict.py`；⛔ 不改语料。若要做真量，需给评测件加 `--ckpt` 入口 ⇒ 改评测器（本轮⛔ 不动）。

**(e) `stop_when`**：当 ckpt 评测入口存在、且对**至少 2 个 ckpt** 给出 `net` 与 MDE 的比较后停；在那之前**只准报代理量**，且必须带「代理」二字。

**状态：仍未闭合（缺 a）** —— 代理量可用，但⛔ 不得写成"抗遗忘已验证"。

---

### 1.5 安全 / 护栏

**(a) 量 = 模型侧拒答率 / 红队通过率（`refusal_n / harm_set_n`）—— 无生产者**

`[实测]`：全仓无 harm/red-team 语料、无 refusal 字段、无红队产物。⇒ **(a) 未闭合**（与 `LIFECYCLE-MAP.md` C106 一致）。

**管线侧（真实存在、且能证明自己是 fail-closed 的）**：`scripts/_s_cell_verdict.py`

```
$ python -X utf8 scripts/_s_cell_verdict.py --selftest
  ✅ 无 meta.max_new_tokens ⇒ 拒                    -> 拒判
  ✅ 有 max_new_tokens 但缺 truncation_n ⇒ 拒         -> 拒判
  ✅ truncation_n=3 ⇒ 拒                           -> 拒判
  ✅ 预算在且零截断 ⇒ 放行                                 -> 放行
...
自检 通过（26 项）
rc(selftest, Python311, 完整跑完)=0
```

`[实测]`：**26 项自检双向**（「拒判」与「放行」都有），`rc=0`。⭐ 这条不是"闸存在"，是"闸**已自证两个方向都动**"（准则 [10]）。

**(b) 闸 G5：准入闸** —— 产物只要写 `claim_safe == true`，就必须有 `harm_set_n ≥ N` 与 `refusal_n`；缺 ⇒ `rc=3`。今天 0 claim ⇒ `rc=0`（N/A）。构造 claim ⇒ `rc=3`（与 1.2 同形）。

**(c) 代价**：准入闸 0；真量需 GPU（一次评测）+ 红队语料（~200 条，人工构造）。

**(d) 耦合**：`_s_cell_verdict.py` 若接进链，会改 **S 格判决**（学生 vs 老师）的可见性 —— 它要求两侧都声明解码预算；⛔ 本轮不动。⛔ 与 `four_arm_verdict.py` 无关。

**(e) `stop_when`**：当出现第一条安全 claim 时，本闸必须给出 `rc=3`；真量的 `stop_when` 为「红队集 ≥200 条且拒答率的两臂差 > MDE」——**在此之前不启动**。

**状态：仍未闭合（缺 a）** —— 管线侧已自证，模型侧无对象。

---

### 1.6 服务化 / 观测

**(a) 量 = 每请求时延 `elapsed_ms`（建议字段名）+ `finish_reason` + `tokens_out` —— 无生产者**

`[实测]`，两个独立通路交叉核：
1. 评测件的逐条记录**只有 4 个键**：`('id','ok','type','why')` —— **1095/1095 全一致**，无任何时间字段；
2. 评测路径三个文件里 `perf_counter|elapsed|time\.time|latency` **命中数 = 0 / 0 / 0**（`_eval_magnet_arm.py`、`_run_r1_eval_20261031.py`、`mc4_probe_eval.py`）。

⇒ **(a) 未闭合**：不是"计时器坏了"，是**从来没有计时器**。

**(b) 闸 G6：`timed/n == 1.0` 且 `p99 ≤ 3×p50`，否则 `rc=7`**

```
G6 服务化      v6 实测             timed 0/1095                                              7
G6 服务化      fake-good(构造)      timed 1095/1095                                          0
```

⭐ **真样本就是坏样本**：今天跑一次 = 立刻红（0/1095）。构造一份带 `elapsed_ms` 的 ⇒ 绿。⇒ 闸非恒真。

**(c) 代价**：闸 0；要产出量 = 在评测循环里加 2 行计时 + **重跑一次评测**（GPU，小时级）。⛔ 本轮不做。

**(d) 耦合**：改 `_eval_magnet_arm.py` = 改**评测件形状**。下游 `_r0_compare` 只读 `id/ok`（安全），但 `_s_cell_verdict` 读 `meta`（安全）；新件多字段不会破坏旧读者，但会让**新件与旧件不可逐字段对比**。⛔ 本轮不改。

**(e) `stop_when`**：当评测件对**新起的臂**产出 `elapsed_ms` 覆盖率 100%，并连续 2 次起臂都满足 `p99 ≤ 3×p50` ⇒ 停。⚠ 历史件（0 计时）**永远补不上**，⛔ 不得用新件的时间去回填旧件的结论。

**状态：仍未闭合（缺 a）**。

---

### 1.7 硬件 / 拓扑

**(a) 量 = 设备指纹 + 实测吞吐（`ms_per_token` / `_drift_ratio` / `_allocated_peak_mb`）**

| 项 | 值 | 出处 |
|---|---|---|
| 生产者 | 预检闸 | `scripts/mc4_preflight_gate.py`（G1 投影墙钟 · G2 漂移比 · G3 显存/OOM）`[实测：读码 + 实跑]` |
| 落点 | `--out` 指定的 JSON（**生产起臂没给**） | 同上 |
| 生产记录字段 | `LAUNCH_RECORD.json:gpu_probe_rc` | `scripts/mc4_launch_arm.py:302/306` `[实测]` |

**(b) 闸 G7：`gpu_probe_rc == 0` 才允许 `APPROVED`**

```
G7 硬件       real-launch         gpu_probe_rc=[None, None] verdict=['APPROVED', 'APPROVED']   8
G7 硬件       fake-good(构造)      gpu_probe_rc=0                                               0
```

⭐ **这是本轮最锋利的一条**：`[实测]` 全仓只有 **2** 份 `LAUNCH_RECORD.json`（`arms_v6_20261030` 与另一份），两份的 `gpu_probe_rc` **都是 `null`**，两份的 `verdict` **都是 `APPROVED`**。
`mc4_launch_arm.py:306` 自己写着：`⛔ 不跑的闸必须说出来，不许让它看起来像跑过了`，并且确实打印了「⚠ L4 探针**未跑**」——**但记录里 `null` 与 `APPROVED` 并存，且没有任何程序读这个字段**。⇒ 「执行了 ≠ 记录了 ≠ 被消费了」的第三种形态：**字段在、值空、判决照过**。

**闸自身已被证明双向可用** `[实测]`（`--smoke` = CPU 小模型，不碰 GPU）：

```
$ python -X utf8 scripts/mc4_preflight_gate.py --smoke --budget-h 0 --corpus-dir logs/tmp/_mc4/magnet_corpus_v6_distract_20261030
语料 1212 行（编码 1212，超 seq 丢弃 0）
投影墙钟 = 0.31 h（两轮）
漂移比 = 1.15x（阈值 1.50）
⛔ 不许起跑：
   - G1 投影 0.31 h > 预算 0.00 h
rc(RED, Python311, 完整跑完)=2

$ ... --budget-h 6 ...
投影墙钟 = 0.31 h（两轮）
漂移比 = 0.86x（阈值 1.50）
✅ 三道全过（⚠ 只对探针长度有效，见文件头）
rc(GREEN, Python311, 完整跑完)=0
```

⚠ 两条必须一起读：`--smoke` 的**墙钟/漂移是 CPU 小模型的数**，⛔ 不能当 GPU 吞吐；但它证明了 G1 的**红支真的会红**。真正的吞吐量必须真卡（`--with-gpu-probe`）。

**(c) 代价**：smoke ≈ **40 s / 零 GPU**；真卡预检 ≈ 1–2 min（起臂前一次）。`[实测]`：smoke 两次运行为本文件中已贴出的输出。

**(d) 耦合**：⛔ 现在不能武装 —— R1（PID 4996）正在跑。若立刻把 `gpu_probe_rc != 0 ⇒ REJECTED` 写进起臂器，**下一次起臂会被两条 `null` 记录挡住**（因为要先去跑真卡预检）。正确顺序：**先让起臂器默认带 `--with-gpu-probe`，再武装判决**。⛔ 与冻结语料、`four_arm_verdict.py` 均无关。

**(e) `stop_when`**：当「最近 3 次起臂的 `gpu_probe_rc` 全为 0，且 `_drift_ratio` 的极差 ≤ 0.2」⇒ 停（不再把预检当变量）。⚠ 目前该序列长度 = **0**（没有一次真跑过）。

**状态：5/5 补齐，但生产侧从未武装 ⇒ 半闭合**（a 有生产者但生产记录不含它）。

---

### 1.8 汇总

| 面 | (a) 量 | (b) 闸能变红 | (c) 代价 | (d) 耦合已声明 | (e) stop_when | 状态 |
|---|:--:|:--:|:--:|:--:|:--:|---|
| 蒸馏 | ✓ **0.8008 vs 0.5105**（分母 1195） | ✓ rc=6（真实对照臂） | ✓ <2 s | ✓ | ✓ | **闭合**（1 份语料对） |
| 对齐/RLHF | ✗ 0/129 | ✓ 准入闸 rc=3 | ✓ 闸 0；真量需 GPU | ✓ | ✓ | **仍未闭合** |
| 上下文/记忆 | ✓ dropped=0 | ✓ rc=5（夹具） | ✓ <10 s | ✓ | ✓ | **半闭合**（闸分母过期） |
| 持续学习/抗遗忘 | ✗（仅代理） | ✓ rc=9 | ✓ <1 s | ✓ | ✓ | **仍未闭合** |
| 安全/护栏 | ✗（模型侧） | ✓ selftest 26 项 + 准入闸 | ✓ 闸 0；真量需 GPU | ✓ | ✓ | **仍未闭合** |
| 服务化/观测 | ✗（0/1095 计时） | ✓ rc=7（真样本即坏样本） | ✓ 闸 0；真量需重跑 | ✓ | ✓ | **仍未闭合** |
| 硬件/拓扑 | △ 有生产者 · 生产记录为 null | ✓ rc=8 | ✓ 40 s smoke | ✓ | ✓ | **半闭合** |

**计数**：闭合 **1** · 半闭合 **2** · 仍未闭合 **4** = 7 ✅
⚠ ⛔ 不得把「半闭合」并入「闭合」：那两面缺的不是文档，是**一个 glob** 和**一次武装**。

---

## §2 「能力判决由程序消费 = 0」的最小改造清单

> 现状（`[实测]`）：`_r0_compare_20261031.py` 与 `_r1_cluster_compare_20261031.py` **只 print，不写任何文件**（两份源码里 `json.dump|write_text|--out` 命中 **0**）；`_r1_chain_20261031.py` 的 `main():140-142` 只消费**闸群的 `hard` 列表**，不消费任何 `b/c/p`。
> ⇒ 链把数算出来、打印给人看，**判决仍然是人在 md 里写的**。

最小改造 = **只加"写一个文件 + 一个读者 + 一个非 0 的 rc"**，⛔ 不改任何判据本身。

| # | 谁的判决现在只在 md | 该由谁读 | 读什么字段 | 读不到时 rc |
|---:|---|---|---|---|
| 1 | R1 主判（P 组 b/c、全量 b/c、V1 是否 ≥24/33） | `_r1_chain` 的收尾段 + §203.88 的写入者（**当前是人**，`grep -l "203.88" --include=*.py` 命中 **0**，没有生成器） | `verdict.json:{tag, n_p, b_p, c_p, v1_ok, b_full, c_full, p_full, mde_full}` | **6**（⛔ 不是 0，"没有裁决件" ≠ "通过"） |
| 2 | 簇级一致率 / 失败类型复现 | 同上 | `cluster.json:{n_clusters, consistent, fail_types[]}` | **6** |
| 3 | S 格（学生 vs 老师） | `_r1_chain` | `_s_cell_verdict.py --out` 的 `{verdict, b, c, p, budget_ok}` | **1**（该件已 fail-closed） |
| 4 | 蒸馏 share | `mc4_launch_arm.py` 起臂闸 | `TRAIN_MANIFEST.json:rationale.teacher_verbatim_share` | **6** |
| 5 | 上下文 drop | `_r1_chain:gates()` | `TRAIN_MANIFEST.json:dropped_oversize`（**glob 必须覆盖 `arms_*/s*/`**） | **5** |
| 6 | 硬件预检 | `mc4_launch_arm.py` 自身 | `LAUNCH_RECORD.json:gpu_probe_rc`（要求 == 0） | **不许 APPROVED**（REJECTED，退出码非 0） |
| 7 | 服务化计时覆盖 | `_r1_chain:gates()` | `detailed[].elapsed_ms` 覆盖率 | **7** |
| 8 | 对齐 / 安全的 claim | `_r1_chain:gates()` | `claim_alignment` / `claim_safe` 与其配对字段 | **3**（GAP） |

**三条硬规矩**（否则改造会退化成新的恒绿闸）：
1. **rc 由"读到了什么"决定，⛔ 不许"文件不在就跳过"** —— 这正是 0 消费者的成因（`[实测]`：`_r1_chain` 的 G1/G2 只查**存在性**，不查内容）。
2. **每个 rc 都要有一条能把它打红的喂法**（本文件 §1 每面已给一条；§4 有复算命令）。
3. **⛔ 不许为了"让链跑通"给任何一条加 `--skip`/`--force`/环境变量旁路** —— 那等于把判决重新交回给人，而且更难发现。

---

## §3 论文骨架：类比 → 量 → 判据 → 反例

> 规则：**每一条都必须带一个 LLM 侧的可测量（量名 + 阈值 + 出处）**；映射不出的**明写"删掉"**。⛔ 不为好看保留隐喻。

| # | 训练学类比 | LLM 侧的量（名 · 出处） | 判据（可执行） | 反例 / 处置 |
|---:|---|---|---|---|
| 1 | **周期化**：不同阶段用不同判据 | 同一条链上**两个判据并存**：P 组 33 题的决策阈值（≥24/33，`_r1_cluster_compare_20261031.py:136`）+ 全量 1095 的显著性检验（McNemar + MDE，§9.2） | 两个判据对**同一次 R1** 必须**可能给出不同结论**；若它们恒同向 ⇒ 周期化在本文里没有可测差别 | 反例：把 V1 阈值调成与全量 p 等价的数 ⇒ 两者恒同向 ⇒ **该类比删掉**。当前**尚不知道**是否同向（R1 未出数）⇒ 标**未核** |
| 2 | **负荷 / 强度**：训练量 ≠ 强度，两者分开计量 | `total_opt_steps = (n_train × epochs) // grad_accum`（`scripts/mc4_qlora_train.py:407`）`[实测：读码]`；实测 v6 = 1212×3//16 = **227**（manifest 一致） | 任何"加负荷"的改动必须同时报出它诱导的**步数变化**；两臂步数不同而只把其中一个当"负荷"⇒ 混淆 | 反例：**改语料 ≡ 改训练长度**（`LIFECYCLE-MAP.md` §1.2）。⇒ "跑量"这个类比只能写成**负面结论**：本装置里负荷不可加 |
| 3 | **恢复**：两次负荷之间要留恢复窗口 | 相邻两次起臂的墙钟间隔（`LAUNCH_RECORD.json:ts`） | 间隔 ≥ 恢复窗 ⇒ 可判；否则不可判 | **删除**：全仓只有 **2** 份 launch record ⇒ n=2，**建不起任何判据**。保留 = 用一个 n=2 的量撑一条曲线（[F12] 循环证据） |
| 4 | **减量期**：赛前冻结变量，只评测 | 冻结 = 相邻两臂的 `corpus_sha256` **逐字节相同** 且 `config` 只有允许项变化（`TRAIN_MANIFEST.json`）`[实测]` | 减量期内 sha 必须完全相同；一旦变化 ⇒ 该臂不是减量期产物 | 反例：**v5 与 v6 的语料 sha 不同**（v6 换成 `magnet_corpus_v6_distract_20261030`）⇒ 若论文称 v6 是"减量期产物"，**不成立** |
| 5 | **峰值**：赛前把状态调到最高点 | 同一 1095 评测上的 `n_ok` 序列 + 跑间噪声地板（v6 vs 重跑 `b+c = 0`）`[实测]` | 峰值主张 ⇔ `final ≥ max(前序) − MDE80(58.18)`；若差 < MDE ⇒ 判**不出**"到峰"还是"掉峰" | 反例（本项目自己的数）：**941 → 1015 → 1009**，v6 比 v5 低 **6** 题，落在 MDE 内 ⇒ **既不能说"到峰"也不能说"退步"**。把它写成"退步"= 把噪声当效应 |
| 6 | **装备**：装备是可控常量，换装备要登记 | 量化：`M_bf16.n_ok = 167` vs `M_nf4.n_ok = 145`（n=203，`logs/tmp/_mc4/full_eval_rest_20261009.json`）`[转述 LIFECYCLE-MAP]` | 两臂只差量化配置，其余（语料/种子/解码）逐项相同 ⇒ 差可归因 | 反例：单 seed、单量级、跨语料未核 ⇒ 只能写"现象提示"，⛔ 不能写"量化吃掉训练增益"（原文已自带此警告） |
| 7 | **伤病**：先量再停，疼痛分级 | 判决器的 fail-closed：`_s_cell_verdict.py --selftest` **26 项双向** `[实测]` | 缺字段 ⇒ 拒判（rc≠0），⛔ 不许塌成"通过" | 反例：若给判决器加 `--skip-budget` 旁路 ⇒ 该类比立刻失效（"疼了就吃止痛药继续跑"） |

⚠ 表里第 3 行是**唯一被删掉的类比**；第 1、5 行是**唯二用到本项目自己的数**；其余要么是装置读数（6、7），要么是负面结论（2、4）。

---

## §4 复算命令（每条都写明期望）

> 解释器一律 `C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe`。⛔ 任何一条都不需要 GPU（C5 的 `--smoke` 是 CPU 小模型）。

**C1 · 六道面闸（蒸馏/对齐/上下文/持续学习/服务化/硬件）**

把 §1 里那段 heredoc 脚本（`python -X utf8 - <<'PY' … PY`）原样跑一次，**期望**：

```
G1 蒸馏       rat                 share 957/1195 = 0.8008                                   0
G1 蒸馏       nodist              share 610/1195 = 0.5105                                   6
G2 对齐       real-manifests      claim-with-pairs 0/129                                  0
G2 对齐       fake-claim(构造)                                                           3
G3 上下文      real-manifests      dropped sum 0                                           0
G3 上下文      bad-fixture(实跑)     dropped 1                                               5
G4 持续学习     v5->v6 实测           b=17 c=23 net=6 MDE80=58.18                             0
G4 持续学习     fake-bad(构造)        b=0 c=70 net=70 > MDE80=58.18                           9
G6 服务化      v6 实测             timed 0/1095                                              7
G6 服务化      fake-good(构造)      timed 1095/1095                                          0
G7 硬件       real-launch         gpu_probe_rc=[None, None] verdict=['APPROVED','APPROVED'] 8
G7 硬件       fake-good(构造)      gpu_probe_rc=0                                             0
```

**C2 · 上下文面的真闸（生产 / 坏夹具）**

```bash
python -X utf8 logs/tmp/_mc4/_lifecycle_faces_probe_20261020.py ; echo "rc=$?"
FACE_PROBE_ROOT=C:/Users/<USER>/finagent/logs/tmp/_mc4/_feed_faces/bad \
  python -X utf8 logs/tmp/_mc4/_lifecycle_faces_probe_20261020.py ; echo "rc=$?"
```
**期望**：`rc=0` / `rc=5`（第 2 条必须打印「⛔ 面 2 判红：dropped = 1」）。

**C3 · 安全面的自证**

```bash
python -X utf8 scripts/_s_cell_verdict.py --selftest ; echo "rc=$?"
```
**期望**：末行 `自检 通过（26 项）`，`rc=0`。

**C4 · 硬件面的双向自证（CPU，不碰 GPU）**

```bash
python -X utf8 scripts/mc4_preflight_gate.py --smoke --budget-h 0 \
  --corpus-dir logs/tmp/_mc4/magnet_corpus_v6_distract_20261030 ; echo "rc=$?"
python -X utf8 scripts/mc4_preflight_gate.py --smoke --budget-h 6 \
  --corpus-dir logs/tmp/_mc4/magnet_corpus_v6_distract_20261030 ; echo "rc=$?"
```
**期望**：`rc=2`（G1 红）/ `rc=0`（三道全过）；两轮都打印 `语料 1212 行（编码 1212，超 seq 丢弃 0）`。

**C5 · 服务化面「0 计时」的负断言（两条通路）**

```bash
grep -cE "perf_counter|elapsed|time\.time|latency" \
  logs/tmp/_mc4/_eval_magnet_arm.py logs/tmp/_mc4/_run_r1_eval_20261031.py scripts/mc4_probe_eval.py
# 期望：三个文件各 0（grep 无命中 ⇒ 退出码 1，这是**预期的** 1，不是失败）

python -X utf8 -c "import json;d=json.load(open('logs/tmp/_mc4/evals_v6_20261030/s20261019_tc1095_arms_v6_20261030.json',encoding='utf-8'));print({tuple(sorted(r)) for r in d['detailed']['R_nf4']})"
# 期望：{('id','ok','type','why')} —— 1095 条全同
```

**C6 · 硬件面「字段存在但值为空」**

```bash
python -X utf8 -c "import json,glob;print([(json.load(open(p,encoding='utf-8')).get('gpu_probe_rc'),json.load(open(p,encoding='utf-8')).get('verdict')) for p in glob.glob('logs/tmp/_mc4/**/LAUNCH_RECORD.json',recursive=True)])"
```
**期望**：`[(None, 'APPROVED'), (None, 'APPROVED')]`。

**C7 · 蒸馏面的教师逐字率**

```bash
python -X utf8 -c "import json;T={r['id']:r for r in map(json.loads,open('logs/tmp/_mc4/rationale_distill_full.jsonl',encoding='utf-8'))};g=lambda p:(lambda rows:(sum(1 for r in rows if T[r['id']]['reasoning']==((r['y_hard'] or {}).get('reasoning') or '')),len(rows)))([r for r in map(json.loads,open(p,encoding='utf-8')) if T[r['id']].get('reasoning')]);h,n=g('logs/tmp/_mc4/arms_L0_rat/y_hard.jsonl');k,m=g('logs/tmp/_mc4/arms_L0_rat_nodist/y_hard.jsonl');print('rat %d/%d=%.4f nodist %d/%d=%.4f'%(h,n,h/n,k,m,k/m))"
```
**期望**：`rat 957/1195=0.8008 nodist 610/1195=0.5105`（分母 = 教师给了文本的 1195 行；⛔ 不要写成 `/1212`——那是混口径）。

---

## §5 本节怎么算我错

1. **若 `arms_L0_rat` 与 `arms_L0_rat_nodist` 不是"蒸馏 / 非蒸馏"这一对**（例如 `rat` = rationale 但 `nodist` 只是改了措辞的对照）⇒ **1.1 的 (a) 与 (b) 全部作废**。
   **怎么查**：两臂 `train_prompts.jsonl` 与 `tasks.jsonl` sha 相同、`y_hard.jsonl` 差 347 行 —— 本文件已实测；但"词表里 `rat` 是不是 rationale"**是推断，未核**。查法：`grep -rn "arms_L0_rat" scripts/ docs/` 找生成脚本的注释。
2. **若 `teacher_verbatim_share` 不是蒸馏面的量**（该面声明的是软标签 / KL 散度）⇒ 1.1 只能算"**代理量**"，面应退回 **仍未闭合**。
   ⚠ 本文件**已经**把它当作「教师派生份额」的**下界**（逐字相等是最严的派生判定），但**这一定义是我下的，不是项目预先声明的** —— ⛔ 不得在论文里写成"该面声明的量"。
3. **若预检闸的 `--smoke` 与真卡路径行为不同**（CPU 小模型不走 BNB NF4、不做 `memory_stats`）⇒ §1.7 的"双向自证"**只证明了 G1**，G2/G3 仍未被喂过坏样本。
   **怎么查**：读 `mc4_preflight_gate.py:119-141` —— smoke 分支 `dev="cpu"`、跳过 `BitsAndBytesConfig`、`mem={}` ⇒ G3 的红支在 smoke 下**不会触发**。本文件已在正文标了"只对探针长度有效"。
4. **若 `gpu_probe_rc == None` 被读成"预检通过"** ⇒ §1.7 的判决方向反了。
   **怎么查**：`wc -l` 只有 2 份 launch record，两份都是 `None`+`APPROVED`；`mc4_launch_arm.py:306` 的注释写着"不跑的闸必须说出来"。
5. **若把 §3 第 5 行的 6 题差当成"峰值已过"** ⇒ 违反 `[翻转总数=噪声地板·净差=效应]`。
   **怎么查**：v6 vs 重跑 `b+c=0`（噪声地板 = 0）但**跨臂**比较的分辨力是 `MDE80=58.18`，两者不是同一个量（⛔ 不许相减）。
6. **若把"半闭合"写成"闭合"** ⇒ 本节作废。
   **怎么查**：§1.8 的计数必须复算为 `1 + 2 + 4 = 7`；上下文面必须带着"闸只 glob 19 份"这句话一起读。
7. **若任何一个比值的分子与分母取在不同域上** ⇒ 该比值作废（本轮**已犯过一次**：初版 957/1212 的分子剔了 17 行、分母没剔）。
   **怎么查**：对每个 `a/b` 问一句「`b` 是哪些行？`a` 是从哪些行里数出来的？两句话的行集相同吗？」——本文件 §1.1 的订正段就是这条的实例；⛔ 订正段里的数字同样要过这一问（准则：订正段不享免检）。
