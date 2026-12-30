# -*- coding: utf-8 -*-
"""R+2 抽取轴训练语料：**只从冻结快照**造题（预注册 §3 + §9.3）。

⭐ 设计要点
1. **只读 `corpus_snapshot.jsonl`**，⛔ 不碰数据库（§9.1）。库在这之后被谁写、写成什么样，
   都与本件无关，也 ⛔ 不许回流。
2. **题面与金标与评测同一个函数产出**：题面 = `FIELD_RULE_TEXT + 两个标记 + 标题/正文`
   （逐字照 `_extract_ruler_20261027.build()`），金标 = 同一个 `gold_of`。
   ⛔ 不许在这里另写一套 —— 否则学生学到 A、被判 B。
3. **每条训练样本先自证能过尺**：`gold_of` 的输出喂回 `score_v2`，必须绿。
   ⛔ 不绿的行**丢掉并报数**：那是「尺自己都不认的目标」，喂给学生等于教它学不会的东西。
4. **剂量可重放**：固定 seed + 固定行序 ⇒ 同一条命令两次跑出**同一 sha256**（§9.3）。

用法：
  python -X utf8 scripts/_r2_build_ext_corpus_20261027.py --build --n 300 --n 900
  python -X utf8 scripts/_r2_build_ext_corpus_20261027.py --build --n 900   # 只造一档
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
FACE = REPO / "logs/tmp/_mc4/extract_face_20261027"
PINS = FACE / "EVAL_DOMAIN_PINS_20261027.json"

SEED = 20261019     # ⚠ 与训练 seed 同号（不是必须，但便于一眼对齐）
OUT_SUB = "ext"


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m
    spec.loader.exec_module(m)
    return m


def _near_dup_key(s: str) -> str:
    """前 200 字（去空白）的 sha1 —— 抓「同一份 PDF 两条 URL」这类近似重复。"""
    head = "".join(s.split())[:200]
    return hashlib.sha1(head.encode("utf-8")).hexdigest()


def build(doses: list[int]) -> int:
    V1 = _load("_ruler_v1", REPO / "scripts/_extract_ruler_20261027.py")
    V2 = _load("_ruler_v2", REPO / "scripts/_extract_ruler_v2_20261027.py")

    blob = SNAP.read_bytes()
    snap_sha = hashlib.sha256(blob).hexdigest()
    rows = [json.loads(l) for l in blob.decode("utf-8").splitlines() if l.strip()]
    print("[快照] %s · %d 行 · sha256 = %s" % (SNAP.name, len(rows), snap_sha))
    meta = json.loads((SNAP_DIR / "corpus_snapshot.meta.json").read_text(encoding="utf-8"))
    if meta["_snapshot_sha256"] != snap_sha:
        print("⛔ 快照 sha256 与 meta 不符（%s…）⇒ 快照被改过，拒绝造题"
              % meta["_snapshot_sha256"][:12])
        return 3

    # ── 泄漏体检（§5.1/§5.2）：快照侧再核一次，⛔ 不信「快照时是 0」这句转述 ──
    # ⚠ 近重复（同一份 PDF 两条 URL）在这里**做不了**：pin 只存 content_sha256，没有正文。
    #   ⇒ 只能说「逐字节交集为 0」，⛔ 不能说「没有近似重复」（未核，见 meta）。
    pins = json.loads(PINS.read_text(encoding="utf-8"))["pins"]
    ev_urls = {p["url"] for p in pins}
    ev_sha = {p["content_sha256"] for p in pins}
    dup_url = sum(r["url"] in ev_urls for r in rows)
    dup_sha = sum(r["text_sha256"] in ev_sha for r in rows)
    print("[泄漏] 行 url∈评测 %d · text_sha256∈评测 %d（应全 0）" % (dup_url, dup_sha))
    if dup_url or dup_sha:
        print("⛔ 快照本身已含评测文档 ⇒ 拒绝造题（先重冻快照）")
        return 3

    order = list(range(len(rows)))          # 快照已是 PK 序 ⇒ 下标即确定序
    maxn = max(doses)
    if maxn > len(order):
        print("⛔ 剂量 %d > 快照行数 %d" % (maxn, len(order)))
        return 2
    rnd = random.Random(SEED)
    picked = sorted(rnd.sample(order, maxn))     # ⭐ 一次抽样取最大档，小档取前缀 ⇒ 嵌套可比
    print("[抽样] seed=%d · 从 %d 行抽 %d（小档 = 同一抽样的前缀 ⇒ 两档嵌套）"
          % (SEED, len(order), maxn))

    OUT_SUB_DIR = SNAP_DIR
    summary = {}
    for n in sorted(doses):
        idx = picked[:n]
        recs, bad_score, bad_gold = [], 0, 0
        for j in idx:
            r = rows[j]
            title = r["pk"][2]
            body = r["text"]
            g = V1.gold_of(title, body)
            if g.get("证券代码") is None or g.get("依据语句") is None:
                bad_gold += 1
            ok, why = V2.score_v2(g, {"fields": g}, V1.doc_of(
                V1.FIELD_RULE_TEXT + "\n=== 公告标题 ===\n" + title + "\n\n=== 公告正文 ===\n" + body))
            if not ok:
                bad_score += 1
                continue                      # ⛔ 尺自己不认 ⇒ 不进训练
            inp = (V1.FIELD_RULE_TEXT + "\n=== 公告标题 ===\n" + title
                   + "\n\n=== 公告正文 ===\n" + body)
            recs.append({
                "id": "r2ext_%04d" % len(recs),
                "type": "extract",
                "input": inp,
                "criteria": {"fields": g},
                "y": {"fields": g},
                "doc": {"symbol": r["pk"][0], "ann_date": r["pk"][1], "title": title,
                        "url": r["url"], "text_sha256": r["text_sha256"]},
            })
        payload = "".join(json.dumps(x, ensure_ascii=False) + "\n" for x in recs).encode("utf-8")
        h = hashlib.sha256(payload).hexdigest()
        path = OUT_SUB_DIR / ("%s_N%d.jsonl" % (OUT_SUB, n))
        path.write_bytes(payload)
        dist = collections.Counter(x["criteria"]["fields"]["公告类型"] for x in recs)
        summary[n] = {"picked": n, "kept": len(recs), "dropped_unscoreable": bad_score,
                      "gold_code_or_quote_null": bad_gold, "sha256": h,
                      "type_dist": dict(dist)}
        print("[N=%d] 抽出 %d · 保留 %d · 丢（尺自己不认）%d · 金标代码/依据为 null %d"
              % (n, n, len(recs), bad_score, bad_gold))
        print("        类型分布 %s" % dict(dist.most_common()))
        print("        落盘 %s · %d 字节 · sha256 = %s" % (path.name, len(payload), h))

    (SNAP_DIR / "ext_corpus.meta.json").write_text(json.dumps({
        "_what": "R+2 抽取轴训练语料（从冻结快照造）",
        "_seed": SEED, "_snapshot": SNAP.name, "_snapshot_sha256": snap_sha,
        "_nesting": "小档 = 同一抽样的前缀",
        "_doses": summary,
        "_gate": "每条样本先过 score_v2；不过的丢掉并记数（⛔ 不喂给模型）",
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", action="store_true")
    ap.add_argument("--n", type=int, action="append", default=[])
    a = ap.parse_args()
    if not a.build:
        print("用法：--build --n 300 --n 900")
        return 2
    if not SNAP.exists():
        print("⛔ 缺快照 %s ⇒ 先跑 `_r2_corpus_snapshot_20261027.py --build`" % SNAP)
        return 2
    doses = a.n or [300, 900]
    return build(doses)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
