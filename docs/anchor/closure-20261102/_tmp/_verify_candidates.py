# -*- coding: utf-8 -*-
"""独立复核 `docs/audit-20261102/CLOSURE-CANDIDATES-20261102.md`。

⛔ 不 import 任何生成器（本件是直接写的），只读**落盘那一份**的字。
⚠ 检查数从 ck() 里数，⛔ 不从常量取（2026-11-02 教训：`% 0` 印出来像一次正常通过）。
"""
from __future__ import annotations

import pathlib
import re
import sys

P = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else
                 r"C:/Users/<USER>/finagent/docs/audit-20261102/CLOSURE-CANDIDATES-20261102.md")
UP = pathlib.Path(r"C:/Users/<USER>/finagent/docs/anchor/closure-20261102/PREMISE-RECHECK-20261102.md")

t = P.read_text(encoding="utf-8")
fail: list[str] = []
n_ck = 0


def ck(cond, msg):
    global n_ck
    n_ck += 1
    print(("  ✅ " if cond else "  ⛔ ") + msg)
    if not cond:
        fail.append(msg)


def section(head: str, nxt: str) -> str:
    return t.split(head, 1)[1].split(nxt, 1)[0]


def rows_of(sec: str) -> list[str]:
    return [x for x in sec.splitlines() if x.startswith("| `")]


print("=== A) 三张表的条数与 id ===")
F = rows_of(section("## 1 · F 类", "## 2 · G 类"))
G = rows_of(section("## 2 · G 类", "### 2.1"))   # ⚠ 必须停在 2.1，否则 §2.1 里的备份表行会被当成 G 行
C = rows_of(section("## 3 ·", "## 4 ·"))


def ids(rows):
    return [x.split("|")[1].strip().split("（")[0].strip("` ") for x in rows]


ck(len(F) == 5, "F 类 5 条（实测 %d）" % len(F))
ck(len(G) == 2, "G 类 2 条（实测 %d）" % len(G))
ck(len(C) == 6, "判不了 6 条（实测 %d）" % len(C))
ck(ids(F) == ["52", "A133", "#80", "14", "W10"], "F 类 id = %s" % ids(F))
ck(ids(G) == ["1", "W29"], "G 类 id = %s" % ids(G))
ck(sorted(ids(C)) == sorted(["A38", "A154", "W26", "A137", "A95", "K3"]), "判不了 id = %s" % ids(C))

print("\n=== B) 与上游四值对账（⛔ 不信本件的自述） ===")
up = UP.read_text(encoding="utf-8")
up_s1 = up.split("## 1 · ", 1)[1].split("## 2 · ", 1)[0]
NOT = []
for x in up_s1.splitlines():
    if not x.startswith("| `"):
        continue
    c = x.split("|")
    if len(c) < 7:
        continue
    if c[4].strip().strip("*") == "已不成立":
        NOT.append(c[1].strip().strip("`"))
ck(len(NOT) == 7, "上游『已不成立』= 7（实测 %d）" % len(NOT))
ck(set(ids(F)) | set(ids(G)) == set(NOT),
   "F∪G == 上游已不成立：%s vs %s" % (sorted(set(ids(F)) | set(ids(G))), sorted(NOT)))
ck(set(ids(F)) & set(ids(G)) == set(), "F 与 G 无重叠")

print("\n=== C) 分桶闭合 ===")
ck("**5 条**" in t and "**2 条**" in t, "标题里的 5 / 2 与本件一致")
ck("**6 前提为假 + 58 仍成立**" in t, "§4 标题写明 6 + 58")
ck(5 + 2 + 6 + 6 + 58 == 77, "分桶之和 = 77")
ck("不入选的 64 条" in t, "§4 写明 64")

print("\n=== D) 每行必须带「文件+行号」或命令读数 ===")
for name, rows in (("F", F), ("G", G)):
    for r in rows:
        i = r.split("|")[1].strip().split("（")[0].strip("` ")
        has_line = bool(re.search(r"\.py:\d+|:\d{3,4}|mtime 20\d\d-\d\d-\d\d", r))
        has_path = bool(re.search(r"`[^`]+\.(py|json|md|db)`", r))
        ck(has_line or has_path, "%s/%s 带路径+行号或产物路径" % (name, i))

print("\n=== E) 类型标签与红线 ===")
ck(all(("缺裁决" in r) for r in F), "F 类每行都写「缺裁决」")
ck(all(("缺事实" in r or "缺裁决" in r) for r in G), "G 类每行都写明类型")
ck("缺裁决" in t and "缺事实" in t, "两类标签都在")
ck(re.search(r"⛔\s*\**\s*未改任何状态格", t) is not None, "§7 声明未改状态格")
ck("本节没做什么" in t, "有「本节没做什么」")
ck("status_mark_mapping" in t or "映射" in t, "§7.9 提到映射红线")

print("\n=== E2) §2.1 的待验预测（到期日 · 核对方式 · 不作证的边界） ===")
s21 = section("### 2.1", "## 3 ·")
ck("2026-11-02 20:00" in s21, "写了到期时刻 2026-11-02 20:00")
ck("SELECT COUNT(DISTINCT factor) FROM observation_factor_pnl WHERE date='2026-10-30'" in s21,
   "写了可复跑的核对 SQL")
ck("不成立意味着什么" in s21, "写了「不成立意味着什么」")
ck("判不了" in s21 and "被证伪" in s21 and "不许" in s21, "写了「没跑 ⇒ 判不了 · 不许记成被证伪」的边界")
ck("没有设定时提醒" in s21, "如实写了「没设提醒」")
ck("20261029_171448" in s21 and "20261030_160331" in s21, "两个备份路径都在")
ck("20261026_160431" in s21, "写了反例备份（⛔ 不把『先10后12』当规律）")
ck("这个日期根本不存在" in s21 and "GROUP BY date" in s21, "措辞已订正为「日期不存在」而非「0 行」")
snap = [x for x in s21.splitlines() if x.startswith("| `backups/") or x.startswith("| 生产库（11-02）")]
ck(len(snap) == 6, "六份快照表 6 行（实测 %d）" % len(snap))
ck(all(re.search(r"\|\s*\**\d+\**\s*\|", r) for r in snap), "每行都带逐日读数")
dn = [r for r in s21.splitlines() if r.startswith("| = **10**") or r.startswith("| `SELECT COUNT(DISTINCT factor)")]
ck(len(dn) == 3, "三格判决表 3 行（实测 %d）" % len(dn))
ck(any("真信号" in r for r in dn), "第三格（跑了但没补 ⇒ 真信号）在")
ck("只跑第一条会把第三格读成第二格" in s21, "写明两条查询必须一起跑")

print("\n=== F) 事实抽查（⛔ 关键读数在盘上仍然成立） ===")
art = pathlib.Path(r"C:/Users/<USER>/finagent/logs/tmp/_mc4/_ruler_runs/s20261019_n1rule3_arm-R_nf4.json")
ck(art.exists() and art.stat().st_size == 49326, "A133 产物 49,326 B 仍在盘")
ck(pathlib.Path(r"C:/Users/<USER>/finagent/src/agent/scheduler.py").exists(), "#80 的 scheduler.py 在")
ck(pathlib.Path(r"C:/Users/<USER>/finagent/src/agent/factor_registry.py").exists(), "14 的 factor_registry.py 在")
ck(pathlib.Path(r"C:/Users/<USER>/finagent/.env").exists(), "W10 的工作树 .env 仍在（这与『不可关』的读数一致）")

print("\n=== 结论 ===")
if fail:
    print("⛔ %d 项不通过：" % len(fail))
    for f in fail:
        print("   -", f)
    sys.exit(1)
print("✅ 全部通过（%d 项检查）" % n_ck)
