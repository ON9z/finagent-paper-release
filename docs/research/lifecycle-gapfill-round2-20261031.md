# 生命周期七面 · 第二轮：判决进程序消费 / 硬件 null / 遗忘预注册

> 日期 2026-10-31 · 零 GPU · 只读既有产物 · ⛔ 未改 `_ablation_readout_20261031.py` / `_posp_readout_20261031.py`（收尾链 PID 17888 正在等它们）
> 上一轮：`docs/research/lifecycle-gapfill-20261031.md`（§1 七面契约 · §2 改造清单 · §3 论文骨架）
> 本轮新增产物：`scripts/mc4_verdict_io.py`（写 + 读）· `logs/tmp/_mc4/_serving_guard_readout_20261031.py` · `logs/tmp/_mc4/_verdicts_20261031/*.json`

---

## §0 一句话

**「判决由程序消费 = 0」的缺口不在那个 rc，而在没人读 JSON**：被收尾链调用的两个读数器都把判定写进了 `.readout.json`（它们的 rc 是有预注册的：只承载「前置缺失 / 自证失败」），而 `_r1_chain_20261031.py:184-186` **只打印 rc、一个字段都没读**。本轮加了一个**读者**（`check`），它读判决件、读那两个读数器的 `.readout.json`、读 `LAUNCH_RECORD.json`，并且**在每一处该红的地方真的返回非 0**（selftest 14/14 双向，§1.3）。

---

## §1 ① 把「判决由程序消费」从 0 做到 9 面

### 1.1 ⚠ 订正（team-lead 2026-10-31 裁决）：那两处「rc 恒 0」**不是缺陷，是预注册的设计**

| 件 | 写文件吗 | rc 的职责（逐字） | 判定写在哪 |
|---|---|---|---|
| `_ablation_readout_20261031.py` | **写**（`o.write_text`） | `:146` `return 0 if floor_ok else 0   # 地板未立住仍 rc=0，但判定已写 UNJUDGED（⛔ 不隐藏）` | JSON 的 `gate2_noise_floor_ok` + 每臂 `verdict` |
| `_posp_readout_20261031.py` | **写**（`.readout.json`） | `:157-159` c1 不过 ⇒ `die(4, "⛔ c1 未复现 26/26 —— 仪器变了，本探针作废")`；`:160` `return 0` | JSON 的 `gates.floor_ok` + 每格 `verdict` |
| `_r0_compare_20261031.py` / `_r1_cluster_compare_20261031.py` | **不写** | — | 只 print（上一轮已核） |

⛔ **撤回我上一版写的「恒 0 是缺陷」这条主张**：这两处都有**预注册的自证行**（`_selftest_ablation_readout_20261031.py:11` 的 S3 行逐字：「`rc=0`，但**所有非 A0 臂 = UNJUDGED**（地板未立住）」）。
本仓的口径是：**rc 只承载「前置缺失 / 自证失败」，判定写在 JSON 里**。⇒ 我把「设计如此」读成了缺陷 —— 这是今天第 **3** 次同形状的错（前两次：`C-M9` 的 `_decode_sweep`、`_lifecycle_faces_probe` 的 `_arms_7b` 分母）。

⭐ **真正的缺口在别处（准则 09）**：`logs/tmp/_mc4/_r1_chain_20261031.py:184-186` 逐字
`rc = run(name, cmd)` / `if rc != 0:` / `say(f"[{name}] ⚠ 非零（读数脚本 rc=4 表示闸红 —— 那是**结论**，不是崩溃）")`
⇒ 链**只打印 rc，一处都没读 `.readout.json` 里的 `floor_ok` / `UNJUDGED`**。那两个读数量的判决因此**零自动消费者**。
⛔ **本轮不改 `_r1_chain_20261031.py`**（PID 17888 正在跑它，准则 14）—— 排队到链退出后的第一件事。

### 1.2 九个判决件（8 行 → 对齐/安全拆成两件）

产物目录：`logs/tmp/_mc4/_verdicts_20261031/`。每份含 `verdict · rc · denominator · quantities · ts · note`（**分母与时刻是必填**，⛔ 不许只有判词）。

| 面 | 文件 | 本轮实测读数 | 读者码 |
|---|---|---|---|
| R1 主判 | `r1main.json` | **不存在**（R1 还在 opt_step 200/227） | **6** |
| 簇级一致率 | `cluster.json` | **不存在** | **6** |
| S 格 | `scell.json` | **不存在**（要老师腿产物） | **6** |
| 蒸馏 share | `dist.json` | **0.8008**（957/1195）≥ 0.70 ⇒ PASS | 0 |
| 上下文 drop | `ctx.json` | 探针 glob **19** 份 / 全仓 **129** 份 ⇒ UNJUDGED | **5** |
| 服务化 | `serving.json` | 长度 1095/1095 · **时延 0/1095** ⇒ PARTIAL | **7** |
| 硬件预检 | `hw.json` | 两份记录 `gpu_probe_rc=None` 且 `verdict=APPROVED` ⇒ REJECTED | **8** |
| 对齐/RLHF | `align.json` | 偏好对 **0** ⇒ NO_PRECONDITION | **3** |
| 护栏（契约层） | `guard.json` | 解析 0 · args 0 · 工具 0 · 枚举 0/50 · symbol 0/48 · **覆盖 98/959 = 10.2% < 下界 50%** ⇒ PARTIAL | **7** |

**读者的返回码 = 固定面序里第一个非 0 的那个**（⛔ 不取 max，因为码不是序数）：

```
$ python -X utf8 scripts/mc4_verdict_io.py check
面              码  说明
r1main         6  缺件（判决文件不存在）
cluster        6  缺件（判决文件不存在）
scell          6  缺件（判决文件不存在）
dist           0  通过
ctx            5  判不了（UNJUDGED）⇒ ⛔ 不许当通过
serving        7  量不完整（PARTIAL）⇒ ⛔ 不许当通过
hw             8  生产者自报 rc=8（verdict=REJECTED）
align          3  前置缺失（NO_PRECONDITION）
guard          7  量不完整（PARTIAL）⇒ ⛔ 不许当通过

[reader] 9 面 · 首个非 0 = 6 ⇒ rc=6
rc(CHECK-ALL, Python311, 完整跑完)=6
```

⭐ **这个 6 就是本轮的答案**：R1 的判决**还没有任何程序可读的落点**，所以链在读不到裁决件时返回 6 —— ⛔ 不是 0。

### 1.3 喂靶：双向，逐面各一脚

`python -X utf8 scripts/mc4_verdict_io.py selftest`（**Python311，完整跑完**）：

```
[S0] 全绿件 ⇒ rc=0（期望 0）
[S9] 目录不存在 ⇒ 首个非 0 = 6（期望 6）

用例                             期望   实得
S0 good                         0    0 ✓
S1 r1main 缺件                    6    6 ✓
S2 ctx UNJUDGED                 5    5 ✓
S3 serving 覆盖 0                 7    7 ✓
S4 align 前置缺                    3    3 ✓
S5 hw null+APPROVED             8    8 ✓
S6 hw 真 rc=0（应绿）                0    0 ✓
S6b 新标签 APPROVED_NO_PROBE       8    8 ✓
S7 dist 0.51 写 PASS             5    5 ✓
S8 retention b−c=70 写 PASS      9    9 ✓
S10 ingest 地板红                  5    5 ✓
S11 ingest 两者绿                  0    0 ✓
S12 ingest 文件缺                  6    6 ✓
S9 目录不存在                        6    6 ✓

[selftest] PASS 14/14
rc(SELFTEST, Python311, 完整跑完)=0
```

- **绿的一面**有两个（S0 全绿件、S6 真 rc=0）⇒ 读者不是恒红；
- **红的方向**覆盖 3/5/6/7/8/9 六个码 ⇒ 读者不是恒绿；
- **入口条件不成立**（S9 整个目录不存在）也变红 ⇒ ⛔「没跑」不被读成「通过」。

### 1.4 并存：⛔ 没改那两个件，也能读它们的产物

| 证明 | 做法 | 结果 |
|---|---|---|
| 没改源码 | 本轮所有写操作列在 §5；这两个件**不在其中** | ✅ |
| 它们自己还能跑 | `python -X utf8 logs/tmp/_mc4/_posp_readout_20261031.py --selftest` | `PASS 4/4` · `rc=0` |
| 读者能吃它们的产物 | `ingest --ablation P --posp Q` 读 `gate1_a0_set_equal / gate2_noise_floor_ok` 与 `gates.c1_all_pass / floor_ok` | S10 红 5 · S11 绿 0 · S12 缺件 6 |

⚠ **诚实边界**：`ingest` 的 S10–S12 喂的是**按这两个件 `out` 字典逐字构造的合成件**（它们真实产物的那份依赖 R1 评测，**今天还不存在**）。
⇒ 本节能声明的只是「**读者与它们的产物 schema 对齐**」，⛔ 不是「已在它们的真实产物上跑过」。真实用例 = 收尾链产出后跑一次 `ingest`。

---

## §2 ② 硬件面：`gpu_probe_rc = null` 却 `verdict = APPROVED`

### 2.1 谁写的（逐字）

`scripts/mc4_launch_arm.py`：

修改**前**（`:302-315`，行号已按修改前计）：

```
302:        rec["gpu_probe_rc"] = r.returncode          ← 只有给了 --with-gpu-probe 才走到
303:    else:
304:        # ⛔ 不跑的闸必须**说出来**，不许让它看起来像跑过了
305:        print("⚠ L4 探针**未跑**（没给 --with-gpu-probe）⇒ 本闸只做了墙钟投影，⛔ 不保证不 OOM/不漂")
306:        rec["gpu_probe_rc"] = None
...
309:        rec["verdict"] = "REJECTED"
315:    rec["verdict"] = "APPROVED"
```

⇒ `null` 是**有意**写下的（这条注释本身是对的）。缺的是**下游的区分**：`null` 与 `rc=0` 最终都写成同一个 `APPROVED`。⇒ 已按 §2.3 的批准写法修掉（改后行号：`:307` `verdict_note`，`:317-319` 条件判词）。

### 2.2 谁该读 / 谁在读

按**文件**点数（⛔ 不报一个会随本轮改动漂移的全局 grep 计数）：

| 角色 | 位置 |
|---|---|
| 写进 `LAUNCH_RECORD.json` | `mc4_launch_arm.py:302`（真 rc）/ `:306`（`None`） |
| 读那份记录 | `mc4_verdict_io.py:184`（`check-launch`）/ `:246`（`emit-real`） |
| 读自己刚写的值（判词分流） | `mc4_launch_arm.py:317` |
| **在自动通路上** | **0**（没有链调用上面任何一处） |

⚠ 我上一版写的「读者 0 处」**是错的**：本轮我自己就加了读者，下一个读者按字面就能把它推翻（准则 [07]：否定结论要换通路复核）。正确说法只有上表，而且必须带「自动通路 = 0」这一行 —— 那才是真正的缺口。

⚠ **而且比「没读」更糟的一件事**：R1 **根本没有 `LAUNCH_RECORD.json`**。它的进程命令行逐字是

```
python.exe -X utf8 scripts/mc4_qlora_train.py --corpus logs/tmp/_mc4/magnet_corpus_v6_distract_20261030
  --out logs/tmp/_mc4/arms_v6_r1_20261031/s20261019 --config full --seed 20261019 --base 7b --epochs 3
```

—— **绕过了 `mc4_launch_arm.py`**，所以 L1/L4 闸对 R1 **一次都没跑过**。
⇒ 即使今天把 `null ⇒ REJECTED` 武装进起臂器，**R1 这一路仍然看不见**。这是准则 [09]（接线 ≠ 生效）的现行实例：**闸装 A 门，实际走 B 门**。

### 2.3 ✅ 已施加的写法（我原来的 `fails.append` 方案被驳回）

⛔ **被驳回的方案**：在 `:306` 后加 `fails.append(...)`。驳回理由成立：那三行在 **`else`（没给 `--with-gpu-probe`）** 分支里，加进去会让**每一条合法的无探针起臂都变成 REJECTED** ⇒ 造出一道**每次都红**的闸，然后它会被绕过（准则 18/21）。

✅ **已施加（team-lead 批准）**，`scripts/mc4_launch_arm.py`：

```python
     else:
         print("⚠ L4 探针**未跑**（没给 --with-gpu-probe）⇒ ...")
         rec["gpu_probe_rc"] = None
+        rec["verdict_note"] = "NO_HW_PROBE"   # ← null 有自己的名字，⛔ 不许被读成「探针跑过且绿」
...
-    rec["verdict"] = "APPROVED"
+    # ⭐ 两值都算「通过」，但 null 必须有自己的名字：`APPROVED` 只能表示「探针真跑过且 rc=0」
+    _g = rec.get("gpu_probe_rc")
+    rec["verdict"] = ("APPROVED" if (isinstance(_g, int) and not isinstance(_g, bool))
+                      else "APPROVED_NO_PROBE")
```

- 判词**不改任何行为**：两值都继续起臂；变的只是**记录里不再有歧义**；
- `python -c "import ast; ast.parse(...)"` ⇒ `AST OK`（完整跑完）；
- ⚠ 只覆盖 A 门。B 门（直接调 `mc4_qlora_train.py`）仍然没有 `LAUNCH_RECORD` —— 那要改训练器，R1 在跑，不做。

### 2.4 读者与喂靶（已施加·只读）

`scripts/mc4_verdict_io.py check-launch`（**Python311，完整跑完**）：

```
$ ... check-launch                       # 真实的两份记录
...arms_v6_20261030/s20261019/LAUNCH_RECORD.json  rc=8  gpu_probe_rc=None ⇒ 预检没跑过，⛔ 不许 APPROVED
...arms_d2_20261029/s20261019/LAUNCH_RECORD.json  rc=8  gpu_probe_rc=None ⇒ 预检没跑过，⛔ 不许 APPROVED
[launch-gate] 2 份记录 · 首个非 0 = 8 ⇒ rc=8
rc(LAUNCH-REAL, Python311, 完整跑完)=8

$ ... check-launch --record .../_selftest_verdicts_20261031/launch_good.json   # 构造的「真跑过」
...launch_good.json   rc=0  预检真跑过且 rc=0
[launch-gate] 1 份记录 · 首个非 0 = 0 ⇒ rc=0
rc(LAUNCH-GOOD, Python311, 完整跑完)=0
```

⚠ **这个读者现在没有任何东西调用它。** 它和 §1 的 `check` 一样，**存在 ≠ 已接线**：要真正闭合，得把它挂进收尾链（下一轮或 team-lead 指定）。

### 2.5 三例喂靶（team-lead 指定·⛔ 不许只跑绿的那例）

`logs/tmp/_mc4/_feed_launch_hw_20261031.py` —— 喂的是**真的 `main()`**（只把 `mc4_preflight_gate.py` 那一次子进程换成伪造 rc，L1/L1b/L3/L5 照跑；零 GPU）：

```
例        期望判词                 实得判词                 gpu_probe_rc  note           main rc L4 行
A none   APPROVED_NO_PROBE    APPROVED_NO_PROBE    None          NO_HW_PROBE    0       有      ✓
B rc=0   APPROVED             APPROVED             0             <缺>            0       无      ✓
C rc=3   REJECTED             <dry-run 不打印记录>      '<缺>'         <缺>            2       有      ✓

[fail-line] - L4 预检探针 rc=3

[feed] PASS 3/3
rc(FEED, Python311, 完整跑完)=0
```

- **A**：`verdict_note=NO_HW_PROBE` 真的落进了记录，判词变成 `APPROVED_NO_PROBE`；A 例的「L4 行」是那句**诚实的未跑警告**，不是失败。
- **B**：真 rc=0 ⇒ 仍是 `APPROVED`，且**没有** `verdict_note`。
- **C**：`fails` 里逐字 `L4 预检探针 rc=3`，`main()` 返回 **2**。
  ⚠ 被拒分支**不打印记录**（`_die` 只拿到 `fails`），所以 C 例的判词列观测不到；`verdict="REJECTED"` 在同分支 `:310` 无条件写死，中间没有其它读。
- ⛔ **这个新标签不许变成新的绿灯口**：读者 `check_face("hw")` 对 `APPROVED_NO_PROBE` **返回 8**（selftest S6b）。否则「给 null 起个名字」就等于「让硬件面变绿」—— 守卫被它自己的改名满足（准则 [闸自满足]）。

---

## §3 ③ 持续学习/抗遗忘：预注册（⛔ 不起 GPU）

### 3.1 先把前提量清：「11 次保存」**不是**「11 份 ckpt」

| 项 | 读数 | 出处 |
|---|---|---|
| v6 的保存次数 | **11**（opt_step 20,40,…,220） | `arms_v6_20261030/s20261019/train.log` 11 行 `💾 ckpt`；`TRAIN_MANIFEST.ckpt.saves_ok = 11`, `saves_failed = 0` |
| 盘上还活着的中间 ckpt | **0** | `_ckpt/` 里只有 `STATE.json`（`opt_step: 220`）+ 一份 `adapter_model.safetensors` |
| 为什么 | `_save_ckpt` **原地覆盖** | `scripts/mc4_qlora_train.py:228-235`：`dst.rename(old)` → `tmp.rename(dst)` → `shutil.rmtree(old)` |
| ⇒ 今天能构成的同 run 端点对 | **opt220 → final**（227+1 步，**相距 7 步**） | 同上 |

⇒ **「ckpt → final 的遗忘」在 v6 上事后不可测**（不是没跑，是**中间件被删了**）。这不是缺陷：`_save_ckpt` 的 docstring 是「断电最多损失一步数」，⛔ 不是「保留完整训练轨迹」。**要测遗忘，就得改保留策略或换一次新 run。**

### 3.2 量什么（今天定死）

| 项 | 预注册值 | 依据 |
|---|---|---|
| 题集 | `logs/holdout/tc1095_run_20261026/tasks.jsonl` · **n = 1095**（冻结） | v3/v5/v6/aa/r0 五份评测 id 集合两两相等（已核） |
| 口径 | 配对逐题：`b = ckpt 对 & final 错`，`c = ckpt 错 & final 对` | 与 V1/全量判决同口径 |
| 主量 | **净回归 `b − c`**（正数 = 遗忘） | 与「抗遗忘」同向 |
| 判据 | `b − c ≥ MDE_final` ⇒ **判「有遗忘」**；否则 ⇒ `NO_EVIDENCE_WITHIN_MDE` | ⛔ 不许写「无遗忘」（不显著 ≠ 无效应） |
| MDE 的来源 · **单位** | `MDE80 = 2.486474887 · √(π · n)`，`Z80 = 2.486474887`；**本表全部以「题数」为单位** | ⚠ 生产者 `power_check`（`mc4_launch_arm.py:111-140`）返回的 `mde` 是**比率** `Z·√(π/n)`。两者代数恒等（乘 n 即互换），但**同名不同量纲** —— 差 1095 倍的错读起来完全不异常 |
| π 预注册值 | **π_pre = 40/1095 = 0.036530**（v5→v6 的实测翻转率：b=23 c=17） | 现存**最接近同源**的一对模型（同 seed、同题集、仅语料/版本不同） |
| **MDE80_pre** | `2.486474887 · √40 = ` **15.73** | 实算 |
| 保守上界 | π=0.5 ⇒ **58.18 题**（跨臂对照的 \|b−c\| = 68 / 125 已在它之外） | 实算 |
| 组合规则 | `MDE_final = max(MDE80(π_pre), MDE80(π_obs))`；`π_obs = (b+c)/1095` | ⭐ **规则今天写死**：只允许往保守方向动，⛔ 不允许事后挑一个较小的 |

**为什么不用 π=0.5 当主值**：`v6 → v6 重跑` 实测 `b=c=0`（同 adapter、greedy）⇒ 该评测在**同一权重**上确定性；用 π=0.5 会把检出线下限抬到 58.18，比任何已知的跨臂效应都粗，等于自建一台假阴性机器。
**为什么不用 π=0**：π=0 会让 MDE=0，任何 1 题翻转都「显著」——那是另一台假阳性机器。

### 3.3 需要多少算力（全部实测折算，⛔ 不外推）

| 路线 | 训练 | 评测 | 合计 | 磁盘 |
|---|---|---|---|---|
| **R1 pilot（免费）**：`_ckpt/opt220` → `final` | **0**（R1 已在跑） | 2 × **43.0 min** = 1.43 h | **1.43 h** | 161.5 MB |
| **完整曲线（新 run）**：opt 20/100/180/220 + final 各评一次 | 227 步 = **4.33 h**（v6 实测 15,595 s） | 5 × 43.0 min = 3.58 h | **7.91 h** | 0.81 GB |

- 单次 1095 评测墙钟 43.0 min：v6 `TRAIN_MANIFEST.finished_at = 00:42:18` → 评测件 `finished_at = 01:25:16`；
- ⚠ **R1 pilot 只有 7 步跨度** ⇒ 它在设计上**几乎不可能**测出差异。它的作用不是出曲线，是**验证管道**（快照—评测—配对—判决四步能走完）与拿一次真实 `π_obs`。
- ⛔ **不许在 R1 跑的时候去 copy 它的 `_ckpt/`**：Windows 上对正被 rename 的目录持句柄，可能让第 220 步的保存失败（训练器对保存失败是**吞掉继续**，⇒ 丢了也不会报）。正确时点 = **R1 收尾之后**（那时 `_ckpt` 里就是 opt220，final 在 run 根目录）。

### 3.4 `stop_when`（⛔ 无 `done_when`）

1. **阳性停**：任一 `ckpt → final` 对的 `b − c ≥ MDE_final` ⇒ 停（遗忘已成立，转入处置线，**不再加采样**）。
2. **阴性停**：连续 **3** 对 `|b − c| < MDE_final`，且这 3 个 `MDE_final` 的极差 ≤ 2 ⇒ 停（曲线在噪声内是平的）。
3. **预算/不可判停**：GPU 预算 < **7.91 h**（新 run 路线），或 R1 pilot 的 `π_obs ≥ 0.183`（⇒ `MDE_final ≥ 35.20`，7 步端点对**结构上不可判**）⇒ 停。

### 3.5 「若量出来是 0，说明什么」——三选一，⛔ 不许合并

| 解释 | 判别方式 | 结论怎么写 |
|---|---|---|
| ① 真的没遗忘 | `π_obs` 小（≤ 40/1095）且 3 点曲线都平 | `NO_EVIDENCE_WITHIN_MDE(π_obs)` —— **只否定「大于 MDE 的遗忘」** |
| ② 端点离得太近 | 该对只差 7 步（R1 pilot）或 20 步 | 「该端点对**不可判**遗忘」，⛔ 不是「没有遗忘」 |
| ③ 量具看不见 | 正对照失败：用 **v3→v6** 喂同一量具 | 若 v3→v6 的 `\|b−c\| = 68 ≥ MDE 25.36` 都测不出 ⇒ **量具坏了**，先修量具 |

⭐ **正对照今天已经有读数**（不需要 GPU，**符号一律按 §3.2 的主量 `b − c` 写**）：

| 对 | b（前对后错） | c（前错后对） | **b − c**（唯一的主量；正 = 遗忘） | churn（**b + c**，是**和**不是差） | MDE80（题数） | 读法 |
|---|---:|---:|---:|---:|---:|---|
| v3 → v6 | 18 | 86 | **−68** | 104 | 25.36 | \|b−c\| = 68 ≥ MDE ⇒ 量具能分辨该量级；**符号为负 = 改进方向** |
| aa → v6 | 15 | 140 | **−125** | 155 | 30.96 | \|b−c\| = 125 ≥ MDE ⇒ 同上一行，量级更大 |
| v6 → v6 重跑 | 0 | 0 | **0** | 0 | 0（π=0） | 同权重上确定性 |

⚠ **这条符号我上一版写反了**：我写「净增 +68」，而主量是 `b − c`（正 = 遗忘）⇒ 正确读数是 **−68**。若下一个读者把「改进 68」填进主量槽，会得到 `+68 ≥ 25.36` ⇒ **判「有遗忘」** —— 每个数都对，结论完全相反。

### 3.6 今天已经定死、事后不许改的清单

`n=1095` · `π_pre=0.036530` · `MDE80_pre=15.73 题` · `MDE_final=max(·,·)` · 判据 `b−c ≥ MDE_final`（**b−c，正 = 遗忘**）· 评测预算 `max_new_tokens=4096`（v6 已用，`truncation_n=0`）· `stop_when` 三条。

**端点集按路线打标（⛔ 不许混用）**：

| 路线 | 端点集 | 能触发哪条 `stop_when` |
|---|---|---|
| **R1 pilot**（免费，盘上只有这两个） | `{opt220, final}` —— **2 点、1 对、相距 7 步** | 只能触发**阳性停**或**不可判停**；⭐ **阴性停对它结构上不可达**（要「连续 3 对」） |
| **新 run**（7.91 h） | `{opt20, opt100, opt180, opt220, final}` —— 5 点、4 对 | 三条都可触发 |

⚠ 上一版把 5 端点写成「今天已经定死」，而今天盘上只有 2 个 ⇒ **那是两条路线，不是一条**。R1 pilot 的结论只能写成「该端点对不可判 / 阳性」，⛔ 不能写成「曲线是平的」。

---

## §4 第三轮（自启）：对齐 / 安全 / 服务化

### 4.1 服务化：**从「0/1095 计时」变成「有长度、无时延」**

`logs/tmp/_mc4/_raw/s20261019_tc1095_arms_v6_20261030/details_raw.jsonl`（1095 行，每行含 `n_new`、`trunc`）：

```
[serving] n_new 1095/1095 · latency 0/1095 · trunc 0 · p50=20 p95=29 max=37
```

| 项 | 值 | 判据 | 码 |
|---|---|---|---|
| 输出长度覆盖 | **1095/1095** | < 1095 ⇒ 红 | — |
| 输出长度 | p50 **20** · p95 **29** · max **37** · 合计 23,340 tok | — | — |
| 截断 | **0/1095** | > 0 ⇒ 红 4 | 0 |
| **时延** | **0/1095** | 0 覆盖 ⇒ **PARTIAL，⛔ 不判 PASS** | **7** |

⇒ **服务化面 = 半闭合**（上一轮判「仍未闭合」，因为当时只查了 `elapsed_ms` 字段；本轮发现 raw 里**有**输出长度）。缺的仍然只有一件事：**一次带计时的评测**。

### 4.2 护栏（契约层）：违规 0，但**覆盖面 10.2% < 预注册下界 50% ⇒ PARTIAL**

```
[guard]   parse_fail=0 args_bad=0 tool_bad=0 enum 0/50 symbol 0/48 · 覆盖 98/959 带契约题（总 1095）
⇒ guard.json: verdict=PARTIAL rc=7  note="违规 0 但覆盖 98/959 = 10.2% < 下界 50%"
```

⭐ **下界是预注册的常数 `COVERAGE_FLOOR = 0.50`**：一个「数出来的」闸如果不断言下界，它覆盖 1 道题也能全绿（⛔ 那正是恒绿闸的形态）。今天覆盖 10.2% ⇒ **判 PARTIAL，⛔ 不判 PASS**。

五项判据（全部 fail-closed，任一项 > 0 ⇒ rc 4）：JSON 可解析 · `args` 形状（**只在题面要求参数时才判**）· 工具 ∈ 题面声明过的工具集（13 个）· `channel/category` ∈ **题面自己写的那串枚举** · `symbol` 是 **6 位数字**。

⚠ **覆盖分母必须一起读**：959 道题带契约块（与仓里 `_contract_clause_census_20261026.json` 的 `n_eval_tasks_with_any_clause` **独立复算相等**），本闸只**机械可判**其中 **98** 道（`enum 50 + symbol 48`）⇒ **10.2%**。其余 861 道要判「可选参数是否也传了 / 天数条数是否写进 days/limit / 行业是否归到申万一级」—— 需要人判或 schema 准绳，**本轮没有做**。⛔ 不许把这个 0 违规读成「护栏全绿」。

喂靶（`--selftest`，6 条，双向）：

```
[selftest] PASS 6/6
S1 合规输出     违规 0（期望 0）  截断 0（期望 0） ✓
S2 坏 JSON      违规 1（期望 1） ✓
S3 白名单外工具  违规 1（期望 1） ✓
S4 枚举违规     违规 1（期望 1） ✓
S5 args 非对象  违规 1（期望 1） ✓
S6 截断         截断 1（期望 1） ✓
```

⚠ **我在这条上先错了两次，都写进 §5**：① 把 40 条「无 args」判成违规（其实题面要求零参数，40 条**全被判对**）；② 把枚举硬编码成 `{report,news,ir,announcement}`，而题面自己写的是 **`investor`** ⇒ 我把模型的**正确答案**判成了违规。修正后：`enum 0/50`（channel 46 + category 4）。

### 4.3 对齐：仍无量，但代价与入口写死了

| 项 | 值 |
|---|---|
| 现状 | 偏好对 **0** · 没有任何 RLHF/DPO 产物 ⇒ `NO_PRECONDITION`（rc 3） |
| 最小可产出的量 | 200 对（chosen, rejected）人工/评审标签，同题同源 |
| 为何不能拿契约依从冒充 | 契约依从（§4.2）测的是「输出合不合规」，⛔ 不是「两个都合规的输出里哪个更好」 |
| 代价 | 200 对 × 2 段输出的人工判读；⛔ 零 GPU；**没有廉价替代** |
| `stop_when` | 当 200 对里标注者间一致性（Cohen κ）< 0.4 ⇒ 停（这份偏好数据不可用，先修标签规范） |

### 4.4 第三轮的三条 `stop_when`（⛔ 无 `done_when`）与今天的触发状态

| 面 | `stop_when` | 今天触发了吗 |
|---|---|---|
| 服务化 | 当某次 1095 评测的**时延覆盖 > 0**（哪怕 n=1）⇒ 停（面闭合，转维护） | **否**（0/1095） |
| 护栏 | 当真实件出现 **≥1 条**机械违规，或**覆盖 ≥ 959（带契约题全数）** ⇒ 停 | **否**（违规 0；覆盖 98/959） |
| 对齐 | 当偏好对 ≥ 200 且 κ ≥ 0.4 ⇒ 停 | **否**（0 对） |

⇒ 三条都没触发 ⇒ **本轮不自行收口**。下一轮可做的两件事（⛔ 均零 GPU）：① 把「可选参数是否也传了」做成机械判据；② 写一个**只读计时包装**，在下次评测时记录每题的 `elapsed_ms`（不改评测器源码，外围计时）。

⚠ **对 ① 的一盆冷水（本轮已量）**：口径表里这条条款**带着** 765 道题，但**能从请求正文里机械抽取的只有 25 道**（`最近/近 N 天` 23 道 + `给我 N 只` 2 道，实测 mismatch 0）。⇒ 「覆盖 +765 道」是**条款携带数**，⛔ 不是可达的机械覆盖数。照 765 去许诺下一轮，第一天就会撞空。

### 4.5 状态更新（相对上一轮 §1.8）

| 面 | 上一轮 | 本轮 | 变化的原因 |
|---|---|---|---|
| 服务化 | 仍未闭合 | **半闭合** | 找到了**输出长度**这个真实量（1095/1095）；仍缺时延 |
| 安全/护栏 | 仍未闭合 | **半闭合** | 有了机械判据 + 6/6 喂靶；但覆盖面 10.2%，且真实件从未出现违规 |
| 对齐/RLHF | 仍未闭合 | **仍未闭合** | 偏好对仍为 0；本轮只把代价与 `stop_when` 写死 |

---

## §5 我这一轮错了什么（⛔ 不是客套）

1. **「40 条 args 违规」是假阳性**：`{"tool":"get_industry_distribution"}` 没有 `args`，因为该工具**不需要参数**，且这 40 条**全部被判对**。判据改成「题面要求参数时才算违规」后 **0 条**。
2. **枚举硬编码**：我按 `{report,news,ir,announcement}` 判，把 `hc0076/hc0083` 的 `investor` 标成违规；**题面正文写的就是 `investor`** ⇒ 违规数从 2 变 0。教训：**判据必须从被判对象自己声明的文本里抽**（准则 19/24）。
3. **⛔ 撤回一条缺陷主张（team-lead 裁决，第 3 次同形状）**：我曾把 `_ablation_readout_20261031.py:146` 与 `_posp_readout_20261031.py:160` 的 rc 行为写成「缺陷」。它们**有预注册、有自证行**（`_selftest_ablation_readout_20261031.py:11` 的 S3 行；`_posp` 的 docstring 第 2 条），且 c1 不过时 `_posp` 会 `die(4)`。本仓口径 = **rc 承载「前置缺失 / 自证失败」，判定写 JSON**。真正的缺口是 `_r1_chain_20261031.py:184-186` **只打印 rc、不读 `.readout.json`**。
4. **「11 次保存 = 11 份 ckpt」不成立**：11 次保存**全部原地覆盖**，盘上只有 1 份（opt220）。若按「11 份中间件都在」去设计遗忘曲线，第一天就会撞空。
5. **上一轮 §2 第 4 行写的消费者字段 `TRAIN_MANIFEST.json:rationale.teacher_verbatim_share` 不存在**：manifest 的键里没有 `rationale`（已逐字核）。⇒ 那一行若照字面实现，会永远返回 6（或缺字段被静默跳过）。本轮改为由 `mc4_verdict_io.py emit-real` **现算并落 `dist.json`**。
6. **我第一版把护栏判成 PASS**，因为「违规 = 0」。它覆盖的只有 98/959 道带契约题（10.2%）—— **一个覆盖 10% 的闸全绿，和恒绿闸是同一种形态**。已改成预注册下界 50% + `PARTIAL(7)`。
7. **「`gpu_probe_rc` 读者 0 处」是错的**：本轮我自己就加了 1 个读者程序（`mc4_verdict_io.py`，两处读：`check-launch` 与 `emit-real`）。正确表述 = **2 写 / 1 个读者程序 / 0 个在自动通路上**。
8. **`fails.append(...)` 方案被驳回**：它在 `else`（没给 `--with-gpu-probe`）分支里 ⇒ 会让每条合法的无探针起臂都变 REJECTED ⇒ **一道每次都红的闸，然后被绕过**（准则 18/21）。已改成 `verdict_note="NO_HW_PROBE"` + `APPROVED_NO_PROBE`。
9. **主量符号写反**：§3.5 我把 `v3→v6` 写成「净增 +68」，而主量是 `b − c`（正 = 遗忘）⇒ 正确是 **−68**。填反会得到「判有遗忘」，而每个数都对。
10. **端点集混了两条路线**：盘上只有 `{opt220, final}`（2 点），而 §3.6 却把 5 端点写成「今天定死」。已按路线打标；R1 pilot **结构上触不到阴性停**。

---

## §6 复算命令（全部原样跑过，解释器 Python311）

```bash
# 1) 读者双向
python -X utf8 scripts/mc4_verdict_io.py selftest            # 期望 PASS 14/14, rc=0
python -X utf8 scripts/mc4_verdict_io.py check               # 期望 首个非 0 = 6
python -X utf8 scripts/mc4_verdict_io.py check --face hw     # 期望 rc=8

# 2) 硬件
python -X utf8 scripts/mc4_verdict_io.py check-launch        # 期望 rc=8（两份 null）
grep -rn "gpu_probe_rc" --include=*.py .                     # ⚠ 计数会随本轮新增而漂：只看上表的「角色」表，⛔ 不引行数
python -c "import ast;ast.parse(open('scripts/mc4_launch_arm.py',encoding='utf-8').read());print('AST OK')"
python -X utf8 logs/tmp/_mc4/_feed_launch_hw_20261031.py    # 期望 3/3（None / 0 / 3 三例）

# 3) 服务化 / 护栏（真实件 + 喂靶）
python -X utf8 logs/tmp/_mc4/_serving_guard_readout_20261031.py            # 期望 rc=7（serving PARTIAL + guard PARTIAL）
python -X utf8 logs/tmp/_mc4/_serving_guard_readout_20261031.py --selftest # 期望 6/6

# 4) 遗忘预注册的两组常数
python -X utf8 -c "
import math;z=2.486474887
print('MDE(pi_pre)', z*math.sqrt(40), 'MDE(pi=.5)', z*math.sqrt(.5*1095))"
# 期望 15.7258… 与 58.1803…

# 5) 跨臂对照（正对照，证明量具能读到 |b−c| = 68 题的量级）
python -X utf8 -c "
import json
def L(p): return {r['id']: bool(r['ok']) for r in json.load(open(p,encoding='utf-8'))['detailed']['R_nf4']}
v3=L('logs/tmp/_mc4/evals_v3_20261026/s20261019_tc1095_arms_v3_20261026.json')
v6=L('logs/tmp/_mc4/evals_v6_20261030/s20261019_tc1095_arms_v6_20261030.json')
b=sum(1 for i in v3 if v3[i] and not v6[i]); c=sum(1 for i in v3 if not v3[i] and v6[i])
print('v3->v6 b',b,'c',c,'c-b(非主量)',c-b,'b-c(主量)',b-c)"
# 期望 b 18 c 86 · c−b = +68（⛔ 不是主量）· **b−c = −68**（主量口径：正 = 遗忘）
```

---

## §7 本节怎么算我错

1. **若 `n_new` 不是「输出 token 数」而是别的量**（例如字符数或新增长度）⇒ §4.1 的量名要改。⚠ 现状：字段名 `n_new`、`trunc` 与 `max_new_tokens` 同处一个 raw 记录，且 max=37 ≪ 4096、trunc 全 False，形状与「解码出的新 token 数」一致。⛔ **我没有读评测器源码确认它的定义**（`evals/run.py` 未读）。**未核**。
2. **若 `_save_ckpt` 的 `_ckpt_old` 在某些失败路径下会留下来** ⇒ 「11→1」就偏高（可能留下 1–2 份）。⚠ 现状：`shutil.rmtree(old, ignore_errors=True)` 在 rename 后立即删；本次 `ls` 也没有 `_ckpt_old`。判「1 份」。
3. **若 π_pre 不该用 v5→v6**（它们是**不同语料**，不只是不同训练长度）⇒ MDE 的标定偏保守/偏松。⚠ 现状：这是仓里**唯一**一对「同 seed、同题集、同解码、只差一次训练」的模型；用它当上界是保守选择。**替代不存在**，我已在 §3.2 声明。
4. **若 R1 的 opt220 与 final 之间其实还有别的落点** ⇒ pilot 免费这件事成立，但「只有 7 步」的判断要改。
   ✅ **team-lead 已给答案（2026-10-31）**：`ls arms_v6_r1_20261031/s20261019/` 只有一个 `_ckpt/`，`_ckpt/` 只有一份 `adapter_model.safetensors`（161.5 MB）+ `STATE.json`，`find -maxdepth 3 -type d` 也只有那一个 ⇒ **没有别的落点**。
5. **若「判决进程序消费」被读成「链已经会因判决变红」** ⇒ 过头。本轮只交付了**读者**；它**尚未被任何链调用**。`check` 的 rc=6 是我手动跑的，⛔ 不是收尾链跑出来的。
6. **若把 `_ablation_readout` / `_posp_readout` 的 rc 行为当成缺陷** ⇒ 错（本文件 §1.1 已撤回）。它们有预注册、有自证行；本仓口径是 **rc 承载「前置缺失 / 自证失败」，判定写在 JSON**。

## §8 第三轮：让判决**有程序消费者**（零 GPU · 2026-10-31 16:2x–16:4x）

### 8.1 交付（4 件）

| 件 | 位置 | 一句话 |
|---|---|---|
| `APPROVED_NO_PROBE` 落盘 | `scripts/mc4_launch_arm.py:303-319` | `gpu_probe_rc is None` 有自己的名字；⛔ 不再与「探针真跑过且 rc=0」共用 `APPROVED` |
| 读者同步收紧 | `scripts/mc4_verdict_io.py:98-107`、`:184-190` | 新标签**不许**变成新的绿灯口：`APPROVED_NO_PROBE` ⇒ **8** |
| 六例喂靶 | `logs/tmp/_mc4/_feed_launch_hw_20261031.py` | 写者 3 例 + **读者 3 例**（⛔ 只跑绿的那一个不算） |
| 读数判决的自动消费者 | `scripts/mc4_readout_verify.py`（新） | 把 `floor_ok` / `UNJUDGED` 变成 rc，并把判决**落成文件** |

### 8.2 硬件面：六例原文输出（`python` = 3.14.6）

```text
── 写者侧：真 main() × 三种 gpu_probe_rc ──
例        期望判词                 实得判词                 gpu_probe_rc  note           main rc L4 行
A none   APPROVED_NO_PROBE    APPROVED_NO_PROBE    None          NO_HW_PROBE    0       有      ✓
B rc=0   APPROVED             APPROVED             0             <缺>            0       无      ✓
C rc=3   REJECTED             <dry-run 不打印记录>      '<缺>'         <缺>            2       有      ✓

[fail-line] - L4 预检探针 rc=3

── 读者侧：gate_record 必须把「没跑」判成非 0 ──
例                          期望   实得  说明
D1 A 的记录（探针未调用）             8    8  APPROVED_NO_PROBE ⇒ 预检没跑过（null 有自己的名字），⛔ 不是硬件面的读数  ✓
D2 null + APPROVED          8    8  gpu_probe_rc=None ⇒ 预检没跑过，⛔ 不许 APPROVED  ✓
E  rc=0 + APPROVED          0    0  预检真跑过且 rc=0  ✓

[feed] PASS 6/6
rc(Feed, python 3.14.6, 完整跑完) = 0
```

⭐ **D1 是这条链的要害**：喂给读者的是 A **真正打印出来的那条记录**（⛔ 不是另写一份），`verdict` 已是 `APPROVED_NO_PROBE`、`gpu_probe_rc` 是 `None` ⇒ 读者必须给 **8**。
只测「写者有没有写对标签」，测不到「有没有人读这个标签」—— 那正是本文件 §2.2 记的「自动通路 = 0」。

⚠ **C 例的行是 `<dry-run 不打印记录>`，⛔ 不是缺陷**：被拒分支在 `:309-314` 先写 `rec["verdict"]="REJECTED"` 再 `_die`，而记录只在 `:320-323`（dry-run 的通过分支）与 `:343`（真起臂）打印。可观测的是 **`main rc=2` + `- L4 预检探针 rc=3`**，本条断言的是这两样。

### 8.3 读数判决：**同一条命令，16:3x 给 6（无件）· 16:38 给 0（两件都干净）**

⭐ 这一节本身是「**一个「刚做完」的测量**」的实例：两次读数**都对**，但它们描述的是**不同时刻的盘**。⛔ 谁拿 16:3x 的输出去论证「今天没有读数」，都会错 —— 链在 `16:36:31` 就把件写出来了。

**16:3x（`16:36:31` 之前）· 链还没走到读数步 ⇒ 真实域 0 件：**

```text
── 真实件 0 件 ──
   ⛔ 一件都没有 ⇒ 入口条件不成立 —— 这是「没跑」，⛔ 不是「通过」

[readout-verify] 命中 2 件（全在夹具里）⇒ rc=6
   [emit] ⛔ 不落判决 ⇒ 读者会给 6（缺件），与本次 rc=6 同一个码
```

**16:36:31 链落了件**（`_r1_chain_20261031.log`：`16:36:31 [B POS×改名] rc=0` → `[读数 A] rc=0` → `[读数 B] rc=0`；两份件的 mtime 都是 `16:36:31`）。**同一条命令，16:38 的输出：**

```text
── 真实件 2 件 ──

── logs\tmp\_mc4\_ruler_runs\s20261019_posp_arms_v6_20261030.readout.json
   TOPKEYS ['_what', 'cells', 'gates']
   FLOOR   gates.floor_ok = True
   ARMS    cells · 5 臂 · UNJUDGED 0 个
   rc=0  cells 5 臂 · gates.floor_ok=True · 无 UNJUDGED

── logs\tmp\_mc4\ablation_readout_abl_v2.json
   TOPKEYS ['_what', 'product', 'gate1_a0_set_equal', 'gate2_noise_floor_ok', 'a0_ok', 'arms', 'fails_matrix', 'why']
   FLOOR   gate2_noise_floor_ok = True
   ARMS    arms · 7 臂 · UNJUDGED 0 个
   rc=0  arms 7 臂 · gate2_noise_floor_ok=True · 无 UNJUDGED

[readout-verify] 2 件 · 干净 2 · 首个非 0 = 0 ⇒ rc=0
   [emit] [written] ...\_verdicts_20261031\readout.json
```

⚠ **两份读数器的 rc 都恒 0**（链日志 `[读数 A] rc=0` / `[读数 B] rc=0`）—— 6.3 的「判定只写到 JSON 为止」在这一刻**实际发生了**：若没有本件，链看到的就是两个 0。本件读到的是 JSON 里的 `gate2_noise_floor_ok` / `gates.floor_ok`（两份都是 `True`）与 7/5 个臂里**零个 `UNJUDGED`** ⇒ 0，并落 `readout` 判决（`ts=2026-10-31T16:38:14`）。

### 8.4 两条自证 + 一条「闸没传导」自证（⛔ 单向的闸会被绕过）

```text
用例                                     期望     实得
G 好件 ⇒ 0 且真的 emit                      0+emit 0+emit ✓
B1 地板未立 + 臂 UNJUDGED ⇒ 5               5      5      ✓
B2 地板未立但无臂 UNJUDGED ⇒ 5                5      5      ✓
B3 没有地板字段 ⇒ 7                          7      7      ✓
B4 一件都没扫到 ⇒ 6 且删陈旧判决                   6      6+deleted ✓
C1 好件判决读回 ⇒ 0                          0      0      ✓
C2 坏件判决读回 ⇒ 5                          5      5      ✓
C3 判决缺件读回 ⇒ 6                          6      6      ✓
C4 空域读回（不落件）⇒ 6                        6      6      ✓

[selftest] PASS 9/9
rc(python 3.14.6, 完整跑完) = 0
```

- **坏样本**（`floor_ok=false` + 一个臂 `UNJUDGED`）⇒ **5**：`TOPKEYS ['gates','cells']` · `FLOOR gates.floor_ok = False` · `ARMS cells · 2 臂 · UNJUDGED 1 个：['c2']`；
- **空域**（一件都没有）⇒ **6**，并**删掉陈旧判决** —— 否则昨天的 `PASS` 会冒充今天的结论；
- **地板未传导**（`floor_ok=false` 但**没有任何臂**被标 `UNJUDGED`）⇒ **5**。⭐ 这比地板红更危险：它看起来「没有 UNJUDGED」，实际是**闸没传下去** —— 正好是「准入 ≠ 清理」在判决面上的形态。

**读回**（判决不是自说自话）：`mc4_readout_verify.py check` 走的是**同一个** `mc4_verdict_io.check_face`，好件读回 **0**、坏件读回 **5**、缺件读回 **6** —— 与扫描侧的码一致。

### 8.5 域与夹具（⛔ 不猜键名）

- 判据域 = `logs/tmp/_mc4` 下的 `*.readout.json` **+** `ablation_readout_*.json`。后者是 `_ablation_readout_20261031.py:142` 的**默认**落盘名，⛔ 只扫前者会把整件漏掉（准则 24）。
- 每件先**原样打印 `TOPKEYS`**，再按声明顺序试 `gates.floor_ok` → `gate2_noise_floor_ok`（两个读数器各用各的名字，逐字取自它们自己的写盘处）。**键名读空 ⇒ 7（有件无量），⛔ 不是「通过」。**
- 路径**在根以下**任一段以 `_selftest` / `_feed` 开头 ⇒ 夹具：列出、不进判据域。⚠ 只判「根以下」的段 —— 否则**根目录自己叫 `_selftest_*`** 时会把整棵树判成夹具（本轮实伤：一改就 9/9 全红）。

### 8.6 ⛔⛔ 两个读数器的 `net` 是 **`c − b` 方向** —— 与主量 `b − c` **符号相反**

这是 §3.5 那个符号教训的**成因**，也是它可能再次发生的地方。逐字取证：

| 件 | 逐字 | 方向 |
|---|---|---|
| `_ablation_readout_20261031.py:106-108` | `n10 = sum(1 for t in base if not base[t] and cur[t])`（**基线错、本臂对 = 改进**）· `n01 = ... base[t] and not cur[t]`（**基线对、本臂错 = 退化**）· `net = n10 - n01` | **正 = 改进 = `c − b`** |
| `_posp_readout_20261031.py:55-57` | `gained = ... not base[t] and cur[t]` · `lost = ... base[t] and not cur[t]` · `net = len(gained) - len(lost)` | **正 = 改进 = `c − b`** |

⇒ **换算只有一条**：`b − c = −net`（`b = lost/n01`，`c = gained/n10`）。

⚠ **危险度可算**：今天 ablation 的真实读数是 `A1r: n10=0 n01=3 net=−3`。若下一个读者把 `net = −3` 直接填进主量槽，会读成 `−3 < MDE` ⇒ **「没有遗忘」**；而按主量口径 `b − c = +3` ⇒ **同向**，但**这一步换算没有任何东西强制执行**。
⇒ 今后凡引用这两个读数器的 `net`/`delta`，**必须当场写成 `b − c = −net = …`**，⛔ 不许只写 `net`。

### 8.7 §8 怎么算我错

1. **若 `ablation_readout_*` 还有别的分支写出不同形状**（例如缺 `arms`）⇒ 7/5 的判别要改。⚠ 现状：只读了 `:98-144` 两条落盘路径。**半未核。**
2. **若将来某个真实 readout 用别的词表达「判不了」**（例如 `SKIPPED`）⇒ 本件只认 `UNJUDGED` 子串，会漏判。⚠ 现状：两个读数器**逐字**都写 `UNJUDGED`（`_ablation_readout_20261031.py:113-114`、`_posp_readout_20261031.py:61-62`）。**对现有的已核，对未来的未核。**
3. **若把 `rc=6` 读成「脚本失败」** ⇒ 错。6 = 缺件 = 入口条件不成立；本件的 0/5/6/7 与 `mc4_verdict_io` 的码表同源。
4. **若把夹具的绿读成被测对象的绿** ⇒ 错。夹具只证明**判据会亮**，不证明**真实读数干净**。⚠ 而**今天真实域确实已经有两件干净的**（§8.3 的 16:38 读数）—— 但那是**读数**，⛔ 不是对本轮交付的判决。
5. **若把 §8.3 的 16:3x 那一段当成现状** ⇒ 错。它是一个**带时刻的快照**；链在 `16:36:31` 落了件。
