# -*- coding: utf-8 -*-
"""自证器（09-19 机制四修）—— 每一项都「拿坏样本喂进去，亲眼看它 FAIL」。

存在理由（记忆 `work-style-guard-must-fail-on-known-bad`）:
  **「测试通过」不等于「测到了东西」。** 本文件把当天四项修复的
  「坏版本 → FAIL？好版本 → PASS？」两张表**一次性重放**，供任何人复跑核对：
      python scripts/_selfproof_mech_fixes.py

覆盖（逐项）:
  ① backlog_status  🚧 块正则 —— 坏版本只认「划掉的」⇒ 13 项只进 4 项
  ② lessons_gate    R 规则        —— 坏版本全文件扫 ⇒ 注入 17 条(含「已被删除」)
  ③ checklist       hook↔gate    —— 坏版本口径不一致 ⇒ 5 个形态对不上
  ④ fence_check     pre-commit    —— 坏样本未闭合围栏 ⇒ 守卫块必须拦
  ⑤ 新鲜度哨兵                     —— 坏样本表落后 5 交易日 ⇒ 必须 FAIL + rc=1

⚠ 只读：不写库、不改仓库。③ 的坏版本用**临时目录里重建的修前脚本**跑真测试文件。
"""
from __future__ import annotations

import importlib.util
import json
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = Path(__file__).resolve().parent.parent
PY = sys.executable
OK, NG = "✅", "❌"


def _load(name: str, rel: str):
    s = importlib.util.spec_from_file_location(name, ROOT / rel)
    m = importlib.util.module_from_spec(s)
    sys.modules[name] = m
    s.loader.exec_module(m)
    return m


def head(t: str) -> None:
    print("\n" + "=" * 78)
    print(t)
    print("=" * 78)


# ── ① backlog_status：坏正则 vs 好正则 ────────────────────────────────────
def proof1() -> bool:
    head("① backlog_status.py —— 🚧 活动挂起项块（坏正则 vs 好正则）")
    lines = (ROOT / "docs/backlog-master-20260917.md").read_text(
        encoding="utf-8", errors="replace").splitlines()
    i = next(n for n, l in enumerate(lines) if l.startswith("## 🚧 活动挂起项"))
    j = next(n for n, l in enumerate(lines) if n > i and l.startswith("## "))
    seg = lines[i:j]
    OLD = r"^(✅|⏳|⛔|🚧)?\s*~~?\*?\*?([A-Z]\d+)\*?\*?~~?"
    NEW = r"^(✅|⏳|⛔|🚧)?\s*~{0,2}\*?\*?([A-Z]\d+)\*?\*?~{0,2}"
    rows = [l for l in seg if l.startswith("|")]
    truth = sum(1 for l in rows if re.match(r"^(~~)?\*{0,2}[A-Z]\d+",
                                            l.strip("|").split("|")[0].strip()))
    out = {}
    for tag, pat in (("BAD(修前)", OLD), ("GOOD(修后)", NEW)):
        ids = []
        for l in rows:
            c = [x.strip() for x in l.strip("|").split("|")]
            if not c or set(c[0]) <= set("-: ") or c[0] == "#":
                continue
            m = re.match(pat, c[0])
            if m:
                ids.append(m.group(2))
        out[tag] = ids
        print(f"  {tag:11} -> {len(ids):>2} 项 {ids}")
    print(f"  真相（块内数据行）   -> {truth:>2} 项")
    bad_ok = len(out["BAD(修前)"]) < truth
    good_ok = len(out["GOOD(修后)"]) == truth
    print(f"  {OK if bad_ok else NG} 坏版本确实漏（{len(out['BAD(修前)'])} < {truth}）"
          f" ; {OK if good_ok else NG} 好版本全中（{len(out['GOOD(修后)'])} == {truth}）")
    return bad_ok and good_ok


# ── ② lessons_gate：坏版本（全文件扫）vs 好版本（按章节 + 去重）───────────
def proof2() -> bool:
    head("② lessons_gate.py —— R 规则注入（坏版本 vs 好版本）")
    lg = _load("lessons_gate", "scripts/lessons_gate.py")
    lines = (ROOT / "docs/task-board.md").read_text(
        encoding="utf-8", errors="replace").splitlines()

    def bad_version(ls: list[str]):
        rules = []
        for line in ls:
            m = re.match(r"^(R\d+)\s+(\S.*)$", line)
            if m:
                rules.append((m.group(1), m.group(2).replace("**", "").strip()))
        return rules

    b = bad_version(lines)
    g, fell_back = lg._r_rules(lines)
    bid, gid = [x[0] for x in b], [x[0] for x in g]
    print(f"  BAD(修前, 全文件无去重) -> {len(b):>2} 条 {bid}")
    print(f"  GOOD(修后, 章节+去重)   -> {len(g):>2} 条 {gid}  fell_back={fell_back}")
    killed = [t for _, t in b if "已被删除" in t]
    print(f"  坏版本注入的「已被删除」行: {len(killed)} 条 → 好版本 "
          f"{sum('已被删除' in t for _, t in g)} 条")
    bad_ok = len(b) > len(g) and len(killed) > 0
    good_ok = len(gid) == len(set(gid)) and not fell_back
    print(f"  {OK if bad_ok else NG} 坏版本确实多注入（{len(b)} > {len(g)}）"
          f" ; {OK if good_ok else NG} 好版本无重复且命中事实源")
    return bad_ok and good_ok


# ── ③ checklist：hook ↔ gate ─────────────────────────────────────────────
CASES3 = [
    ("(1)甲项目内容(2)乙项目内容(3)丙项目内容", 3),
    ("（1）甲项目内容（2）乙项目内容（3）丙项目内容", 3),
    ("1. a 2. b 3. c", 3),
    ("1. 甲项目内容 ① 乙项目内容 2. 丙项目内容", 3),
    ("函数 a(1) 和 b(2) 和 c(3) 都返回值", 0),
    ("1. 2. 3.", 0),
]


def proof3() -> bool:
    head("③ checklist_hook ↔ checklist_gate —— 口径一致性")
    hook = _load("checklist_hook", "scripts/checklist_hook.py")
    gate = _load("checklist_gate", "scripts/checklist_gate.py")
    bad = good = 0
    for text, exp in CASES3:
        h, g = len(hook.count_items(text)), len(gate.extract(text))
        r = (h == g == exp)
        good += r
        bad += (h != g)          # 坏版本口径不一致的判据 = hook≠gate
        print(f"  {'PASS' if r else 'FAIL'} 期望={exp} hook={h} gate={g}  {text[:34]!r}")
    print(f"  好版本 {good}/{len(CASES3)} 一致")
    # ── 坏版本：临时目录里**重建修前脚本**，跑**真的测试文件** ──────────────
    with tempfile.TemporaryDirectory() as td:
        T = Path(td)
        (T / "scripts").mkdir()
        (T / "tests").mkdir()
        g = (ROOT / "scripts/checklist_gate.py").read_text(encoding="utf-8")
        gi = g.index("    # ⚠ 09-19 补（**与 hook 口径不一致**之第 1 条根因）：")
        gj = g.index("]\nCIRCLED =")
        g_old = g[:gi] + g[gj:]
        assert "if not desc:" in g_old
        g_old = g_old.replace("if not desc:", "if len(desc) < 4:")
        (T / "scripts/checklist_gate.py").write_text(g_old, encoding="utf-8")
        h = (ROOT / "scripts/checklist_hook.py").read_text(encoding="utf-8")
        nc = "    nums += list(_PAT_CIRCLED.findall(t))"
        assert nc in h
        (T / "scripts/checklist_hook.py").write_text(
            h.replace(nc, '    nums += [str("①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮".index(c) + 1)'
                           ' for c in _PAT_CIRCLED.findall(t)]'), encoding="utf-8")
        shutil.copy(ROOT / "tests/test_checklist_extractors.py",
                    T / "tests/test_checklist_extractors.py")
        r = subprocess.run([PY, "-X", "utf8", "-m", "pytest", "-q",
                            "tests/test_checklist_extractors.py"],
                           cwd=T, capture_output=True, text=True, encoding="utf-8")
        tail = [l for l in r.stdout.splitlines() if "failed" in l or "passed" in l]
        print(f"  坏版本（重建修前脚本 + 真测试文件）-> {' / '.join(tail[-1:])}")
        bad_ok = r.returncode != 0
    print(f"  {OK if bad_ok else NG} 坏版本跑同一份测试**必须红**（否则测试没测到东西）")
    return good == len(CASES3) and bad_ok


# ── ④ fence_check 挂 pre-commit：守卫块吃坏样本必须拦 ────────────────────
def proof4() -> bool:
    head("④ .githooks/pre-commit 围栏守卫 —— 坏样本必须拦")
    src = (ROOT / ".githooks/pre-commit").read_text(encoding="utf-8")
    a = src.index("# Markdown fence-pairing guard")
    # 块尾 = 下一段的分隔线行首（不要写死短横线个数 —— 那是个易变事实）
    b = src.rindex("# ---", a, src.index("# Doc-number drift guard"))
    block = src[a:b].rstrip().rstrip("-").rstrip()
    gate = "if git diff --cached --name-only --diff-filter=ACM | grep -qE '\\.md$'; then"
    assert gate in block, "未找到 staged-.md 门"
    # 唯一改动 = 把 git 门换成 true（本环境禁 git 写 ⇒ 无法 stage）
    block = block.replace(gate, "if true; then")
    with tempfile.TemporaryDirectory() as td:
        T = Path(td)
        (T / "scripts").mkdir()
        (T / "docs").mkdir()
        shutil.copy(ROOT / "scripts/fence_check.py", T / "scripts/fence_check.py")
        (T / "docs/good.md").write_text("# ok\n\n```\ncode\n```\n", encoding="utf-8")
        (T / "guard.sh").write_text(
            f'PY="{Path(PY).as_posix()}"\nROOT="{T.as_posix()}"\n' + block + "\n",
            encoding="utf-8")

        def run() -> int:
            return subprocess.run(["sh", "guard.sh"], cwd=T, capture_output=True,
                                  text=True, encoding="utf-8").returncode

        good_rc = run()
        (T / "docs/bad.md").write_text(
            "# bad\n\n正文里有 ``` 跟正文同一行\n\n```\n未闭合\n", encoding="utf-8")
        bad_rc = run()
        (T / "docs/bad.md").unlink()
        (T / "scripts/fence_check.py").rename(T / "scripts/_x.py")
        miss = subprocess.run(["sh", "guard.sh"], cwd=T, capture_output=True,
                              text=True, encoding="utf-8")
        print(f"  坏样本（未闭合围栏）  -> rc={bad_rc} {'（拦住 ✓）' if bad_rc == 1 else '（没拦住 ✗）'}")
        print(f"  好样本（全部配对）    -> rc={good_rc} {'（放行 ✓）' if good_rc == 0 else '（误拦 ✗）'}")
        print(f"  找不到 fence_check.py -> rc={miss.returncode} "
              f"{'fail-loud ✓' if 'SKIPPED' in miss.stdout else '静默 ✗'}")
        ok = bad_rc == 1 and good_rc == 0 and "SKIPPED" in miss.stdout
    print(f"  {OK if ok else NG} 坏拦 / 好放 / 缺件响亮")
    return ok


# ── ⑤ 新鲜度哨兵：坏样本必须 FAIL + rc=1 ─────────────────────────────────
def proof5() -> bool:
    head("⑤ freshness_sentinel.py —— 坏样本必须 FAIL")
    fs = _load("freshness_sentinel", "scripts/freshness_sentinel.py")
    CAL = ["2026-09-18", "2026-09-17", "2026-09-16", "2026-09-15", "2026-09-14",
           "2026-09-11", "2026-09-10", "2026-09-09", "2026-09-08", "2026-09-07"]
    # ⚠ 用 `fs.classified_specs()`（单一事实源）: 09-20 哨兵加 EVENT_GATED/NON_SENSOR
    #   两个 bucket 后, 自拼三个名单的版本让最小库缺表 ⇒ NODATA ⇒ 好样本也 rc=2 ⇒ 自证当场红
    specs = fs.classified_specs()
    with tempfile.TemporaryDirectory() as td:
        def build(name: str, over: dict) -> str:
            p = Path(td) / name
            c = sqlite3.connect(str(p))
            c.execute("CREATE TABLE stock_daily (date TEXT)")
            c.executemany("INSERT INTO stock_daily VALUES (?)", [(d,) for d in CAL])
            done = {"stock_daily"}
            for t, col in specs:
                if t in done:
                    continue
                done.add(t)
                c.execute(f"CREATE TABLE {t} ({col} TEXT)")
                c.execute(f"INSERT INTO {t} VALUES (?)", (over.get(t, CAL[0]),))
            c.commit()
            c.close()
            return str(p)

        bad = build("bad.db", {"money_flow_daily": "2026-09-11"})   # 落后 5 交易日
        good = build("good.db", {})
        c_bad = sqlite3.connect(f"file:{bad}?mode=ro", uri=True)
        c_good = sqlite3.connect(f"file:{good}?mode=ro", uri=True)
        r_bad, r_good = fs.evaluate(c_bad), fs.evaluate(c_good)
        c_bad.close()
        c_good.close()          # Windows: 不关连接 ⇒ 临时目录删不掉（WinError 32）
        rc_bad = subprocess.run([PY, "-X", "utf8", str(ROOT / "scripts/freshness_sentinel.py"),
                                 "--db", bad, "--strict"],
                                capture_output=True, text=True, encoding="utf-8").returncode
        rc_good = subprocess.run([PY, "-X", "utf8", str(ROOT / "scripts/freshness_sentinel.py"),
                                  "--db", good, "--strict"],
                                 capture_output=True, text=True, encoding="utf-8").returncode
        row = next(r for r in r_bad["rows"] if r["table"] == "money_flow_daily")
        print(f"  坏样本 money_flow_daily: lag={row['lag']}td severity={row['severity']} "
              f"fails={r_bad['fails']} rc={rc_bad}")
        print(f"  好样本: fails={r_good['fails']} rc={rc_good}")
        ok = rc_bad == 1 and rc_good == 0 and row["severity"] == "FAIL"
    print(f"  {OK if ok else NG} 坏 FAIL+rc1 / 好 PASS+rc0")
    return ok


def main() -> int:
    print("自证：09-19 机制四项修复 + 新鲜度哨兵（坏版本会响 且 好版本不响）")
    res = {"① backlog_status 正则": proof1(),
           "② lessons_gate R 规则": proof2(),
           "③ hook↔gate 口径": proof3(),
           "④ pre-commit 围栏守卫": proof4(),
           "⑤ 新鲜度哨兵": proof5()}
    head("汇总")
    for k, v in res.items():
        print(f"  {OK if v else NG} {k}")
    print()
    return 0 if all(res.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
