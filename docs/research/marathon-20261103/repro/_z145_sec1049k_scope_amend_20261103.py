# -*- coding: utf-8 -*-
"""Z145 · 把「判决标签的**作用域**」写进论文 §10.49(k) —— **在 18:01 那次跑之前**。

## 为什么
预注册正文（15:40）第 3 条逐字：「Jaccard ≥ 0.8 的词 ≥ 10/13 ⇒ 判「尺子过严」，**那 183 道**
从「模型错」改判」。⚠ 那句写在**覆盖度未知**之时；16:0x §10.49(g) 才量出这 13 个词只覆盖
183 道里的 **113 道**。⇒ 若让它原样落进 §10.52，论文的首条判决会**多认领 70 道**。

## 改什么 / ⛔ 不改什么
⛔ **阈值一个字不改**（≥10/13 · ≤6/13 · 7–9 判不了）；⛔ **分母不改**（仍是 /13）。
✅ 只把**标签的外延**收回它能管住的那 113 道，并把余下 70 道指向第二臂（§10.49(i)）。
⚠ 这不是「看过结果再挑口径」：覆盖度这个事实在**跑之前**就已落盘（§10.49(g)(i)）。

## 准则 32
113 / 183 由 `_z136.compute()` 现算（与 §10.49(g) 同一函数），⛔ 本件不手写。

## 闸
① 锚点 1 处。② 幂等。③ 现算出的覆盖度必须是 113/183（⛔ 变了 ⇒ 不写，先查）。④ 孤立 LF 不变。
"""
from __future__ import annotations
import datetime, importlib.util, os, pathlib, shutil, sys

REPO = pathlib.Path(r"C:/Users/<USER>\finagent")
SRC = REPO / "logs" / "tmp" / "_mc4"
DST = REPO / "docs" / "research" / "marathon-20261103" / "repro"
PAPER = REPO / "docs" / "research" / "marathon-20261103" / "PAPER-SKELETON-20261103.md"
ANCHOR = "\r\n## §10.50 "
TITLE = "### (k) 判决标签的作用域：能改判的是 **113 道**，⛔ 不是 183 道"
SELF = pathlib.Path(__file__)


def main() -> int:
    s = importlib.util.spec_from_file_location(
        "z136", SRC / "_z136_sec1052_representativeness_20261103.py")
    z = importlib.util.module_from_spec(s)
    s.loader.exec_module(z)
    d = z.compute()
    cov, alln = d["cover"]["换工具"], d["modes"]["换工具"]
    if (cov, alln) != (113, 183):                                             # ── 闸③
        print("⛔ 闸③ 现算覆盖度 %d/%d ≠ 113/183 ⇒ 事实变了，先查再改" % (cov, alln)); return 2
    pct = "%.1f%%" % (100.0 * cov / alln)

    t = PAPER.read_bytes().decode("utf-8")
    if t.count(ANCHOR) != 1:                                                 # ── 闸①
        print("⛔ 闸① 锚点 %d 次 ≠ 1" % t.count(ANCHOR)); return 2
    if TITLE in t:                                                           # ── 闸②
        print("✅ 闸② 本节已存在 ⇒ 幂等退出"); return 0

    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    L = [TITLE,
         "",
         "> %s · 生成器 `repro/_z145_sec1049k_scope_amend_20261103.py`（零 API · 零 GPU）。"
         "⚠ 写于 **18:01 那次测量跑之前**，且写在**结果未知**之时。" % now,
         "",
         "**问题**：预注册正文（15:40）第 3 条逐字写着「≥10/13 ⇒ 判「尺子过严」，"
         "**那 183 道**从「模型错」改判」。⚠ 那句写在**覆盖度未知**之时 —— "
         "16:0x §10.49(g) 才量出这 13 个词只覆盖 %d 道里的 **%d 道（%s）**。" % (alln, cov, pct),
         "⇒ 若原样落进结果节，论文的首条判决会**凭空多认领 %d 道**：" % (alln - cov),
         "那 %d 道**根本不在**本臂的对象里，它们的 J 一次都没被量过。" % (alln - cov),
         "",
         "**改什么**：判决**三值**不变（≥10/13 尺子过严 · ≤6/13 模型错 · 7–9 判不了），"
         "分母不变（仍是 `/13`）；只把**标签的外延**收回它能管住的 %d 道，"
         "余下 %d 道一律指向第二臂（§10.49(i)，预注册 sha16 已钉死）。" % (cov, alln - cov),
         "",
         "**⛔ 不改什么**：阈值一个字不改 · 分母不改 · 第二臂的对象与阈值不改。"
         "⛔ 也**不**把这 %d 道并进本臂 —— 并进去就等于比较两个不同总体，"
         "而两者的 J 分布**可能方向相反**（§10.49(i) 第 3 条硬边界）。" % (alln - cov),
         "",
         "**为什么这不是事后挑口径**：覆盖度 `%d / %d` 由 `_z136.compute()` 现算（与 §10.49(g) "
         "同一函数，准则 32），而 §10.49(g) 与 §10.49(i) **都写在 18:01 之前**。"
         "本节的唯一作用是：⛔ 不让一个**跑之前就能发现**的外延错误，"
         "因为「它是预注册的原话」而获得免检待遇。" % (cov, alln),
         "",
         "**落点**：`repro/_z127_sec1052_results_20261103.py` 现在把「预注册三值」与「作用域」"
         "**分成两行印**：判决行只印三值；作用域行逐字写明「能改判的是这 %d 道」，"
         "并当场印出 `%d / %d` 与余量 `%d`。" % (cov, cov, alln, alln - cov),
         ""]
    block = "\r\n".join(L) + "\r\n"

    new = t.replace(ANCHOR, "\r\n" + block + ANCHOR, 1)
    lone0 = t.count("\n") - t.count("\r\n")
    lone1 = new.count("\n") - new.count("\r\n")
    if lone1 != lone0:                                                       # ── 闸④
        print("⛔ 闸④ 孤立 LF %d → %d ⇒ 一个字都没写" % (lone0, lone1)); return 2
    b0 = PAPER.read_bytes()
    tmp = PAPER.with_suffix(".tmp")
    tmp.write_bytes(new.encode("utf-8"))
    os.replace(tmp, PAPER)
    print("→ §10.49(k) 已插入：%d → %d B（%+d）· 覆盖度 %d/%d"
          % (len(b0), PAPER.stat().st_size, PAPER.stat().st_size - len(b0), cov, alln))
    shutil.copyfile(SELF, DST / SELF.name)
    print("→ repro/ 同步")
    return 0


if __name__ == "__main__":
    sys.exit(main())
