# -*- coding: utf-8 -*-
"""尺子 `hard_ruler_v1` 的**契约口径**再评分器 —— 只读已在盘的 run json，⛔ 不重跑 API、⛔ 不改冻结尺。

═══ 为什么需要它（2026-10-14 一手实测发现）═══
冻结尺 `magnet_collq` 的判据是 `args_any=[{industry:<口语名>}, {industry:<申万一级名>}]`，
即**同时接受**口语名。⚠ 但 `evals/run.py::tools_hint()` 把工具的真实 schema 喂进 prompt，
它对 `get_industry_stocks` 的**自述**是：

    - get_industry_stocks(industry*, limit)   # 查询某【申万一级行业】的所有股票。

⇒ **契约要求 `industry` 是【申万一级行业名】**。把口语名填进去 = **违反它自己声明的契约**，
  而冻结尺的 lenient 判据会把它**判成对** ⇒ 尺子比契约**松**。

⇒ 本脚本对**同一批回答**加一把**契约口径**的尺（⛔ 不改冻结尺、⛔ 不重跑）：
  · lenient（冻结尺原判）= 工具选对即算对（args 宽容）
  · strict （契约口径）  = 工具对 **且** `industry` ∈ {申万一级名}(由尺子自己的 slots 给出)
  ⇒ 两个数并存上报（准则：口径变了就要**换名字**，⛔ 不许沿用旧名）。⚠ 后者是【加严】，⛔ 不是「订正」。

用法：
  python -X utf8 docs/audit-20261014/mc4-strict-rescore.py --dir logs/tmp/_mc4/hard_ruler_v1 --run deepseek-flash_teacher_v5.json
"""
from __future__ import annotations

import argparse
import collections
import json
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent.parent if HERE.name == "audit-20261014" else HERE.parent


def industry_of(raw: str | None) -> str | None:
    """从（可能被截断的）raw 里抠出 industry 的值。⛔ 抠不到就返回 None（⛔ 不猜）。"""
    if not raw:
        return None
    m = re.search(r'"industry"\s*:\s*"([^"]*)"', raw)
    return m.group(1).strip() if m else None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True, help="尺子目录（含 tasks.jsonl）")
    ap.add_argument("--run", required=True, help="该目录下的 run json 文件名")
    ap.add_argument("--only", default="magnet_collq,formal_twin",
                    help="逗号分隔的 sub_axis；默认两个行业名轴")
    a = ap.parse_args()

    d = pathlib.Path(a.dir)
    tasks = {json.loads(l)["id"]: json.loads(l)
             for l in (d / "tasks.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()}
    recs = json.loads((d / a.run).read_text(encoding="utf-8"))["recs"]
    want = set(x for x in a.only.split(",") if x)

    cnt = collections.Counter()
    byname: dict[str, list[int]] = collections.defaultdict(lambda: [0, 0, 0])
    for r in recs:
        if r["sub_axis"] not in want:
            continue
        t = tasks[r["id"]]
        sw = t["slots"].get("sw")
        collq = t["slots"].get("industry")
        got = industry_of(r.get("raw"))
        tool = r["tools_votes"][0] if r.get("tools_votes") else None
        gold_tool = r.get("gold_tool") or t.get("gold_tool") or ""
        lenient = bool(r["ok"])
        # ⚠ strict 只对【契约里有"须是申万一级"这条】的工具加严。
        #   `get_industry_stocks(industry*)` 的 description 逐字写着「某申万一级行业」⇒ 加严。
        #   其余工具的 gold 轴（如 query_iwencai_stocks 的自然语言 query）不加严（契约没这条）。
        strict = (tool == gold_tool) and (gold_tool != "get_industry_stocks" or got == sw)
        cnt["n"] += 1
        cnt["lenient"] += int(lenient)
        cnt["strict"] += int(strict)
        cnt["tool_wrong"] += int(tool != "get_industry_stocks")
        if r["sub_axis"] == "magnet_collq":
            byname[collq][1] += 1
            byname[collq][0] += int(lenient)
            byname[collq][2] += int(strict)

    n = cnt["n"]
    print(f"run={a.run}  axis={sorted(want)}  n={n}")
    print(f"  lenient(冻结尺原判·工具对即算对)  {cnt['lenient']:3d}/{n} = {100*cnt['lenient']/n:5.1f}%")
    print(f"  strict (契约口径·industry 须=申万一级) {cnt['strict']:3d}/{n} = {100*cnt['strict']/n:5.1f}%")
    print(f"  【工具就选错】                {cnt['tool_wrong']:3d}/{n} = {100*cnt['tool_wrong']/n:5.1f}%")
    print(f"  ⇒ 差额 = 工具对但 argv 违约    {cnt['lenient']-cnt['strict']:3d} 条")
    if byname:
        print("\n  magnet_collq 逐名（lenient / strict / n）：")
        for k in sorted(byname):
            L, N, S = byname[k]
            print(f"    {k:5s}  lenient {L}/{N}   strict {S}/{N}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
