# -*- coding: utf-8 -*-
"""R+2 · 臂 **D2** 的窗口级训练语料 —— **只改抽样分布**（预注册 `docs/mc4-d2-window-prior-prereg-20261029.md`）。

## 与 D1 的差别（逐字对照）

| | D1 | D2 |
|---|---|---|
| 文档池 | `random.Random(20261019).sample(range(6141), 300)` | **同一个池、同一个种子** |
| 候选窗 | 该篇经过 `score_v2` 自证的全部窗 | 同 |
| **抽样** | 每篇**均匀随机** 3 窗 | **定行数分层抽样**：850 行里 **191** 个含金额窗 + **659** 个 null 窗 |
| 行数 | 900（合并时长度闸丢 50 ⇒ 臂实际 850） | **850（不变）**，且**预过滤**使合并时再丢 0 行 |
| 几何 / 题面 / 标签 | 120/280/220 · `window_task` · `gold_of` | **全部不变** |

⭐ 为什么是 191/851 = 22.5%：评测侧 1587 个真实评测窗里含金额 **357 = 22.5%**（台账 §59.2 实测）。
   D1 的训练窗只有 **12.2%**（104/851）⇒ 欠采样 **1.84×**。D2 就是把这个 1.84× 抹平，**别的都不动**。

⛔ 三条禁止：
1. ⛔ 不扩文档池（扩池 = 同时改样本来源，不是单变量）。
2. ⛔ 不按「某题必须命中」补样本（那是按结果挑样本）。
3. ⛔ 不删 null 窗到评测比例以下 —— 96 题里有 **32 题**金标金额本来就是 null（答 null 即算对），
   null 窗是**必要的**，只是不能占 87.7%。

用法：
  python -X utf8 scripts/_r2_build_window_corpus_D2_20261029.py --build
"""
from __future__ import annotations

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

SEED = 20261019            # 文档抽样（与 D1 逐字相同）
SEED_PICK = SEED + 2       # ⚠ 新的随机流：D1 用 SEED+1 抽窗，⛔ 复用会同一条流把两件事绑在一起
HEAD_CHARS, WIN_CHARS, STRIDE = 120, 280, 220

N_ROWS = 850               # ⚠ 订正（§3.1）：= `d1_mix` 的窗口段行数（改语料 ≡ 改训练长度）
TARGET_RATE = 0.225        # = 评测侧实测 357/1587
N_AMT = int(round(N_ROWS * TARGET_RATE))     # 191
N_NULL = N_ROWS - N_AMT                      # 659
SEQ = 1024                 # = `mc4_qlora_train.CONFIGS["full"]["seq"]`，与合并脚本的长度闸同一判据

MARK_T, MARK_B = "=== 公告标题 ===", "=== 公告正文 ==="


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m
    spec.loader.exec_module(m)
    return m


def windows_of(body: str):
    """⛔ 逐字照抄 `_r2_window_student_20261027.windows_of`（几何必须是推理那一套）。"""
    head = body[:HEAD_CHARS]
    wins, i = [], 0
    while i < len(body):
        wins.append(head + "\n" + body[i:i + WIN_CHARS])
        if i + WIN_CHARS >= len(body):
            break
        i += STRIDE
    return wins


def main() -> int:
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", action="store_true")
    ap.add_argument("--docs", type=int, default=300)
    a = ap.parse_args()
    if not a.build:
        print("用法：--build [--docs 300]")
        return 2

    V1 = _load("_ruler_v1", REPO / "scripts/_extract_ruler_20261027.py")
    V2 = _load("_ruler_v2", REPO / "scripts/_extract_ruler_v2_20261027.py")
    sys.path.insert(0, str(REPO / "evals"))
    from run import build_prompt                                       # noqa: E402
    from _r2_window_student_20261027 import window_task                 # noqa: E402

    blob = SNAP.read_bytes()
    snap_sha = hashlib.sha256(blob).hexdigest()
    rows = [json.loads(l) for l in blob.decode("utf-8").splitlines() if l.strip()]
    pins = json.loads(PINS.read_text(encoding="utf-8"))["pins"]
    ev_urls = {p["url"] for p in pins}
    ev_sha = {p["content_sha256"] for p in pins}
    if any(r["url"] in ev_urls or r["text_sha256"] in ev_sha for r in rows):
        print("⛔ 快照含评测文档 ⇒ 拒造")
        return 3
    print("[快照] %d 行 · sha256=%s… · 取 %d 篇（种子 %d，与 D1 同）"
          % (len(rows), snap_sha[:12], a.docs, SEED))

    docs_idx = sorted(random.Random(SEED).sample(range(len(rows)), a.docs))

    # ── 候选窗：逐篇按 D1 同一道门槛筛，保留 doc 次序（⛔ 先筛后抽，不按结果挑）──
    cand = []          # [{"j": doc_order, "w": 窗文本, "g": 金标, "inp": 题面, "doc": {...}}]
    stat = collections.Counter()
    for j, di in enumerate(docs_idx):
        r = rows[di]
        title, body = r["pk"][2], r["text"]
        full_task = {"id": "doc", "type": "extract",
                     "input": (V1.FIELD_RULE_TEXT + "\n" + MARK_T + "\n" + title
                               + "\n\n" + MARK_B + "\n" + body),
                     "criteria": {"fields": V1.gold_of(title, body)}}
        for w in windows_of(body):
            wtask = window_task(full_task, w)
            g = V1.gold_of(title, w)
            ok, _why = V2.score_v2(g, {"fields": g}, V1.doc_of(wtask["input"]))
            stat["win_total"] += 1
            if not ok:
                stat["win_dropped_unscoreable"] += 1
                continue
            cand.append({"j": j, "w": w, "g": g, "inp": wtask["input"],
                         "doc": {"symbol": r["pk"][0], "ann_date": r["pk"][1], "title": title,
                                 "url": r["url"], "text_sha256": r["text_sha256"]}})
        stat["docs"] += 1

    # ── ⭐ 可行池 = 可评分 ∧ 整段对话 ≤ seq（**先过滤、后抽样**；预注册 §3.1）──
    #    判据与合并脚本的长度闸逐字相同（system+user+assistant+eos ≤ seq）。
    from transformers import AutoTokenizer
    from run import SYSTEM as _SYSTEM
    import glob as _glob
    snap = sorted(_glob.glob(r"D:\hf-cache\hub\models--Qwen--Qwen2.5-7B-Instruct\snapshots\*"))[-1]
    tok = AutoTokenizer.from_pretrained(snap)

    def ntok(inp, g):
        msgs = [{"role": "system", "content": _SYSTEM},
                {"role": "user", "content": build_prompt(
                    {"id": "x", "type": "extract", "input": inp, "criteria": {"fields": g}})},
                {"role": "assistant", "content": json.dumps({"fields": g}, ensure_ascii=False)}]
        s = tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=False)
        return len(tok(s, add_special_tokens=False).input_ids)

    over = 0
    feasible = []
    for i, c in enumerate(cand):
        if ntok(c["inp"], c["g"]) > SEQ:
            over += 1
            continue
        feasible.append(i)
    print("[可行池] 可评分 %d · 超 seq=%d 剔 %d · 可行 %d"
          % (len(cand), SEQ, over, len(feasible)))

    amt = [i for i in feasible if cand[i]["g"].get("首个金额_元") is not None]
    nul = [i for i in feasible if cand[i]["g"].get("首个金额_元") is None]
    print("[候选] 可行池 含金额 %d (%.1f%%) · null %d · 文档 %d"
          % (len(amt), 100.0 * len(amt) / max(1, len(feasible)), len(nul), stat["docs"]))

    # ── 预注册 §3 的可行性闸（⛔ 不够就停，不降级目标）──
    if len(amt) < N_AMT or len(nul) < N_NULL:
        print("⛔ 池子不够：需 金额≥%d / null≥%d，实得 %d / %d ⇒ 拒造（⛔ 不许降目标凑数）"
              % (N_AMT, N_NULL, len(amt), len(nul)))
        return 4

    rnd = random.Random(SEED_PICK)
    pick_amt = rnd.sample(amt, N_AMT)          # ⚠ 同一条随机流，先金额
    pick_nul = rnd.sample(nul, N_NULL)         #            再 null
    picked = sorted(set(pick_amt) | set(pick_nul))   # 按候选次序（= doc 次序）排 ⇒ 可复现
    assert len(picked) == N_ROWS, (len(picked), N_ROWS)

    recs = []
    for k, ci in enumerate(picked):
        c = cand[ci]
        rid = "r2win2_%04d" % k
        task = {"id": rid, "type": "extract", "input": c["inp"], "criteria": {"fields": c["g"]}}
        # ── 自证（预注册 §3；⛔ 写进文档不算）──
        again = window_task({"id": "doc", "type": "extract", "input": c["inp"],
                             "criteria": {"fields": c["g"]}}, c["w"])["input"]
        assert again == c["inp"], "题面不自洽：%s" % rid
        assert "fields 必须且只能包含这些键" in build_prompt(task), "题面缺字段契约：%s" % rid
        ok, why = V2.score_v2(c["g"], {"fields": c["g"]}, V1.doc_of(c["inp"]))
        assert ok, "尺子自己不认 %s：%r" % (rid, why)
        recs.append({"id": rid, "type": "extract", "input": c["inp"],
                     "criteria": {"fields": c["g"]}, "y": {"fields": c["g"]}, "doc": c["doc"]})

    n_amt = sum(1 for r in recs if r["y"]["fields"].get("首个金额_元") is not None)
    rate = n_amt / len(recs)
    assert n_amt == N_AMT, (n_amt, N_AMT)
    assert 0.220 <= rate <= 0.230, rate
    assert len(recs) == N_ROWS
    # ⭐ 非平凡自证：预过滤真生效 ⇒ 合并脚本的长度闸对窗口段必须丢 0 行
    n_over = sum(1 for r in recs if ntok(r["input"], r["y"]["fields"]) > SEQ)
    assert n_over == 0, "预过滤失效：%d 条仍超 seq（合并时会掉行 ⇒ 行数等式破裂）" % n_over
    print("[长度自证] 落盘 %d 条全部 ≤ seq=%d（候选池层面剔掉 %d 条超长窗）"
          % (len(recs), SEQ, over))

    payload = "".join(json.dumps(x, ensure_ascii=False) + "\n" for x in recs).encode("utf-8")
    h = hashlib.sha256(payload).hexdigest()
    out = SNAP_DIR / ("win2_h%d_w%d_N%d.jsonl" % (HEAD_CHARS, WIN_CHARS, len(recs)))
    out.write_bytes(payload)
    print("[样本] 落 %d 条 · 含金额 %d (%.1f%%) · sha256=%s"
          % (len(recs), n_amt, 100 * rate, h))
    print("       落盘 %s · %d 字节" % (out.name, len(payload)))
    (SNAP_DIR / ("win2_corpus_h%d_w%d.meta.json" % (HEAD_CHARS, WIN_CHARS))).write_text(json.dumps({
        "_what": "R+2 设计 D 的窗口级训练语料（臂 D2：只改抽样分布）",
        "_prereg": "docs/mc4-d2-window-prior-prereg-20261029.md",
        "_snapshot": SNAP.name, "_snapshot_sha256": snap_sha,
        "_geometry": {"head": HEAD_CHARS, "win": WIN_CHARS, "stride": STRIDE},
        "_docs_sampled": a.docs, "_seed_docs": SEED, "_seed_pick": SEED_PICK,
        "_selection": "定行数分层抽样：%d 条含金额窗 + %d 条 null 窗（目标比 %.3f），"
                      "候选池先按「整段对话 ≤ seq=%d」过滤（预注册 §3.1）"
                      % (N_AMT, N_NULL, TARGET_RATE, SEQ),
        "_n_rows": len(recs), "_n_amount_nonnull": n_amt, "_amount_nonnull_rate": rate,
        "_cand_windows": len(cand), "_cand_feasible": len(feasible),
        "_cand_amount_feasible": len(amt), "_cand_null_feasible": len(nul),
        "_pool_dropped_over_seq": over,
        "_dropped_unscoreable":
            stat["win_dropped_unscoreable"],
        "_sha256": h,
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
