# 缺陷：**仪器是 3B，adapter 是 7B** —— 冻结主尺 K-906 上 v7 线没有读数

> 由 `repro/_z53_probe_base_mismatch_20261103.py` 现算并写盘（准则 32）。零 API。measured_at 2026-11-03 09:46。

## 1 · 一句话

`scripts/mc4_probe_eval.py` 的底模**硬编码为 Qwen2.5-3B**（hidden 2048 / ffn 11008），且 argparse **没有**任何改基座的参数；v7exp 的 adapter 张量形状是 `lora_A [16, 3584]` / ffn **18944** ⇒ 底模是 **7B**。
两者**结构上不可能匹配**。

## 2 · 现场（2026-11-03 09:00:49，驱动日志原样）

```
RuntimeError: Error(s) in loading state_dict for PeftModelForCausalLM:
  size mismatch for ...layers.0.self_attn.q_proj.lora_A.default.weight:
    copying a param with shape torch.Size([16, 3584]) from checkpoint,
    the shape in current model is torch.Size([16, 2048]).
```

驱动随即记 `⚠ v7exp × tc1095 失败 rc=4`，然后**继续去训 v7full** —— 这一步是对的（⛔ 不该让一次评测失败拖住训练），但它意味着 **tc1095 这一面在 v7 线上就此空掉**。

## 3 · ⚠ 这是一条**复发**，不是新发现

`scripts/_finface_arm_20261030.py` **在 2026-10-30 就写过**：

> `# ⚠ mc4_probe_eval.SNAP 指向 **3B**（hidden 2048），而本 adapter 的 TRAIN_MANIFEST 写着 `base = Qwen2.5-7B-Instruct`（hidden **3584**）⇒ 直接用它加载会 shape mismatch。`

并且立刻做了本地绕行（从训练器 `SNAP_SPEC` 派生快照 + 断言 `TRAIN_MANIFEST.base`）。
⇒ **修复留在了那一个脚本里，没有回到仪器上**，于是下一批调用方照撞。这正是「半个修复比没有修复更误导」：看得见的坑被绕开了，**看不见的同类调用方一个都没被保护**。

## 4 · 影响：⛔ 不是「分数低」，是「没有分数」

K-906 是本项目**冻结主尺**：n = **906**，老师 **783**（86.4%）、v6 基线 **744**（82.1%）。
v7exp / v7full 在这把尺上**一条读数都不会有**。

⚠ 但要说准：驱动的 `report()` 读完整后确认，**它会如实打印 `tc1095 （无）`** —— ⛔ 所以这不是「隐藏失败实验」，是**缺一次测量**。（我最初只看了片段就推断「报告不列 tc1095」，**错了**，此处订正。）

## 5 · 补救（⛔ 不改仪器、⛔ 不改在跑的驱动）

正确的那把工具自己就写着要求：`evals/exam_v4_student_eval.py` 的 `--snapshot` 帮助文本 —— 「7B 臂**必须显式给**，否则 adapter 与基座不匹配」。驱动等 v7full 训完后，用**它**补跑：

```bash
"C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe" -X utf8 evals/exam_v4_student_eval.py \
    --dir logs/holdout/tc1095_run_20261026 --arm R_nf4 \
    --adapter logs/tmp/_mc4/arms_v7exp_20261102/s20261019 \
    --snapshot "D:/hf-cache/hub/models--Qwen--Qwen2.5-7B-Instruct/snapshots/a09a35458c702b33eeacc393d103063234e8bc28" \
    --max-new 8192 --out logs/tmp/_mc4/s116_v7exp_tc1095.json
```

⚠ 注意输出结构不同：这把工具写 `recs`，而 `mc4_probe_eval.py` 写 `detailed.R_nf4` ⇒ 驱动的 `report()` 读的是后者 ⇒ **补跑后仍需用 `recs` 自行复算 K-906 那 906 道**，⛔ 不能指望驱动自动认出来。　⚠ A146 并报：`K_rows` **906** · `K_unique_content` **837** · `unique_skeleton` **86**（906 行 = 837 去重题面 + 69 组各多 1 行；86 个 skeleton）；**906 是行数，⛔ 不是独立题数**；去重率只作诊断、⛔ 不当新基线。

## 6 · 结论与边界

· 判决：**这不是学生的失败，是仪器与基座不匹配**。⛔ 任何「v7 在 tc1095 上落后」的读法都不成立。
· ⛔ 本件不改 `mc4_probe_eval.py`（`mc4_decision_gate.py:17` 明写不改）、不改在跑的驱动、不起 GPU。
· ⭐ 真正的修复方向：**让仪器自己断言基座**（读 adapter 的 `lora_A` 宽度 vs 底模 `hidden_size`），⛔ 不是让每个调用方记得传 `--snapshot`。

## 7 · 连锁效应：三个等待器挂在**永不产出**的哨兵上

这是本缺陷真正的**代价**，⛔ 不是那条 `rc=4`。

`_s193b`（迁移读数）与 `_s196`（基座读数 + 草稿纸探针）都把 **`s116_v7full_tc1095.json`** 当「整条链跑完」的哨兵 —— 而**上面第 2 节证明它永远不会被产出**。

| 脚本 | 挂的哨兵 | 等多久 | 到点做什么 |
|---|---|---:|---|
| `_s193b_compute_readout_20261103.py` | ⛔ 假 | **1440 分钟** | `return 5` ⇒ **不跑** |
| `_s196_post_v7_queue_20261103.py` | ⛔ 假 | **1440 分钟** | `return 5` ⇒ **不跑** |
| `_s193_dose_driver_20261103.py` | ⛔ 假 | **1440 分钟** | 它自己已写 DEFERRED，无所谓 |

⚠ 它们的轮询起点是 02:19，上限 1440 分钟 ⇒ **次日 02:19 到点放弃**；而 v7 链（v7full 3 epoch × 519 步）在那之前早就训完了。⇒ **GPU 空转一整晚，整条后 v7 队列 100% 丢失，且日志里只留下一行「超时 ⇒ 不跑」。**

**真哨兵**：`_s116c_v7_driver_20261102.py::report()` 的**最后一句**无条件写 `logs/tmp/_mc4/s116_v7_READOUT.txt`。⚠ 保守性正是想要的：若 `train()` 失败，`main()` 提前 return、`report()` **不跑** ⇒ 哨兵不出现 ⇒ 等待器不启动（训练失败时不该把卡让给读数）。

**处置（2026-11-03 09:15）**：建 `_r2` 副本只改哨兵那一行（反向归一化后与原文逐行相等），杀掉 4 个 `python.exe`（2 个 trampoline + 2 个真身，用 `psutil` 按 **argv 里的脚本名**匹配 —— ⛔ 不用子串：`python -c` 的命令行会把被查询的名字自己也带上，那就是「查询自身被匹配」），复核残留 0，再起 r2。两条 r2 的日志已各自打印 `⏳ 等 …（s116_v7_READOUT.txt，最多 1440 分钟）`。

⚠ 一条**不做**的事：⛔ 不伪造 `s116_v7full_tc1095.json` 让旧等待器「活过来」—— 那等于伪造一份从未产生的 tc1095 读数，是隐藏失败实验。

## 8 · 复算

```bash
"C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe" -X utf8 \
    docs/research/marathon-20261103/repro/_z53_probe_base_mismatch_20261103.py
```

入口闸（9 道）：探针仍硬编码 3B 且**无** `--base` / `--snapshot` · adapter 的 `lora_A` 宽度恰为 3584、ffn 18944 · 3B 指纹 2048/11008 · 驱动的 `eval_tc1095` 仍调它 · 10-30 的警告句仍在 · 7B 评测器的告示句仍在 · 日志里那条 mismatch 恰为 3584→2048 · K-906 锚点恰为 906/783/744 · **真哨兵由 `report()` 写** 且挂假哨兵的脚本集合恰为 ['_s193_dose_driver_20261103.py', '_s193b_compute_readout_20261103.py', '_s196_post_v7_queue_20261103.py']。
