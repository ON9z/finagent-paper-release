# -*- coding: utf-8 -*-
"""喂靶：证明 `a2_ontology.a3_params_closure`（2026-10-16 新增的反向 closure 断言）
【真的会红】—— ⛔ 不是证明它「跑了」。

⭐ 依据：用户 2026-10-16 指示「给 `--coverage` 补反向 closure 断言（含显式豁免集 +
  **喂假字段证明会红**）」· 工程准则 [10]「机制要能自证：拿已知坏样本喂一遍，
  证明它真的会红」+ [05]「断言必须双向夹逼」+ [06]「判据会不会恒真」。

四个样本（两个方向 × 红/绿）：
  A. 真 A3 源                      ⇒ **绿**（0 条）      ← ⚠ 这半必须【非平凡】：见下方断言
  B. A3 源 + 一个假字段            ⇒ **红**（未分类）
  C. 豁免集里塞一个【不存在】的名字 ⇒ **红**（幻影豁免）← 反方向的半个
  D. 源里没有 `class Params`       ⇒ **红**（判不了，⛔ 不许当「通过」）

⚠ A 的非平凡性：光「绿」不够（一个恒真的检查也全绿）。⇒ A 里**同时**断言
  字段数 ≥ 20 且三个桶**都非空** ⇒ 它确实在【分类】而不是把一切都吞进豁免集
  （准则 [06]：喂靶要能回答「这个检查在什么输入下会不成立」）。

⛔ 只读：不写任何文件。用法：`python -X utf8 docs/marathon/_feed_a3_closure.py`
"""
from __future__ import annotations

import importlib.util
import pathlib
import re
import sys

DOCS = pathlib.Path(__file__).resolve().parent
A2_PY = DOCS / "a2_ontology.py"
A3_PY = DOCS / "sim" / "model.py"

ANCHOR = "fault_pctmax_scale"
FAKE = "zz_fake_field_20261016"


def load_mod():
    spec = importlib.util.spec_from_file_location("a2_ont", A2_PY)
    m = importlib.util.module_from_spec(spec)
    sys.modules["a2_ont"] = m
    spec.loader.exec_module(m)
    return m


def main() -> int:
    m = load_mod()
    src = A3_PY.read_text(encoding="utf-8")
    fails = []

    # ---- A. 真源 ⇒ 绿，且【非平凡】 -------------------------------------------------
    rows, errs = m.a3_params_closure(src)
    n_fwd = sum(1 for _, w in rows if w == "正向")
    n_rev = sum(1 for _, w in rows if w == "反向")
    n_ex = sum(1 for _, w in rows if w == "豁免")
    print(f"A. 真 A3 源：字段 {len(rows)} 个（正向 {n_fwd} · 反向 {n_rev} · 豁免 {n_ex}）"
          f"，errs={len(errs)}")
    if errs:
        fails.append(f"A 应为绿而红了：{errs[:2]}")
    if not (len(rows) >= 20 and n_fwd and n_rev and n_ex):
        fails.append(f"A 的绿是【平凡】的（字段 {len(rows)} / 正向 {n_fwd} / 反向 {n_rev}"
                     f" / 豁免 {n_ex}）⇒ 断言可能恒真，⛔ 不算证据")

    # ---- B. 塞一个假字段 ⇒ 红 -------------------------------------------------------
    if ANCHOR not in src:
        fails.append(f"B 的锚点 '{ANCHOR}' 在 A3 源里找不到 ⇒ 样本没法构造（⛔ 不静默跳过）")
    else:
        doctored = re.sub(
            rf"(?m)^(\s*{ANCHOR}\b.*)$",
            rf"\1\n    {FAKE}: float = 1.0  # 喂靶注入（⛔ 盘上源里没有这个字段）",
            src, count=1)
        if doctored == src:
            fails.append("B 的注入没生效（替换后源没变）⇒ 样本是假的")
        rows_b, errs_b = m.a3_params_closure(doctored)
        hit = any(FAKE in msg for _, msg in errs_b)
        print(f"B. 假字段 '{FAKE}' ⇒ errs={len(errs_b)}，其中点了该字段名 = {hit}")
        if not hit:
            fails.append(f"B 应为红且点名 '{FAKE}'：errs={errs_b[:2]}")

    # ---- C. 幻影豁免 ⇒ 红（反方向） -------------------------------------------------
    rows_c, errs_c = m.a3_params_closure(src, exempt=[("no_such_param_20261016", "喂靶")])
    hit_c = any("no_such_param_20261016" in msg for _, msg in errs_c)
    print(f"C. 幻影豁免 ⇒ errs={len(errs_c)}，点了该名字 = {hit_c}")
    if not hit_c:
        fails.append(f"C 应为红（幻影豁免）：errs={errs_c[:2]}")

    # ---- D. 没有 class Params ⇒ 红（判不了） ----------------------------------------
    rows_d, errs_d = m.a3_params_closure("x = 1\n")
    print(f"D. 无 `class Params` ⇒ errs={len(errs_d)}，rows={len(rows_d)}")
    if not errs_d:
        fails.append("D 应为红（判不了 ≠ 通过）：errs 为空")

    print()
    if fails:
        print("❌ 喂靶 FAIL —— 以下断言不成立：")
        for f in fails:
            print(f"  - {f}")
        return 2
    print("✅ 喂靶 PASS —— A 绿（非平凡）· B/C/D 三条坏样本各自变红")
    return 0


if __name__ == "__main__":
    sys.exit(main())
