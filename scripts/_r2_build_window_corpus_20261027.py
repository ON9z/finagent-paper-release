# -*- coding: utf-8 -*-
"""R+2 · 设计 D 的**训练语料**：窗口级样本（臂 `D1` = v5 语料 + 900 条窗口行）。

⚠ 三道必须同时成立，否则这语料会教出「训练题面 ≠ 评测题面」的东西（准则 32）：
1. **窗口几何逐字等于推理**：`_r2_window_student_20261027.py` 的 `HEAD_CHARS/WIN_CHARS/STRIDE`。
2. **题面 = `build_prompt(窗口 task)`**，而窗口 task 的 `input` 与推理时 `window_task()` 逐字节相同。
3. **金标 = 同一个 `gold_of(标题, 窗口文本)`**，且**先自证**它能过 `score_v2`（不过的丢掉并记数）。
   ⇒ 窗口金标是**窗口级**的：窗内没有金额就标 null，⛔ 不拿全文金标去教它「窗里没有的东西」。

⭐ 选窗规则（⚠ 这里**必须先写死**，否则就是事后挑样本）：
   每个文档在**通过门槛的窗**里**均匀随机**取 3 窗（`seed = 20261019 + 1`），不足 3 窗就全取。
   ⛔ **不按「有没有金额」挑** —— 那样会把评测里的 null 占比压垮（顾问 2026-10-27 对 B 方案的告诫）。
   ⇒ 该规则会在报告里附带「训练窗里非空金额占比」，供后续判断先验是否失衡。

用法：
  python -X utf8 scripts/_r2_build_window_corpus_20261027.py --build --docs 300 --per-doc 3
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import importlib.util
import json
import pathlib
import random
import sys

REPO = pathlib.Path(__file__).resolve().parents[1]
SNAP_DIR = REPO / "logs/tmp/_mc4/r2_corpus_20261027"
SNAP = SNAP_DIR / "corpus_snapshot.jsonl"
PINS = REPO / "logs/tmp/_mc4/extract_face_20261027/EVAL_DOMAIN_PINS_20261027.json"

SEED = 20261019
SEED_WIN = SEED + 1          # ⚠ 与文档抽样分开，避免「同一条随机流」把两件事绑在一起

HEAD_CHARS, WIN_CHARS, STRIDE = 120, 280, 220   # ⚠ §13：200/440/376 训不动（87% 被左砍）
MARK_T, MARK_B = "=== 公告标题 ===", "=== 公告正文 ==="


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m
    spec.loader.exec_module(m)
    return m


def windows_of(body: str):
    head = body[:HEAD_CHARS]
    wins, i = [], 0
    while i < len(body):
        wins.append(head + "\n" + body[i:i + WIN_CHARS])
        if i + WIN_CHARS >= len(body):
            break
        i += STRIDE
    return wins


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", action="store_true")
    ap.add_argument("--docs", type=int, default=300)
    ap.add_argument("--per-doc", type=int, default=3)
    a = ap.parse_args()
    if not a.build:
        print("用法：--build --docs 300 --per-doc 3")
        return 2

    V1 = _load("_ruler_v1", REPO / "scripts/_extract_ruler_20261027.py")
    V2 = _load("_ruler_v2", REPO / "scripts/_extract_ruler_v2_20261027.py")
    sys.path.insert(0, str(REPO / "evals"))
    from run import build_prompt                      # noqa: E402  ⛔ 与训练/评测同一个函数
    from _r2_window_student_20261027 import window_task   # noqa: E402  ⛔ 与推理同一个函数

    blob = SNAP.read_bytes()
    snap_sha = hashlib.sha256(blob).hexdigest()
    rows = [json.loads(l) for l in blob.decode("utf-8").splitlines() if l.strip()]
    meta = json.loads((SNAP_DIR / "corpus_snapshot.meta.json").read_text(encoding="utf-8"))
    if meta["_snapshot_sha256"] != snap_sha:
        print("⛔ 快照 sha256 与 meta 不符 ⇒ 拒造")
        return 3
    pins = json.loads(PINS.read_text(encoding="utf-8"))["pins"]
    ev_urls = {p["url"] for p in pins}
    ev_sha = {p["content_sha256"] for p in pins}
    if any(r["url"] in ev_urls or r["text_sha256"] in ev_sha for r in rows):
        print("⛔ 快照含评测文档 ⇒ 拒造")
        return 3
    print("[快照] %s · %d 行 · sha256=%s…" % (SNAP.name, len(rows), snap_sha[:12]))

    docs_idx = sorted(random.Random(SEED).sample(range(len(rows)), a.docs))
    rnd = random.Random(SEED_WIN)
    recs = []
    stat = collections.Counter()
    amt_nonnull = 0
    for j in docs_idx:
        r = rows[j]
        title, body = r["pk"][2], r["text"]
        # ⭐ 全文档 task 走**评测面同一条构造**；窗口 task 走**推理面同一个函数**（准则 32/09）
        full_task = {"id": "doc", "type": "extract",
                     "input": (V1.FIELD_RULE_TEXT + "\n" + MARK_T + "\n" + title
                               + "\n\n" + MARK_B + "\n" + body),
                     "criteria": {"fields": V1.gold_of(title, body)}}
        recs_doc = []
        for w in windows_of(body):
            wtask = window_task(full_task, w)
            g = V1.gold_of(title, w)
            ok, _why = V2.score_v2(g, {"fields": g}, V1.doc_of(wtask["input"]))
            stat["win_total"] += 1
            if not ok:
                stat["win_dropped_unscoreable"] += 1
                continue                      # ⛔ 尺自己不认 ⇒ 不喂
            recs_doc.append((w, g, wtask["input"]))
        stat["docs_with_0_win"] += (len(recs_doc) == 0)
        take = min(a.per_doc, len(recs_doc))
        pick = sorted(rnd.sample(range(len(recs_doc)), take)) if take else []
        for k in pick:
            w, g, inp = recs_doc[k]
            if g.get("首个金额_元") is not None:
                amt_nonnull += 1
            rid = "r2win_%04d" % len(recs)
            task = {"id": rid, "type": "extract", "input": inp, "criteria": {"fields": g}}
            # ⭐ 自证：这条 input 交回 `window_task` 再造一次，必须**逐字不变**
            assert window_task({**full_task, "input": window_task(full_task, w)["input"]}, w)["input"] == inp
            assert "fields 必须且只能包含这些键" in build_prompt(task)
            recs.append({"id": rid, "type": "extract", "input": inp,
                         "criteria": {"fields": g}, "y": {"fields": g},
                         "doc": {"symbol": r["pk"][0], "ann_date": r["pk"][1], "title": title,
                                 "url": r["url"], "text_sha256": r["text_sha256"]}})

    payload = "".join(json.dumps(x, ensure_ascii=False) + "\n" for x in recs).encode("utf-8")
    h = hashlib.sha256(payload).hexdigest()
    out = SNAP_DIR / ("win_h%d_w%d_N%d.jsonl" % (HEAD_CHARS, WIN_CHARS, len(recs)))
    out.write_bytes(payload)
    amt_rate = amt_nonnull / max(1, len(recs))
    print("[窗口] 候选 %d · 丢（尺自己不认）%d · 文档 %d（其中 0 窗 %d）"
          % (stat["win_total"], stat["win_dropped_unscoreable"], a.docs, stat["docs_with_0_win"]))
    print("[样本] 落 %d 条 · 非空金额占比 %.1f%% · sha256=%s" % (len(recs), 100 * amt_rate, h))
    print("       落盘 %s · %d 字节" % (out.name, len(payload)))
    (SNAP_DIR / ("win_corpus_h%d_w%d.meta.json" % (HEAD_CHARS, WIN_CHARS))).write_text(json.dumps({
        "_what": "R+2 设计 D 的窗口级训练语料（臂 D1）",
        "_snapshot": SNAP.name, "_snapshot_sha256": snap_sha,
        "_geometry": {"head": HEAD_CHARS, "win": WIN_CHARS, "stride": STRIDE},
        "_docs_sampled": a.docs, "_seed_docs": SEED, "_per_doc": a.per_doc, "_seed_win": SEED_WIN,
        "_selection": "通过门槛的窗里**均匀随机**取 per_doc 个（⛔ 不按有无金额挑）",
        "_n_rows": len(recs), "_amount_nonnull_rate": amt_rate,
        "_cand_windows": stat["win_total"], "_dropped_unscoreable": stat["win_dropped_unscoreable"],
        "_sha256": h,
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
