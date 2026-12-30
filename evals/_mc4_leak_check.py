# -*- coding: utf-8 -*-
"""§16.4 **预注册的格式泄漏检查**：用 `arms_L0_rat`（后缀条件化两格式）训出的学生，
在**无 SUFFIX** 的评测题面上，会不会把答案包进 `{"reasoning", "answer"}`。

═══ 判据（预注册，⛔ 不许事后改）═══
对 `details_raw.jsonl` 里的每条 `raw` 做 `parse_json_reply`：
- **`reasoning` 键条数 > 0 ⇒ 该 run 作废**（⛔ 不进任何判决表）；
- `answer` 键里再套一层（`{"answer": {...}}`）也算契约破坏，单独计数；
- 解析失败的条数单独计（⛔ 不算「泄漏」，但 **>0 ⇒ 判红**：§29.3 ③′，见 `verdict()`）。

═══ 为什么它必须先被喂靶 ═══
「0 条」有两种来源：**真的没泄漏**，或**判据根本没在看**（键名写错 / 读错字段 / 文件没读进去）。
⇒ 本件自证四投：
  ① 已知该绿：本仓**现有**（没训过 SUFFIX）的 raw 件 ⇒ 必须 0；
  ② 已知该坏：在①的副本里塞一条带 `reasoning` ⇒ 必须 >0（且 rc=2）；
  ③ 入口条件不成立：空文件 / 文件不存在 ⇒ 必须**红**（⛔ 不是「0 条 ⇒ 通过」）；
  ④ 已知该坏（§29.3 ③′）：塞一条**解析不了**的 raw ⇒ 必须判红（⛔ 不能当「没泄漏」放行）。

用法：
  python -X utf8 evals/_mc4_leak_check.py --selftest
  python -X utf8 evals/_mc4_leak_check.py --raw logs/tmp/_mc4/_raw/<tag>/details_raw.jsonl
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parent
sys.path.insert(0, str(HERE))
from run import parse_json_reply                                 # noqa: E402  ⭐ 评测面同一个解析器


def _obj(raw):
    """把模型原始回复解析成 dict；失败 → None。⭐ 用评测面**同一个**解析器。"""
    return parse_json_reply(raw)


def verdict(st: dict) -> int:
    """⭐ 唯一的判决函数（main 与自证都走它，⛔ 不各写一遍）。

    ⭐ 2026-10-19 06:1x 落地 §29.3 ③′：`n_unparsed > 0 ⇒ 判红`。
    ⚠ 落地**之前**已量过全部 7 份现有 raw（ruler1×5 · ruler3×2）：`解析失败` 全为 **0**
    ⇒ 这条**不会回溯作废任何已跑 run**（不做这一步，就等于事后挑口径）。
    ⚠ 保守方向：解析不了 ≠ 没泄漏 —— `reasoning` 可能就藏在解析不了的那段文本里。
    """
    if st["n"] == 0:
        return 2                     # 判不了 ≠ 通过
    if st["n_reasoning"] > 0:
        return 2                     # §16.4 预注册：>0 作废
    if st["n_unparsed"] > 0:
        return 2                     # §29.3 ③′：解析失败 > 0 ⇒ 判不了 ⇒ 判红
    return 0


def scan(path: pathlib.Path) -> dict:
    st = {"n": 0, "n_reasoning": 0, "n_answer_nested": 0, "n_unparsed": 0,
          "reasoning_ids": []}
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        st["n"] += 1
        o = _obj(row.get("raw", ""))
        if o is None:
            st["n_unparsed"] += 1
            continue
        if "reasoning" in o:
            st["n_reasoning"] += 1
            st["reasoning_ids"].append(row.get("id"))
        if "answer" in o and isinstance(o.get("answer"), dict):
            st["n_answer_nested"] += 1
    return st


def selftest() -> int:
    import tempfile
    fails = 0
    good = REPO / "logs/tmp/_mc4/_raw/s20261016_ruler1_arms_L48/details_raw.jsonl"
    if not good.exists():
        print("  ① 找不到已知该绿的 raw 件：", good)
        return 2
    with tempfile.TemporaryDirectory() as td:
        d = pathlib.Path(td)
        # ① 已知该绿：现有（没训过 SUFFIX）的 raw ⇒ 必须 0
        st = scan(good)
        ok = st["n"] > 0 and st["n_reasoning"] == 0 and verdict(st) == 0
        print("  ①已知该绿（现有 raw 件）⇒ n=%d · reasoning=%d · 解析失败=%d（期望 0/0）· verdict=%d（期望 0）⇒ %s"
              % (st["n"], st["n_reasoning"], st["n_unparsed"], verdict(st), "PASS" if ok else "FAIL"))
        fails += 0 if ok else 1
        # ② 已知该坏：复制 + 塞一条带 reasoning ⇒ 必须 >0
        lines = good.read_text(encoding="utf-8").splitlines()
        bad_line = json.dumps({"arm": "x", "id": "bad_0001", "type": "classify",
                               "raw": json.dumps({"reasoning": "理由", "answer": {"label": "x"}},
                                                 ensure_ascii=False)}, ensure_ascii=False)
        p2 = d / "bad.jsonl"
        p2.write_text("\n".join(lines[:5] + [bad_line]) + "\n", encoding="utf-8", newline="\n")
        st2 = scan(p2)
        ok2 = (st2["n_reasoning"] == 1 and st2["reasoning_ids"] == ["bad_0001"]
               and verdict(st2) == 2)
        print("  ②已知该坏·塞 1 条带 reasoning ⇒ reasoning=%d ids=%s verdict=%d（期望 2）⇒ %s"
              % (st2["n_reasoning"], st2["reasoning_ids"], verdict(st2), "PASS" if ok2 else "FAIL"))
        fails += 0 if ok2 else 1
        # ④ §29.3 ③′ 已知该坏：塞一条**解析不了**的 raw ⇒ 必须判红
        #    （⚠ 若不加这一投，③′ 的落地就是「一条没被喂过靶的断言」= 不存在）
        bad4 = json.dumps({"arm": "x", "id": "bad_0002", "type": "classify",
                           "raw": "这不是 JSON，解析不了"}, ensure_ascii=False)
        p4 = d / "unparsed.jsonl"
        p4.write_text("\n".join(lines[:5] + [bad4]) + "\n", encoding="utf-8", newline="\n")
        st4 = scan(p4)
        ok4 = (st4["n_unparsed"] == 1 and st4["n_reasoning"] == 0 and verdict(st4) == 2)
        print("  ④已知该坏·塞 1 条解析不了的 raw ⇒ 解析失败=%d · reasoning=%d · verdict=%d（期望 2）⇒ %s"
              % (st4["n_unparsed"], st4["n_reasoning"], verdict(st4), "PASS" if ok4 else "FAIL"))
        fails += 0 if ok4 else 1
        # ③ 入口条件不成立：空文件必须**判红**（⛔ 不能读成「0 条 ⇒ 通过」）
        p3 = d / "empty.jsonl"
        p3.write_text("", encoding="utf-8", newline="\n")
        st3 = scan(p3)
        ok3 = st3["n"] == 0 and verdict(st3) == 2
        print("  ③入口不成立·空文件 ⇒ n=%d verdict=%d（期望 2）⇒ %s"
              % (st3["n"], verdict(st3), "PASS" if ok3 else "FAIL"))
        fails += 0 if ok3 else 1
    print("SELFTEST:", "PASS" if fails == 0 else "FAIL")
    return 0 if fails == 0 else 2


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--raw", help="details_raw.jsonl")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    if not a.raw:
        raise SystemExit("⛔ 必须给 --raw（⛔ 不许空跑当通过）")
    p = (REPO / a.raw).resolve()
    if not p.exists():
        print("⛔ 文件不存在：", p)
        return 2
    st = scan(p)
    print("条数 %d · reasoning 键 %d · answer 再嵌套 %d · 解析失败 %d"
          % (st["n"], st["n_reasoning"], st["n_answer_nested"], st["n_unparsed"]))
    rc = verdict(st)
    if rc == 2:
        if st["n"] == 0:
            print("⛔ 0 条 ⇒ **判不了**（⛔ 不是通过）")
        elif st["n_reasoning"] > 0:
            print("⛔ 格式泄漏 %d 条（ids=%s）⇒ 按 §16.4 该 run 作废"
                  % (st["n_reasoning"], st["reasoning_ids"][:10]))
        else:
            print("⛔ 解析失败 %d 条 ⇒ **判不了**（⛔ 不是通过）；按 §29.3 ③′ 判红"
                  % st["n_unparsed"])
        return rc
    print("✅ 无格式泄漏")
    return rc


if __name__ == "__main__":
    sys.exit(main())
