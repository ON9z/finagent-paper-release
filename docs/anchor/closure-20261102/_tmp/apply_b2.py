# -*- coding: utf-8 -*-
"""批次 2：9 条 open 的三段式声明。锚点自动定位（要求唯一）。"""
from __future__ import annotations

import pathlib
import subprocess
import sys

ROOT = pathlib.Path(r"C:/Users/<USER>/finagent")
LEDGER = ROOT / "docs" / "backlog-master-20260917.md"
TMP = ROOT / "docs" / "anchor" / "closure-20261102" / "_tmp"
PY = sys.executable

S = subprocess.run(["date", "+%Y-%m-%d %H:%M"], capture_output=True, text=True).stdout.strip()

B = {
    "A56": (
        f"⭐ {S} 本线三段式声明（只 append）—— 前提：用户 2026-09-26「修④保⑤」逐字保留 ⏳ 显示 ⇒ 与实质工作无关；"
        "谁能解：用户；判据：无（这是一条显示决定，⛔ 不是待办）。⚠ 实质工作（方向件 §10 落盘）已于 11-01 完成、"
        "11-02 复核在盘（44,942 B）。可复制短句：「A56：是否解除『修④保⑤』的保留显示，让本行收口？」"
    ),
    "A26": (
        f"⭐ {S} 本线三段式声明（只 append）—— 前提：① A38 的「LLM 出候选进同一套 10 闸门」口径未定 "
        "② .env 无 IWENCAI_API_KEY ⇒ query_iwencai_stocks 在 key 判断处提前 return ③ 双账户审计只补了鳄鱼侧；"
        "谁能解：用户（定 A38 口径 + 配 key）；判据：grep -n \"^AI_SELECT_ENABLED\" src/agent/orchestrator.py 应得 True，"
        "且 .env 里该 key 存在（⚠ 只打 key_len、⛔ 不读值），且 llm_call_log 出现猎豹账户行。⛔ 未改代码、未动首标记"
    ),
    "A80": (
        f"⭐ {S} 本线三段式声明（只 append）—— 前提：触发点① 是日历日 2027-03-31（未到）；② 本轮结清；③ 轮 94 结清；"
        "谁能解：时间（到期日是唯一动作）；判据：到期日重跑三条通路（AST import 图／%shadow% 表／factor_hypotheses 行数），"
        "并在 #6 数据侧解冻时重核 ②。⛔ 无待办、⛔ 未动首标记"
    ),
    "A95": (
        f"⭐ {S} 本线三段式声明（只 append）—— 前提：可用内存 4,202.5 MB（10-31 读数），而 factor_env_map.run() 实测增长约 5 GB，"
        "且 R1 训练与收尾链在跑 ⇒ 条件是内存，⛔ 不是代码；谁能解：等训练收尾链结束，由 team-lead 排期跑；"
        "判据：收尾后在同一台机用守卫外壳跑，记整棵子树 RSS 峰值 < 可用内存/2。⛔ 本笔未跑、未动首标记"
    ),
    "A87": (
        f"⭐ {S} 本线三段式声明（只 append）—— 前提：到期点 466 交易日 ≈2028-08 未到；且本仓日历上界实测 2026-12-31 "
        "⇒ 466 这个数现在算不出来（用什么算的仍未核）；谁能解：时间 + 日历上界延伸后由 team-lead 重算；"
        "判据：到期日复核，或日历上界延伸后重算 466 交易日。可复制短句：「A87：466 交易日要不要按现日历上界先重算一次？」"
    ),
    "A71": (
        f"⭐ {S} 本线三段式声明（只 append）—— 前提：⑥ 的优化（industry/delist/report_date 转 category 约省 600MB）"
        "会静默换成本分档（date 参与字符串比较、混 concat/merge 会降级）⇒ 须显式立项；谁能解：用户批立项 + team-lead 排期；"
        "判据：逐列改 + 改前/改后逐日 IC 逐位相同（双向夹逼）。⛔ 本笔不改代码、未动首标记"
    ),
    "N5": (
        f"⭐ {S} 本线三段式声明（只 append）—— 前提：① 生产者 A95 的内存条件未成立（4,202.5 MB < 约 5 GB 增长）"
        "② 零消费者 ③ 未接线 ⇒ 会再停更；谁能解：内存条件解除后 team-lead 重跑；接线或退役 = 用户裁；"
        "判据：grep -rln factor-environment-map src/ scripts/ tests/ 的命中数 > 1（出现真消费者），或调度表出现 env 事件。"
        "可复制短句：「N5：这个零消费者且未调度的环境图，接线还是退役？」"
    ),
    "N6": (
        f"⭐ {S} 本线三段式声明（只 append）—— 前提：计数单位已定为「or 0 字面 676 处」，但「哪一类 or 0 算缺陷」没有判据 "
        "⇒ 无法逐处判定（现状 = 只登记）；谁能解：team-lead 定扫描判据（MECH_FROZEN 下不新增闸）；"
        "判据：按该判据跑，高危子集 = 0 或逐条有处置标记。可复制短句：「N6：676 处 or 0，判据定成什么才算处置完？」"
    ),
    "T4": (
        f"⭐ {S} 本线三段式声明（只 append）—— 前提：FastTrack 守卫 FAST_TRACK_READ_ONLY=True 使该路今天不可达"
        "（阻断甲：portfolio.py 的 return :131 早于 _session :133）；谁能解：用户（下单口启用前必修）；"
        "判据：把 return 挪到 _session 之后，并跑一次 paper 交易路径的单测，AttributeError 不再出现。"
        "⛔ 本笔不改代码、未动首标记"
    ),
}

lines = LEDGER.read_text(encoding="utf-8").split("\n")
rc_all = 0
for key in ["A56", "A26", "A80", "A95", "A87", "A71", "N5", "N6", "T4"]:
    text = B[key]
    assert "|" not in text and "\n" not in text, key
    cands = [i for i, ln in enumerate(lines, 1)
             if ln.startswith(f"| **{key}** |") or ln.startswith(f"| {key} |")]
    if len(cands) != 1:
        print(f"{key}: 锚点命中 {len(cands)} 行 ⇒ 跳过")
        rc_all |= 2
        continue
    f = TMP / f"b2_{key}.txt"
    f.write_text(text + "\n", encoding="utf-8")
    before = LEDGER.stat().st_size
    r = subprocess.run(
        [PY, "-X", "utf8", "scripts/_ledger_edit.py", "append",
         "--row", f"| **{key}** |", "--text-file", str(f)] if lines[cands[0]-1].startswith(f"| **{key}** |")
        else [PY, "-X", "utf8", "scripts/_ledger_edit.py", "append", "--row", f"| {key} |", "--text-file", str(f)],
        cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8",
    )
    after = LEDGER.stat().st_size
    rc_all |= r.returncode
    exp = len((text + "\n").encode())
    print(f"{key}: rc={r.returncode} delta={after-before} expect={exp} ok={(after-before)==exp}")
    print("   ", (r.stdout or r.stderr).strip().splitlines()[-1])
print("STAMP", S)
raise SystemExit(rc_all)
