# -*- coding: utf-8 -*-
"""GOAL §0.3 的 16 面 × `docs/marathon/**` 命中普查（只读 · 可复跑 · 零副作用）。

存在理由（2026-10-17 建）：
  本线多处写过形如「X **只出现在** Y」「期望 **0**」「某词 = 0 文件」的断言。
  它们的判据集 = `docs/marathon/**` —— 一个**随工作单调增长**的集合
  ⇒ 这类断言是【时点量写成了状态量】（记忆 `work-style-point-in-time-vs-state`），
  **会在没有任何人动过它的情况下静默变假**。
  实测多处已变假，逐处见 `AUDIT-20261017.md` 的 S-6。

  本脚本 = 那条主张的**可复跑判据**。
  ⛔ **不新增钩子** —— 用户明写不许为此加钩子（原文逐字见 `A5-llm-instantiation.md`）。

设计（两条，都是为了不重犯本件要治的那个病）：
  · 面名**从 `GOAL.md §0.3` 的清单解析**，⛔ **不硬编码** ⇒ 本脚本**不含任何面名**
    ⇒ 它**不会把自己算进命中**（记忆 `work-style-generator-must-not-match-its-own-glob`）。
  · 扫描**显式**跳过 `__pycache__`；跳过本脚本自己（防御性，即使它不含面名）。

用法：
    python -X utf8 docs/marathon/face_claim_census.py             # 人读
    python -X utf8 docs/marathon/face_claim_census.py --state     # 只查 STATE §2 的逐面覆盖
    python -X utf8 docs/marathon/face_claim_census.py --selftest  # 喂靶（准则 10）
"""
from __future__ import annotations

import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = Path(__file__).resolve().parent          # docs/marathon/
GOAL = ROOT / "GOAL.md"
STATE = ROOT / "STATE-20261017.md"
SELF = Path(__file__).resolve()

SKIP_DIRS = {"__pycache__"}
SUFFIXES = {".md", ".py"}


# ---------------------------------------------------------------- 解析
def parse_goal_faces(goal_text: str) -> list[str]:
    """从 `GOAL.md §0.3` 的「目标面清单」表解析面名（⛔ 不硬编码面名）。"""
    faces: list[str] = []
    for raw in goal_text.splitlines():
        s = raw.strip()
        if not (s.startswith("| 用户点名") or s.startswith("| 我补")):
            continue
        cells = [c.strip() for c in s.strip("|").split("|")]
        if len(cells) < 2:
            continue
        for part in cells[-1].split("·"):          # · 是 U+00B7
            name = part.replace("*", "").strip()
            if name:
                faces.append(name)
    return faces


def parse_state_rows(state_text: str) -> list[str]:
    """从 `STATE-20261017.md §2` 的表解析行名（第一列是序号的那些行）。"""
    rows: list[str] = []
    in_sec = False
    for raw in state_text.splitlines():
        s = raw.strip()
        if s.startswith("## "):
            in_sec = s.startswith("## 2.")
            continue
        if not in_sec or not s.startswith("|"):
            continue
        cells = [c.strip() for c in s.strip("|").split("|")]
        if len(cells) >= 2 and cells[0].isdigit():
            rows.append(cells[1])
    return rows


def iter_scan_files() -> list[Path]:
    out = []
    for p in sorted(ROOT.rglob("*")):
        if not p.is_file() or p.suffix not in SUFFIXES:
            continue
        if any(part in SKIP_DIRS for part in p.parts):
            continue
        if p.resolve() == SELF:
            continue
        out.append(p)
    return out


def word_hits(files: list[Path], word: str) -> list[tuple[str, int, str]]:
    """返回 [(相对路径, 行号, 该行 strip 后前 90 字)]。"""
    out: list[tuple[str, int, str]] = []
    for p in files:
        try:
            text = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        try:
            rel = str(p.relative_to(ROOT)).replace("\\", "/")
        except ValueError:                       # ⚠ 喂靶用的临时件在 ROOT 之外
            rel = p.name
        for i, line in enumerate(text.splitlines(), 1):
            if word in line:
                out.append((rel, i, line.strip()[:90]))
    return out


# ---------------------------------------------------------------- 喂靶
def _selftest() -> int:
    """证明「匹配器不是恒真」：拿**真的** `word_hits` 喂一段种好已知有/已知无的文本。

    ⚠ 喂的是**本脚本真用的那个函数**，⛔ 不是另写一个只在这一节里绿的东西
    （记忆 `work-style-probe-must-use-the-objects-own-builder` 的同族）。
    """
    import tempfile

    fake_faces = ["ALPHAFACE", "BETAFACE"]
    got = parse_goal_faces("| 用户点名 | **ALPHAFACE** · **BETAFACE** |")
    ok_parse = got == fake_faces
    print("[SELFTEST] 解析目标面清单 : %s  (%r)" % ("PASS" if ok_parse else "FAIL", got))

    ok_find = False
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "planted.md"
        p.write_text("line1\nzzz ALPHAFACE zzz\nALPHAFACE again\n", encoding="utf-8")
        got_hits = word_hits([p], "ALPHAFACE")
        gone = word_hits([p], "BETAFACE")
        ok_find = (len(got_hits) == 2) and (len(gone) == 0)
        print("[SELFTEST] 真匹配器 已知有/已知无: %s  (有=%d 期望 2 / 无=%d 期望 0)"
              % ("PASS" if ok_find else "FAIL", len(got_hits), len(gone)))

    ok_empty = parse_goal_faces("no table here") == []
    print("[SELFTEST] 入口条件（无表 ⇒ 必须红）: %s" % ("PASS" if ok_empty else "FAIL"))

    rc = 0 if (ok_parse and ok_find and ok_empty) else 1
    print("[SELFTEST] RESULT = %s (rc=%d)" % ("OK" if rc == 0 else "RED", rc))
    return rc


# ---------------------------------------------------------------- main
def main(argv: list[str]) -> int:
    if "--selftest" in argv:
        return _selftest()

    goal_text = GOAL.read_text(encoding="utf-8", errors="replace")
    faces = parse_goal_faces(goal_text)
    if not faces:
        print("⛔ 解析不出面名 —— 入口条件不成立（⛔ 这不等于「通过」）")
        return 2

    files = iter_scan_files()
    state_rows = parse_state_rows(STATE.read_text(encoding="utf-8", errors="replace"))
    state_blob = "\n".join(state_rows)

    if "--state" in argv:
        print("=== STATE §2 逐面覆盖（规则 = 面的任一 `/` 分段**字面**出现在 §2 行名里）===")
        miss = []
        for f in faces:
            parts = [x.strip() for x in f.split("/") if x.strip()]
            hit = next((p for p in parts if p in state_blob), None)
            if hit:
                print("  ✅ %-16s ← 字面命中「%s」" % (f, hit))
            else:
                miss.append(f)
                print("  ❌ %-16s ← §2 行名里**无**任何分段字面命中" % f)
        print("\n❌ 未覆盖 = %d 面：%s" % (len(miss), " · ".join(miss) if miss else "（无）"))
        print("⚠ 本行是**字面**读数（= 下界）。另有 **2 处宽映射**（那是**判断**，⛔ 不是 grep）"
              "—— 逐处逐字见 `A5-llm-instantiation.md §2.5.1c`。")
        print("   ⇒ ⚠ 两个数都要报（字面 / 扣掉宽映射后）；⛔ 不许只报好看的那个。")
        return 0

    print("=== 面数 = %d（解析自 GOAL.md §0.3）· 扫描文件 = %d 件（跳过 __pycache__ 与本脚本）==="
          % (len(faces), len(files)))
    print()
    print("%-16s %6s  %s" % ("面", "命中", "首次命中（前 3 处）"))
    print("-" * 100)
    for f in faces:
        hs = word_hits(files, f)
        head = " · ".join("%s:%d" % (a, b) for a, b, _ in hs[:3]) if hs else "（0 命中）"
        print("%-16s %6d  %s" % (f, len(hs), head))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
