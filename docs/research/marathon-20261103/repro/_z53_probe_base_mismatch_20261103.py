# -*- coding: utf-8 -*-
"""Z53 · 仪器缺陷：`scripts/mc4_probe_eval.py` 是 **3B-only**，却被派去评 **7B** adapter。

    C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe -X utf8 \
        docs/research/marathon-20261103/repro/_z53_probe_base_mismatch_20261103.py [--dry]

## 事实（本件逐条现算，⛔ 不引用转述）
· `mc4_probe_eval.py` 的 `SNAP` 硬编码为 **Qwen2.5-3B-Instruct**（hidden 2048 / ffn 11008），
  且 argparse **没有** `--base` 一类的参数 ⇒ 这条通路**结构上装不上 7B adapter**。
· v7exp 的 adapter 张量形状是 `lora_A: [16, 3584]` / `[16, 18944]` ⇒ 底模是 **7B**（hidden 3584 / ffn 18944）。
· 驱动的 `eval_tc1095()` 把这两者凑在一起 ⇒ 2026-11-03 09:00 实测崩在
  `RuntimeError: Error(s) in loading state_dict ... shape [16, 3584] ... current [16, 2048]`。

## ⚠ 这是一条**复发**，不是新发现
`scripts/_finface_arm_20261030.py` **在 2026-10-30 就写过**同一句警告并做了本地绕行
（从训练器的 `SNAP_SPEC` 派生快照、并断言 `TRAIN_MANIFEST.base`）。
⇒ 修复留在了**那一个脚本里**，没有回到**仪器**上 ⇒ 下一批调用方（v7 驱动）照撞。
同族：准则 17（半个修复比没有修复更误导）· 准则 23（判据该用在哪几处）。

## 影响（⛔ 不是「分数低」，是「没有分数」）
K-906 是本项目**冻结主尺**：n=906，老师 **783**、v6 基线 **744**。
v7 线（v7exp / v7full）在这把主尺上**一条读数都不会有** —— 驱动会如实打印 `（无）`。
⛔ 因此本件**不**主张「驱动的报告在隐藏失败」：读完整 `report()` 后确认它会打 `（无）`。

## ⛔ 本件不做什么
· ⛔ 不改 `scripts/mc4_probe_eval.py`（`scripts/mc4_decision_gate.py:17` 明写不改）。
· ⛔ 不改正在运行的驱动（`_s116c_v7_driver_20261102.py` 此刻在训 v7full）。
· ⛔ 不在此刻起 GPU 作业（驱动占卡）。补救命令写在件里，等驱动跑完再执行。
"""
from __future__ import annotations

import datetime
import json
import pathlib
import re
import struct
import sys

R = pathlib.Path("C:/Users/<USER>/finagent")
PROBE = R / "scripts/mc4_probe_eval.py"
DRIVER = R / "logs/tmp/_mc4/_s116c_v7_driver_20261102.py"
LOG = R / "logs/tmp/_mc4/_s116c_v7_driver_20261102.log"
PRIOR = R / "scripts/_finface_arm_20261030.py"
EVAL7 = R / "evals/exam_v4_student_eval.py"
ADAPTER = R / "logs/tmp/_mc4/arms_v7exp_20261102/s20261019/adapter_model.safetensors"
SNAP3 = pathlib.Path("C:/Users/<USER>/.cache/huggingface/hub/models--Qwen--Qwen2.5-3B-Instruct/"
                     "snapshots/aa8e72537993ba99e69dfaafa59ed015b17504d1/config.json")
SNAP7 = pathlib.Path("D:/hf-cache/hub/models--Qwen--Qwen2.5-7B-Instruct/"
                     "snapshots/a09a35458c702b33eeacc393d103063234e8bc28/config.json")
K906 = R / "logs/holdout/tc1095_run_20261026/K_SET_906_20261026.json"
# ---- 连锁效应（§10.19 的下游）：三个等待器挂在**永不产出**的哨兵上
W193 = R / "logs/tmp/_mc4/_s193b_compute_readout_20261103.py"
W193R = R / "logs/tmp/_mc4/_s193b_compute_readout_20261103_r2.py"
W196 = R / "logs/tmp/_mc4/_s196_post_v7_queue_20261103.py"
W196R = R / "logs/tmp/_mc4/_s196_post_v7_queue_20261103_r2.py"
W193_LOG = R / "logs/tmp/_mc4/_s193b_readout.log"
W196_LOG = R / "logs/tmp/_mc4/_s196_post_v7_queue.log"
TRUE_SENT = R / "logs/tmp/_mc4/s116_v7_READOUT.txt"
OUT = R / "docs/research/marathon-20261103/DEFECT-PROBE-BASE-MISMATCH-20261103.md"
PAPER = R / "docs/research/marathon-20261103/PAPER-SKELETON-20261103.md"
PAPER_MARK = "### 10.19 仪器基座不匹配"
DRY = "--dry" in sys.argv

RESULT: dict = {}


def main() -> int:
    # ---- 1 · 仪器是 3B-only（改了就红：加了 --base 就必须重写本件）
    psrc = PROBE.read_text(encoding="utf-8")
    if "Qwen2.5-3B-Instruct" not in psrc:
        raise SystemExit("⛔ 探针的快照不再是 3B ⇒ 本件的核心前提变了 ⇒ 停")
    if re.search(r'add_argument\(\s*["\']--base', psrc):
        raise SystemExit("⛔ 探针已支持 --base ⇒ 「结构上装不上 7B」变假 ⇒ 停")
    if "add_argument(\"--snapshot\"" in psrc or "add_argument('--snapshot'" in psrc:
        raise SystemExit("⛔ 探针已支持 --snapshot ⇒ 停")

    # ---- 2 · adapter 是 7B（形状现算，⛔ 不读 TRAIN_MANIFEST 的自述）
    with ADAPTER.open("rb") as f:
        n = struct.unpack("<Q", f.read(8))[0]
        hdr = json.loads(f.read(n))
    la = {k: tuple(v["shape"]) for k, v in hdr.items() if "lora_A" in k}
    widths = sorted({s[1] for s in la.values()})   # ⭐ 只取 lora_A 的第二维：audit 侧 [16,3584] / mlp 侧 [16,18944]
    c7 = json.loads(SNAP7.read_text(encoding="utf-8"))
    c3 = json.loads(SNAP3.read_text(encoding="utf-8"))
    if widths != [3584, 18944]:
        raise SystemExit("⛔ adapter 的 lora_A 宽度变了（%s）⇒ 底模指纹不成立 ⇒ 停" % widths)
    hid = [widths[0]]
    ffn = widths[-1]
    if (c7["hidden_size"], c7["intermediate_size"]) != (3584, 18944):
        raise SystemExit("⛔ 7B 指纹变了 ⇒ 停")
    if (c3["hidden_size"], c3["intermediate_size"]) != (2048, 11008):
        raise SystemExit("⛔ 3B 指纹变了 ⇒ 停")

    # ---- 3 · 驱动确实把这两者凑在一起
    dsrc = DRIVER.read_text(encoding="utf-8")
    if "mc4_probe_eval.py" not in dsrc.split("def eval_tc1095")[1].split("def report")[0]:
        raise SystemExit("⛔ 驱动的 eval_tc1095 已不调 3B 探针 ⇒ 本件失效 ⇒ 停")

    # ---- 4 · 这是一条**复发**：绕行早在 10-30 就写过
    usrc = PRIOR.read_text(encoding="utf-8")
    if "`mc4_probe_eval.SNAP` 指向 **3B**" not in usrc:
        raise SystemExit("⛔ 找不到 10-30 的那句警告 ⇒ 「复发」这个说法变假 ⇒ 停")

    # ---- 5 · 正确的那把工具自己写着「7B 必须显式给 --snapshot」
    esrc = EVAL7.read_text(encoding="utf-8")
    if "7B 臂**必须显式给**" not in esrc:
        raise SystemExit("⛔ 7B 评测器的告示变了 ⇒ 停")

    # ---- 6 · 现场日志里的那条崩
    lg = LOG.read_text(encoding="utf-8", errors="replace")
    m = re.search(r"size mismatch for base_model\.model\.model\.layers\.0\.self_attn\.q_proj\.lora_A"
                  r".*?torch\.Size\(\[16, (\d+)\]\).*?torch\.Size\(\[16, (\d+)\]\)", lg, re.S)
    if not m:
        raise SystemExit("⛔ 驱动日志里找不到那条 shape mismatch ⇒ 停（是不是被别的日志覆盖了？）")
    got, cur = int(m.group(1)), int(m.group(2))
    if (got, cur) != (3584, 2048):
        raise SystemExit("⛔ 日志里的形状不是 (3584→2048) 而是 (%d→%d) ⇒ 停" % (got, cur))
    if "v7exp × tc1095 失败" not in lg:
        raise SystemExit("⛔ 驱动没记下这次失败 ⇒ 停")

    # ---- 7 · 主尺的锚点
    k = json.loads(K906.read_text(encoding="utf-8"))
    if (k.get("n"), k.get("teacher_ok"), k.get("baseline_ok")) != (906, 783, 744):
        raise SystemExit("⛔ K-906 锚点变了（%r/%r/%r）⇒ 停"
                         % (k.get("n"), k.get("teacher_ok"), k.get("baseline_ok")))

    # ---- 8 · 连锁效应：等待器挂在「永不产出」的哨兵上（本缺陷的**下游**）
    FAKE = 'M / "s116_v7full_tc1095.json"'
    TRUE = 'M / "s116_v7_READOUT.txt"'
    if TRUE not in dsrc:
        raise SystemExit("⛔ 驱动里找不到真哨兵 s116_v7_READOUT.txt ⇒ 连锁效应的替代品不成立 ⇒ 停")
    rep = dsrc.split("def report")[1]
    if 's116_v7_READOUT.txt' not in rep:
        raise SystemExit("⛔ 真哨兵不是 report() 写的 ⇒ 它在失败路径上也会出现 ⇒ 停")
    # 哪些脚本还挂着假哨兵（⛔ 恒真判据的相反面：这个集合**可以**变小）
    holders = sorted(p.name for p in (R / "logs/tmp/_mc4").glob("_s19*_20261103*.py")
                     if p.is_file() and FAKE in p.read_text(encoding="utf-8", errors="replace"))
    if holders != ["_s193_dose_driver_20261103.py", "_s193b_compute_readout_20261103.py",
                   "_s196_post_v7_queue_20261103.py"]:
        raise SystemExit("⛔ 挂假哨兵的脚本集合变了（%r）⇒ 本件 §7 要重写 ⇒ 停" % holders)
    for w, r_ in ((W193, W193R), (W196, W196R)):
        if TRUE not in r_.read_text(encoding="utf-8"):
            raise SystemExit("⛔ %s 里没有新哨兵 ⇒ 停" % r_.name)
        if FAKE not in w.read_text(encoding="utf-8"):
            raise SystemExit("⛔ %s 里没有旧哨兵 ⇒ 「已换」这个说法变假 ⇒ 停" % w.name)
    mm = re.search(r"wait_file\(\s*SENTINEL\s*,\s*(\d+)", W193.read_text(encoding="utf-8"))
    if not mm or int(mm.group(1)) != 1440:
        raise SystemExit("⛔ 等待上限不是 1440 分钟 ⇒ 停")
    mins = int(mm.group(1))
    l193 = W193_LOG.read_text(encoding="utf-8", errors="replace")
    l196 = W196_LOG.read_text(encoding="utf-8", errors="replace")
    if "s116_v7full_tc1095.json" not in l193 or "s116_v7_READOUT.txt" not in l193:
        raise SystemExit("⛔ s193b 的日志里看不到「换哨兵前后」两种等待 ⇒ 停")
    if "s116_v7_READOUT.txt" not in l196:
        raise SystemExit("⛔ s196 的日志里看不到新哨兵的等待 ⇒ 停")

    RESULT.update(dict(hid=hid[0], ffn=ffn, got=got, cur=cur, kn=k["n"],
                       mins=mins, holders=holders,
                       kt=k["teacher_ok"], kb=k["baseline_ok"]))
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")

    L = []
    A = L.append
    A("# 缺陷：**仪器是 3B，adapter 是 7B** —— 冻结主尺 K-906 上 v7 线没有读数")
    A("")
    A("> 由 `repro/_z53_probe_base_mismatch_20261103.py` 现算并写盘（准则 32）。零 API。measured_at %s。" % now)
    A("")
    A("## 1 · 一句话")
    A("")
    A("`scripts/mc4_probe_eval.py` 的底模**硬编码为 Qwen2.5-3B**（hidden %d / ffn %d），"
      "且 argparse **没有**任何改基座的参数；v7exp 的 adapter 张量形状是 "
      "`lora_A [16, %d]` / ffn **%d** ⇒ 底模是 **7B**。"
      % (c3["hidden_size"], c3["intermediate_size"], hid[0], ffn))
    A("两者**结构上不可能匹配**。")
    A("")
    A("## 2 · 现场（2026-11-03 09:00:49，驱动日志原样）")
    A("")
    A("```")
    A("RuntimeError: Error(s) in loading state_dict for PeftModelForCausalLM:")
    A("  size mismatch for ...layers.0.self_attn.q_proj.lora_A.default.weight:")
    A("    copying a param with shape torch.Size([16, %d]) from checkpoint," % got)
    A("    the shape in current model is torch.Size([16, %d])." % cur)
    A("```")
    A("")
    A("驱动随即记 `⚠ v7exp × tc1095 失败 rc=4`，然后**继续去训 v7full** —— 这一步是对的"
      "（⛔ 不该让一次评测失败拖住训练），但它意味着 **tc1095 这一面在 v7 线上就此空掉**。")
    A("")
    A("## 3 · ⚠ 这是一条**复发**，不是新发现")
    A("")
    A("`scripts/_finface_arm_20261030.py` **在 2026-10-30 就写过**：")
    A("")
    A("> `# ⚠ mc4_probe_eval.SNAP 指向 **3B**（hidden 2048），而本 adapter 的 TRAIN_MANIFEST 写着 "
      "`base = Qwen2.5-7B-Instruct`（hidden **3584**）⇒ 直接用它加载会 shape mismatch。`")
    A("")
    A("并且立刻做了本地绕行（从训练器 `SNAP_SPEC` 派生快照 + 断言 `TRAIN_MANIFEST.base`）。")
    A("⇒ **修复留在了那一个脚本里，没有回到仪器上**，于是下一批调用方照撞。"
      "这正是「半个修复比没有修复更误导」：看得见的坑被绕开了，"
      "**看不见的同类调用方一个都没被保护**。")
    A("")
    A("## 4 · 影响：⛔ 不是「分数低」，是「没有分数」")
    A("")
    A("K-906 是本项目**冻结主尺**：n = **%d**，老师 **%d**（%.1f%%）、v6 基线 **%d**（%.1f%%）。"
      % (k["n"], k["teacher_ok"], 100.0 * k["teacher_ok"] / k["n"],
         k["baseline_ok"], 100.0 * k["baseline_ok"] / k["n"]))
    A("v7exp / v7full 在这把尺上**一条读数都不会有**。")
    A("")
    A("⚠ 但要说准：驱动的 `report()` 读完整后确认，**它会如实打印 `tc1095 （无）`** —— "
      "⛔ 所以这不是「隐藏失败实验」，是**缺一次测量**。（我最初只看了片段就推断「报告不列 tc1095」，**错了**，此处订正。）")
    A("")
    A("## 5 · 补救（⛔ 不改仪器、⛔ 不改在跑的驱动）")
    A("")
    A("正确的那把工具自己就写着要求：`evals/exam_v4_student_eval.py` 的 `--snapshot` 帮助文本 —— "
      "「7B 臂**必须显式给**，否则 adapter 与基座不匹配」。驱动等 v7full 训完后，用**它**补跑：")
    A("")
    A("```bash")
    A('"C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe" -X utf8 evals/exam_v4_student_eval.py \\')
    A("    --dir logs/holdout/tc1095_run_20261026 --arm R_nf4 \\")
    A("    --adapter logs/tmp/_mc4/arms_v7exp_20261102/s20261019 \\")
    A('    --snapshot "D:/hf-cache/hub/models--Qwen--Qwen2.5-7B-Instruct/snapshots/a09a35458c702b33eeacc393d103063234e8bc28" \\')
    A("    --max-new 8192 --out logs/tmp/_mc4/s116_v7exp_tc1095.json")
    A("```")
    A("")
    A("⚠ 注意输出结构不同：这把工具写 `recs`，而 `mc4_probe_eval.py` 写 `detailed.R_nf4` ⇒ "
      "驱动的 `report()` 读的是后者 ⇒ **补跑后仍需用 `recs` 自行复算 K-906 那 %d 道**，"
      "⛔ 不能指望驱动自动认出来。" % k["n"])
    A("")
    A("## 6 · 结论与边界")
    A("")
    A("· 判决：**这不是学生的失败，是仪器与基座不匹配**。⛔ 任何「v7 在 tc1095 上落后」的读法都不成立。")
    A("· ⛔ 本件不改 `mc4_probe_eval.py`（`mc4_decision_gate.py:17` 明写不改）、不改在跑的驱动、不起 GPU。")
    A("· ⭐ 真正的修复方向：**让仪器自己断言基座**（读 adapter 的 `lora_A` 宽度 vs 底模 `hidden_size`），"
      "⛔ 不是让每个调用方记得传 `--snapshot`。")
    A("")
    A("## 7 · 连锁效应：三个等待器挂在**永不产出**的哨兵上")
    A("")
    A("这是本缺陷真正的**代价**，⛔ 不是那条 `rc=4`。")
    A("")
    A("`_s193b`（迁移读数）与 `_s196`（基座读数 + 草稿纸探针）都把 **`s116_v7full_tc1095.json`** "
      "当「整条链跑完」的哨兵 —— 而**上面第 2 节证明它永远不会被产出**。")
    A("")
    A("| 脚本 | 挂的哨兵 | 等多久 | 到点做什么 |")
    A("|---|---|---:|---|")
    A("| `_s193b_compute_readout_20261103.py` | ⛔ 假 | **%d 分钟** | `return 5` ⇒ **不跑** |" % mins)
    A("| `_s196_post_v7_queue_20261103.py` | ⛔ 假 | **%d 分钟** | `return 5` ⇒ **不跑** |" % mins)
    A("| `_s193_dose_driver_20261103.py` | ⛔ 假 | **%d 分钟** | 它自己已写 DEFERRED，无所谓 |" % mins)
    A("")
    A("⚠ 它们的轮询起点是 02:19，上限 %d 分钟 ⇒ **次日 02:19 到点放弃**；"
      "而 v7 链（v7full 3 epoch × 519 步）在那之前早就训完了。"
      "⇒ **GPU 空转一整晚，整条后 v7 队列 100%% 丢失，且日志里只留下一行「超时 ⇒ 不跑」。**" % mins)
    A("")
    A("**真哨兵**：`_s116c_v7_driver_20261102.py::report()` 的**最后一句**无条件写 "
      "`logs/tmp/_mc4/s116_v7_READOUT.txt`。⚠ 保守性正是想要的：若 `train()` 失败，`main()` 提前 return、"
      "`report()` **不跑** ⇒ 哨兵不出现 ⇒ 等待器不启动（训练失败时不该把卡让给读数）。")
    A("")
    A("**处置（2026-11-03 09:15）**：建 `_r2` 副本只改哨兵那一行（反向归一化后与原文逐行相等），"
      "杀掉 4 个 `python.exe`（2 个 trampoline + 2 个真身，用 `psutil` 按 **argv 里的脚本名**匹配 —— "
      "⛔ 不用子串：`python -c` 的命令行会把被查询的名字自己也带上，那就是「查询自身被匹配」），"
      "复核残留 0，再起 r2。两条 r2 的日志已各自打印 `⏳ 等 …（s116_v7_READOUT.txt，最多 %d 分钟）`。" % mins)
    A("")
    A("⚠ 一条**不做**的事：⛔ 不伪造 `s116_v7full_tc1095.json` 让旧等待器「活过来」—— "
      "那等于伪造一份从未产生的 tc1095 读数，是隐藏失败实验。")
    A("")
    A("## 8 · 复算")
    A("")
    A("```bash")
    A('"C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe" -X utf8 \\')
    A("    docs/research/marathon-20261103/repro/_z53_probe_base_mismatch_20261103.py")
    A("```")
    A("")
    A("入口闸（9 道）：探针仍硬编码 3B 且**无** `--base` / `--snapshot` · adapter 的 `lora_A` 宽度恰为 %d、ffn %d · "
      "3B 指纹 2048/11008 · 驱动的 `eval_tc1095` 仍调它 · 10-30 的警告句仍在 · "
      "7B 评测器的告示句仍在 · 日志里那条 mismatch 恰为 %d→%d · K-906 锚点恰为 %d/%d/%d · "
      "**真哨兵由 `report()` 写** 且挂假哨兵的脚本集合恰为 %r。"
      % (hid[0], ffn, got, cur, k["n"], k["teacher_ok"], k["baseline_ok"], holders))
    md = "\n".join(L) + "\n"
    if not DRY:
        OUT.write_bytes(md.encode("utf-8"))

    P = []
    B = P.append
    B("")
    B("---")
    B("")
    B(PAPER_MARK + "：**3B 探针评 7B adapter**")
    B("")
    B("> 由 `repro/_z53_probe_base_mismatch_20261103.py` 追加（纯 LF · 幂等）。"
      "详细件 `DEFECT-PROBE-BASE-MISMATCH-20261103.md`。measured_at %s。" % now)
    B("")
    B("`scripts/mc4_probe_eval.py` 的底模**硬编码为 3B**（hidden %d / ffn %d），argparse 无任何改基座的参数；"
      "v7exp 的 adapter 是 **7B**（`lora_A [16, %d]` / ffn %d）⇒ 结构上不可能匹配。"
      "2026-11-03 09:00:49 实测崩在 `size mismatch ... [16, %d] → [16, %d]`。"
      % (c3["hidden_size"], c3["intermediate_size"], hid[0], ffn, got, cur))
    B("")
    B("⇒ 冻结主尺 K-906（n=%d，老师 %d、v6 基线 %d）上，**v7exp / v7full 一条读数都不会有**。"
      % (k["n"], k["teacher_ok"], k["baseline_ok"]))
    B("⚠ 这不是「隐藏失败」：读完整 `report()` 确认它会如实打印 `tc1095 （无）` —— 是**缺一次测量**。")
    B("")
    B("⚠ 这是**复发**：`scripts/_finface_arm_20261030.py` 在 10-30 就写过同一句警告并做了**本地**绕行。"
      "修复没有回到仪器上 ⇒ 下一批调用方照撞（准则 17 / 23）。")
    B("")
    B("⛔ **真代价在连锁效应上**：`_s193b`（迁移读数）与 `_s196`（基座读数 + 草稿纸探针）都把"
      "**永不产出**的 `s116_v7full_tc1095.json` 当收尾哨兵 ⇒ 各等 %d 分钟、到点 `return 5`「不跑」，"
      "而那时 GPU 早已空转一整晚。真哨兵是 `report()` 无条件写的 `s116_v7_READOUT.txt`；"
      "2026-11-03 09:15 已用 `_r2` 副本换哨兵并把两条队列重新挂上（旧进程已杀、残留复核 0）。" % mins)
    B("")
    B("⭐ 真正的修复方向：**让仪器自己断言基座**（adapter 的 `lora_A` 宽度 vs 底模 `hidden_size`），"
      "⛔ 不是让每个调用方记得传 `--snapshot`。补救 = 训练跑完后用 `evals/exam_v4_student_eval.py --snapshot <7B>` 补跑，"
      "并用它写出的 `recs` 自行复算 K-906（输出结构与该探针不同）。")
    B("")
    B("> 本块由 `repro/_z53_probe_base_mismatch_20261103.py` 追加（纯 LF · 幂等）· measured_at %s" % now)
    block = "\n".join(P) + "\n"

    if not DRY:
        b = PAPER.read_bytes()
        if b.count(b"\r\n"):
            raise SystemExit("⛔ 进来时就有 CRLF ⇒ 停")
        t = b.decode("utf-8")
        if PAPER_MARK not in t:
            out = (t.rstrip("\n") + "\n" + block).encode("utf-8")
            if b"\r\n" in out:
                raise SystemExit("⛔ 产出里有 CRLF ⇒ 停")
            PAPER.write_bytes(out)
            print("paper: %d B -> %d B" % (len(b), len(out)))
        else:
            if t.count(PAPER_MARK) != 1:
                raise SystemExit("⛔ 标记出现 %d 次 ⇒ 停" % t.count(PAPER_MARK))
            i = t.find(PAPER_MARK)
            j = t.rfind("\n---\n", 0, i)
            if j < 0:
                raise SystemExit("⛔ 找不到 §10.19 前的分隔线 ⇒ 停")
            kk = t.find("\n---\n", i)
            tail = t[kk:] if kk >= 0 else ""
            out = (t[:j] + block + tail).encode("utf-8")
            if b"\r\n" in out:
                raise SystemExit("⛔ 产出里有 CRLF ⇒ 停")
            if tail and not out.endswith(tail.encode("utf-8")):
                raise SystemExit("⛔ 替换后 §10.19 之后的正文被改动了 ⇒ 停")
            if out == b:
                print("paper: 幂等跳过（逐字节相同）")
            else:
                PAPER.write_bytes(out)
                print("paper: §10.19 段重写 %d B -> %d B" % (len(b), len(out)))

    print("3B 探针 hidden=%d ffn=%d | 7B adapter lora_A 宽=%d ffn=%d | 崩溃 %d→%d | K-906 %d 老师 %d 基线 %d"
          % (c3["hidden_size"], c3["intermediate_size"], hid[0], ffn, got, cur,
             k["n"], k["teacher_ok"], k["baseline_ok"]))
    if DRY:
        print(md)
    else:
        print("ok -> %s (%d B)" % (OUT.name, len(md.encode("utf-8"))))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
