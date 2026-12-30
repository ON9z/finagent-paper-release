# -*- coding: utf-8 -*-
"""Z143 · 把「第二臂（其余 70 道）」的预注册写进论文 §10.49(i) —— **在它跑之前**。

## 为什么
§10.49(g) 已量出 13 个词只覆盖 113 / 183。若只报 13 词那一臂，论文对 183 道的结论
就**永远缺 70 道**；而**看过结果之后再补**这一臂 = 事后挑口径。
⇒ 现在（18:01 与 18:25 两次跑之前）把第二臂的对象、估计量、判决阈值写死。

## 数字来源（准则 32）
17 对 / 70 道**不是手写的**：本件调 `_z142_run183_rest_20261103.self_check_object()` ——
即那个跑之前要过的闸⑤用的**同一个函数**，(对, 道数) 由它产出，论文里印的是它的返回值。

## 闸
① 锚点 `\\r\\n## §10.50 ` 恰好 1 处。
② 幂等：`### (i) 预注册（第二臂）` 已在 ⇒ 退出 0。
③ `self_check_object()` 必须给出 (17, 70)，且 `_z142.TERMS` 与它集合相等；否则不写。
④ 预注册件的 sha16 必须等于 `_z142.PREREG_SHA16`（⛔ 改了却没同步 ⇒ 不写）。
⑤ 先验后写：孤立 LF 会变 ⇒ 不写。
"""
from __future__ import annotations
import datetime
import hashlib
import importlib.util
import os
import pathlib
import shutil
import sys

REPO = pathlib.Path(r"C:/Users/<USER>\finagent")
SRC = REPO / "logs" / "tmp" / "_mc4"
DST = REPO / "docs" / "research" / "marathon-20261103" / "repro"
PAPER = REPO / "docs" / "research" / "marathon-20261103" / "PAPER-SKELETON-20261103.md"
ANCHOR = "\r\n## §10.50 "
TITLE = "### (i) 预注册（第二臂）：把剩下那 **70 道**补满"
SELF = pathlib.Path(__file__)


def main() -> int:
    s = importlib.util.spec_from_file_location("z142", SRC / "_z142_run183_rest_20261103.py")
    z = importlib.util.module_from_spec(s)
    s.loader.exec_module(z)
    # ⚠ 61.7% 也必须**算出来**（准则 32）：复用 §10.49(g) 那一个 compute()。
    s136 = importlib.util.spec_from_file_location(
        "z136", SRC / "_z136_sec1052_representativeness_20261103.py")
    z136 = importlib.util.module_from_spec(s136)
    s136.loader.exec_module(z136)
    _d = z136.compute()
    pct = "%.1f%%" % (100.0 * _d["cover"]["换工具"] / _d["modes"]["换工具"])

    pairs, n_items = z.self_check_object()                                   # ── 闸③
    if (len(pairs), n_items) != (z.EXPECT_PAIRS, z.EXPECT_ITEMS) or pairs != set(z.TERMS):
        print("⛔ 闸③ 对象 (%d, %d) ≠ (%d, %d) 或 TERMS 集合不等 ⇒ 不写"
              % (len(pairs), n_items, z.EXPECT_PAIRS, z.EXPECT_ITEMS))
        return 2
    _h = hashlib.sha256(z.PREREG.read_bytes()).hexdigest()[:16]
    if _h != z.PREREG_SHA16:                                                 # ── 闸④
        print("⛔ 闸④ 预注册件 sha16 = %s ≠ 登记 %s" % (_h, z.PREREG_SHA16)); return 2

    t = PAPER.read_bytes().decode("utf-8")
    if t.count(ANCHOR) != 1:                                                 # ── 闸①
        print("⛔ 闸① 锚点 %d 次 ≠ 1" % t.count(ANCHOR)); return 2
    if TITLE in t:                                                           # ── 闸②
        print("✅ 闸② 本节已存在 ⇒ 幂等退出"); return 0

    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    L = [TITLE,
         "",
         "> %s · 生成器 `repro/_z143_sec1049i_prereg_expansion_20261103.py`（零 API · 零 GPU · 只读库）。" % now,
         "> 预注册件（**写于本臂跑之前**）：`docs/research/marathon-20261103/PREREG-183-EXPANSION-20261103.md`"
         "（sha16 `%s`，跑之前由 `_z142` 的闸②逐字节校验；⚠ 它住在 `docs/` 而 ⛔ 不是 `logs/tmp/`，"
         "后者被 git-ignore，一次清理就没了）。" % _h,
         "",
         "**为什么要第二臂**：(g) 已量出那 13 个词只覆盖 %d 道里的 **%d 道（%s）**。"
         "只报 13 词那一臂，本文对 183 道的结论就**永远缺 %d 道**；"
         "而**看过结果之后再补**这一臂 = 事后挑口径 ⇒ 故现在把对象与阈值写死。"
         % (_d["modes"]["换工具"], _d["cover"]["换工具"], pct,
            _d["modes"]["换工具"] - _d["cover"]["换工具"]),
         "",
         "**对象**（从数据枚举，⛔ 不是按结果挑）：不属于那 13 个词、且失败方式为「换工具」的错题 —— "
         "**%d 对（俗名，申万一级）· %d 道**。⚠ 41 个俗名里另有 9 个在这三种失败方式下"
         "**没有一条「换工具」错题** ⇒ 不入选（没有对象可量）。" % (len(pairs), n_items),
         "",
         "**估计量**（与 §10.49 逐字相同）：`J = |问财集合 ∩ 金标集合| / |并集|`，两侧 `limit=1000`"
         "（`_z128` 修正件 2），**J ≥ 0.8 记该词「尺子过严」**。",
         "",
         "**判决**（按比例搬，⛔ 不另发明阈值）：`10/13 = 0.769` × %d = **13.08** ⇒ **≥ 14 / %d 尺子过严**；"
         "`6/13 = 0.462` × %d = **7.85** ⇒ **≤ 7 / %d 模型错成立**；**8–13 ⇒ 判不了**。"
         % (len(pairs), len(pairs), len(pairs), len(pairs)),
         "",
         "**⛔ 三条硬边界**：",
         "",
         "1. ⛔ **两臂不相加、不合并、不平均** —— 分母是 **113** 与 **%d**，合并即造数。" % n_items,
         "2. ⛔ 本臂**不**回答「那 70 道以外的题」；也 ⛔ 不推广到另外 9 个没有换工具错题的俗名。",
         "3. 若两臂 J 的分布**方向相反** ⇒ 合起来也**不能说「183 道整体如何」**：那是两个总体，"
         "⛔ 不是同一个总体的两块样本。",
         "",
         "⚠ 调用失败的词（`alt_error` / `gold_error`）记「**判不了**」，⛔ 不许当 J=0 计入「模型错」"
         "（空集比值会把「没量到」洗成「量到了且是坏的」）。",
         ""]
    block = "\r\n".join(L) + "\r\n"

    new = t.replace(ANCHOR, "\r\n" + block + ANCHOR, 1)
    lone0 = t.count("\n") - t.count("\r\n")
    lone1 = new.count("\n") - new.count("\r\n")
    if lone1 != lone0:                                                       # ── 闸⑤
        print("⛔ 闸⑤ 孤立 LF %d → %d ⇒ 一个字都没写" % (lone0, lone1)); return 2
    b0 = PAPER.read_bytes()
    tmp = PAPER.with_suffix(".tmp")
    tmp.write_bytes(new.encode("utf-8"))
    os.replace(tmp, PAPER)
    print("→ §10.49(i) 已插入：%d → %d B（%+d）· 对象 %d 对 / %d 道 · sha16 %s"
          % (len(b0), PAPER.stat().st_size, PAPER.stat().st_size - len(b0),
             len(pairs), n_items, _h))
    shutil.copyfile(SELF, DST / SELF.name)
    print("→ repro/ 同步")
    return 0


if __name__ == "__main__":
    sys.exit(main())
