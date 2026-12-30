# -*- coding: utf-8 -*-
"""给「**既无格内锚点、又不在留底册**」的已收口行逐条跑【四条通路】，报它有没有可定位的证据。

⭐ 为什么要有这个脚本（⚠ 而不是我口头说一句「我找过了」）：
   ⚠ 「**我找过了、没有**」是一句**无法复核**的话 —— 本仓规矩是**给它一个可复跑的判据**
   （⭐ 「诊断必须带做完判据」）⇒ ⭐ 这个脚本就是那个判据 ✓

## 四条通路（⚠ 换通路的意义：**每条要换掉一个共因**）

| # | 通路 | 为什么它是一条独立的路 |
|---|---|---|
| ① | **格内** | 依据可能就写在那格里 |
| ② | **已闭留底册**（账本 `## 已闭留底`）| ⭐ 本仓**设计**上把依据放这儿（该节标题逐字「每条 close 留一行：原编号/出处/依据」）|
| ③ | **提交信息**（`git log --all --grep`） | 活干完通常会留下一笔提交 |
| ④ | **审计分片**（`AUDIT-S*.json`） | ⚠ **只算 `action=close`** —— ⭐ `keep`/`unverifiable`/`update_cell` 是**否决票**，⛔ 不是收口证据 |

⚠⛔ **本脚本只读** —— 它**不重开、不改任何判决**（改判决是【决定】不是清理）。
⭐ 用法：`python -X utf8 scripts/evidence_gap_report.py [--json]`
"""
from __future__ import annotations

import json
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import backlog_status as bs  # noqa: E402

LEDGER = ROOT / "docs" / "backlog-master-20260917.md"
AUD = ROOT / "docs" / "audit-staleness-20260925"
REGISTER_HEAD = "## 已闭留底"
CLOSING_ACTIONS = ("close",)          # ⚠ 只有它算收口证据

# ⭐⭐ 锚点表**只有一份** —— 直接**加载那道闸**，⛔ 不在这里再抄一遍。
#   ⚠ 为什么：本仓准则 17「**一条逻辑作用在几个地方？我改了几个？**」
#     —— 我第一版**抄了一份**，那就成了**三处副本**（闸 / 一次性脚本 / 这里）⇒ 迟早漂移 ✓
#   ⭐ 做法与本仓 `audit_actions_queue.py` 同源（它**问**状态机，⛔ 不自己解析账本）✓
def _load_anchors():
    import importlib.util
    p = ROOT / "tests" / "test_closed_rows_have_evidence.py"
    spec = importlib.util.spec_from_file_location("_evgap_gate", p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return [rx.pattern for rx, _ in m.PAT]


PAT = [re.compile(p) for p in _load_anchors()]
IDTOK = re.compile(r"[A-Za-z_][A-Za-z0-9_.]{3,}")


def register_ids() -> set:
    lines = LEDGER.read_text(encoding="utf-8").split("\n")
    head = next((i for i, ln in enumerate(lines) if ln.startswith(REGISTER_HEAD)), None)
    if head is None:
        return set()
    end = next((j for j in range(head + 1, len(lines)) if lines[j].startswith("## ")), len(lines))
    out = set()
    for ln in lines[head:end]:
        if not ln.startswith("|"):
            continue
        c = [x.strip() for x in ln.strip().strip("|").split("|")]
        if c and not set(c[0]) <= set("-: "):
            out.add(c[0].strip("*` ").split(":", 1)[-1].strip())   # ⚠ 去 `closed:` 前缀
    return out


def audit_closes() -> dict:
    """`{id: 记录}` —— ⚠ **只收 action=close**（否决票不算证据）。"""
    out = {}
    for f in sorted(AUD.glob("AUDIT-S*.json")):
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
        except Exception:
            continue
        for r in (d if isinstance(d, list) else d.get("rows", [])):
            if isinstance(r, dict) and str(r.get("action", "")).strip() in CLOSING_ACTIONS:
                out.setdefault(str(r.get("id", "")).strip(), []).append((f.name, r))
    return out


def git_grep(words) -> list:
    hits = []
    for w in words:
        cp = subprocess.run(["git", "log", "--all", "-i", "--grep=%s" % w,
                             "--format=%h %ad %s", "--date=format:%m-%d %H:%M", "-2"],
                            cwd=str(ROOT), capture_output=True, text=True,
                            encoding="utf-8", errors="replace")
        for ln in (cp.stdout or "").strip().split("\n"):
            if ln.strip():
                hits.append("%-20s ⇒ %s" % (w, ln[:100]))
    return hits


def main(argv) -> int:
    want_json = "--json" in argv
    d = bs.parse()
    # ⭐ 2026-10-31（`A93` 裁决）：**排除第三态（无状态格）** —— 它的 `status` 是回退到的
    #   末格，实测 132 条里有 **25 条**首标记恰好是 `✅`/`✔`，旧写法会把它们算成「已收口」，
    #   进而进 `gap`（= 已收口却无证据）⇒ **凭一个出处格里的 ✅ 制造假缺口**。
    closed = [it for s in d["sections"] for it in s["items"]
              if not bs._is_third_state(it)
              and bs._lead_mark(it.get("status") or "") in bs.DONE_MARKS]
    reg = register_ids()
    gap = [it for it in closed
           if not any(rx.search(it["status"] or "") for rx in PAT)
           and str(it["id"]) not in reg]
    au = audit_closes()

    rows = []
    for it in gap:
        rid = str(it["id"])
        words = []
        for t in IDTOK.findall(it["desc"] or ""):
            b = t.rstrip(".")
            if b not in words and "github" not in b.lower():
                words.append(b)
            if len(words) >= 2:
                break
        rows.append({"uid": it["uid"], "id": rid,
                     "status": (it["status"] or "")[:70],
                     "in_cell": False, "in_register": False,
                     "audit_close": bool(au.get(rid)),
                     "git_hits": git_grep(words) if words else []})

    if want_json:
        print(json.dumps({"n": len(rows), "rows": rows}, ensure_ascii=False, indent=1))
    else:
        print("⭐ 既无格内锚点、又不在留底册的已收口行 = %d" % len(rows))
        print("   （⚠ 四条通路都跑了；⭐ 下面只有【审计 close】那一栏算收口证据）\n")
        found = [r for r in rows if r["audit_close"]]
        print("   ⛔ 有审计 `action=close` 记录的 = %d" % len(found))
        for r in found:
            print("      %s" % r["uid"][:60])
        print("   ⭐ 其余 %d 条：**四条通路都没有可定位的收口证据**" % (len(rows) - len(found)))
        for r in rows:
            if not r["audit_close"]:
                print("      %-6s %-44s | %s" % (r["id"], r["uid"][:44], r["status"][:40]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
