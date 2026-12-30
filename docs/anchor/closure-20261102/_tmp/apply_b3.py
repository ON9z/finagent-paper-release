# -*- coding: utf-8 -*-
"""批次 3：8 条 open 的三段式声明。⚠ 数字 id 有重号 ⇒ 用【该行自己内容的唯一前缀】定位。"""
from __future__ import annotations

import pathlib
import subprocess
import sys

ROOT = pathlib.Path(r"C:/Users/<USER>/finagent")
LEDGER = ROOT / "docs" / "backlog-master-20260917.md"
TMP = ROOT / "docs" / "anchor" / "closure-20261102" / "_tmp"
PY = sys.executable
S = subprocess.run(["date", "+%Y-%m-%d %H:%M"], capture_output=True, text=True).stdout.strip()

JOBS = [
    ("| 1 | 🔴🔴", "1", (
        f"⭐ {S} 本线三段式声明（只 append）—— 前提：10-12/10-13 两日回填未跑（5.4GB 重活不能与 DCell 评测抢内存；"
        "⑤ 疑似被 web_server 重启打断，⚠ 未核）；谁能解：评测链结束后由 team-lead 触发（S2 已授权）；"
        "判据：用修复后的 rebuild() 回填那两日，且 scripts/_smoke_factor_pnl_horizon_residency.py 的 max_resident=1、"
        "回填后两日 factor_pnl 行数 > 0。⛔ 本笔未跑回填、未动首标记"
    )),
    ("| 4 | `factor_registry` seed", "4", (
        f"⭐ {S} 本线三段式声明（只 append）—— 前提：剩的那一半 = 加 cron 自动化 ⇒ 撞 MECH_FROZEN；"
        "谁能解：用户（解冻）；判据：grep -rn \"seed()\" src/ 出现 CLI 之外的调用点，或调度表出现 seed 的每日事件。"
        "可复制短句：「4：是否解冻加一条 cron 每日同步 factor_registry？」⛔ 未改代码、未动首标记"
    )),
    ("| 14 | 699 万根", "14", (
        f"⭐ {S} 本线三段式声明（只 append）—— 前提：未立项 + K1/K8；谁能解：用户（立项或退役）；"
        "判据：grep -rn futures_minute --include=*.py . 出现因子/研究消费方。"
        "可复制短句：「14：699 万根期货分钟线无消费者 —— 立项还是退役？」⛔ 未动首标记"
    )),
    ("| 16 | 观察表", "16", (
        f"⭐ {S} 本线三段式声明（只 append）—— 前提：逐表 cadence 尚未落成配置（3 张同沿 + plate_boom 事件驱动已裁，"
        "但未写进代码），且 10-08 未回填；谁能解：team-lead 排期（代码改动）；"
        "判据：本格 ① 自带的那四条 SELECT，在 10-08 与 10-15 两日都得到预期值。⛔ 未改代码、未写库、未动首标记"
    )),
    ("| 56 | 鳄鱼盘后", "56", (
        f"⭐ {S} 本线三段式声明（只 append）—— 前提：审计逐字「不许 close」＋无对照组/无基准"
        "（⛔ 不判 56.1% 赢率好不好）；谁能解：用户（解除该否决或给一条基准）；"
        "判据：重跑 logs/tmp/_cc44_20261030/t2_remeasure_20261030.py 得 mean/median/win_rate。"
        "可复制短句：「56：82 笔 BUY 的次日收益均值 0.50%，要不要给一条基准或对照组？」"
    )),
    ("| 57 | 猎豹全宇宙", "57", (
        f"⭐ {S} 本线三段式声明（只 append）—— 前提：是否补 750 轮转分批 = 架构决定（09-28 已裁粒度 = 决策时刻可见性，"
        "但未决定补）；谁能解：用户；判据：replay 回测含轮转后重跑，与现读数对比。"
        "可复制短句：「57：要不要把 750 轮转分批补进 replay 回测？」⛔ 未改代码、未动首标记"
    )),
    ("| 60 | `gh` CLI", "60", (
        f"⭐ {S} 本线三段式声明（只 append）—— 前提：是否为了其他用途登录 gh = 产品取舍"
        "（gh 未登录这件事本身已实测【非静默】，见 A24）；谁能解：用户；"
        "判据：gh auth status 的登录态，以及用到 gh 的闸是否改成「不可用 ⇒ 红」。"
        "可复制短句：「60：gh CLI 要不要登录（PAT）？」⛔ 未改代码、未动首标记"
    )),
    ("| 95 | 交易路中低", "95", (
        f"⭐ {S} 本线三段式声明（只 append）—— 前提：7 项合一，结构上需先拆行，而拆行该由人判；"
        "谁能解：用户（批准拆行，或逐项裁）；判据：7 个子项各有独立状态（现状：2 项已修、1 项改标设计如此、其余未动）。"
        "⛔ 本笔不拆行、未改代码、未动首标记"
    )),
]

rc = 0
for anchor, name, text in JOBS:
    assert "|" not in text and "\n" not in text, name
    f = TMP / f"b3_{name}.txt"
    f.write_text(text + "\n", encoding="utf-8")
    before = LEDGER.stat().st_size
    r = subprocess.run([PY, "-X", "utf8", "scripts/_ledger_edit.py", "append",
                        "--row", anchor, "--text-file", str(f)],
                       cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8")
    after = LEDGER.stat().st_size
    rc |= r.returncode
    exp = len((text + "\n").encode())
    print(f"{name}: rc={r.returncode} delta={after-before} expect={exp} ok={(after-before)==exp}")
    print("   ", (r.stdout or r.stderr).strip().splitlines()[-1])
print("STAMP", S)
raise SystemExit(rc)
