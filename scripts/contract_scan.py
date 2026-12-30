# -*- coding: utf-8 -*-
"""**测量契约扫描器** —— STOP-B 的核对工具（`ml-program-root-cause-20261023.md §5`）。

它回答一个问题，而且**只**回答这一个：

> 现存产物里，有多少份**带齐**了那 11 个必填字段？

## 11 个字段（逐字取自 §3）
`model / ruler / ruler_sha256 / harness_sha256 / budget_max_tokens / votes /
 positive_control / negative_control / noise_floor / n / ok`

## 判定规则（⛔ 都是"会为假"的条件，准则 06）
- **存在性**：字段在 `meta`（没有 `meta` 就用顶层 dict）里，且值不是 `None` / `""`
- **对照**：`positive_control` / `negative_control` 只有 `status == "MEASURED"` 才算带齐。
  `MISSING` / `ERROR` / 缺失 ⇒ **不算** —— 这是本件的全部意义（"量不了"≠"量过了"）。
- **`ok`**：必须是 **bool**，⛔ 不是 `"True"` 字符串、⛔ 不是数字。
  ⚠ 本件**判不了** `ok` 会不会为假 —— 那是各产物自己的责任（`contract_meta` 里已喂过负控）。

## 候选集怎么定的（准则：名字级普查 ≠ 对象级普查）
⛔ 不按文件名。按**内容**：顶层是 dict，且有 `recs` 或 `rows` 是**非空 list[dict]**，
且每个元素带 `id`。⇒ 产物不是靠名字被认出来的。

## 输出
- 屏幕：分母 / 合规数 / 逐字段缺失计数 / 不合规清单（每条一行，⛔ 不折叠）
- `--json <path>`：**字段**，⛔ 不是散文（供下游脚本消费）
- ⚠ 默认输出路径 **不在扫描根之内**（准则 31：产物不许写进它自己的扫描范围）

用法：
  python -X utf8 scripts/contract_scan.py --selftest
  python -X utf8 scripts/contract_scan.py
  python -X utf8 scripts/contract_scan.py --json docs/audit-20261023/_contract_scan.json
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent

FIELDS = ["model", "ruler", "ruler_sha256", "harness_sha256", "budget_max_tokens",
          "votes", "positive_control", "negative_control", "noise_floor", "n", "ok"]

# 别名：同一个概念在不同产物里叫法不同。⚠ 只收**同义**的，⛔ 不收"差不多"的。
ALIASES = {
    "model": ["model"],
    "ruler": ["ruler", "dir", "ruler_dir"],
    "ruler_sha256": ["ruler_sha256", "ruler_sha", "tasks_sha256"],
    "harness_sha256": ["harness_sha256", "harness_sha"],
    "budget_max_tokens": ["budget_max_tokens", "max_tokens", "budget"],
    "votes": ["votes", "repeat", "n_votes"],
    "positive_control": ["positive_control"],
    "negative_control": ["negative_control"],
    "noise_floor": ["noise_floor"],
    "n": ["n"],
    "ok": ["ok"],
}
# 这两个必须 MEASURED；别的字段只看"在不在且非空"
CONTROL_FIELDS = {"positive_control", "negative_control"}

SCAN_ROOTS = ["evals/frozen", "logs/tmp/_mc4"]
MAX_BYTES = 8_000_000


def meta_of(d: dict) -> dict:
    """产物自己的 meta：有 `meta` 用它，否则**顶层就是**（`_teacher_live_*` 那一族）。"""
    m = d.get("meta")
    return m if isinstance(m, dict) else d


def is_artifact(d) -> bool:
    if not isinstance(d, dict):
        return False
    for k in ("recs", "rows"):
        v = d.get(k)
        if isinstance(v, list) and v and all(isinstance(x, dict) for x in v) \
                and all("id" in x for x in v):
            return True
    return False


def field_ok(m: dict, name: str) -> tuple:
    """→ (是否带齐, 实得值/原因)。"""
    val, key = None, None
    for a in ALIASES[name]:
        if a in m:
            val, key = m[a], a
            break
    if key is None:
        return False, "缺"
    if name in CONTROL_FIELDS:
        if not isinstance(val, dict):
            return False, "不是 dict"
        st = str(val.get("status", "")).upper()
        return (st == "MEASURED"), "status=%s" % (st or "<无>")
    if name == "ok":
        return isinstance(val, bool), "ok=%r" % (val,)
    if name == "n":
        return isinstance(val, int) and val > 0, "n=%r" % (val,)
    if name == "noise_floor":
        return val is not None and val != "", "noise_floor=%s" % json.dumps(val, ensure_ascii=False)[:40]
    return (val is not None and val != ""), "%s=%s" % (key, str(val)[:40])


def judge(d: dict) -> dict:
    m = meta_of(d)
    miss, detail = [], {}
    for f in FIELDS:
        ok, why = field_ok(m, f)
        detail[f] = why
        if not ok:
            miss.append(f)
    return {"fields_missing": miss, "n_missing": len(miss),
            "ok": not miss, "detail": detail}


def candidates() -> list:
    out = []
    for r in SCAN_ROOTS:
        base = ROOT / r
        if not base.exists():
            continue
        for p in base.rglob("*.json"):
            try:
                if p.stat().st_size > MAX_BYTES:
                    continue
                d = json.loads(p.read_text(encoding="utf-8", errors="replace"))
            except Exception:                     # noqa: BLE001
                continue
            if is_artifact(d):
                out.append((p, d))
    return sorted(out, key=lambda x: str(x[0]))


def self_control() -> dict:
    """⚠ 这个不是正控，是**量具灵敏度**：一个"什么都缺"的产物必须被判不合规。"""
    return {"recs": [{"id": "x"}]}


def run(emit_json: str = "") -> int:
    cands = candidates()
    rows = []
    field_missing = {f: 0 for f in FIELDS}
    for p, d in cands:
        j = judge(d)
        rel = str(p.relative_to(ROOT)).replace("\\", "/")
        m = meta_of(d)
        rows.append({"path": rel, "ruler": m.get("ruler") or m.get("dir") or "",
                     "n_missing": j["n_missing"], "ok": j["ok"],
                     "fields_missing": j["fields_missing"]})
        for f in j["fields_missing"]:
            field_missing[f] += 1

    n = len(rows)
    good = sum(1 for r in rows if r["ok"])
    print("=" * 78)
    print("测量契约扫描 —— STOP-B 核对量具（到期 2026-10-30）")
    print("=" * 78)
    print("扫描根：%s" % " · ".join(SCAN_ROOTS))
    print("分母（按内容认出的产物）= **%d** 份" % n)
    # ⚠ 准则：数出来的闸必须断言【下界】，否则它塌到 0 也全绿
    if n < 20:
        print("⛔ rc=2：分母只有 %d 份（下界 20）⇒ 要么扫描根错了，要么解析器坏了。"
              "⛔ 不许把「扫到 0 份」读成「全部合规」。" % n)
        return 2
    print("带齐 11 字段 = **%d / %d = %.1f%%**" % (good, n, 100.0 * good / n))
    print("\n-- 逐字段缺失份数（分母 %d）--" % n)
    for f in FIELDS:
        bar = "#" * min(40, field_missing[f] * 40 // max(1, n))
        print("  %-20s %4d  %s" % (f, field_missing[f], bar))
    bad = [r for r in rows if not r["ok"]]
    print("\n-- 不合规清单（%d 份，逐条列出，⛔ 不折叠）--" % len(bad))
    for r in bad:
        print("  %-72s 缺 %d: %s" % (r["path"], r["n_missing"], ",".join(r["fields_missing"])))
    if emit_json:
        out = ROOT / emit_json if not pathlib.Path(emit_json).is_absolute() else pathlib.Path(emit_json)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps({
            "as_of_scan": context_time(),
            "scan_roots": SCAN_ROOTS, "n_artifacts": n, "n_compliant": good,
            "field_missing_counts": field_missing,
            "rows": rows,
        }, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
        print("\n落盘（字段，⛔ 非散文）：%s" % out)
    return 0


def context_time() -> str:
    import datetime
    return datetime.datetime.now().isoformat(timespec="seconds")


def selftest() -> int:
    """准则 10：拿**已知好/坏**样本喂进去，证明它两个方向都会动。"""
    good = {"meta": {
        "model": "m", "ruler": "r", "ruler_sha256": "a" * 64, "harness_sha256": "b" * 64,
        "budget_max_tokens": 8192, "votes": 3,
        "positive_control": {"status": "MEASURED"}, "negative_control": {"status": "MEASURED"},
        "noise_floor": {"per_task_flip_rate": 0.02}, "n": 10, "ok": True},
        "recs": [{"id": "t1"}]}
    bad_missing = {"meta": {"model": "m"}, "recs": [{"id": "t1"}]}
    bad_control = json.loads(json.dumps(good))
    bad_control["meta"]["positive_control"] = {"status": "MISSING"}
    bad_control["meta"]["negative_control"] = {"status": "MISSING"}
    bad_ok_type = json.loads(json.dumps(good))
    bad_ok_type["meta"]["ok"] = "True"          # 字符串 ≠ bool
    bad_n_zero = json.loads(json.dumps(good))
    bad_n_zero["meta"]["n"] = 0
    flat_meta = {k: v for k, v in good["meta"].items()}   # 无 meta，键在顶层
    flat_meta.update({"rows": [{"id": "t1"}]})

    cases = [
        ("① 11 字段齐全 ⇒ 合规", good, True),
        ("② 只给 model ⇒ 不合规", bad_missing, False),
        ("③ 两个对照都 MISSING ⇒ 不合规（本件的核心）", bad_control, False),
        ("④ ok 是字符串 'True' ⇒ 不合规", bad_ok_type, False),
        ("⑤ n=0 ⇒ 不合规", bad_n_zero, False),
        ("⑥ 无 meta、字段在顶层 ⇒ 合规（兼容 _teacher_live 族）", flat_meta, True),
        ("⑦ 不是产物（没有 recs/rows）⇒ 不入选", {"hello": 1}, None),
    ]
    bad = 0
    for label, obj, want in cases:
        if want is None:
            got = is_artifact(obj)
            ok = got is False
            print("  %s %-46s 实得入选=%s 期望=不入选" % ("✅" if ok else "⛔", label, got))
        else:
            j = judge(obj)
            ok = j["ok"] is want
            print("  %s %-46s 实得=%s 期望=%s 缺=%s"
                  % ("✅" if ok else "⛔", label, j["ok"], want,
                     ",".join(j["fields_missing"]) or "-"))
        bad += (not ok)
    print("\n%s" % ("✅ 扫描器自证全绿（好样本绿、四种坏样本各自红）" if not bad
                    else "⛔ %d 条判错" % bad))
    return 1 if bad else 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--json", default="")
    a = ap.parse_args()
    return selftest() if a.selftest else run(a.json)


if __name__ == "__main__":
    sys.exit(main())
