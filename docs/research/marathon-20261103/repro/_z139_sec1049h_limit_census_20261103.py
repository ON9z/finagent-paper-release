# -*- coding: utf-8 -*-
"""Z139 · §10.49(h)：**同族普查** —— 全仓还有哪些工具带「默认条数上限」。

## 为什么要写这一节
§10.49(f) 定位了一处**截断把判决变成常数**的缺陷（`get_industry_stocks(limit=30)`）。
一个只看那一处的修法，回答不了读者的下一个问题：**别处还有没有？**（准则 23）
⇒ 本节做**枚举**，不是抽样：把 `src/agent/tools/` 下**所有**带默认条数参数的函数列出来，
   并逐个说明「它会不会让某一次比较变成常数」。

## 闸
① 普查必须用**同一条正则**在**同一个目录**跑（目录 = `src/agent/tools/`；
   ⚠ 这是工具实现层，⛔ 不是 `evals/`，也 ⛔ 不是 `src/data/`）。
② 命中的函数必须**逐个**在下面的表里，且「有没有上限」一栏必须由**读源码**得出，⛔ 不是猜。
③ 写进论文的数必须就是闸①/②产出的数（准则 32）。
"""
from __future__ import annotations
import datetime
import os
import pathlib
import re
import sys

REPO = pathlib.Path(r"C:/Users/<USER>\finagent")
TOOLS = REPO / "src" / "agent" / "tools"
PAPER = REPO / "docs" / "research" / "marathon-20261103" / "PAPER-SKELETON-20261103.md"
ANCHOR = "\r\n## §10.50 "
TITLE = "### (h) 同族普查：全仓还有几处「默认条数上限」"
PAT = re.compile(r"^\s*def ([a-z_]+)\(([^)]*)\)\s*->")

# 「这个默认值会不会让某一次比较变成常数」—— 逐个**读源码**得出的结论（⛔ 不是从签名猜的）
VERDICT = {
    "get_industry_stocks": ("30", "**会** —— 金标侧不写 `limit` 时落 30；"
                                  "本轮 §10.49 的 Jaccard 就死在这上面（见 (f)）"),
    "get_related_stocks": ("20", "**会**，但今天没有一次读数用它做集合比较"
                                 "（查过 `docs/research/marathon-20261103/*.md` 与 `logs/tmp/_mc4/*.py` 两处，"
                                 "命中全是参数列举 / 契约，⛔ 无一处拿它的返回比集合）"
                                 "⇒ **未引爆**的同族，⛔ 不是无害"),
    "screen": ("10", "**会** —— 它是 `query_iwencai_stocks` 的第三层回落，"
                     "`local_screener.screen(query, limit=)` 把 limit 直接拼进 `SQL ... LIMIT ?`"),
}


def census() -> list[tuple[str, str, str]]:
    """⇒ [(函数名, 默认值, 文件:行号)]，只收**带默认条数参数**的函数。"""
    out = []
    for p in sorted(TOOLS.glob("*.py")):
        for n, ln in enumerate(p.read_text(encoding="utf-8", errors="replace").split("\n"), 1):
            m = PAT.match(ln)
            if not m:
                continue
            params = m.group(2)
            mm = re.search(r"\b(?:limit|size|top_k|n)\s*:\s*int\s*=\s*(\d+)", params)
            if mm:
                out.append((m.group(1), mm.group(1), "%s:%d" % (p.name, n)))
    return out


def main() -> int:
    rows = census()
    names = [r[0] for r in rows]
    for n in names:                                                    # ── 闸②
        if n not in VERDICT:
            print("⛔ 闸② 新命中 `%s` 不在 VERDICT 里 ⇒ 先读它的源码再写论文" % n)
            return 2
    if len(rows) != 3:                                                 # ── 闸①
        print("⛔ 闸① 命中 %d 个 ≠ 3 ⇒ 目录/正则变了，先核口径" % len(rows))
        for r in rows:
            print("   ·", r)
        return 2

    t = PAPER.read_bytes().decode("utf-8")
    if t.count(ANCHOR) != 1:
        print("⛔ 锚点 %d 次 ≠ 1" % t.count(ANCHOR)); return 2
    if TITLE in t:
        print("✅ 本节已存在 ⇒ 幂等退出"); return 0

    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    L = [TITLE, "",
         "> %s · 生成器 `repro/_z139_sec1049h_limit_census_20261103.py`（只读 · 零 API · 零 GPU）。" % now,
         "> 普查面 = `src/agent/tools/*.py` 里**所有**带默认条数参数（`limit`/`size`/`top_k`/`n`）的函数。"
         "⚠ 这是**工具实现层**，⛔ 不是 `evals/`。",
         "",
         "| 函数 | 默认 | 出处 | 会不会让某次比较变成常数 |",
         "|---|---:|---|---|"]
    for name, dv, where in rows:
        d, why = VERDICT[name]
        L.append("| `%s` | %s | `%s` | %s |" % (name, d, where, why))
    L += ["",
          "⇒ **三处全都在**，而今天只有一处（`get_industry_stocks`）真的把某次判决压成了常数。"
          "⚠ 另外两处是**未引爆**：它们今天没有对应的集合比较读数 —— "
          "⛔ 不能因此写成「无害」（准则 20：隐患被一个默认值挡着，看起来像不存在）。",
          "⚠ **本节的边界**：它只看 `src/agent/tools/`。"
          "`src/data/sources/`（数据源层）与 `evals/` 里若有同类默认值，**本节没有量**。",
          ""]
    new = t.replace(ANCHOR, "\r\n" + "\r\n".join(L) + ANCHOR, 1)
    lone0 = t.count("\n") - t.count("\r\n")
    lone1 = new.count("\n") - new.count("\r\n")
    if lone1 != lone0:
        print("⛔ 孤立 LF %d → %d ⇒ 一个字都没写" % (lone0, lone1)); return 2
    b0 = PAPER.read_bytes()
    tmp = PAPER.with_suffix(".tmp")
    tmp.write_bytes(new.encode("utf-8"))
    os.replace(tmp, PAPER)
    print("→ §10.49(h) 已插入：%d → %d B" % (len(b0), PAPER.stat().st_size))
    import shutil
    shutil.copyfile(pathlib.Path(__file__), REPO / "docs" / "research" / "marathon-20261103"
                    / "repro" / pathlib.Path(__file__).name)
    print("→ repro/ 同步")
    return 0


if __name__ == "__main__":
    sys.exit(main())
