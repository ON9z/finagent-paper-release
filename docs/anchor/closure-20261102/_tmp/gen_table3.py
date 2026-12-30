# -*- coding: utf-8 -*-
"""订正 2：上表摘句对 A109 / A20 / 52 三条取错了（取到「两次改判据」那句政策样板）。"""
from __future__ import annotations

import pathlib
import subprocess

ROOT = pathlib.Path(r"C:/Users/<USER>/finagent")
PROG = ROOT / "docs" / "anchor" / "closure-20261102" / "PROGRESS.md"
S = subprocess.run(["date", "+%Y-%m-%d %H:%M:%S"], capture_output=True, text=True).stdout.strip()

ROWS = [
    ("A109", "本仓没有『提交前必须全套绿』的强制 ⇒ 盘上没有坏实例可数（02:17 三分 = 判不了）",
     "用户（本行 C2 = 用户点头，L1；02:14 裁「归 (a) 真·建闸类」）",
     "候选形状两个（新鲜度判据 + 警告 vs 硬阻断），判据 = 那条 284 秒的提交前全套（本格逐字），若要落地须先裁选哪个形状"),
    ("A20", "三个盲区里 ① 已由 tests/test_defect_claim_gate.py 补上（在册）；②③ 是触发表的内容缺口，没有可数载体",
     "⚠ 两处归属打架：本格老段逐字「要闭本行须先裁『出口够不够』（那是改判据 ⇒ 归用户）」 vs 02:14 裁「待执行 · 归主会话」 ⇒ ⛔ 本线不替任何一方裁",
     "判据 =「报告里出现【存在性否定】且未给四路证据」（四路 = 注释-docstring · 配置 · 设计文档 · 记忆库；_QUIT/_QUIT_MEM 已定义）；要害在【出口强度】：登记要四路，钩子只要 _shows_where_looked"),
    ("52", "盘上找不到 pending_orders 的载体（find + 5 个库只读查询实跑 ⇒ 0）⇒ ⛔ 不能把『没有载体』写成『缺陷已不存在』",
     "主会话（02:14 裁「待执行」）；激活前提 = FAST_TRACK_READ_ONLY 设回 False（team-lead 2026-11-01 补 ⑦）",
     "SELECT COUNT(*) FROM pending_orders WHERE status='pending' AND created_at < datetime('now','-1 day') = 0；⚠ 今天它是【空满足】；另有可复跑 pytest tests/test_pending_orders_have_age_visibility.py -q ⇒ 2 passed"),
]

out = [f"### 订正 2 · 上表摘句对 3 条取错（生成于 {S}）", "",
       "⚠ 成因：上一版的「最后一条含『判据』的句子」被 D1 政策样板句（「**两次改判据**都往更严方向改」）命中 —— "
       "那是**动词**『改判据』，不是本条的判据。⇒ 这三条以下表为准，上表那三格作废（⛔ 不是我改了账本，只是本表取句错）。", "",
       "| id | 前提（摘句） | 谁能解（摘句） | 判据（摘句） |", "|---|---|---|---|"]
for a, b, c, d_ in ROWS:
    out.append(f"| {a} | {b} | {c} | {d_} |")
out += ["",
        "⭐ 顺带浮出一条**需你裁**的：**A20 同一格内两处归属不同** —— 老段「改判据 ⇒ 归用户」 vs 你 02:14 的「待执行 · 归主会话」。",
        "⛔ 本线没有替任何一方裁，也没有改那一格。可复制短句：「A20：出口强度（四路证据 vs 现有钩子）要不要改？改了归谁做？」", ""]

chunk = "\n".join(out) + "\n"
with open(PROG, "a", encoding="utf-8", newline="") as f:
    f.write(chunk)
print("WROTE", len(chunk.encode()), "bytes")
print("STAMP", S)
