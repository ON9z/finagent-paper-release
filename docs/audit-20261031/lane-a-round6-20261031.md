# lane-a 第 6 轮 · 撤回令回执 + 判活订正（本轮**不产出新读数**）

- 时刻：2026-10-31 16:08–16:12（北京时间）
- 性质：**回执 + 订正**。⛔ 没有起任何进程做计算（除只读探活）；⛔ 无 DB 写；⛔ 无 commit。
- 触发：team-lead 撤回 FN-4 指令（内存 3.06 GiB / R1 未落盘），并订正 R1 的 pid 对。

---

## §1 撤回令回执：**FN-4 在撤回令到达之前已经跑完了**

⛔ 不能把「收到撤回令」写成「我没跑过」。时间线（我自己的落盘时刻，非回忆）：

| 时刻 | 事件 | 出处 |
|---|---|---|
| 15:52 | 第 4 轮探活：可用 **3.06 GiB**；`Get-Process -Id 4996` 在 | `lane-a-round4-20261031.md:11` |
| ~15:5x | FN-4 串行开跑，开跑前可用 **2.67 GiB** | `lane-a-round4-20261031.md:73` |
| 16:03:xx | 最后一次探活：4996 仍在，WorkingSet 64 MB | 同上 |
| **16:06** | `lane-a-round4-20261031.md` 落盘（含 13/13 `RUNNER_OK`） | 文件 mtime |
| **16:08** | 收到撤回令 | 本条 |

⇒ 撤回令对**未来**有效；对**已发生**的那次不成立。已发生的读数：

- 13 名 rc=0 `RUNNER_OK`（合计 490.6 s），3 名按规则跳过（`ocf_yield` · `profit_elasticity` · `target_price_revision_momentum`，需 4.35–4.68 GiB）。
- 单进程峰值 RSS **6,477–9,293 MB**，而开跑时可用仅 **2.67 GiB** ⇒ 差额由 **pagefile** 顶住。
- ⚠ **这正是撤回令说的那件事**：我当时的地板是「< 1.5 GiB 停」，它**没有拦住**「用 6.5 GiB 去换 2.67 GiB 可用」。地板被遵守了，但它**不是安全边际** —— 这条我在第 4 轮 `:73` 自己写了，但已经是在**跑完之后**写的。

### §1.1 R1 有没有被那次跑伤到？—— 用「连续性」判，不用「还活着」判

| 判据 | 读数 |
|---|---|
| 进程是否重启过 | **否**：17976 与 4996 的 `CreationDate` 都是 **11:58:33**（与断电后重启时刻一致，`Get-CimInstance Win32_Process`） |
| 步数是否连续推进 | 是：第 4 轮记录 `opt_step 200` → 现 **220**（`_ckpt/STATE.json`，`saved_at 16:03:02`） |
| ⚠ 这能证明什么 | 只证明**这次没死**。⛔ 不证明「串行 + pagefile」是安全做法 —— 它证明的是**运气与 pagefile 同时在场**。 |

⇒ 撤回令的推理成立，且**比我的执行更正确**：我的「串行 ⇒ 一次只有一个进程 ⇒ 不会互相踩」忽略了**单个进程的峰值可以超过可用内存**这一半。

---

## §2 判活订正：R1 是**两个** pid，不是一个

| 来源 | pid | 现状（16:08:18 实测） |
|---|---|---|
| 我的第 3/4/5 轮文档（`:269` / `:11` / `:25`） | 只写了 **4996** | 在（`python`，START 11:58:33，venv `train-qlora`） |
| team-lead 订正 | **17976** | 在（`python`，START 11:58:33，`Python311\python.exe`） |
| 收尾链 | 17888 | 在（START 14:46:27，`_r1_chain_20261031.py --wait-min 200`） |
| `r1-launch-ruling:159` 那对 | 17020 / 15252 | ⛔ **已死**（断电前第一次跑），本轮**未**使用 |

⚠ **我的错**：我把「4996 在」当成了「R1 在」。4996 与 17976 是**同一命令行、同一启动秒**的两个进程（venv 的 trampoline 双 pid，见记忆 `work-style-venv-python-trampoline-two-pids`）⇒ 查一个**能**判活，但**不能**判「只有一个」。今后 R1 判活写成 pid **对**。

---

## §3 R1 现状：**尚未落盘**

| 项 | 读数 | 判据 |
|---|---|---|
| `TRAIN_MANIFEST.json` | **不存在**（`ls` → No such file） | `r1-launch-ruling:113` 的第 2 条核对方式 |
| `opt_step` | **220 / 227**（`saved_at 16:03:02`，STATE mtime 16:03:04） | — |
| ETA | ≈ **16:11**（7 步 × 65.9 s/步） | ⚠ **外推，非实测**；仅 7 步，误差 ≤ 1–2 min |
| 评测 | 未开始（manifest 未出） | — |

---

## §4 ① 与 ③ 已在第 4 轮落盘，本轮无新增

- **① 分母错配普查**：`lane-a-round4-20261031.md` §1（18 行表）。本轮**不重跑**、不扩域。
- **③ 「等条件」9 条复查**：`lane-a-round4-20261031.md` §3（0 条条件成立；A17 反向；A80/A107 已读数；A66/A114 提分类；A134/A87/A95/A71 仍阻塞）。
- ⇒ 本轮这两项若再无新事实，**不做二次劳动**；我的 `stop_when` 仍成立（第 5 轮 `§5`）。

---

## §5 本节怎么算我错

1. **若 17976 与 4996 不是 trampoline 双 pid，而是两个独立的训练进程**（例如一份 CPU 一份 GPU）⇒ §2 的「对」结论会变成「有两个真训练进程」，`psutil` 的 WorkingSet 读数（17976 = 0 MB）也就不该被读成 trampoline。⚠ 现状：两者 `CreationDate` 同秒、命令行同为 `mc4_qlora_train.py --corpus ...`，但**只有 17976 的 WS 是 0 MB** —— 这一条**只能靠读命令行**判，我没有 `Get-CimInstance` 的 `ParentProcessId` 核对。**本轮未核**。
2. **若 pagefile 在 2.67 GiB 可用时已经耗尽** ⇒ 那次 FN-4 的 9.3 GB 峰值应当引发 OOM 而非完成；它完成了 ⇒ pagefile 有余量。但这**不推广**：下一次 9 GB 峰值仍可能踩到 R1。
3. **若 R1 在 16:03:02 之后停住**（`saved_at` 未再更新）⇒ §3 的「ETA 16:11」就不成立。⚠ 核对方式：重读 `_ckpt/STATE.json` 的 `opt_step`，> 220 ⇒ 在推进。

---

## §6 命令与 rc（⛔ 全部只读）

```bash
# 内存 + 三个 pid（无 Python 计算）
powershell -NoProfile -Command "...Get-CimInstance Win32_OperatingSystem; Get-Process -Id 17976,4996,17888"      # rc=0
#   FreeGiB=4.8 / TotalGiB=15.69   Now=2026-10-31 16:08:18
#   PID 17976 ALIVE python WS_MB=0 | PID 4996 ALIVE python WS_MB=377 | PID 17888 ALIVE python WS_MB=2

# 启动时刻（判「有没有重启」）
powershell -NoProfile -Command "...Get-CimInstance Win32_Process -Filter ProcessId=..."                          # rc=0
#   17976 start=10/31/2026 11:58:33 · 4996 start=10/31/2026 11:58:33 · 17888 start=10/31/2026 14:46:27

# R1 进度
python -X utf8 -c "import json;d=json.load(open('logs/tmp/_mc4/arms_v6_r1_20261031/s20261019/_ckpt/STATE.json'));print(d['opt_step'],d['saved_at'])"   # rc=0 → 220 2026-10-31T16:03:02
ls logs/tmp/_mc4/arms_v6_r1_20261031/s20261019/TRAIN_MANIFEST.json                                               # rc=2（不存在 = 未落盘）
```

⚠ 解释器：上面 `python -X utf8` = 仓内默认 3.11.9 入口；`powershell` 只做探活，**不跑仓内脚本**。
