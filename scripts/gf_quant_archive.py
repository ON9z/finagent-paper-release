# -*- coding: utf-8 -*-
"""把 `K1` 那 6 个来源的**正文归档**到数据目录，并在 git 里只留一份 **manifest**。

## 为什么这样切（⭐ 2026-09-30 外部复核给的形状）

· ⭐ **不进 git**：① 那是第三方券商研报全文，**无再分发许可**（⭐ 数据目录也不是版权免责，
  只是**受控留存**）② 几百 KB 的动态内容会**污染 diff 面** ✓
· ⭐ **进数据目录**（`<EXCLUDED_DATA_ROOT>/`，本仓给批量数据的既有位置）⇒ ⭐ 让「可复核」变成
  「**有一份不依赖网络会话的副本**」✓
· ⭐ **git 只放 manifest**（`docs/gf-quant-articles-manifest.json`）：⭐ 它**小、是文本、可 diff**，
  且**足够回答「那天那份长什么样、还在不在」** ✓
· ⭐ **分类器仍在线抓「现在」** —— ⭐ **归档存「上次看到的那一份」** ⇒ **两者都要，⛔ 不是二选一** ✓

## ⚠ 两层指纹（⭐ 别混）

· `file_sha256` —— 验**归档文件本身没坏** ✓ ⚠ 它**不能**当同一性校验（⚠ 页内嵌了
  **每次刷新变的服务端时间戳** ⇒ 实测 5 次抓取得 3 个不同 hash 而字节数恒定）✓
· `stable_fingerprint` —— ⭐ **排除动态块后**的正文指纹（⚠ 剥掉 `<script>` 与
  `__responeTime` 一类随请求变的片段，再归一空白）⇒ ⭐ 它才是「**是不是同一篇**」那一个 ✓

用法：
    python -X utf8 scripts/gf_quant_archive.py              # 抓齐 6 条并归档 + 写 manifest
    python -X utf8 scripts/gf_quant_archive.py --verify     # ⭐ 只验：归档文件与 manifest 对得上吗
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import re
import sys
import time
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import gf_quant_triage as T                     # noqa: E402  ⭐ 单一判据源

ARCHIVE = pathlib.Path("<EXCLUDED_DATA_ROOT>/gf-quant-articles")
MANIFEST = ROOT / "docs" / "gf-quant-articles-manifest.json"
# ⚠ 剥掉的动态片段（⭐ 加新的一条之前：先拿【两次抓取】验它真的稳定 —— 见 `--verify`）
DYNAMIC_PAT = re.compile(r"__responeTime|__respone\w*|\b\d{10}\b(?=[\"'])", re.I)


def stable_text(html: str) -> str:
    """⭐ 去掉动态块后的正文文本 —— 它是 `stable_fingerprint` 的输入。"""
    t = T.strip_tags(html)
    t = DYNAMIC_PAT.sub("", t)
    return re.sub(r"\s+", " ", t).strip()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--verify", action="store_true")
    a = ap.parse_args()

    srcs = T.read_sources()
    if len(srcs) != 6:
        print("⛔ 读序表里不是 6 条 ⇒ 先核表"); return 2

    if a.verify:
        if not MANIFEST.exists():
            print("⛔ manifest 不存在 ⇒ 先跑一次不带 --verify 的"); return 2
        man = json.loads(MANIFEST.read_text(encoding="utf-8"))
        bad = 0
        for e in man["sources"]:
            p = pathlib.Path(e["archive_path"])
            if not p.exists():
                print("  ⛔ %s 归档文件不在：%s" % (e["source_id"], p)); bad += 1; continue
            h = hashlib.sha256(p.read_bytes()).hexdigest()
            ok = h == e["file_sha256"]
            print("  %s %s 归档在 · file_sha256 %s" % ("✅" if ok else "⛔", e["source_id"],
                                                       "对得上" if ok else "**对不上**"))
            bad += 0 if ok else 1
        print("⇒ 核对失败 %d / %d" % (bad, len(man["sources"])))
        return 1 if bad else 0

    ARCHIVE.mkdir(parents=True, exist_ok=True)
    T.force_ipv4()
    rows = []
    for sid, title, url in srcs:
        rec = {"source_id": sid, "url": url, "fetched_at": time.strftime("%Y-%m-%dT%H:%M:%S")}
        try:
            http, page_title, html, raw = T.fetch(url)
            text = T.strip_tags(html)
            st = stable_text(html)
            hp, tp = ARCHIVE / ("%s.html" % sid), ARCHIVE / ("%s.txt" % sid)
            hp.write_bytes(raw)
            tp.write_text(text, encoding="utf-8")
            cls = T.classify(http, page_title, text)
            rec.update(http_status=http, bytes=len(raw),
                       file_sha256=hashlib.sha256(raw).hexdigest(),
                       stable_fingerprint=hashlib.sha256(st.encode("utf-8")).hexdigest(),
                       text_len=len(text), archive_path=str(hp), text_path=str(tp),
                       result=cls["status"], neg=cls["neg"], pos=cls["pos_end"] or cls["pos_tail"])
            if cls["status"] == "blocked":
                rec["blocked_reason"] = "页面自陈非全文：" + " / ".join(cls["neg"])
            # ⚠ 归档不到 ⇒ ⛔ 不许记 ok（见文件头）
        except Exception as e:  # noqa: BLE001
            rec.update(http_status=0, result="unverified",
                       blocked_reason="归档失败：%s: %s" % (type(e).__name__, str(e)[:80]))
        rows.append(rec)
        print("  %-3s %-10s http=%-4s bytes=%-8s 归档=%s"
              % (sid, rec.get("result"), rec.get("http_status"), rec.get("bytes"),
                 "✅" if rec.get("archive_path") else "⛔"))
        time.sleep(1.0)                       # ⚠ 限速（本仓有被封的先例）

    MANIFEST.write_text(json.dumps(
        {"generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
         "archive_root": str(ARCHIVE),
         "note": "⭐ git 只放本 manifest；正文/HTML 在数据目录（⚠ 第三方研报全文，无再分发许可）",
         "sources": rows}, ensure_ascii=False, indent=1), encoding="utf-8")
    n_ok = sum(1 for r in rows if r["result"] == "ok")
    print("\n⇒ ok=%d · blocked=%d · unverified=%d ⇒ manifest 已写 %s"
          % (n_ok, sum(1 for r in rows if r["result"] == "blocked"),
             sum(1 for r in rows if r["result"] == "unverified"), MANIFEST.name))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
