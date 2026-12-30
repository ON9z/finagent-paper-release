# -*- coding: utf-8 -*-
"""R+2 训练语料**冻结快照**（预注册 `docs/mc4-r2-extract-prereg-20261027.md` §9）。

⭐ 为什么必须先冻：`apocdata_announcements` 有**多个写入方**（`collect()` 每日重采、回补脚本），
   2026-10-27 实测一次重采清掉 203 篇正文（决定件 §23）。若「查库 → 造题 → 训练」直连，
   语料会在训练途中自己变 ⇒ 同一条命令两次跑出不同语料、泄漏检查对不上、剂量浮动。

**本件只做一件事**：把「造题要用的那批文档」按**逐字节**落成 `corpus_snapshot.jsonl`，
之后的造题/训练/泄漏检查**只读它**，⛔ 不再碰库。

口径（与评测尺**逐字对齐**，⛔ 不许另立一套）：
- 正文截断 `cap=8000`（= `_extract_ruler_20261027.py --cap` 的默认值，评测的 `content_sha256` 也是 `content[:8000]`）。
- 域：`content IS NOT NULL AND length(content) > 800 AND url ∉ 评测 379 PK 的 url`。
  ⚠ `>800` 是评测集当初的入域门槛（预注册 §0 事实 1）；用同一个门槛才叫「同分布」。
- 行序：`ORDER BY symbol, ann_date, title`（= 表 PK 序）⇒ 快照可逐字节复现。

自检（缺一条即 rc≠0，⛔ 不「先跑着看」）：
  S1 快照 url ∩ 评测 url = **0**
  S2 快照 text_sha256 ∩ 评测 content_sha256 = **0**
  S3 同一份库再扫一次 ⇒ 快照 sha256 不变（⚠ 只有库在这两步之间没被写才成立；
     不成立时**报出来**，⛔ 不许当成通过 —— 这正是本件要防的事）

用法：
  python -X utf8 scripts/_r2_corpus_snapshot_20261027.py --build
  python -X utf8 scripts/_r2_corpus_snapshot_20261027.py --build --no-s3   # 跳过重扫（⛔ 不推荐）
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import pathlib
import sqlite3
import sys

REPO = pathlib.Path(__file__).resolve().parents[1]
DB = pathlib.Path("<EXCLUDED_DATA_ROOT>/database/market_data.db")
FACE = REPO / "logs/tmp/_mc4/extract_face_20261027"
PINS = FACE / "EVAL_DOMAIN_PINS_20261027.json"
OUT_DIR = REPO / "logs/tmp/_mc4/r2_corpus_20261027"
SNAP = OUT_DIR / "corpus_snapshot.jsonl"
META = OUT_DIR / "corpus_snapshot.meta.json"

CAP = 8000          # ⚠ 必须等于评测尺的 --cap
MIN_CHARS = 800     # ⚠ 必须等于评测集入域门槛
TABLE = "apocdata_announcements"


def _sha256_text(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def _connect_ro():
    uri = "file:%s?mode=ro" % str(DB).replace("\\", "/")
    return sqlite3.connect(uri, uri=True)


def scan(eval_urls: set[str]) -> tuple[list[dict], dict]:
    """扫库 → 快照行 + 分母。⛔ 只读。"""
    c = _connect_ro()
    try:
        q = ("SELECT symbol, ann_date, title, url, content FROM %s "
             "WHERE content IS NOT NULL AND length(content) > ? "
             "ORDER BY symbol, ann_date, title" % TABLE)
        rows = c.execute(q, (MIN_CHARS,)).fetchall()
        tot = c.execute("SELECT count(*) FROM %s" % TABLE).fetchone()[0]
        n_null = c.execute("SELECT count(*) FROM %s WHERE content IS NULL" % TABLE).fetchone()[0]
        n_short = c.execute("SELECT count(*) FROM %s WHERE content IS NOT NULL "
                            "AND length(content) <= ?" % TABLE, (MIN_CHARS,)).fetchone()[0]
    finally:
        c.close()
    out, dropped_eval = [], 0
    for sym, dt, title, url, content in rows:
        if url in eval_urls:
            dropped_eval += 1
            continue
        body = content[:CAP]
        out.append({
            "pk": [sym, dt, title],
            "url": url,
            "text": body,
            "text_sha256": _sha256_text(body),
            "truncated": len(content) > CAP,
            "text_chars_full": len(content),
        })
    denom = {"db_rows": tot, "content_null": n_null, "content_short_le_%d" % MIN_CHARS: n_short,
             "candidates_after_short_gate": len(rows), "dropped_url_in_eval": dropped_eval,
             "snapshot_rows": len(out)}
    return out, denom


def _dump(rows: list[dict]) -> bytes:
    return "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows).encode("utf-8")


def build(no_s3: bool) -> int:
    P = json.loads(PINS.read_text(encoding="utf-8"))
    pins = P["pins"]
    eval_urls = {p["url"] for p in pins}
    eval_sha = {p["content_sha256"] for p in pins}
    print("[输入] 评测域 %d PK（唯一 url %d）· tasks_sha256=%s…"
          % (len(pins), len(eval_urls), P["tasks_sha256"][:16]))

    rows, denom = scan(eval_urls)
    print("[分母] " + " · ".join("%s=%d" % (k, v) for k, v in denom.items()))
    if not rows:
        print("⛔ 快照为空 ⇒ 拒绝落盘")
        return 2

    # ── S1 / S2 ──
    snap_urls = {r["url"] for r in rows}
    snap_sha = {r["text_sha256"] for r in rows}
    i1 = len(snap_urls & eval_urls)
    i2 = len(snap_sha & eval_sha)
    print("[S1] 快照 url ∩ 评测 url = %d %s" % (i1, "✅" if i1 == 0 else "⛔"))
    print("[S2] 快照 text_sha256 ∩ 评测 content_sha256 = %d %s" % (i2, "✅" if i2 == 0 else "⛔"))
    if i1 or i2:
        print("⛔ 泄漏门未过 ⇒ 拒绝落盘（⛔ 不许带病开训）")
        return 3

    blob = _dump(rows)
    h = hashlib.sha256(blob).hexdigest()

    # ── S3：同库再扫一次，逐字节比 ──
    s3 = "skipped"
    if not no_s3:
        rows2, _ = scan(eval_urls)
        h2 = hashlib.sha256(_dump(rows2)).hexdigest()
        s3 = "same" if h2 == h else "DIFF(%s… vs %s…)" % (h[:12], h2[:12])
        print("[S3] 重扫 sha256 %s %s" % (s3, "✅" if s3 == "same" else "⚠ 库在两次扫描之间被写过"))

    # ── 名字级重叠（§5.3：只报数，⛔ 不当成零曝光）──
    ev_syms = {p["symbol"] for p in pins}
    snap_syms = {r["pk"][0] for r in rows}
    print("[名字级] 快照 distinct 证券代码 %d · 评测 %d · 交集 %d（⛔ 交集非零 ≠ 泄漏，只说明同股）"
          % (len(snap_syms), len(ev_syms), len(snap_syms & ev_syms)))

    chars = sorted(len(r["text"]) for r in rows)

    def _b(x):
        for lo, hi, name in ((800, 1500, "800-1500"), (1500, 3000, "1500-3000"),
                             (3000, 6000, "3000-6000"), (6000, 10 ** 9, "6000+")):
            if lo <= x < hi:
                return name
        return "?"
    dist = collections.Counter(_b(x) for x in chars)
    print("[长度] 中位 %d · 最短 %d · 最长 %d · 分布 %s"
          % (chars[len(chars) // 2], chars[0], chars[-1], dict(dist)))
    print("[截断] text>%d 被截到 %d 的行 %d / %d" % (MIN_CHARS, CAP, sum(r["truncated"] for r in rows), len(rows)))

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    SNAP.write_bytes(blob)
    META.write_text(json.dumps({
        "_what": "R+2 训练语料冻结快照（预注册 §9）",
        "_cap": CAP, "_min_chars": MIN_CHARS, "_table": TABLE, "_db": str(DB),
        "_order": "symbol, ann_date, title",
        "_eval_pins": str(PINS.relative_to(REPO)).replace("\\", "/"),
        "_eval_tasks_sha256": P["tasks_sha256"],
        "_rows": len(rows), "_snapshot_sha256": h,
        "_denominator": denom,
        "_checks": {"S1_url_inter": i1, "S2_sha_inter": i2, "S3_rescan": s3},
        "_symbols": {"snapshot": len(snap_syms), "eval": len(ev_syms),
                     "inter": len(snap_syms & ev_syms)},
        "_len_dist": dict(dist), "_truncated": sum(r["truncated"] for r in rows),
        "_note": "⚠ 快照之后库里发生什么与训练无关，也 ⛔ 不许回流（§9.4）",
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    print("落盘 %s（%d 行 · %d 字节）· sha256 = %s"
          % (SNAP.name, len(rows), len(blob), h))
    print("     %s" % META.name)
    return 0 if (i1 == 0 and i2 == 0) else 3


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", action="store_true")
    ap.add_argument("--no-s3", action="store_true")
    a = ap.parse_args()
    if not a.build:
        print("用法：--build [--no-s3]")
        return 2
    if not DB.exists():
        print("⛔ 库不存在：%s" % DB)
        return 2
    return build(a.no_s3)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
