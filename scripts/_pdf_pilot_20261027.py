# -*- coding: utf-8 -*-
"""R+2 前置探针：6,805 条「有 URL 无正文」的 cninfo PDF，**文本抽取可行性**实测。

为什么必须先探：决策件 §19 说 R+2 第一步是「采集新文档」。但如果那 6,805 个 PDF
抽不出可用中文（扫描件 / 图片型 / 字体未嵌入），那整条 R+2 计划建在沙上。
⇒ 先花 1 分钟量 20 篇，⛔ 不在没量之前写下载器、⛔ 不往生产库写一个字。

硬约束：
  1. **只读**：DB 用 `file:...?mode=ro`，本脚本**不 UPDATE 任何行**。
  2. **抽文本必须走生产同一个函数**（`announcements_apocdata._fetch_pdf_text`）——
     否则我量的是「另一个抽文本器」，⛔ 不是 R+2 将来真会用的那一个。
  3. **分层抽样**：按 `category` 分层（年报/风险提示/诉讼…的 PDF 类型差别很大），
     且固定 seed ⇒ 可复现。
  4. 输出落 `logs/tmp/_mc4/pdf_pilot_20261027/`，与抽取臂的产物目录分开。

用法：python -X utf8 scripts/_pdf_pilot_20261027.py --n 20
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import random
import re
import sqlite3
import sys
import time

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
MOD = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                   "src", "data", "market", "announcements_apocdata.py")
OUT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                       "logs", "tmp", "_mc4", "pdf_pilot_20261027")
CJK = re.compile(r"[\u4e00-\u9fff]")


def _load_prod_mod():
    """按路径加载生产模块（⛔ 不 `import src....`：那会把整包依赖拉进来）。"""
    spec = importlib.util.spec_from_file_location("_ann_prod", MOD)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=20)
    ap.add_argument("--seed", type=int, default=20261027)
    a = ap.parse_args()

    os.makedirs(OUT_DIR, exist_ok=True)
    mod = _load_prod_mod()
    tool = mod._pdftotext()
    print("pdftotext = %r" % tool)
    if not tool:
        print("⛔ 找不到 pdftotext ⇒ 方案 B 不可用 ⇒ 本探针无法判定（⛔ 不是「PDF 抽不出文本」）")
        return 3

    conn = sqlite3.connect("file:%s?mode=ro" % DB, uri=True)
    try:
        rows = conn.execute(
            "SELECT symbol, ann_date, category, title, url FROM apocdata_announcements "
            "WHERE content IS NULL AND url LIKE '%.PDF%'").fetchall()
    finally:
        conn.close()
    print("池子：有 URL 无正文 = %d 条" % len(rows))

    # 分层：每个 category 至少抽 1，再按剩余随机补足到 n
    rnd = random.Random(a.seed)
    by_cat: dict[str, list] = {}
    for r in rows:
        by_cat.setdefault((r[2] or "<无类别>"), []).append(r)
    print("类别分布：%s" % ", ".join("%s=%d" % (k[:12], len(v))
                                for k, v in sorted(by_cat.items(), key=lambda x: -len(x[1]))[:10]))
    picked = [rnd.choice(v) for k, v in sorted(by_cat.items()) for _ in (0,) if v]
    rest = [r for r in rows if r not in picked]
    rnd.shuffle(rest)
    picked = (picked + rest)[:a.n]

    recs = []
    for i, (sym, adate, cat, title, url) in enumerate(picked, 1):
        t0 = time.time()
        rec = {"symbol": sym, "ann_date": adate, "category": cat, "title": title,
               "url": url, "chars": None, "cjk": None, "err": None, "secs": None}
        try:
            txt = mod._fetch_pdf_text(url)
            if txt is None:
                rec["err"] = "fetch_returned_None(>8MB 或抽不出)"
            else:
                rec["chars"] = len(txt)
                rec["cjk"] = round(len(CJK.findall(txt)) / max(1, len(txt)), 4)
                rec["head"] = txt.strip().replace("\n", " ")[:80]
        except Exception as e:
            rec["err"] = "%s: %s" % (type(e).__name__, str(e)[:120])
        rec["secs"] = round(time.time() - t0, 2)
        recs.append(rec)
        print("[%2d/%2d] %s %s chars=%s cjk=%s %.1fs %s"
              % (i, len(picked), sym, adate, rec["chars"], rec["cjk"], rec["secs"],
                 rec["err"] or ""), flush=True)
        time.sleep(0.3)

    out = os.path.join(OUT_DIR, "pilot_%d_%d.json" % (a.n, a.seed))
    with open(out, "w", encoding="utf-8") as f:
        json.dump({"n": len(recs), "seed": a.seed, "pool": len(rows),
                   "pdftotext": tool, "recs": recs}, f, ensure_ascii=False, indent=1)

    # ── 判据（⛔ 三条都要打，缺一条就是半个读数）─────────────────────────
    ok_call = [r for r in recs if r["err"] is None]
    usable = [r for r in recs if (r["chars"] or 0) > 800 and (r["cjk"] or 0) >= 0.30]
    garbage = [r for r in recs if r["chars"] is not None and (r["chars"] <= 800 or (r["cjk"] or 0) < 0.30)]
    print()
    print("=" * 70)
    print("分母 = %d 篇（抽样；池子 %d）" % (len(recs), len(rows)))
    print("  取回且抽出文本      %d/%d" % (len([r for r in recs if r["chars"] is not None]), len(recs)))
    print("  可用(>800字 且 CJK>=0.30) %d/%d = %.0f%%"
          % (len(usable), len(recs), 100.0 * len(usable) / max(1, len(recs))))
    print("  抽了但不可用/过短/CJK 低 %d" % len(garbage))
    print("  抓取失败            %d" % len([r for r in recs if r["err"]]))
    print("  中位耗时            %.2f s/篇" % sorted(r["secs"] for r in recs)[len(recs) // 2])
    print("  落盘：%s" % out)
    print("⚠ 本脚本**没有写库**（DB 以 mode=ro 打开）；⚠ 抽样 n=%d ⇒ 只能给【可行性】不能给【全量产出率】"
          % len(recs))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
