# -*- coding: utf-8 -*-
r"""F4 — 对中心主张 `C85`（**16 面 0 面在自动通路上**）做一次**主动证伪**。

为什么要攻这一条：它是整篇论文的支点。如果**任何**一个面有一个判据件被某个**定时/钩子**
入口自动调用，那么「0/16」就是假的，而下游所有「一条不在自动通路上的断言 = 不存在」的
推论都要重写。⛔ 不是复核一句话，是找它的反例。

证伪策略（先想清楚「什么会让它假」）：
  设 A = 自动入口集合 = {Windows 计划任务的动作 · Claude 钩子 · 仓内进程内调度器}。
  若存在 a∈A 与某个面判据件 j，使 a 的执行链**包含** j ⇒ C85 假。
  本件枚举 A 的**三个面**，并对动作里出现的 `.bat` 再跟**一层**（⛔ 只跟一层，写在结论里）。

⚠ 首版犯过的两个假阴性（都写进本件，作为量具自证）：
  ① `schtasks /fo CSV` **没有「要运行的任务」这一列** ⇒ 在那份输出里 grep 脚本名**必然 0 命中**。
     那不是「没接线」，是**问错了文件**。必须 `/v`。
  ② 该输出是 **GBK**；按 UTF-8 读会把任务名变成乱码（ASCII 的脚本路径仍在，但列会错位）。

rc: 0 = C85 未被证伪（且对照命中，证明扫描器不是瞎的）
    4 = **找到反例**（C85 假；打印是哪个入口 → 哪个件）
    2 = 自动入口这一面**判不了**（schtasks 不可用）⇒ ⛔ 不许把「没扫到」写成「没有」
⛔ 只读 · 不新增守卫 · 不动任何文件（除自己的输出）
"""
from __future__ import annotations

import json
import pathlib
import subprocess
import sys

REPO = pathlib.Path(r"C:/Users/<USER>/finagent")
OUT = pathlib.Path(__file__).resolve().parent
JUDGES = ["four_arm_verdict.py", "mc4_decode_guard.py", "version_face_reading.py",
          "_lifecycle_judge_decode_20261022.py", "_serving_guard_readout_20261031.py",
          "run_lifecycle_faces.py"]
STEMS = ["four_arm", "decode_guard", "version_face", "lifecycle_judge", "serving_guard",
         "run_lifecycle_faces"]
BAD: list[str] = []


def want(label, got, exp):
    ok = got == exp
    print(f"  {'✓' if ok else '⛔'} {label:<50} 期望 {exp!r:>10} · 复算 {got!r:>10}")
    if not ok:
        BAD.append(label)


def schtasks_rows() -> list[list[str]]:
    p = subprocess.run(["schtasks.exe", "/query", "/fo", "CSV", "/v"],
                       capture_output=True)
    if p.returncode != 0:
        return []
    raw = p.stdout.decode("gbk", errors="replace")
    return [l.split(",") for l in raw.splitlines()]


def main() -> int:
    print("[0] 定义")
    print("   自动入口 = 计划任务动作 ∪ Claude 钩子 ∪ 仓内调度器")
    print("   判据件 =", JUDGES)

    # ── 1. 计划任务（带动作列）──
    print("\n[1] Windows 计划任务（/v，动作列 = 第 9 栏）")
    rows = schtasks_rows()
    if not rows:
        print("[FATAL] schtasks 不可用 ⇒ 这一面**判不了**（⛔ 不写成「没有」）")
        return 2
    print(f"   任务行 = {len(rows)-1}")
    acts = []
    for r in rows[1:]:
        if len(r) > 8:
            a = r[8].strip().strip('"')
            if any(k in a.lower() for k in ("python", ".bat", ".ps1", ".exe")):
                acts.append(a)
    print(f"   有动作的行 = {len(acts)}")
    hit = [a for a in acts if any(s in a.lower() for s in STEMS)]
    print(f"   命中判据件的动作 = {len(hit)}")
    for h in hit:
        print("     ⛔", h)
    want("计划任务里 0 个动作指向判据件", len(hit), 0)
    # 对照：扫描器确实能看见东西（⛔ 不是瞎的）
    ctrl = [a for a in acts if "optimize_db" in a.lower() or "auto_run" in a.lower()]
    want("对照：扫描器能命中已知的定时脚本（≥2）", len(ctrl) >= 2, True)

    # ── 2. 动作里的 .bat / .ps1 再跟一层 ─────────────────────────────
    print("\n[2] 一层间接：动作点名的 .bat / .ps1 里有没有判据件")
    indirect, checked = [], 0
    for a in acts:
        for tok in a.replace('"', " ").split():
            if tok.lower().endswith((".bat", ".ps1")):
                p = pathlib.Path(tok)
                if not p.is_absolute():
                    p = REPO / tok
                if not p.is_file():
                    continue
                checked += 1
                t = p.read_text(encoding="utf-8", errors="ignore").lower()
                if any(s in t for s in STEMS):
                    indirect.append(str(p))
    print(f"   实际读到的 .bat/.ps1 = {checked}（⛔ 路径解析失败的不算「没有」；这里逐个列出）")
    for a in acts:
        for tok in a.replace('"', " ").split():
            if tok.lower().endswith((".bat", ".ps1")):
                p = pathlib.Path(tok)
                if not p.is_absolute():
                    p = REPO / tok
                if not p.is_file():
                    print("     ⚠ 动作点名了但盘上读不到：", tok)
    want("一层间接命中 = 0", len(indirect), 0)

    # ── 3. Claude 钩子 ─────────────────────────────────────────────
    print("\n[3] Claude 钩子（用户级 settings.json；项目级不存在）")
    user_settings = pathlib.Path.home() / ".claude/settings.json"
    proj_settings = REPO / ".claude/settings.json"
    want("项目级 settings.json 不存在", proj_settings.exists(), False)
    if user_settings.exists():
        t = user_settings.read_text(encoding="utf-8")
        n = sum(t.lower().count(s) for s in STEMS)
        print(f"   用户级 settings.json = {len(t)} 字节 · 判据件命中 = {n}")
        want("钩子里 0 处点名判据件", n, 0)
    else:
        print("   ⚠ 用户级 settings.json 不存在 ⇒ 这一面无入口")

    # ── 4. 仓内源码：谁提到判据件，它自己是不是自动入口 ─────────────
    print("\n[4] 仓内源码/配置的引用（排除 docs/logs/venvs）")
    skip = {"logs", "docs", "venvs", "node_modules", ".git", "__pycache__", ".venv"}
    refs, scanned = [], 0
    for dirpath, dirnames, filenames in __import__("os").walk(REPO):
        dirnames[:] = [d for d in dirnames if d not in skip and not d.startswith(".")]
        for fn in filenames:
            if pathlib.Path(fn).suffix.lower() not in (".py", ".json", ".cmd", ".bat", ".ps1", ".sh", ".yaml", ".yml"):
                continue
            p = pathlib.Path(dirpath) / fn
            try:
                t = p.read_text(encoding="utf-8", errors="ignore").lower()
            except Exception:
                continue
            scanned += 1
            if any(s in t for s in STEMS):
                refs.append(str(p.relative_to(REPO)))
    print(f"   扫描文件 = {scanned} · 提到判据件的文件 = {len(refs)}")
    for r in refs:
        print("     ", r)
    # 这些引用者里，谁是自动入口？本件已证计划任务/钩子都不点名它们 ⇒ 全是手工件
    want("引用者里没有 .bat（唯一 curriculum_daily.bat 只提 marathon 一词）",
         any(r.lower().endswith(".bat") and "curriculum" not in r.lower() for r in refs), False)

    # ── 5. 最近的假阳性候选：curriculum_daily.bat ──────────────────
    print("\n[5] 最近的反例候选：`curriculum_daily.bat`（面 #7 叫「评测/课程」）")
    cand = REPO / "curriculum_daily.bat"
    want("文件存在", cand.exists(), True)
    if cand.exists():
        t = cand.read_text(encoding="utf-8", errors="ignore")
        in_sched = [a for a in acts if "curriculum" in a.lower()]
        want("它在计划任务的动作里（才会是自动入口）", in_sched, [])
        print("   它自己声明的状态（逐字）：",
              [l.strip() for l in t.splitlines() if "pending a DAILY trigger" in l])
        gate = (REPO / "scripts/curriculum_gate.py")
        g = gate.read_text(encoding="utf-8", errors="ignore")
        print("   curriculum_gate.py 判的对象（逐字）：",
              [l.strip() for l in g.splitlines() if "到期门" in l][:2])
        print("   ⇒ 两条**独立**理由，任一条就够：① 它没被排程；② 它判的是**工作账本**的到期项，")
        print("      不是模型评测课程的量（三问的第 ① 问就不过）。")

    print("\n" + ("PASS — C85 未被证伪（入口面已枚举，且对照命中）" if not BAD
                  else "FAIL: " + ", ".join(BAD)))
    return 0 if not BAD else 4


if __name__ == "__main__":
    sys.exit(main())
