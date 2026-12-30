# -*- coding: utf-8 -*-
"""批次 4：10 条 open 的三段式声明（锚点唯一性由脚本先断言）。"""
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
    "115": (
        f"⭐ {S} 本线三段式声明（只 append）—— 前提：本条是「半个修复」：_UTIL_TOL 族已带回归锁，COOLDOWN 族仍未做；"
        "谁能解：team-lead 排期（改代码 + 回归样例）；判据：COOLDOWN 族每个常量都有对应回归样例，"
        "且 AUDIT-S5#115 的 K5 否决由用户解除。⛔ 不 close（审计逐字 K5）。⛔ 未改代码、未动首标记"
    ),
    "123": (
        f"⭐ {S} 本线三段式声明（只 append）—— 前提：「删不删」＝用户决定，审计 D13（哪些已被删）未判；"
        "谁能解：用户；判据：三个口径各自的数（审计 57／09-29 点名 28／本轮剔除账本 30）在一份报告里并列且逐条处置。"
        "可复制短句：「123：这批死/重复脚本，删还是留？」⛔ 未删文件、未动首标记"
    ),
    "A133": (
        f"⭐ {S} 本线三段式声明（只 append）—— 前提：N1+规则那一格尚未跑（已排队 _queue_n1rule_20261021.sh）；"
        "谁能解：team-lead 排期；判据：预注册预测 live ≥ 237 且 0093/0094/0103 全改吐 医药生物，"
        "反例 = 任一仍吐 医药 ⇒ RULE_DID_NOT_TRANSFER_N1。⛔ 未改代码、未动首标记"
    ),
    "A142": (
        f"⭐ {S} 本线三段式声明（只 append）—— 前提：口径 A（41/58）与 B（0/58，limit=5）的差别有一半来自参数"
        "（B 的天花板 = limit/该行业全票）；谁能解：用户（定哪个口径是官方尺）；"
        "判据：同一条 raw 上补跑 limit＝全集的 B 口径。可复制短句：「A142：41 是口径 A 的数 —— 官方尺取 A，"
        "还是补跑 limit＝全集 的 B？」⛔ 未动首标记"
    ),
    "#80": (
        f"⭐ {S} 本线三段式声明（只 append）—— 前提：对象是【缺失的存活探针】，盘上无坏产物载体 ⇒ 三分 = 判不了；"
        "谁能解：用户（设计取舍：24h 尘封后换弱信号/健康页标灰）；判据：落地后对一条人为 stuck-running 样本能报出来。"
        "⛔ 未改代码、未动首标记"
    ),
    "K3": (
        f"⭐ {S} 本线三段式声明（只 append）—— 前提：PBO/CPCV 在 n_dates=16 上算不出稳定值（判据部分不可判）；"
        "谁能解：用户（是否新立项：更长样本，或换一个能在小块上稳定的过拟合判据）；"
        "判据：扩展样本后过四道闸（覆盖／缺失机制／置换 p<0.05／DSR≥0.95）。⛔ 未跑回测、未动首标记"
    ),
    "W9": (
        f"⭐ {S} 本线三段式声明（只 append）—— 前提：#160 已收口 ⇒「归属仍 #160」是一条断掉的线，残项无主；"
        "且 DROP 一列 = schema 变更（写生产库）；谁能解：用户逐字点名；判据："
        "SELECT COUNT(*) FROM news_articles WHERE is_analyzed=1 AND date(publish_time) >= '2026-09-11' 须为 0。"
        "可复制短句：「W9：is_analyzed 列 DROP 不 DROP？（#160 已闭，残项现无主）」⛔ 未写库、未动首标记"
    ),
    "W26": (
        f"⭐ {S} 本线三段式声明（只 append）—— 前提：① 不能读进程 env（风险面）② 分片「三个 webhook 为空」"
        "与 .env 实测非空是两套口径，未裁谁对；谁能解：我/team-lead（改从日志判）；"
        "判据：日志里 400 响应体含「空 webhook」字样 + 定位是哪条 _post 腿。⛔ 未读 env 值、未动首标记"
    ),
    "W57": (
        f"⭐ {S} 本线三段式声明（只 append）—— 前提：用户已裁 乙（北向 7 条留 B 档「有条件活」），"
        "41 条与 61 条「都先别动」；谁能解：用户（再裁 ①②③）；判据：① 41 条 A 档改判 ② 61 条三分法 "
        "③ 93 条未核族定位 —— 三件各有落盘。⛔ 未动判据、未动首标记"
    ),
    "W62": (
        f"⭐ {S} 本线三段式声明（只 append）—— 前提：②③④ 脚本面各要一个 generated_at 类字段（未落），"
        "读面未量过；谁能解：team-lead 排期（改脚本）；判据：python -X utf8 scripts/mechanism_self_service.py "
        "复量，且读面被量过一次。⛔ 未改代码、未动首标记"
    ),
}

lines = LEDGER.read_text(encoding="utf-8").split("\n")
rc = 0
for key in ["115", "123", "A133", "A142", "#80", "K3", "W9", "W26", "W57", "W62"]:
    text = B[key]
    assert "|" not in text and "\n" not in text, key
    forms = [f"| **{key}** |", f"| {key} |"]
    pref = None
    for f_ in forms:
        hits = [ln for ln in lines if ln.startswith(f_)]
        if len(hits) == 1:
            pref = f_
            break
    if pref is None:
        print(f"{key}: 无唯一锚点 ⇒ 跳过")
        rc |= 2
        continue
    f = TMP / f"b4_{key.replace('#','n')}.txt"
    f.write_text(text + "\n", encoding="utf-8")
    before = LEDGER.stat().st_size
    r = subprocess.run([PY, "-X", "utf8", "scripts/_ledger_edit.py", "append",
                        "--row", pref, "--text-file", str(f)],
                       cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8")
    after = LEDGER.stat().st_size
    rc |= r.returncode
    exp = len((text + "\n").encode())
    print(f"{key}: rc={r.returncode} delta={after-before} expect={exp} ok={(after-before)==exp}")
    print("   ", (r.stdout or r.stderr).strip().splitlines()[-1])
print("STAMP", S)
raise SystemExit(rc)
