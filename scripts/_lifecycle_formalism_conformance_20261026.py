# -*- coding: utf-8 -*-
"""全生命周期 16 面 **形式化一致性检查** —— 把 `A5 §2.5.1f` 那张手维护的表变成**可复跑的字段**。

用户 2026-10-26 第 4 点：把马拉松训练学的形式化结构性扩展到整个 LLM 生命周期。
⛔ 本件**不新判任何一面**、⛔ 不改任何台账、⛔ 不新增闸/钩子（照 `A5 §0.3` 既有裁定）。

它只做三件事，每件都能被喂靶打红：
  1. **解析** `§2.5.1f` 的 16 行（分母当场打印，⛔ 不写死 16）。
  2. **落地**：把「谁在判」列里的反引号路径抽出来，**逐个查盘上在不在**（⚠ 这是表里唯一能机械核的部分）。
  3. **分档**：`judge_state ∈ {none, partial, present, unparsed}`，并核「收线面必写复活条件」。
     ⚠ `unparsed` = **本件读不懂这个格子**（⛔ 不是「判据不完整」）—— 2026-10-29 加入：
     旧版把任何没认出的写法**兜底成 `partial`**，于是「只差一个空格的 `⛔无`」被读成「部分有判据」。
     现改为**单独一格 + 打出原格 + rc=3**，照本仓政策「判不出就列出来给人读，⛔ 不许替它猜」。

⭐ 为什么要它：表里写着 `✅ 判据有：scripts/xxx.py`，那个文件**可能在改名后就不在了**，
而表不会自己红。同族坑：`work-style-requirement-in-doc-is-not-implemented`。

⚠ 口径（⛔ 事后不改）：
  · 事实的最小单位 = `§2.5.1f` 表格里的**一行**（= 用户点名的 1 个面）。
  · 判据的匹配单位 = **该行的「谁在判」列（2026-10-29 起列名为「谁在判它（判据件）」）里出现的反引号路径**。
    ⚠ 按**列位置**取（`COLS` 第 6 格），⛔ 不按表头文字匹配 ⇒ 改列名不会让本件静默换格。
  · ⛔ 本件**不评价**禁令写得好不好 —— 那是人判；它只报「写没写 / 文件在不在 / 复活条件写没写」。

跑法： python -X utf8 scripts/_lifecycle_formalism_conformance_20261026.py [--a5 PATH] [--json]
      `--a5` 只用于**喂靶**（喂一份故意改坏的副本，证明本件会红）。
退出码：0 = 无「表里点名但盘上不存在」的判据件；1 = 有（那才是真缺陷）；2 = 表解析不出 16 行；
        3 = 有格子本件读不懂（`unparsed`，⚠ 这是「判不了」，⛔ 不是通过；优先级低于 1）。
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys

REPO = pathlib.Path(__file__).resolve().parents[1]
DEFAULT_A5 = REPO / "docs/marathon/A5-llm-instantiation.md"
SEC = "### 2.5.1f"
COLS = ["face", "tier", "ban", "diff", "producer", "judge", "ledger"]

# 只认这些后缀的反引号内容为「判据件路径」；⛔ 不把 `C-M9` / `G10` 这种代号当路径
PATH_RE = re.compile(r"`([^`]*?\.(?:py|json|md|sh))`")

# ⚠ 表里常写**裸文件名**（`four_arm_verdict.py`），而它实际在 `docs/marathon/` 下。
#   ⛔ 直接把裸名当相对仓库根的路径查盘 ⇒ 会把**在的文件报成缺**（work-style-lookup-miss-masquerades-as-false）。
#   解析顺序写死在这里，找到就记下**真实路径**（字段，⛔ 不是散文）。
SEARCH_DIRS = ["", "scripts", "docs/marathon", "evals", "logs/tmp/_mc4"]


def resolve(rel: str) -> str | None:
    p = pathlib.Path(rel)
    if p.is_absolute():
        return p.as_posix() if p.exists() else None
    for d in SEARCH_DIRS:
        cand = REPO / d / rel if d else REPO / rel
        if cand.exists():
            return cand.relative_to(REPO).as_posix()
    hits = [x for x in REPO.rglob(p.name) if ".git" not in x.parts][:2]
    return hits[0].relative_to(REPO).as_posix() if hits else None


def parse_rows(text: str) -> tuple[list[dict], int]:
    lines = text.splitlines()
    start = None
    for i, l in enumerate(lines):
        if l.startswith(SEC):
            start = i
            break
    if start is None:
        return [], 0
    rows, n_sep = [], 0
    for l in lines[start + 1:]:
        if l.startswith("### ") or l.startswith("## "):
            break
        if not l.startswith("|"):
            continue
        cells = [c.strip() for c in l.strip().strip("|").split("|")]
        if len(cells) < 7:
            continue
        if set("".join(cells)) <= set("-: "):
            n_sep += 1
            continue
        if cells[0].startswith("`§0.3`"):
            continue
        rows.append(dict(zip(COLS, cells)))
    return rows, n_sep


def judge_state(cell: str) -> str:
    """四值。⛔ 最后一个分支不许再兜成 `partial`（那会把「读不懂」冒充成「部分有判据」）。"""
    head = cell[:12]
    if head.startswith("⛔ 无"):
        return "none"
    if head.startswith("⚠ 部分") or "部分" in cell[:6]:
        return "partial"
    if "✅" in head or "判据有" in cell[:20]:
        return "present"
    return "unparsed"


def nonnegative(cell: str) -> bool:
    return not cell[:6].startswith("⛔")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--a5", default=str(DEFAULT_A5))
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    p = pathlib.Path(a.a5)
    rows, n_sep = parse_rows(p.read_text(encoding="utf-8"))
    if len(rows) != 16:
        print("⛔ 表解析出 %d 行（应为 16，分隔行 %d）⇒ 表结构变了，本件的口径失效"
              % (len(rows), n_sep))
        return 2

    faces, missing_all = [], []
    for r in rows:
        face = r["face"].strip("*` ")
        st = judge_state(r["judge"])
        paths = sorted(set(PATH_RE.findall(r["judge"])))
        resolved = {x: resolve(x) for x in paths}
        miss = [x for x, v in resolved.items() if v is None]
        missing_all += [(face, x) for x in miss]
        code = re.findall(r"C-M\d+", r["ledger"])
        faces.append({
            "face": face,
            "tier": r["tier"].strip("*"),
            "ban_written": "禁止" in r["ban"],
            "ban_is_falsifiable": not r["ban"].lstrip("*").startswith("说不清"),
            "measurable_diff": nonnegative(r["diff"]),
            "producer": nonnegative(r["producer"]),
            "judge_state": st,
            "judge_cell": r["judge"],
            "judge_files": paths,
            "judge_files_resolved": resolved,
            "judge_files_missing": miss,
            "ledger_code": code,
            "revival_stated": "复活" in r["ledger"],
            "live": "活" in r["ledger"][:8],
        })

    n = len(faces)
    summary = {
        "denominator_faces": n,
        "judge_none": sum(1 for f in faces if f["judge_state"] == "none"),
        "judge_partial": sum(1 for f in faces if f["judge_state"] == "partial"),
        "judge_present": sum(1 for f in faces if f["judge_state"] == "present"),
        "judge_unparsed": sum(1 for f in faces if f["judge_state"] == "unparsed"),
        "producer_present": sum(1 for f in faces if f["producer"]),
        "diff_present": sum(1 for f in faces if f["measurable_diff"]),
        "ban_falsifiable": sum(1 for f in faces if f["ban_is_falsifiable"]),
        "revival_stated": sum(1 for f in faces if f["revival_stated"]),
        "judge_files_named": sum(len(f["judge_files"]) for f in faces),
        "judge_files_missing": len(missing_all),
    }
    doc = {"_what": "A5 §2.5.1f 16 面形式化一致性（字段版）",
           "_source": str(p.relative_to(REPO)) if str(p).startswith(str(REPO)) else str(p),
           "_rule": "判据件的存在性按**盘上文件**核；禁令/可测差别的质量⛔ 不由本件评价",
           "summary": summary, "faces": faces,
           "missing": [{"face": f, "file": x} for f, x in missing_all]}

    if a.json:
        print(json.dumps(doc, ensure_ascii=False, indent=1))
    else:
        print("分母 = %d 面（表行 16 / 分隔行 %d）" % (n, n_sep))
        print("判据：none=%d · partial=%d · present=%d · **unparsed=%d**   生产者有=%d   可测差别有=%d"
              % (summary["judge_none"], summary["judge_partial"],
                 summary["judge_present"], summary["judge_unparsed"],
                 summary["producer_present"], summary["diff_present"]))
        print("禁令可证伪=%d/%d   复活条件已写=%d/%d   判据件点名=%d 缺=%d"
              % (summary["ban_falsifiable"], n, summary["revival_stated"], n,
                 summary["judge_files_named"], summary["judge_files_missing"]))
        print("\n%-14s %-7s %-8s %-9s %s" % ("面", "判据档", "生产者", "可测差别", "判据件"))
        for f in faces:
            mark = ("🔴" if f["judge_files_missing"] else
                    "❓" if f["judge_state"] == "unparsed" else
                    "✅" if f["judge_state"] == "present" else "⛔")
            print("%s %-12s %-8s %-9s %-8s %s"
                  % (mark, f["face"], f["judge_state"],
                     "有" if f["producer"] else "无",
                     "有" if f["measurable_diff"] else "无",
                     ",".join(f["judge_files"]) or "—"))
        if missing_all:
            print("\n🔴 表里点名但盘上不存在：")
            for f, x in missing_all:
                print("   %-12s %s" % (f, x))
        unparsed = [f for f in faces if f["judge_state"] == "unparsed"]
        if unparsed:
            print("\n❓ 本件读不懂这些格子（⛔ 不替你猜成 partial；原文如下）：")
            for f in unparsed:
                print("   %-12s %s" % (f["face"], f["judge_cell"][:200]))
            print("   ⇒ 若它其实是「部分」/「无」，把该格改成以 `⚠ 部分` / `⛔ 无` 开头；")
            print("     若它是第三种形态，改本件的 judge_state（⛔ 不要改表去迁就解析器里的一段猜）。")
    if missing_all:
        return 1
    if any(f["judge_state"] == "unparsed" for f in faces):
        return 3
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
