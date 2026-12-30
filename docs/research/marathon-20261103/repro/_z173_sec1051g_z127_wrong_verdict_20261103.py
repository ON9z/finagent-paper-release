# -*- coding: utf-8 -*-
"""Z173 · 写 §10.51(g)：索引里登记的 §10.52 生成器 `_z127` **会印出错判决** —— 附实跑证据。

## 为什么要写
§10.51(c) 的索引把 `_z127_sec1052_results_20261103.py` 登记为「§10.52 结果成文」的作者。
而它把「未测」定义成 `jaccard is None`（= `call_failed = True`），闸③ 还要求它与 JSON 自报的
`n_unjudged` 相等；这批数据的空是 `alt_n = 0` 且 `call_failed = False` ⇒ 两边都报 0 ⇒ 闸③ 绿
⇒ `hit = 0 ≤ 6` ⇒ 印「**模型错成立**」。
⇒ 读者照索引跑它，会拿到一个**错误结论**，而它打印的一切都正常。

## 本件自己跑一遍再写（准则 32：写下的数字必须是量到的那个）
`measure()` 把论文截到 `## §10.52` 之前做成**临时副本**，令 `_z127.PAPER` 指向副本后执行 `main()`，
把它的最后一行原样摘出来；**若它没有印「模型错成立」，本件拒绝写**（那说明结论已不成立）。
⛔ 真稿一个字节都不动（跑完核对 sha256 未变）。

## 闸
① 幂等（已有 `### (g) ⚠ 索引里登记的 §10.52 生成器` ⇒ rc=0）② `## §10.52` 标题恰好 1 处
③ 负控必须实跑出「模型错成立」，否则不写 ④ 写后：占位符 0 · 新标题 1 处 · 孤立 LF 不变 · 增量 == 块字节
"""
from __future__ import annotations

import contextlib
import hashlib
import importlib.util
import io
import os
import pathlib
import re
import sys
import tempfile

REPO = pathlib.Path(r"C:/Users/<USER>\finagent")
PAPER = REPO / "docs" / "research" / "marathon-20261103" / "PAPER-SKELETON-20261103.md"
SRC127 = REPO / "logs" / "tmp" / "_mc4" / "_z127_sec1052_results_20261103.py"
HEAD = "### (g) ⚠ 索引里登记的 §10.52 生成器 `_z127` 会印出**错**判决（实跑证据）"
ANCHOR = "## §10.52"
PH = re.compile(r"%[sd](?![0-9a-zA-Z_])")


def run_z127_on_copy():
    """真跑一次 `_z127`，返回 (rc, 最后一行, 副本起始字节数, 真稿 sha16 未变?)"""
    before = hashlib.sha256(PAPER.read_bytes()).hexdigest()[:16]
    t = PAPER.read_bytes().decode("utf-8")
    fp = pathlib.Path(tempfile.mkdtemp(prefix="z173nc_")) / "paper.md"
    head_text = t[:t.index(ANCHOR)]
    fp.write_bytes(head_text.encode("utf-8"))
    spec = importlib.util.spec_from_file_location("z127nc", SRC127)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.PAPER = fp
    buf = io.StringIO()
    rc = None
    with contextlib.redirect_stdout(buf):
        try:
            rc = mod.main()
        except SystemExit as e:
            rc = e.code
    out = [l for l in buf.getvalue().splitlines() if "追加 §10.52" in l]
    after = hashlib.sha256(PAPER.read_bytes()).hexdigest()[:16]
    return rc, (out[-1] if out else "<无「追加 §10.52」行>"), len(head_text.encode("utf-8")), before == after


def measure():
    rc, last, n_head, untouched = run_z127_on_copy()
    return {"rc": rc, "last": last, "n_head": n_head, "untouched": untouched}


def block(m) -> str:
    assert m["untouched"], "⛔ 负控把真稿改了 ⇒ 停（红线）"
    assert m["rc"] == 0, "负控 rc=%r ≠ 0 ⇒ 前提变了，⛔ 不许按旧结论写" % (m["rc"],)
    assert "模型错成立" in m["last"], "负控没印出「模型错成立」 ⇒ 本节的结论不成立，⛔ 不许写"
    return (
        "\n" + HEAD + "\n\n"
        "**事实（本件实跑，⛔ 不是读码推断）**：把论文截到 `## §10.52` 之前做成临时副本"
        "（起始 %d B），令 `_z127` 指向它后执行，它的最后一行是\n\n"
        "```\n%s\n```\n\n"
        "⚠ 真稿在这期间**一个字节都没动**（跑前跑后 sha256[:16] 相同）。\n\n"
        "**为什么会错**：`_z127` 把「未测」定义为 `jaccard is None`（即 `call_failed = True`），"
        "闸③ 还要求它与 JSON 自报的 `n_unjudged` 相等 —— 而这一次的空是 `alt_n = 0` 且 `call_failed = False`"
        "（来源返回空集被 `except` 吞掉），两边都报 **0** ⇒ 闸③ 通过 ⇒ `hit = 0 ≤ 6` ⇒ 印「模型错成立」。\n"
        "⇒ 这与 §10.52 / §10.53 记的是**同一个缺陷**：空集比值被判成 0 分。而 `_z127` 上**每一次自检都是绿的**。\n\n"
        "**⛔ 为什么不就地改 `_z127`**：它的 sha256 登记在 §10.51(c) 的索引里；改一个字节，索引立刻对不上。\n"
        "**本节与 §10.52 / §10.53 的生成器是**：`_z170`（13 词臂）与 `_z172`（17 词臂）—— 两者的判据都是 "
        "`alt_n > 0`，而不是 `call_failed`。\n"
        "⚠ **给读者的一句话**：照 §10.51(c) 索引跑 `_z127`，你会得到一个**错误结论**，"
        "而它打印的每一个字都看起来正常。\n"
        % (m["n_head"], m["last"])
    )


def run(path: pathlib.Path) -> int:
    t = path.read_bytes().decode("utf-8")
    lines = t.split("\r\n")
    if any(ln.startswith("### (g) ⚠ 索引里登记的 §10.52 生成器") for ln in lines):   # 闸①
        print("✅ 已有 §10.51(g) ⇒ 幂等退出"); return 0
    idx = [i for i, ln in enumerate(lines) if ln.startswith(ANCHOR)]
    if len(idx) != 1:
        print("⛔ 闸② `%s` 标题 %d 处 ≠ 1 ⇒ 不猜插哪" % (ANCHOR, len(idx))); return 2
    m = measure()
    try:
        blk = block(m)                                                      # 闸③
    except AssertionError as e:
        print("⛔ 闸③ %s ⇒ 一个字不写" % e); return 2
    if PH.search(blk):
        print("⛔ 闸④ 块里有占位符残留"); return 2
    blk_lines = blk.replace("\n", "\r\n").strip("\r\n").split("\r\n")
    i = idx[0]
    new_lines = lines[:i] + blk_lines + [""] + lines[i:]
    out = "\r\n".join(new_lines)
    if sum(1 for ln in out.split("\r\n") if ln.startswith("### (g) ⚠ 索引里登记的 §10.52 生成器")) != 1:
        print("⛔ 闸④ 新标题不是恰好 1 处"); return 2
    l0 = t.count("\n") - t.count("\r\n"); l1 = out.count("\n") - out.count("\r\n")
    if l0 != l1:
        print("⛔ 闸④ 孤立 LF %d → %d" % (l0, l1)); return 2
    b0 = path.read_bytes(); b1 = out.encode("utf-8")
    expect = len(("\r\n".join(blk_lines) + "\r\n\r\n").encode("utf-8"))
    if len(b1) - len(b0) != expect:
        print("⛔ 闸④ 增量 %d ≠ 预期 %d" % (len(b1) - len(b0), expect)); return 2
    tmp = path.with_suffix(".tmp"); tmp.write_bytes(b1); os.replace(tmp, path)
    print("→ 写入 §10.51(g)：%d → %d B（%+d）" % (len(b0), len(b1), len(b1) - len(b0)))
    return 0


if __name__ == "__main__":
    sys.exit(run(PAPER))
