# -*- coding: utf-8 -*-
"""**臂索引（ARM_INDEX）** —— 一行一臂：语料 sha · adapter · 训练日志 · 评测件 · 判决及其出处。

> 建因：`docs/llm-lifecycle-marathon-20261028.md` §2.14 ——「仓库没有『哪条臂被评测过』的索引」。

## ⛔ 三条纪律（写进代码，⛔ 不是写进注释）

1. **身份事实一律现读**：`adapter_bytes / corpus_sha256 / n_train / total_opt_steps / finished_at`
   从 `TRAIN_MANIFEST.json` 与盘上文件读，⛔ 不许在注册表里手打 —— 手打的那份会漂而没人知道。
2. **判决必须带出处**：`verdict_source` 是一个**能在盘上找到**的路径；找不到 ⇒ 该行 `verdict=null`
   且 `_verdict_provenance="未索引到判决件"`。⭐ **⛔ 不许凭记忆填判决**。
3. **`--check` 会重算**：每一行的每个路径都要存在、adapter 字节数与 manifest 相等、
   登记表里的语料 sha 与盘上现算相等。任一不成立 ⇒ **rc=2**。

⚠ 本件**不**做自动发现（「哪个文件才是判决」由 `logs/tmp/_mc4/_NOTE_verdict_producers_20261020.md`
   逐个点名，⛔ 不是靠 glob 猜）—— 注册表是**显式表**，漏掉的臂就**不在**索引里，而不是「被猜进来」。

用法：
    python -X utf8 scripts/mc4_arm_index.py --build
    python -X utf8 scripts/mc4_arm_index.py --check
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import sys
import time

REPO = pathlib.Path(__file__).resolve().parents[1]
OUT = REPO / "logs/tmp/_mc4/ARM_INDEX.jsonl"
MEM = pathlib.Path.home() / ".claude/projects/C--Users-<USER>/memory"
LEDGER = REPO / "docs/mc4-experiment-ledger-20261028-eta-correction.md"
LIFECYCLE = REPO / "docs/llm-lifecycle-marathon-20261028.md"

# ⛔ 判决出处必须是**真文件**；`provenance` 说明它是几手：一手=机器可读产物，二手=记忆件
REGISTRY = [
    {
        "arm_id": "d1", "adapter_dir": "logs/tmp/_mc4/arms_d1_20261027/s20261019",
        "train_log": "logs/tmp/_mc4/r2_d1_20261028/detached_d1_train.log",
        "eval_results": [
            "logs/tmp/_mc4/extract_face_20261027/window_D1_geo120-280-220_20261027.json",
            "logs/tmp/_mc4/extract_face_20261027/_d1_vs_teacher_20261028.json",
            "logs/tmp/_mc4/extract_face_20261027/_paired_A-B_20261028.json",
            "logs/tmp/_mc4/r2_d1_20261028/field_regression_D1.json",
        ],
        "verdict": "主判据成立（D1 43/96 vs D0 19/96，b=26 c=2 p=1.516e-06）；"
                   "对老师 51/96 落后 8 题（b=17 c=25 p=0.918）",
        "verdict_source": str(LEDGER) + " #§55",
        "provenance": "一手（台账 §55 由 _paired_A-B/_d1_vs_teacher 两个产物支撑）",
    },
    {
        "arm_id": "d2", "adapter_dir": "logs/tmp/_mc4/arms_d2_20261029/s20261019",
        "train_log": "logs/tmp/_mc4/arms_d2_20261029/s20261019/train.log",
        "eval_results": [
            "logs/tmp/_mc4/extract_face_20261027/window_D2_geo120-280-220_20261027.json",
            "logs/tmp/_mc4/extract_face_20261027/_paired_D1-D2_20261029.json",
            "logs/tmp/_mc4/r2_d2_20261029/field_regression_D2.json",
            "logs/tmp/_mc4/extract_face_20261027/_d2_vs_teacher_20261029.json",
            "logs/tmp/_mc4/r2_d2_20261029/CHAIN_D2_REPORT.json",
        ],
        "verdict": "D2 40/96 vs D1 43/96（b=7 c=10 p=0.8338）⇒ 未观察到优于 D1；40<52 未超越老师；"
                   "≥35 准入 D3；F4 触发（公告类型·证券简称回归 ⇒ 进观察池）",
        "verdict_source": str(LEDGER) + " #§195",
        "provenance": "一手（台账 §195 由 CHAIN_D2_REPORT.json 与 _d2_landing_adjudicate 两产物支撑）",
    },
    {
        "arm_id": "v5", "adapter_dir": "logs/tmp/_mc4/arms_v5_20261026/s20261019",
        "train_log": None,
        "eval_results": [],
        "verdict": "格 B（p=6.589e-08）；增益集中于 exec_check 族，无行业槽 402 题反落后 12",
        "verdict_source": str(MEM / "finagent-v5-cell-b-result-20261027.md"),
        "provenance": "二手（记忆件）",
    },
    {
        "arm_id": "v3", "adapter_dir": "logs/tmp/_mc4/arms_v3_20261026/s20261019",
        "train_log": None,
        "eval_results": [],
        "verdict": "格 D（p=0.32）；对自身基线 884→941·增益极度集中",
        "verdict_source": str(MEM / "finagent-v3-cell-d-result-20261027.md"),
        "provenance": "二手（记忆件）",
    },
    {
        "arm_id": "aa", "adapter_dir": "logs/tmp/_mc4/arms_aa_20261026/s20261019",
        "train_log": None,
        "eval_results": [],
        "verdict": None,
        "verdict_source": None,
        "provenance": "A/A 对照臂（噪声地板），⛔ 它不产出判决；用途见 %s" % LIFECYCLE.name,
    },
]


def _sha_bytes(p: pathlib.Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def _sha_text(p: pathlib.Path) -> str:
    """⭐ **与训练器逐字同一口径**：`mc4_qlora_train.py:420`
    `{n: _sha((cdir/n).read_text(encoding="utf-8"))}` —— 哈希的是**归一化后的文本**，
    ⛔ 不是盘上的字节（`read_text` 会把 CRLF 折成 LF）。

    ⚠ 已知后果（**登记，不修**）：训练器的断点判据因此对「只改行尾」不敏感。
    本件两个口径都算，`corpus_sha256_raw_differs` 非空时能看出来 ——
    免得把「盘上字节变了」和「口径不同」混成同一件事（我第一次就是这么误报的）。"""
    return hashlib.sha256(p.read_text(encoding="utf-8").encode("utf-8")).hexdigest()


def _row(reg: dict) -> dict:
    adir = REPO / reg["adapter_dir"]
    man_p = adir / "TRAIN_MANIFEST.json"
    man = json.loads(man_p.read_text(encoding="utf-8"))
    corp = REPO / man["corpus"]
    # ⭐ 语料 sha **现算**，并与 manifest 对拍（漂了就红，⛔ 不静默采信 manifest）
    files = sorted(corp.glob("*.jsonl"))
    live = {p.name: _sha_text(p) for p in files}
    raw = {p.name: _sha_bytes(p) for p in files}
    same = live == man["corpus_sha256"]
    return {
        "arm_id": reg["arm_id"],
        "adapter_dir": reg["adapter_dir"],
        "adapter_bytes": (adir / "adapter_model.safetensors").stat().st_size,
        "adapter_bytes_manifest": man.get("adapter_bytes"),
        "adapter_sha256": _sha_bytes(adir / "adapter_model.safetensors"),
        "base": man.get("base"), "base_snapshot": man.get("base_snapshot"),
        "config": man.get("config"),
        "corpus": man["corpus"], "corpus_sha256": man["corpus_sha256"],
        "corpus_sha256_live": live, "corpus_sha256_match": same,
        "_hash_caliber": "text-normalized（= 训练器 :420 口径）",
        "corpus_sha256_raw_differs": [n for n in live if live[n] != raw[n]],
        "n_train": man.get("n_train"), "total_opt_steps": man.get("total_opt_steps"),
        "finished_at": man.get("finished_at"),
        "train_log": reg["train_log"],
        "eval_results": reg["eval_results"],
        "verdict": reg["verdict"], "verdict_source": reg["verdict_source"],
        "_verdict_provenance": reg["provenance"],
        "_built": time.strftime("%Y-%m-%d %H:%M:%S"),
    }


def _all_paths(row: dict) -> list[str]:
    paths = [row["adapter_dir"], row["corpus"]]
    paths += [row["train_log"]] if row["train_log"] else []
    paths += row["eval_results"]
    paths += [row["verdict_source"].split(" #")[0]] if row["verdict_source"] else []
    return paths


def _check_rows(rows: list[dict]) -> list[str]:
    """判据本体（`--check` 与 `--selftest` 共用同一份，⛔ 不写两套）。"""
    bad = []
    for r in rows:
        for p in _all_paths(r):
            if not (REPO / p).exists():
                bad.append("%s：路径不存在 %s" % (r["arm_id"], p))
        if not r["corpus_sha256_match"]:
            bad.append("%s：语料 sha 与 manifest 不符（同一口径=文本，盘上 %r）"
                       % (r["arm_id"], r["corpus_sha256_live"]))
        if r["adapter_bytes"] != r["adapter_bytes_manifest"]:
            bad.append("%s：adapter 字节 %s ≠ manifest %s"
                       % (r["arm_id"], r["adapter_bytes"], r["adapter_bytes_manifest"]))
        if r["verdict"] and not r["verdict_source"]:
            bad.append("%s：有判决却没有出处" % r["arm_id"])
    return bad


def _selftest(rows: list[dict]) -> int:
    """双向自证：真索引必须绿；**四类已知坏**必须各自变红（⛔ 单向不算）。"""
    base = _check_rows(rows)
    ok_real = not base
    cases = {
        "路径不存在": [dict(rows[0], adapter_dir="logs/tmp/_mc4/__no_such_dir__")],
        "语料 sha 不符": [dict(rows[0], corpus_sha256_match=False)],
        "字节数与 manifest 不符": [dict(rows[0], adapter_bytes=-1)],
        "有判决没出处": [dict(rows[0], verdict_source=None)],
    }
    all_ok = ok_real
    print("[selftest] 真索引：%d 条问题 ⇒ %s" % (len(base), "✅ 绿" if ok_real else "⛔ 本该绿却红"))
    for name, bad_rows in cases.items():
        got = _check_rows(bad_rows)
        hit = bool(got)
        all_ok &= hit
        print("  %-18s ⇒ %s %s" % (name, "✅ 红" if hit else "⛔ 没红（判据对这类失明）",
                                   ("：" + got[0][:70]) if got else ""))
    print("[selftest] 结论：%s" % ("✅ 双向成立" if all_ok else "⛔ 有单向"))
    return 0 if all_ok else 2


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", action="store_true")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if not (a.build or a.check or a.selftest):
        print(__doc__)
        return 2

    rows = [_row(r) for r in REGISTRY]
    if a.selftest:
        return _selftest(rows)

    if a.build:
        blob = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows).encode("utf-8")
        OUT.parent.mkdir(parents=True, exist_ok=True)
        OUT.write_bytes(blob)
        print("[落盘] %s · %d 行 · %d B · sha256=%s"
              % (OUT.relative_to(REPO), len(rows), len(blob), hashlib.sha256(blob).hexdigest()[:12]))
        for r in rows:
            print("  %-3s 语料 %-52s 步 %-4s 判决=%s"
                  % (r["arm_id"], r["corpus"].split("/")[-1], r["total_opt_steps"],
                     (r["verdict"] or "—")[:28]))
    if a.check:
        for r in rows:
            if r.get("corpus_sha256_raw_differs"):
                print("ℹ %s：盘上字节 ≠ 文本口径（%s）—— CRLF/LF 差异，⛔ 不是内容漂移"
                      % (r["arm_id"], ",".join(r["corpus_sha256_raw_differs"])))
        bad = _check_rows(rows)
        for b in bad:
            print("⛔ " + b)
        print("[check] %d 行 · 问题 %d 条 ⇒ %s"
              % (len(rows), len(bad), "✅ 全绿" if not bad else "⛔ 红"))
        return 0 if not bad else 2
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
