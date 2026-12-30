# -*- coding: utf-8 -*-
"""R+2 **开训硬门**（预注册 §2 + §8）：`gold_of` 的输出喂回 `score_v2` 必须 **379/379**。

⭐ 为什么这是硬门：R+2 的标签由 `gold_of` 确定性生成，判据是 `score_v2`。
   若「尺自己的答案」都过不了尺 ⇒ 学生学到的目标与自己被判的目标**不是同一个东西**，
   训练得再好也只是在拟合一条不自洽的规则（决定件 §22 实测修订前 **304/379**，75 题红）。

⚠ 本件同时核**金标要不要重算**：`gold_of` 在 18:1x 被改过（金额写法）。
   若用**现行** `gold_of` 重算出的金标 ≠ 冻结题集里存的金标 ⇒ 冻结题集的金标不是现行尺的金标
   ⇒ 必须报出来（⛔ 不许静默用旧金标训练/评测）。
   ⚠ 但冻结题集是**冻结件**，本件**只报不改**。

用法：
  python -X utf8 scripts/_r2_gold_selfcheck_20261027.py
  python -X utf8 scripts/_r2_gold_selfcheck_20261027.py --verbose   # 逐题打红的那些
"""
from __future__ import annotations

import argparse
import collections
import importlib.util
import json
import pathlib
import sys

REPO = pathlib.Path(__file__).resolve().parents[1]
FACE = REPO / "logs/tmp/_mc4/extract_face_20261027"
TASKS = FACE / "tasks_extract_20261027.jsonl"
PINS = FACE / "EVAL_DOMAIN_PINS_20261027.json"


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m
    spec.loader.exec_module(m)
    return m


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--verbose", action="store_true")
    ap.add_argument("--expect-n", type=int, default=379)
    a = ap.parse_args()

    V1 = _load("_ruler_v1", REPO / "scripts/_extract_ruler_20261027.py")
    V2 = _load("_ruler_v2", REPO / "scripts/_extract_ruler_v2_20261027.py")

    raw = TASKS.read_bytes()
    import hashlib
    h = hashlib.sha256(raw).hexdigest()
    pins = json.loads(PINS.read_text(encoding="utf-8"))
    print("[输入] %s（%d 字节）· sha256 = %s" % (TASKS.name, len(raw), h))
    print("       冻结锚 tasks_sha256 = %s … %s"
          % (pins["tasks_sha256"][:16], "✅ 一致" if pins["tasks_sha256"] == h else "⛔ 不一致"))

    tasks = [json.loads(l) for l in raw.decode("utf-8").splitlines() if l.strip()]
    print("[输入] %d 题（锚 %d）" % (len(tasks), pins["n"]))

    n_green = 0
    red = []
    gold_diff = []
    for t in tasks:
        inp = t["input"]
        title = inp.split("=== 公告标题 ===", 1)[-1].split("=== 公告正文 ===", 1)[0].strip("\n").strip()
        body = inp.split("=== 公告正文 ===", 1)[-1].lstrip("\n")
        doc = V1.doc_of(inp)
        stored = t["criteria"]["fields"]
        recomputed = V1.gold_of(title, body)
        if recomputed != stored:
            gold_diff.append(t["id"])
        ok, why = V2.score_v2(recomputed, recomputed, doc)
        n_green += bool(ok)
        if not ok:
            red.append((t["id"], why))

    print("[门] `gold_of` → `score_v2`：**%d / %d** %s"
          % (n_green, len(tasks), "✅ 过门" if n_green == len(tasks) else "⛔ 未过门"))
    if gold_diff:
        print("⚠ 现行 `gold_of` 重算 ≠ 冻结题集金标：**%d 题** %s"
              % (len(gold_diff), gold_diff[:10]))
        print("   ⇒ 冻结金标是**旧版 gold_of** 的产物；本件只报不改（冻结件）。")
    else:
        print("✅ 现行 `gold_of` 逐题重算 == 冻结题集金标（%d 题全同）" % len(tasks))

    if red:
        c = collections.Counter(str(w)[:60] for _, w in red)
        print("[红] %d 题，原因分布：" % len(red))
        for k, v in c.most_common(10):
            print("   %3d × %s" % (v, k))
        if a.verbose:
            for i, (tid, why) in enumerate(red[:15], 1):
                print("   %2d. %s %s" % (i, tid, json.dumps(why, ensure_ascii=False)[:200]))

    rc = 0
    if n_green != len(tasks):
        print("⛔ **硬门未过** ⇒ R+2 ⛔ 不许开训（预注册 §2/§8）")
        rc = 3
    if len(tasks) != a.expect_n:
        print("⛔ 题数 %d ≠ 期望 %d" % (len(tasks), a.expect_n))
        rc = rc or 4
    return rc


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
