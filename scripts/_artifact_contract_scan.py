# -*- coding: utf-8 -*-
"""STOP-B 的核对命令：**数**有多少份评测产物缺「测量契约」字段。

## 它回答的唯一一个问题
`docs/audit-20261023/ml-program-root-cause-20261023.md §3` 把 8 个症状压成 1 份**强制字段**：
`model / ruler / ruler_sha256 / harness_sha256 / budget_max_tokens / votes /
 positive_control / negative_control / noise_floor / n / ok`

那个文件的 §5 给 STOP-B 定了核对日 **2026-10-30** 与核对方式「一份扫描脚本数缺字段的产物份数」。
**本件就是那个脚本** —— 在此之前它不存在（准则：一条不在自动通路上的断言 = 不存在）。

## 三条纪律
1. **只读**：⛔ 不写任何文件（准则 31：输出物不得写进它自己的扫描范围）。
2. **只报不拦**：本件⛔ 不改任何判据、⛔ 不拦任何跑分；它只对一个方向返回非 0
   （`CUTOFF` 之后**新**产出的、连别名口径都不合规的产物）—— 见 `--cutoff` 说明。
3. **必须自证会红**（准则 10）：`--selftest` 用系统临时目录造两个已知样本，
   一个好一个坏，断言「好的过、坏的必须被点名」。⛔ 不碰仓里任何文件。

## 两种口径（⛔ 不许只报一种）
- `strict`：11 个字段**全在顶层**（`contract_shape_eval.py` 的写法）。
- `alias` ：允许旧产物把 `votes` 叫 `repeat`、把 `budget_max_tokens` 叫 `max_tokens`，
  且允许这些字段住在 `meta` 子字典里。
⚠ `strict` 落在 `alias` 后面报，是因为仓里 290 份历史产物**全部**是 `meta` 形状 ——
  只报 strict 会得到一个「290/290 全红」的数，那个数没有信息量。
"""
from __future__ import annotations

import glob
import json
import os
import sys
import tempfile
import time

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

REQUIRED = [
    "model", "ruler", "ruler_sha256", "harness_sha256", "budget_max_tokens",
    "votes", "positive_control", "negative_control", "noise_floor", "n", "ok",
]
ALIAS = {
    "votes": ("votes", "repeat"),
    "budget_max_tokens": ("budget_max_tokens", "max_tokens"),
}
ROW_KEYS = ("recs", "rows", "details", "items", "records")

# 存量产物在这之前出生 ⇒ 只报不改（ratchet 的宽限侧）。
CUTOFF = time.mktime(time.strptime("2026-10-23 00:00:00", "%Y-%m-%d %H:%M:%S"))


def rows_of(d):
    if not isinstance(d, dict):
        return None
    for k in ROW_KEYS:
        if isinstance(d.get(k), list):
            return d[k]
    return None


def present(d: dict, canonical: str) -> str | None:
    """返回该字段被找到的位置：'top' / 'meta' / None。"""
    names = ALIAS.get(canonical, (canonical,))
    for nm in names:
        if nm in d and d[nm] is not None:
            return "top"
    meta = d.get("meta")
    if isinstance(meta, dict):
        for nm in names:
            if nm in meta and meta[nm] is not None:
                return "meta"
    return None


def judge(d: dict) -> dict:
    top = {f: (f in d and d[f] is not None) for f in REQUIRED}
    anyl = {f: present(d, f) for f in REQUIRED}
    return {
        "strict": all(top.values()),
        "alias": all(anyl.values()),
        "missing_strict": [f for f in REQUIRED if not top[f]],
        "missing_alias": [f for f in REQUIRED if anyl[f] is None],
        "from_meta": sorted(f for f, loc in anyl.items() if loc == "meta"),
    }


def scan(paths):
    out = []
    for p in paths:
        try:
            d = json.load(open(p, encoding="utf-8"))
        except Exception:
            continue
        if rows_of(d) is None:
            continue
        v = judge(d)
        v["path"] = os.path.relpath(p, REPO)
        try:
            v["mtime"] = os.path.getmtime(p)
        except OSError:
            v["mtime"] = 0.0
        out.append(v)
    return out


def report(rows, title):
    n = len(rows)
    s = sum(1 for r in rows if r["strict"])
    a = sum(1 for r in rows if r["alias"])
    new = [r for r in rows if r["mtime"] >= CUTOFF]
    new_bad = [r for r in new if not r["alias"]]
    print("== %s ==" % title)
    print("  分母（认得出的评测产物）= %d" % n)
    print("  strict 合规（11 字段全在顶层）= %d/%d = %.1f%%" % (s, n, 100.0 * s / max(1, n)))
    print("  alias  合规（允许 meta/repeat/max_tokens 别名）= %d/%d = %.1f%%" % (a, n, 100.0 * a / max(1, n)))
    print("  CUTOFF(%s) 之后出生 = %d 份，其中 alias 不合规 = %d 份"
          % (time.strftime("%Y-%m-%d %H:%M", time.localtime(CUTOFF)), len(new), len(new_bad)))
    return n, s, a, new, new_bad


def selftest() -> int:
    """准则 10：造一对已知好/已知坏样本，断言「好的过、坏的必须被点名」。"""
    tmp = tempfile.mkdtemp(prefix="artscan_")
    good = {f: "x" for f in REQUIRED}
    good.update({"n": 3, "ok": 2, "recs": [{"id": "a", "ok": True}]})
    bad = {"model": "m", "n": 3, "ok": 2, "recs": [{"id": "a", "ok": True}]}  # 只有 3/11
    gp = os.path.join(tmp, "good.json")
    bp = os.path.join(tmp, "bad.json")
    json.dump(good, open(gp, "w", encoding="utf-8"), ensure_ascii=False)
    json.dump(bad, open(bp, "w", encoding="utf-8"), ensure_ascii=False)
    # 两个样本都当成 CUTOFF 之后新产物
    for p in (gp, bp):
        os.utime(p, (time.time(), time.time()))
    print("⚠ --selftest：临时目录 = %s（⛔ 不碰仓内文件）\n" % tmp)
    rows = scan([gp, bp])
    n, s, a, new, new_bad = report(rows, "自测样本（2 份）")
    ok = True
    if len(rows) != 2:
        print("  ⛔ 只认出 %d 份（期望 2）⇒ 扫描器漏了" % len(rows)); ok = False
    g = next((r for r in rows if r["path"].endswith("good.json")), None)
    b = next((r for r in rows if r["path"].endswith("bad.json")), None)
    if not (g and g["strict"] and g["alias"]):
        print("  ⛔ 已知**好**样本没过 ⇒ 判据会把合规产物判红"); ok = False
    else:
        print("  ✅ 已知好样本 strict+alias 双过")
    if not (b and not b["strict"] and not b["alias"]):
        print("  ⛔ 已知**坏**样本没被判红 ⇒ 这条判据恒绿"); ok = False
    else:
        print("  ✅ 已知坏样本被点名，缺 %d 个字段：%s" % (len(b["missing_alias"]), b["missing_alias"]))
    if len(new_bad) != 1:
        print("  ⛔ 新产物违规数 = %d（期望 1）⇒ 返回码那条通路也是坏的" % len(new_bad)); ok = False
    else:
        print("  ✅ 新产物违规 = 1 ⇒ 非 0 返回码那条通路有信号")
    print("\n%s" % ("✅ 自测通过（双向：好的过、坏的必红）" if ok else "⛔ 自测失败"))
    for p in (gp, bp):
        try:
            os.remove(p)
        except OSError:
            pass
    try:
        os.rmdir(tmp)
    except OSError:
        pass
    return 0 if ok else 1


def main() -> int:
    if "--selftest" in sys.argv:
        return selftest()

    pats = ["logs/tmp/_mc4/**/*.json", "evals/frozen/**/*.json"]
    paths = []
    for pat in pats:
        paths.extend(glob.glob(os.path.join(REPO, pat), recursive=True))
    paths = sorted(set(paths))
    rows = scan(paths)
    n, s, a, new, new_bad = report(rows, "全仓评测产物 · 测量契约覆盖")

    if n == 0:
        print("\n⛔ 分母 = 0 ⇒ 什么都没扫到。这不是「全部合规」，是量具坏了。")
        return 2

    print("\n-- 缺字段最多的 10 份（按缺得少排序，便于看出最接近合规的）--")
    for r in sorted(rows, key=lambda x: len(x["missing_alias"]))[:10]:
        print("  %-58s strict=%-5s alias=%-5s 缺=%s"
              % (r["path"][-58:], r["strict"], r["alias"], r["missing_alias"] or "—"))

    print("\n-- CUTOFF 之后出生、且 alias 不合规（这才是要拦的那一批）--")
    if not new_bad:
        print("  （无）")
    for r in new_bad:
        print("  ⛔ %s 缺=%s" % (r["path"], r["missing_alias"]))

    print("\n判据：CUTOFF 之前 = 存量欠账，**只报不拦**；CUTOFF 之后 = 新产物，必须合规。")
    return 1 if new_bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
