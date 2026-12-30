# -*- coding: utf-8 -*-
"""生命周期第 8 面「推理/解码」的**判决器**（模板 T 的第三件：生产者已有，缺的就是这个）。

## 这个面缺什么（census 原话）
`scripts/_lifecycle_face_census_20261018.py` 判 `推理/解码 = NONE`，理由不是没有读数
（k 阶梯 16/24/32/48 已实测：acc 9.38% → 70.54% → 83.04% → 89.73%），
而是**没有任何脚本会在「解码预算低于饱和点」时报红**。
⇒ 一条存在但不在任何自动通路上的事实 = 不存在（[[work-style-a-rule-not-on-a-path-is-not-a-rule]]）。
⇒ 本文件就是那条通路。

## 禁令（本面的 `H` 合法形状）
> **任何用于下判决的评测产物，其 `max_new_tokens` 必须 ≥ `k_sat`**
> （`k_sat` = 阶梯里第一个「截断签名消失」的 k）。
> 低于它的产物**只能当探针**，⛔ 不得进「模型会不会」的判决。

## 四条断言（每条都能被已知坏样本打红 —— 见 `--selftest`）
| # | 断言 | 违反时 |
|---|---|---|
| A1 | 阶梯内 `ok(k)` **非降** | 红 ⇒ `k` 不是控制变量，本面的 `Δ` 选错了 |
| A2 | **顶档**截断签名数 = 0 | 判不了(rc=2) ⇒ `k_sat` 未知，⛔ 不能给上界 |
| A3 | 所有评测产物 `max_new_tokens ≥ k_sat` | 红；**无该字段的记 UNJUDGED 并打出来**（⛔ 静默放过） |
| A4 | 各档题号集**完全相同** | 红 ⇒ 在比不同的题 |

## 用法
```
python -X utf8 scripts/_lifecycle_judge_decode_20261022.py            # 用真产物判
python -X utf8 scripts/_lifecycle_judge_decode_20261022.py --selftest # 已知坏样本喂一遍
```
rc: 0 = 面闭 · 2 = 判不了（缺条件）· 3 = 红（有违反）
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys
import tempfile

REPO = pathlib.Path(r"C:/Users/<USER>\finagent")
SWEEP = REPO / "logs" / "tmp" / "_mc4" / "_decode_sweep"
RUNS = REPO / "logs" / "tmp" / "_mc4" / "_ruler_runs"

# 截断签名：JSON 中途断掉 / 引号没闭合 / 空串。
# ⚠ 这是**文字签名**不是 token 计数 —— 产物里没有 token 字段（memory 已记）。
# ⚠ 签名只能证明「有截断」，⛔ 不能证明「没截断」⇒ 所以 A2 只是必要条件，
#   它成立时我们才**敢说** k_sat ≤ 顶档；它不成立时只能说「判不了」。
TRUNC = (
    re.compile(r"不是 JSON 对象[:：]\s*['\"]?\{?[^\}]*$"),   # JSON 中途断
    re.compile(r"^\s*$"),                                    # 空串
)
TRUNC_WORDS = ("无解析", "未闭合", "截断")


def is_trunc(row: dict) -> bool:
    why = str(row.get("why") or "")
    if any(w in why for w in TRUNC_WORDS):
        return True
    return any(p.search(why) for p in TRUNC)


def load_ladder(sweep: pathlib.Path):
    """读 dec_k*.json ⇒ [(k, rows, path)]，按 k 升序。"""
    out = []
    for p in sorted(sweep.glob("dec_k*.json")):
        j = json.loads(p.read_text(encoding="utf-8"))
        k = j.get("max_new_tokens")
        if k is None:
            print("⚠ %s 无 max_new_tokens 字段 ⇒ 不收进阶梯" % p.name)
            continue
        rows = None
        for _arm, v in (j.get("detailed") or {}).items():
            if isinstance(v, list) and v:
                rows = v
                break
        if not rows:
            print("⚠ %s 没有 detailed 行 ⇒ 不收进阶梯" % p.name)
            continue
        out.append((int(k), rows, p))
    out.sort(key=lambda t: t[0])
    return out


def judge(ladder, artifacts, tag=""):
    """返回 (rc, 说明列表)。⛔ 不做 IO，纯判 —— selftest 直接喂合成数据。"""
    log = []

    def say(s=""):
        log.append(s)
        print(s)

    say("=" * 78)
    say("【推理/解码 · 判决器】%s" % tag)
    say("=" * 78)
    if not ladder:
        say("✗ 没有阶梯产物 ⇒ 判不了")
        return 2, log

    # A4：题号集必须完全相同（先查，否则后面所有比较都在比不同的题）
    id_sets = {k: frozenset(r["id"] for r in rows) for k, rows, _ in ladder}
    ks = sorted(id_sets)
    base = id_sets[ks[0]]
    a4_ok = all(id_sets[k] == base for k in ks)
    say("\nA4 题号集一致：%s（%d 档 · 各 %d 题）"
        % ("✓" if a4_ok else "✗ 红", len(ks), len(base)))
    if not a4_ok:
        for k in ks:
            say("    k=%-3d n=%d 差集 %s" % (k, len(id_sets[k]),
                                            sorted(id_sets[k] ^ base)[:4]))

    # A1：ok(k) 非降
    accs = []
    for k, rows, _ in ladder:
        ok = sum(1 for r in rows if r.get("ok"))
        accs.append((k, ok, len(rows)))
    say("\n阶梯（ok/n · acc · 截断签名数）：")
    for (k, ok, n), (_, rows, _) in zip(accs, ladder):
        say("    k=%-3d %3d/%-3d = %6.2f%%   截断 %d/%d"
            % (k, ok, n, 100.0 * ok / n, sum(1 for r in rows if is_trunc(r)), n))
    down = [(accs[i][0], accs[i + 1][0], accs[i][1], accs[i + 1][1])
            for i in range(len(accs) - 1) if accs[i + 1][1] < accs[i][1]]
    a1_ok = not down
    say("A1 单调非降：%s" % ("✓" if a1_ok else "✗ 红 —— 下降对：%s" % (down,)))

    # A2：顶档截断签名 = 0 ⇒ k_sat ≤ 顶档 k
    ktop, rows_top, _ = ladder[-1]
    t_top = sum(1 for r in rows_top if is_trunc(r))
    a2_ok = t_top == 0
    say("A2 顶档(k=%d)截断签名：%d ⇒ %s"
        % (ktop, t_top, "✓ k_sat ≤ %d" % ktop if a2_ok else "✗ 判不了：k_sat 未知"))
    if a2_ok:
        # k_sat = 第一个「本档截断=0」的 k（从低往高扫，⛔ 不直接取顶档）
        k_sat = None
        for k, rows, _ in ladder:
            if sum(1 for r in rows if is_trunc(r)) == 0:
                k_sat = k
                break
        say("    ⇒ k_sat = %d（阶梯里第一个截断=0 的档）" % k_sat)
    else:
        k_sat = None

    # A3：所有评测产物的 max_new_tokens ≥ k_sat
    if k_sat is None:
        say("\nA3 生产预算 ≥ k_sat：⏸ 跳过（k_sat 未知）")
        a3_bad, a3_unjudged, a3_n = [], [], 0
    else:
        a3_bad, a3_unjudged, a3_n = [], [], 0
        # ⚠ 阶梯自己的产物**就是探针**（低 k 是实验条件，不是违规）⇒ 排除，但**打出排除数**，
        #   ⛔ 不静默丢（否则「违规 0」可能是靠悄悄少看几份换来的）。
        lad_paths = {pathlib.Path(p).resolve() for _, _, p in ladder if p is not None}
        probe_excluded = 0
        for p in artifacts:
            if pathlib.Path(p).resolve() in lad_paths:
                probe_excluded += 1
                continue
            try:
                j = json.loads(pathlib.Path(p).read_text(encoding="utf-8"))
            except Exception:  # noqa: BLE001
                a3_unjudged.append((p.name, "读不了"))
                continue
            if not isinstance(j, dict):
                a3_unjudged.append((p.name, "非对象"))
                continue
            v = j.get("max_new_tokens", j.get("max_new"))
            if v is None:
                a3_unjudged.append((p.name, "无字段"))
                continue
            a3_n += 1
            try:
                if int(v) < k_sat:
                    a3_bad.append((p.name, int(v)))
            except (TypeError, ValueError):
                a3_unjudged.append((p.name, "字段非数"))
        say("\nA3 生产预算 ≥ k_sat(%d)：分母 %d 份带字段 · 违规 %d · UNJUDGED %d · 阶梯探针排除 %d"
            % (k_sat, a3_n, len(a3_bad), len(a3_unjudged), probe_excluded))
        if a3_bad:
            say("    ✗ 红 —— 低于 k_sat 的产物：%s" % (a3_bad[:8],))
        if a3_unjudged:
            say("    ⚠ 记 UNJUDGED（⛔ 不算通过）：%s" % (a3_unjudged[:8],))

    say("\n" + "-" * 78)
    if not a4_ok or not a1_ok or (k_sat is not None and a3_bad):
        say("判决：**红** —— 本面出现违反，⛔ 不得声称闭合")
        return 3, log
    if k_sat is None:
        say("判决：**判不了** —— 阶梯没把截断打干净 ⇒ 给不出 k_sat 上界")
        return 2, log
    if a3_n == 0:
        # ⚠ 分母为 0 时 A3 是**恒真**的（准则 06）⇒ ⛔ 不许报绿：一份可判的产物都没有
        say("判决：**判不了** —— A3 分母为 0（%d 份全部 UNJUDGED）⇒ 预算断言没有作用在任何东西上"
            % len(a3_unjudged))
        return 2, log
    say("判决：**绿** —— k_sat=%d 已定，生产预算全部 ≥ 它" % k_sat)
    say("⚠ 边界（⛔ 别读大）：单 adapter · 单语料 · 1 个 seed ⇒ 这是【必要条件】不是充分条件；")
    say("   UNJUDGED > 0 时，「全部达标的概率」仍未被证明。")
    return 0, log


def collect_artifacts():
    return sorted(list(RUNS.glob("*.json")) + list(SWEEP.glob("dec_k*.json")))


def selftest():
    """准则 10：拿**已知会失败**的样本喂一遍，贴出它真的红了。"""
    print("#" * 78)
    print("# 自测：每条断言各喂一个已知坏样本（⛔ 不碰真数据）")
    print("#" * 78)
    ok_rows = [{"id": "t%02d" % i, "ok": True, "why": "对"} for i in range(10)]
    bad_rows = [{"id": "t%02d" % i, "ok": False, "why": "不是 JSON 对象: '{\"n_posit"} for i in range(10)]
    # k=16 档：6 对 + 4 条截断签名 ⇒ k_sat 应被定在 48（⛔ 不是 16）
    mid_rows = ([{"id": "t%02d" % i, "ok": True, "why": "对"} for i in range(6)]
                + [{"id": "t%02d" % i, "ok": False, "why": "不是 JSON 对象: '{\"n_posit"}
                   for i in range(6, 10)])
    # 只隔离 A2：准确率不掉（10→10），但顶档仍带截断签名
    ok_trunc = [dict(r, why="不是 JSON 对象: '{\"n_posit") for r in ok_rows]

    cases = []
    # ① 正常阶梯 + 一份达标产物：应绿（⚠ 必须带产物 —— 没有产物时分母=0，A3 恒真，按设计应判不了）
    # ② A1 违反：k 增大而 ok 下降
    cases.append(("② A1 违反(顶档更差)", [(16, ok_rows, None), (48, mid_rows, None)], [], 3))
    # ③ A2 违反：顶档仍有截断签名（**准确率不动**，只让 A2 红 ⇒ 隔离）
    cases.append(("③ A2 违反(顶档截断)", [(16, ok_rows, None), (48, ok_trunc, None)], [], 2))
    # ④ A4 违反：两档题号集不同
    other = [dict(r) for r in ok_rows[:9]]
    cases.append(("④ A4 违反(题号集不同)", [(16, mid_rows, None), (48, other, None)], [], 3))

    fail = 0
    with tempfile.TemporaryDirectory() as td:
        # A3 的两个样本（需要真文件）
        good_a = pathlib.Path(td) / "good.json"
        bad_a = pathlib.Path(td) / "bad.json"
        nof_a = pathlib.Path(td) / "nofield.json"
        good_a.write_text(json.dumps({"max_new_tokens": 256}), encoding="utf-8")
        bad_a.write_text(json.dumps({"max_new_tokens": 16}), encoding="utf-8")
        nof_a.write_text(json.dumps({"ok": 1}), encoding="utf-8")
        cases.insert(0, ("① 好阶梯 + 达标产物(256 ≥ 48)",
                         [(16, mid_rows, None), (48, ok_rows, None)], [good_a], 0))
        cases.append(("⑤ A3 违反(生产 16 < k_sat 48)", [(16, mid_rows, None), (48, ok_rows, None)], [bad_a], 3))
        cases.append(("⑥ A3 全达标(256 ≥ 48)", [(16, mid_rows, None), (48, ok_rows, None)], [good_a], 0))
        # ⑦ 分母为 0 + 全 UNJUDGED ⇒ ⛔ 必须判不了（恒真的闸不许报绿）
        cases.append(("⑦ 全 UNJUDGED(分母 0)—— 必须判不了",
                      [(16, mid_rows, None), (48, ok_rows, None)], [nof_a], 2))

        for name, lad, arts, want in cases:
            rc, log = judge(lad, arts, tag=name)
            hit = (rc == want)
            print("  ⇒ 期望 rc=%d 实得 rc=%d %s\n" % (want, rc, "✓" if hit else "✗ 自测失败"))
            if not hit:
                fail += 1
    print("#" * 78)
    print("# 自测结果：%d/%d 通过" % (len(cases) - fail, len(cases)))
    print("#" * 78)
    return 0 if fail == 0 else 4


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--sweep", default=str(SWEEP))
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    ladder = load_ladder(pathlib.Path(a.sweep))
    arts = collect_artifacts()
    rc, _ = judge(ladder, arts, tag="真产物")
    print("\n产物分母：阶梯 %d 档 · 待审评测产物 %d 份" % (len(ladder), len(arts)))
    return rc


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
