# -*- coding: utf-8 -*-
"""批次 1：给 8 条 open 补【三段式】挂起/上报声明。时刻、写文本、写账本同一条命令。"""
from __future__ import annotations

import pathlib
import subprocess
import sys

ROOT = pathlib.Path(r"C:/Users/<USER>/finagent")
LEDGER = ROOT / "docs" / "backlog-master-20260917.md"
TMP = ROOT / "docs" / "anchor" / "closure-20261102" / "_tmp"
PY = sys.executable

ts = subprocess.run(["date", "+%Y-%m-%d %H:%M"], capture_output=True, text=True)
assert ts.returncode == 0
S = ts.stdout.strip()

B = {
    "A66": (
        f"⭐ {S} 本线三段式声明（只 append；⛔ 未翻首标记）—— 前提：审计 D12 逐字「条目没有任何一句给出"
        "『这 25 项算什么状态才叫做完』」⇒ 缺的是【完成定义】，⛔ 不是执行力（残项那条写死天数已于 10-06 改掉）；"
        "谁能解：用户（或用户指定的审计方）给出 25 项的完成口径，或裁「整表转观察池」；"
        "判据：docs/session-findings-20260924.md 那 25 项逐条有处置标记（现状：多数未处置）。"
        "可复制短句：「A66：25 项未挂项清单，你要『逐条处置』还是『整表转观察池』？AUDIT-S3 的『不许 close』是否解除？」"
        "⛔ 本笔未改文件、未动首标记、未改计数"
    ),
    "A134": (
        f"⭐ {S} 本线三段式声明（只 append）—— 前提：外部退市收益源未到手（用户 2026-10-31 已裁：⛔ 不合成出场价、"
        "⛔ 不改判据）；谁能解：外部数据源（采购/接入）＝用户侧；判据：拿到源后重跑本条那条四元组 SQL，"
        "当 last_on_or_after = delisted 时重立判据（当前读数 439/123/316/0）。⛔ 本笔未改代码、未写库、未动首标记"
    ),
    "A62": (
        f"⭐ {S} 本线三段式声明（只 append）—— 前提：本行是【常驻可证伪判据】（src/ 生产代码里传 sigma_eta 的命中 = 0），"
        "⛔ 不是等某个裁决（⑥ 的等待对象 01:01 已到）；谁能解：无人能「做完」它 —— 它只在变假条件触发时动作"
        "（一旦非测试代码开始传 sigma_eta）；判据：AST/grep 扫 src/ 的 sigma_eta 传参命中数（今 = 0）。"
        "⚠ 审计 AUDIT-S3 逐字「不许 close」⇒ 要把它移出未收口，须用户先解除该否决。可复制短句："
        "「A62：这条常驻判据行是否转观察池？AUDIT-S3 的『不许 close』是否解除？」⛔ 未改代码、未动首标记"
    ),
    "A178": (
        f"⭐ {S} 本线三段式声明（只 append）—— 前提：修它要改生产文件（orchestrator.py 的 :128/:143/:155 仓储传参、"
        "price_volume_score 供数、:87 一致性集合收窄）⇒ 生产面改动须用户点名；谁能解：用户（授权修）＋ team-lead（排期）；"
        "判据：修后 compute_sentiment_from_db 的返回值不再恒等于同一个常数（三处落点已定位，"
        "⚠ 本笔不宣称哪一处是唯一成因）。⛔ 未改代码、未写库、未动首标记"
    ),
    "A177": (
        f"⭐ {S} 本线三段式声明（只 append）—— 前提：要让闸判「是不是追加行」需要一份可机读白名单"
        "（例如描述首词白名单），而白名单本身没人定过；谁能解：用户定白名单口径，team-lead 实现 Gate G"
        "（排在 F_P 之后）；判据：Gate G 新增用例「同节撞号且非追加行 ⇒ 红」，并喂一条真撞号样本证明它会红。"
        "⛔ 未改代码、未动首标记"
    ),
    "A68": (
        f"⭐ {S} 本线三段式声明（只 append）—— 前提：本条从未定义「什么叫做完」（格内只有『待办（2026-09-24 登记）』"
        "＋一条复核指针）；谁能解：用户裁 —— 并入 A20 的表述规范，或明确「观察期内不再出现同形表述」即算完；"
        "判据：按所选口径可复跑（并入 ⇒ 以 A20 那条闸的红/绿为准；观察 ⇒ 账本内同形表述的新增条数 = 0）。"
        "可复制短句：「A68：并入 A20 的表述规范，还是转观察池？」⛔ 未改文件、未动首标记"
    ),
    "A70": (
        f"⭐ {S} 本线三段式声明（只 append）—— 前提：两件设计项（放宽权重格至可表达 <1／加做空或排除高组形态）"
        "都改判决机制 ⇒ 须先立预注册（本仓硬规矩：改口径由冻结计划定）；谁能解：用户批预注册口径，team-lead 排期实现；"
        "判据：① 权重格放宽后用 w=-0.25/-0.5 重跑四臂并落表；② 新形态进 _backtest_series 后用它重跑 Sloan "
        "可交易形态并落表。⛔ 未改代码、未动首标记"
    ),
    "A135": (
        f"⭐ {S} 本线三段式声明（只 append）—— 前提：① .env 加密与权限方案未定（用户逐字「先定加密与权限」）"
        "② minute_bars.db 在两个备份日之间最多 6 天只存在于活盘；谁能解：用户（裁 .env 方案 + 备份频率）；"
        "判据：下一次定时备份实跑后，备份树里 docs/scripts/src 三项与 .env 的命中数（现 = 0），"
        "以及 minute_bars 的备份间隔是否 ≤ 用户所裁上限。⛔ 未改文件、未写库、未动首标记"
    ),
}

rc_all = 0
for key in ["A66", "A134", "A62", "A178", "A177", "A68", "A70", "A135"]:
    text = B[key]
    assert "|" not in text and "\n" not in text, key
    f = TMP / f"b1_{key}.txt"
    f.write_text(text + "\n", encoding="utf-8")
    before = LEDGER.stat().st_size
    r = subprocess.run(
        [PY, "-X", "utf8", "scripts/_ledger_edit.py", "append",
         "--row", f"| **{key}** |", "--text-file", str(f)],
        cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8",
    )
    after = LEDGER.stat().st_size
    rc_all |= r.returncode
    exp = len((text + "\n").encode())
    print(f"{key}: rc={r.returncode} delta={after-before} expect={exp} ok={(after-before)==exp}")
    print("   ", (r.stdout or r.stderr).strip().splitlines()[-1])
print("STAMP", S)
raise SystemExit(rc_all)
