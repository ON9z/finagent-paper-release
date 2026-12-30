# -*- coding: utf-8 -*-
"""记忆索引的**【尺子】：冻结回放集 + 固定重放器**（⚠ 压缩前必先有它）。

## 为什么有它（⚠ 外部顾问 2026-09-29 Q3，逐字）
> 「**冻结回放集：当场跑，不靠人工看**」·「⛔ **没有它，改任何东西都会被『感觉』骗**」
> 判据：`ΔRecall@5 ≥ 0` · `ΔMRR@5 ≥ 0` · **平均读入字节下降 ≥50%** · 失败 query 数不增加
> ⚠ 内容不丢校验：把旧索引每行的 sha 与新冷层的 sha 比，**差集必须为空**

⚠ 而**为什么需要它**（本仓的实测）：每会话自动加载 **52.3 KB**
（`MEMORY.md` **33.9 KB / 126 行**，均 **275 字节/行** + `MEMORY-INDEX-B.md` **18.4 KB**），
⭐ 顾问指出病根是「**每行既要当指针又要当摘要**」⇒ 目标形状是 **`name⇥type⇥path⇥aliases`、每行 ≤100B**。
⚠ 但**压缩前必须先有尺子**，否则「检索还能用吗」只能靠感觉 ⇒ ⛔ 那正是「自编尺子」那一类病。

## 用法
    python -X utf8 scripts/memory_index_ruler.py freeze     # 从旧索引生成并冻结回放集（⚠ 写盘 + sha）
    python -X utf8 scripts/memory_index_ruler.py replay --index <文件> --out <json>
    python -X utf8 scripts/memory_index_ruler.py compare --old <json> --new <json>
    python -X utf8 scripts/memory_index_ruler.py selftest   # 喂靶：好/坏索引各一遍，证明尺子会红
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import re
import statistics
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

MEM = pathlib.Path(r"C:/Users/<USER>\.claude\projects\C--Users-<USER>\memory")
SOURCES = ("MEMORY.md", "MEMORY-INDEX-B.md")
# ⚠ 2026-10-05 订正（⚠ 本元组的【值】未动 —— 那是这把尺子的口径；⛔ 改值 = 改量具）：
#   原注释逐字「两份【每会话自动加载】的索引」是**错的** —— 实测只有 MEMORY.md 每会话自动注入。
#   依据（一手）：`scripts/_build_memory_index_b.py` 自己的 TOP 逐字写「域知识钩子已搬到同目录的
#   MEMORY-INDEX-B.md —— ⚠ **开工前 Read 它**」⇒ 分层的目的本来就是让它**不进**注入。
#   出处：账本 `#211` 的 2026-10-02 订正；审计 `docs/audit-staleness-20260925/CONSOLIDATED-20261003.md:86`
#   （两处独立点名「建议改注释」）✓
OUT = pathlib.Path(__file__).resolve().parent.parent / "logs" / "memory_ruler"
TOPK = 5
# ⚠ 解析：索引一行形如 `- [标题](文件名.md) — 钩子文字…`
LINE_RE = re.compile(r"\(([^()]+\.md)\)")          # 旧索引形状：`- [标题](x.md) — 钩子`
# ⭐⭐ 2026-09-29 加：**hot 索引是 TSV**（`type⇥path⇥aliases`）⇒ ⚠ 它的 path **不在括号里**
#   ⚠ 实测：不认这个形状时，尺子**一行都读不到** ⇒ `avg_read_bytes = 0.0`、recall 全 0
#   ⭐ 而那个 0 **会被读成「新索引变差了」** —— ⛔ 实际是**仪器不匹配**（⚠ 同族：
#     「工具层降级会被读成没有」的镜像：**仪器不匹配会被读成内容变差**）✓
TSV_RE = re.compile(r"(?:^|\t)([^\t]+\.md)(?:\t|$)")


def _target_of(line: str) -> str | None:
    """⭐ 同时认**两种**索引形状：旧散文 `(x.md)` 与 hot 的 TSV `type⇥path⇥aliases`。

    ⚠ 不认 TSV 时，尺子对 hot **一行都读不到** ⇒ recall 全 0 ⇒ ⭐ **那个 0 会被误读成「变差了」** ✓
    """
    m = LINE_RE.search(line)
    if m:
        return m.group(1)
    m = TSV_RE.search(line)
    if m:
        return m.group(1)
    # ⭐⭐ 2026-09-29 加：**认【机器清单】的 JSONL 形状**（⚠ 顾问 Q4：「机器清单做检索后端」）
    #   ⚠ 向后兼容：旧两种形状（散文 `(x.md)` / TSV）仍先判 ⇐ ⛔ 不改它们的行为 ✓
    if line.startswith("{"):
        try:
            import json as _j
            d = _j.loads(line)
            v = d.get("path")
            if isinstance(v, str) and v.endswith(".md"):
                return v
        except Exception:
            return None
    return None


def _lines(path: pathlib.Path):
    """⇒ [(行号, 该行文本, 指向的 .md 文件名)]；⚠ 只取**有指针**的行。"""
    out = []
    for i, l in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        t = _target_of(l)
        if t:
            out.append((i, l.strip(), t))
    return out


def freeze() -> int:
    """⭐ 从**旧索引**生成回放集并冻结（⚠ 每行 1~3 条查询，`expected` = 该行指向的 .md）。"""
    OUT.mkdir(parents=True, exist_ok=True)
    qs = []
    for src in SOURCES:
        p = MEM / src
        if not p.exists():
            print("  ⚠ 缺 %s ⇒ 跳过" % src); continue
        for ln, text, target in _lines(p):
            # ① 原行的**关键词**（⚠ 去 markdown 记号与停用词字符）
            body = re.sub(r"[`*\[\]（）()#>|—-]", " ", text)
            toks = [t for t in re.split(r"\s+", body) if len(t) >= 2][:8]
            if toks:
                qs.append({"q": " ".join(toks[:4]), "expected": target,
                           "src": "%s:%d" % (src, ln), "kind": "line"})
            # ② 括号里的**标题**（⚠ 索引行的 `- [标题](f.md)`）
            mt = re.search(r"\[([^\]]+)\]", text)
            if mt:
                qs.append({"q": mt.group(1)[:40], "expected": target,
                           "src": "%s:%d" % (src, ln), "kind": "title"})
            # ③ 目标文件名**去扩展名**（⚠ 常含关键词）
            stem = target[:-3].replace("-", " ")
            qs.append({"q": stem, "expected": target,
                       "src": "%s:%d" % (src, ln), "kind": "stem"})
    fp = OUT / "frozen.jsonl"
    fp.write_text("\n".join(json.dumps(q, ensure_ascii=False) for q in qs) + "\n", encoding="utf-8")
    sha = hashlib.sha256(fp.read_bytes()).hexdigest()
    (OUT / "frozen.sha256").write_text(sha + "\n", encoding="utf-8")
    print("  ✅ 冻结回放集: %s" % fp)
    print("     查询 %d 条 · sha256 = %s" % (len(qs), sha[:16]))
    kinds = {}
    for q in qs:
        kinds[q["kind"]] = kinds.get(q["kind"], 0) + 1
    print("     分类 = %s" % kinds)
    print("     ⚠ 冻结后 ⛔ 不许再改这个文件（改了就不是同一把尺子）")
    return 0


def _tok(s: str):
    return set(t for t in re.split(r"[^0-9A-Za-z\u4e00-\u9fff]+", s.lower()) if len(t) >= 2)


def replay(index: pathlib.Path, queries: pathlib.Path):
    """⭐ 固定打分：命中数 / 平局按 path 字典序；⚠ top-k 固定。返回逐条结果 + 平均读入字节。"""
    rows = []          # (行文本, 目标)
    for i, l in enumerate(index.read_text(encoding="utf-8").splitlines(), 1):
        t_ = _target_of(l)                      # ⭐ 两种形状都认（见 _target_of 的说明）
        if t_:
            rows.append((l.strip(), t_))
    # ⚠ 一行都没读到时【大声说】—— ⛔ 否则下游的 recall=0 会被误读成「索引变差」
    if not rows:
        print("  ⛔ **尺子读到了 0 行** ⇒ ⚠ 这是【仪器问题】，⛔ 不是索引变差（检查索引形状）")
    res, nbytes = [], 0
    for q in (json.loads(x) for x in queries.read_text(encoding="utf-8").splitlines() if x.strip()):
        qt = _tok(q["q"])
        scored = []
        for l, target in rows:
            lt = _tok(l)
            s = len(qt & lt) / (len(qt) or 1)
            scored.append((s, target, l))
        scored.sort(key=lambda x: (-x[0], x[1]))
        top = scored[:TOPK]
        rank = next((i + 1 for i, (_, t, _) in enumerate(top) if t == q["expected"]), 0)
        nbytes += sum(len(l.encode()) for _, _, l in top) / max(len(top), 1)
        res.append({"src": q["src"], "q": q["q"], "expected": q["expected"],
                    "rank": rank, "hit": rank > 0})
    rec = sum(1 for r in res if r["hit"]) / max(len(res), 1)
    mrr = sum((1.0 / r["rank"]) if r["hit"] else 0.0 for r in res) / max(len(res), 1)
    return {"recall@%d" % TOPK: round(rec, 4), "mrr@%d" % TOPK: round(mrr, 4),
            "avg_read_bytes_per_query": round(nbytes / max(len(res), 1), 1),
            "n_queries": len(res), "n_fail": sum(1 for r in res if not r["hit"]),
            "detail": res}


def compare(oldp: pathlib.Path, newp: pathlib.Path) -> int:
    o, n = json.loads(oldp.read_text(encoding="utf-8")), json.loads(newp.read_text(encoding="utf-8"))
    k_r, k_m = "recall@%d" % TOPK, "mrr@%d" % TOPK
    d_r, d_m = n[k_r] - o[k_r], n[k_m] - o[k_m]
    drop = 100.0 * (1 - n["avg_read_bytes_per_query"] / max(o["avg_read_bytes_per_query"], 1))
    print("=" * 62)
    print("  尺子：旧 vs 新（⚠ 同一份冻结回放集）")
    print("=" * 62)
    for k in (k_r, k_m, "avg_read_bytes_per_query", "n_fail"):
        print("  %-26s 旧 %-10s → 新 %-10s" % (k, o[k], n[k]))
    print("  Δ%s = %+.4f   Δ%s = %+.4f   读入字节降 %.1f%%"
          % (k_r, d_r, k_m, d_m, drop))
    ok = (d_r >= 0) and (d_m >= 0) and (drop >= 50.0) and (n["n_fail"] <= o["n_fail"])
    print("\n  ⭐ 判据（%s）: ΔRecall>=0 且 ΔMRR>=0 且 字节降>=50%% 且 失败数不增" % ("✅ 通过" if ok else "⛔ 不通过"))
    if not ok:
        print("     ⇒ ⛔ **回滚或补 aliases/tags 后再跑**（⛔ 不许就这样上线）")
    print("  ⚠ 诚实边界：尺子只量**检索**，⛔ 不量「回答质量」；⚠ 且它量的是**索引行**的命中。")
    return 0 if ok else 1


def selftest() -> int:
    """⭐ 准则 10：拿**已知会失败**的样本喂一遍，证明尺子真的会红。"""
    OUT.mkdir(parents=True, exist_ok=True)
    good = OUT / "_sel_good.md"
    bad = OUT / "_sel_bad.md"
    good.write_text("- [甲](a-target.md) — 关于接手压缩与 token 的词\n"
                    "- [乙](b-target.md) — 关于闸与守卫的词\n", encoding="utf-8")
    # ⭐ 坏索引：把指针全指向**别的文件** ⇒ 命中必然掉
    bad.write_text("- [甲](z-other.md) — 关于接手压缩与 token 的词\n"
                   "- [乙](z-other.md) — 关于闸与守卫的词\n", encoding="utf-8")
    qs = OUT / "_sel_q.jsonl"
    qs.write_text(json.dumps({"q": "接手 压缩 token", "expected": "a-target.md", "src": "sel:1"},
                             ensure_ascii=False) + "\n" +
                  json.dumps({"q": "闸 守卫", "expected": "b-target.md", "src": "sel:2"},
                             ensure_ascii=False) + "\n", encoding="utf-8")
    ro, rn = replay(good, qs), replay(bad, qs)
    (OUT / "_sel_old.json").write_text(json.dumps(ro, ensure_ascii=False), encoding="utf-8")
    (OUT / "_sel_new.json").write_text(json.dumps(rn, ensure_ascii=False), encoding="utf-8")
    print("  好索引 recall=%s  坏索引 recall=%s" % (ro["recall@5"], rn["recall@5"]))
    red = compare(OUT / "_sel_old.json", OUT / "_sel_new.json")
    print("\n  ⭐ 坏样本下 compare 返回 %d ⇒ %s" % (red, "✅ 尺子会红" if red != 0 else "⛔ 尺子恒绿（无效）"))
    for f in (good, bad, qs, OUT / "_sel_old.json", OUT / "_sel_new.json"):
        f.unlink(missing_ok=True)
    return 0 if red != 0 else 2


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=("freeze", "replay", "compare", "selftest"))
    ap.add_argument("--index", default="")
    ap.add_argument("--out", default="")
    ap.add_argument("--old", default="")
    ap.add_argument("--new", default="")
    a = ap.parse_args()
    if a.cmd == "freeze":
        return freeze()
    if a.cmd == "selftest":
        return selftest()
    if a.cmd == "replay":
        r = replay(pathlib.Path(a.index), OUT / "frozen.jsonl")
        if a.out:
            pathlib.Path(a.out).write_text(json.dumps(r, ensure_ascii=False), encoding="utf-8")
        print(json.dumps({k: v for k, v in r.items() if k != "detail"}, ensure_ascii=False))
        return 0
    if not (a.old and a.new):
        print("  ⛔ compare 需要 --old --new"); return 1
    return compare(pathlib.Path(a.old), pathlib.Path(a.new))


if __name__ == "__main__":
    raise SystemExit(main())
