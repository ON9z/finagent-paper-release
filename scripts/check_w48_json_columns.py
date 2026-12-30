# -*- coding: utf-8 -*-
"""`W48` 收口判据（可复跑，只读）—— 五个 json 列的【存量非法 JSON 已清零】，且**写者未回归**。

⭐ 口径**不在这里**（⛔ 不另写一把尺子）：默认口径的定义处 = `scripts/_fix_json_repr_columns.py`
   的文件头（「存量 5,279」那 5 个写者位点）。本脚本只做两件事：

  ① **第一通路（= 定义处自己）**：把那个脚本原样跑一遍（dry-run），取它两个逐字输出：
       `计划改写 = 0 格` ∧ 五个位点各自 `非法0`
     ⚠ 它自己的库路径是**硬编码**的 ⇒ 只在「默认生产库」模式下跑；换库（喂靶）时**显式跳过并打印**，
       ⛔ 不静默跳过（静默跳过 = 判据被空满足）。

  ② **第二通路（独立复量）**：直连同一个库（`mode=ro`），对**同一份列清单**各跑一条
     `json_valid(x) IS NOT 1` 计数 ⇒ 必须同为 0。
     （准则 07：否定结论必须换一条通路复核；⚠ 列清单**从定义处 import**，⛔ 不在这里重抄一遍，
       免得两处各自漂移。）

  ⭐ ②b **附加 clause（比定义处默认口径【严】一档，故意 fail-closed）**：
       定义处把**空串**排除在默认口径外（理由：空串无信息可还原 ⇒ 目标值只能靠人裁）。
       而本行 2026-10-09 已由用户逐字裁过、2,304 格空串已落 `[]` ⇒ 之后**空串应为 0**。
       ⇒ 这里额外断言 `空串 == 0`；它若 >0，说明有**新**的空串写入面 ⇒ 判据红。
       ⚠ 这一条是本脚本加的、⛔ **不是**定义处的默认口径 —— 所以它**自报家门**（见输出行 `[附加]`）。

用法：
    python -X utf8 scripts/check_w48_json_columns.py      # exit 0 = 满足 · 1 = 未满足 · 2 = 判不了
⚠ `FINAGENT_MARKET_DB` 可换库（喂靶用；换库时自动跳过通路 ①）。
⛔ 只读（真库以 `mode=ro` 打开）；⛔ 不写库、⛔ 不改文件、⛔ 不跑 --apply。
"""
from __future__ import annotations

import os
import re
import sqlite3
import subprocess
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

HERE = Path(__file__).resolve().parent
FIX = HERE / "_fix_json_repr_columns.py"
DEFAULT_DB = "<EXCLUDED_DATA_ROOT>/database/market_data.db"

# ⭐ 列清单从【定义处】import，⛔ 不重抄（两处各自漂移是这类判据最常见的坏法）
sys.path.insert(0, str(HERE))
import _fix_json_repr_columns as FIXMOD  # noqa: E402

TARGETS = [(t, c) for (t, c, _mode) in FIXMOD.TARGETS]

DB = os.environ.get("FINAGENT_MARKET_DB", DEFAULT_DB)
IS_DEFAULT = (DB == DEFAULT_DB)

bad: list[str] = []

if not os.path.exists(DB):
    print(f"W48 判据【判不了】: 库不存在 {DB}")
    sys.exit(2)

# ── 通路 ①：定义处脚本自己（只在默认生产库上跑）─────────────────────────────
if IS_DEFAULT:
    p = subprocess.run([sys.executable, "-X", "utf8", str(FIX)],
                       capture_output=True, text=True, encoding="utf-8")
    out = (p.stdout or "") + (p.stderr or "")
    print(f"W48 通路① `_fix_json_repr_columns.py`（dry-run）rc={p.returncode}")
    if p.returncode != 0:
        bad.append(f"① 定义处脚本 rc={p.returncode}（⛔ 非 0 ⇒ 不得判满足）")
    if "计划改写 = 0 格" not in out:
        bad.append("① 定义处脚本未打 `计划改写 = 0 格`")
    for t, c in TARGETS:
        hit = [ln for ln in out.splitlines() if t in ln and c in ln]
        if not hit:
            bad.append(f"① 输出里找不到 {t}.{c} 那一行")
        elif not any(re.search(r"非法0\s*$", ln) for ln in hit):
            bad.append(f"① {t}.{c} 定义处判出非法非 0: {hit[0].strip()!r}")
else:
    print(f"W48 通路① 【本次跳过】—— 定义处脚本的库路径是硬编码的（⛔ 不静默跳过）")

# ── 通路 ②：独立复量（直连 mode=ro）─────────────────────────────────────────
con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
print(f"W48 通路② 独立复量（{DB}，mode=ro）")
for t, c in TARGETS:
    tot = con.execute(f"SELECT count(*) FROM {t}").fetchone()[0]
    nul = con.execute(f"SELECT count(*) FROM {t} WHERE {c} IS NULL").fetchone()[0]
    # 空串：合法 JSON 的【否】也需要它 —— json_valid('') = 0，故单列出来报
    emp = con.execute(f"SELECT count(*) FROM {t} WHERE {c} = ''").fetchone()[0]
    badn = con.execute(
        f"SELECT count(*) FROM {t} WHERE {c} IS NOT NULL AND {c} <> '' "
        f"AND json_valid({c}) IS NOT 1").fetchone()[0]
    print(f"  {t}.{c:24s} 总{tot:6d} NULL{nul:5d} 空串{emp:5d} 非法JSON{badn:4d}")
    if badn:
        bad.append(f"② {t}.{c} 仍 {badn} 行非法 JSON")
    if emp:
        bad.append(f"②[附加] {t}.{c} 有 {emp} 个空串（⛔ 本行 2026-10-09 落地后应为 0）")
con.close()

if bad:
    print("W48 判据未满足：")
    for b in bad:
        print("   -", b)
    sys.exit(1)

print(f"W48 判据满足：五列（{len(TARGETS)} 个位点）非法 JSON 全 0 · 空串全 0 · "
      f"定义处脚本自报 `计划改写 = 0 格`")
