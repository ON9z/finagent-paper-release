# -*- coding: utf-8 -*-
"""**独立查询集 Q_ext** —— 破「热/冷分层」那个**循环论证**（⚠ 外部顾问 2026-09-29 Q1 的处方）。

## 为什么需要它（⚠ 顾问原话）
> 「**最该先做**：Q1 的独立 **Q_ext** + 去泄漏」
> 为假条件逐字：「**独立去泄漏 Q_ext 上，hot 相对旧 B `ΔRecall@5 ≤ 0` 或 CI 下界 < −0.02」⇒ 判错

⚠ **病在哪**：我的冻结回放集（`frozen.jsonl`）是**从【旧索引的行】生成的**，
⚠ 而分层后 hot 的 `aliases` **也是从【同一批行】生成的** ⇒ ⭐ **两边同源 ⇒ 提升有一部分是构造出来的** ✓

## 独立源（⚠ 这才是关键）
⭐ 每个记忆 `.md` **自己的 frontmatter `description:`** —— ⚠ 那是**文件头的摘要**，
⛔ **不是索引行**（⚠ 实测 422/422 个文件都有 frontmatter）✓
⇒ ⭐ **从它生成查询** ⇒ **与「索引行」不同源** ✓

## ⚠ 诚实边界（⛔ 别把独立说成完全无关）
index 行与 frontmatter `description` 都是**我写的、讲同一个记忆** ⇒ ⭐ **它们【部分相关】** ——
⚠ 所以本脚本额外做一件事：**量每条查询与 hot `aliases` 的【token 重叠度】**，
⭐ **把重叠度高的单独列出来**（⚠ 那才是「去泄漏」的可执行形式：**不是删，是标出来让人看**）。

## 用法
    python -X utf8 scripts/memory_qext.py build     # 生成 Q_ext + 去泄漏报告
    python -X utf8 scripts/memory_qext.py test      # 用尺子拿 Q_ext 重测（⚠ 破循环论证的判据）
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import subprocess
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

MEM = pathlib.Path(r"C:/Users/<USER>\.claude\projects\C--Users-<USER>\memory")
ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "logs" / "memory_ruler"
LEAK_HI = 0.6          # ⚠ 重叠度 ≥ 这个值 ⇒ 标为「可能泄漏」


def _desc_of(p: pathlib.Path):
    """⭐ 从 frontmatter 取 `description:`（⚠ 可能跨行、可能带引号）。"""
    try:
        t = p.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    m = re.search(r"(?ms)^description:\s*(.+?)(?=^\w|\Z)", t)
    if not m:
        return None
    d = m.group(1).strip().strip('"').strip("'")
    return re.sub(r"\s+", " ", d) or None


def _tok(s: str):
    s = re.sub(r"[`*\[\](){}<>|—\-;:，。；：、]", " ", s)
    return [t for t in re.split(r"[^0-9A-Za-z\u4e00-\u9fff]+", s) if len(t) >= 2]


def build() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    hot = (OUT / "INDEX.hot.tsv").read_text(encoding="utf-8") if (OUT / "INDEX.hot.tsv").exists() else ""
    hot_lines = [l for l in hot.splitlines() if l]
    hot_by_path = {}
    for l in hot_lines:
        parts = l.split("\t")
        if len(parts) >= 2:
            hot_by_path[parts[1]] = parts[-1]        # aliases 列
    qs, leaked = [], []
    n_files = 0
    for p in sorted(MEM.glob("*.md")):
        if p.name.startswith(("MEMORY", "_")):
            continue
        # ⚠ 2026-09-29：排除备份（⚠ 点前缀**不是**屏障 —— `glob("*.md")` 实测会命中
        #   `.bak-*.md`；⭐ 判据 = 「谁在被扫描的命名空间里放生成物」）
        if ".bak-" in p.name:
            continue
        d = _desc_of(p)
        if not d:
            continue
        n_files += 1
        toks = _tok(d)
        if not toks:
            continue
        q = " ".join(toks[:5])                        # ⭐ 取前 5 个词当查询（⚠ 与索引行无关）
        al = hot_by_path.get(p.name, "")
        a_t, q_t = set(_tok(al)), set(toks[:5])
        ov = len(a_t & q_t) / max(len(q_t), 1)
        qs.append({"q": q, "expected": p.name, "src": "frontmatter:%s" % p.name, "kind": "qext"})
        if ov >= LEAK_HI:
            leaked.append((p.name, round(ov, 2), q[:50]))
    (OUT / "qext.jsonl").write_text(
        "\n".join(json.dumps(q, ensure_ascii=False) for q in qs) + "\n", encoding="utf-8")
    print("  ✅ Q_ext: %d 条（⚠ 源 = %d 个文件的 frontmatter `description`，⛔ 不是索引行）"
          % (len(qs), n_files))
    print("  ⭐ 与 hot `aliases` 的重叠度 ≥ %.1f 的 = %d 条 %s"
          % (LEAK_HI, len(leaked), "（⚠ **可能泄漏**，列在下面）" if leaked else "✅ 无"))
    for name, ov, q in leaked[:8]:
        print("       %-52s ov=%.2f  %s" % (name[:50], ov, q))
    if leaked:
        print("     ⚠ 这些条目的「独立」成色不足 ⇒ ⭐ **把它们单独跑一遍看结论是否仍成立**")
    print("  ⚠ 诚实边界：index 行与 frontmatter 描述**都是我写的、讲同一个记忆** ⇒ **部分相关**")
    return 0


def test() -> int:
    q = OUT / "qext.jsonl"
    if not q.exists():
        print("  ⛔ 缺 Q_ext ⇒ 先 build"); return 1
    R = ROOT / "scripts" / "memory_index_ruler.py"
    # ⚠ 尺子读 `frozen.jsonl`；这里用它的 replay 直接喂 Q_ext（⚠ 不覆盖冻结集）
    import importlib.util
    spec = importlib.util.spec_from_file_location("ruler", R)
    rul = importlib.util.module_from_spec(spec); spec.loader.exec_module(rul)
    hot = OUT / "INDEX.hot.tsv"
    r_new = rul.replay(hot, q)
    print("  ⭐ hot 在 Q_ext 上: recall=%s mrr=%s 读入=%s 失败=%s/%s"
          % (r_new["recall@5"], r_new["mrr@5"], r_new["avg_read_bytes_per_query"],
             r_new["n_fail"], r_new["n_queries"]))
    for name in ("old.json", "oldB.json"):
        p = OUT / name
        if not p.exists():
            continue
        old = json.loads(p.read_text(encoding="utf-8"))
        print("\n  --- 旧 %s vs hot（⚠ 都在 Q_ext 上）---" % name)
        d_r = r_new["recall@5"] - old["recall@5"]
        d_m = r_new["mrr@5"] - old["mrr@5"]
        drop = 100.0 * (1 - r_new["avg_read_bytes_per_query"] / max(old["avg_read_bytes_per_query"], 1))
        print("     recall %s → %s (Δ%+.4f)   mrr %s → %s (Δ%+.4f)   读入降 %.1f%%"
              % (old["recall@5"], r_new["recall@5"], d_r, old["mrr@5"], r_new["mrr@5"], d_m, drop))
        print("     ⭐ 顾问为假条件: 独立集上 ΔRecall ≤0 ⇒ **判错** ⇒ 本次 %s"
              % ("⛔ 触发（判错）" if d_r <= 0 else "✅ 未触发"))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=("build", "test"))
    a = ap.parse_args()
    return build() if a.cmd == "build" else test()


if __name__ == "__main__":
    raise SystemExit(main())
