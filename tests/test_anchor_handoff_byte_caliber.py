# -*- coding: utf-8 -*-
"""守卫 —— 交接块的「≤4 KB」上限，量的必须是【真正落到盘上】的那串字节。

## 为什么有它（2026-10-05，机制审计 B2）

`scripts/anchor_handoff.py` 给跨轮接手一个自称的 **O(1)** 保证，判据是**每块 ≤ 4096 字节**。
而它原来量的是 `len(text.encode("utf-8"))` —— **LF 口径**；
写盘走 `Path.write_text(text)`，Windows 上 `newline=None` 会把每个 `\\n` 翻成 `\\r\\n`
⇒ ⭐ **盘上比守卫量到的多【行数】个字节**。

实测（2026-10-05，先冻结原始清单再重算）：**477 个真块里 32 个盘上 > 4096**（超 3–35 字节），
而守卫**全部静默放行**；`INDEX.jsonl` 登记的 `bytes` 也是同一个 LF 数
⇒ ⭐ **任何拿 `INDEX.bytes` 对 `stat().st_size` 的对账必然对不上**（拿 LF 数去比盘上大小）。

⚠ 同族：本仓 2026-09-29 记过的「**断言在文本里 vs 在字节里**」—— 口径错一格，
   闸看起来每一秒都在工作，而它守的是别的东西。

## 判据（三条，互相独立）

① **量 == 写**：`_disk_bytes()` 就是 `write_bytes()` 落盘的那串字节（**同一个函数产出**，
   ⛔ 不是「守卫去预测 `write_text` 在本平台会写多少」—— 那种预测会在平台/参数变化时静默错开）。
② **守卫拒绝**：把「LF ≤ 4096 而盘上 > 4096」的块喂进去 ⇒ **必须报超限**；
   ⚠ 同一测试里断言**旧口径（LF）会放行它** ⇒ 这条锁**不是空满足**。
③ **登记 == 盘上**：`append()` 之后 `INDEX.bytes == len(dst.read_bytes())`
   —— ⭐ 这是审计报告自己写的判据逐字：`block.stat().st_size == index.bytes`。

⚠ 反向也不能咬：**盘上也 ≤ 4096 的块必须放行**（否则这道闸就是「恒红」的噪声源）。
"""
from __future__ import annotations

import importlib.util
import json
import pathlib
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parent.parent

_SPEC = importlib.util.spec_from_file_location(
    "_anchor_handoff_under_test", ROOT / "scripts" / "anchor_handoff.py")
ah = importlib.util.module_from_spec(_SPEC)
sys.modules["_anchor_handoff_under_test"] = ah
_SPEC.loader.exec_module(ah)


# ── fixture：造一个「LF 字节数恰好 = lf_target」的合规块 ──────────────────────
def _block(lf_target: int) -> str:
    """造一块 `len(text.encode('utf-8')) == lf_target` 的**合规**块（四个必填字段都在）。

    ⚠ 钟点用【本测试自己此刻的时钟】写死 —— 它在 `_round_time_violations` 的 10 分钟容差内，
      且⛔ 不写 `__NOW__`（那样 append 会替换，本测试就拿不到「写下去的原文」去比了）。
    """
    text = ("round: %s\n"
            "now: 起点（本块只用来量字节）\n"
            "next: 下一步\n"
            "risks: 无\n" % time.strftime("%H:%M"))
    filler = "  " + "x" * 58 + "\n"          # 每行 61 个 LF 字节
    while len(text.encode("utf-8")) + len(filler) <= lf_target:
        text += filler
    text += "y" * (lf_target - len(text.encode("utf-8")))    # 收尾补齐（不引入新行）
    return text


def test_disk_bytes_is_the_byte_string_that_reaches_disk():
    """⭐ 判据①：`_disk_bytes` 就是盘上那串字节 —— 归一 LF 再展开成 CRLF。"""
    assert ah._disk_bytes("a\nb\n") == b"a\r\nb\r\n"
    assert ah._disk_bytes("a\r\nb\r\n") == b"a\r\nb\r\n", "已经是 CRLF 的输入要幂等（⛔ 不许翻成 \\r\\r\\n）"
    assert ah._disk_bytes("no newline") == b"no newline"
    # ⚠ 反夹逼：两个口径**确实不同**（否则下面几条锁全是空满足）
    assert len("a\nb\n".encode("utf-8")) == 4
    assert len(ah._disk_bytes("a\nb\n")) == 6, "一个 2 行的样本就差 2 个字节 ⇒ 477 块那种规模差的是【行数】"


def test_guard_rejects_a_block_that_is_over_the_limit_only_on_disk():
    """⭐ 判据②：LF 合规而**盘上超限**的块 ⇒ 必须被拒（而旧口径会放行它）。"""
    t = _block(ah.MAX_BLOCK_BYTES - 50)
    lf = len(t.encode("utf-8"))
    disk = len(ah._disk_bytes(t))
    assert lf <= ah.MAX_BLOCK_BYTES < disk, (
        "⚠ fixture 没落在两个口径之间 ⇒ 本测试会空满足（lf=%d · disk=%d · 上限=%d）"
        % (lf, disk, ah.MAX_BLOCK_BYTES))
    bad = ah._check_block(t)
    size = [b for b in bad if "%d 字节" % disk in b]
    assert size, ("⛔ 守卫没拒绝【盘上超限】的块 ⇒ 这就是 2026-10-05 那个 B2 缺陷的形状"
                  "（lf=%d 会放行 · disk=%d 才是真的 · 上限=%d）\n  实际违规=%s"
                  % (lf, disk, ah.MAX_BLOCK_BYTES, bad))
    others = [b for b in bad if "字节" not in b]
    assert not others, "⚠ fixture 另有违规 ⇒ 这不是一条干净的锁：%s" % others


def test_guard_passes_a_block_that_is_under_the_limit_on_disk():
    """⭐ 反向：盘上也远小于上限的**合规**块必须放行（⛔ 否则这道闸是噪声源）。"""
    t = _block(200)
    bad = ah._check_block(t)
    assert not bad, "⚠ 一块完全合规的小块被拒了：%s" % bad


def test_append_records_the_bytes_that_land_on_disk(tmp_path, monkeypatch):
    """⭐ 判据③（集成）：`append()` 之后 `INDEX.bytes == 盘上大小`，且**量 == 写**。

    ⚠ 全程在 `tmp_path` 里跑（`monkeypatch` 把模块级 `A` 换掉）⇒ ⛔ 不碰真实 `docs/anchor/`。
    """
    A = tmp_path / "anchor"
    (A / "handoff").mkdir(parents=True)
    # 预置一行合法索引 ⇒ 下一个块号 = 000001（也顺带避开 `not _used and _files` 那条守卫）
    # ⚠ 必须 `write_bytes` 显式 LF：`write_text` 在本平台会把 `\n` 写成 `\r\n`
    #   ⇒ ⭐ 那个 `\r` 会被下面「INDEX 必须是 LF」那条断言抓成**假红**
    #     （⚠ 第一版就是这么红的：**测试错、生产对** —— 与 2026-09-27 那次同族）。
    (A / "INDEX.jsonl").write_bytes(
        json.dumps({"round": "000000", "ts": "x", "handoff": "handoff/000000.md",
                    "bytes": 1, "sha8": "0" * 8}).encode("utf-8") + b"\n")
    monkeypatch.setattr(ah, "A", A)

    text = _block(900)
    src = tmp_path / "blk.md"
    src.write_text(text, encoding="utf-8")      # 盘上是 CRLF，read_text 归一回 LF ⇒ 与 text 相同

    assert ah.append(str(src)) == 0, "append 拒绝了这块（违规清单见上面的打印）"

    dst = A / "handoff" / "000001.md"
    raw = dst.read_bytes()
    row = json.loads((A / "INDEX.jsonl").read_text(encoding="utf-8").splitlines()[-1])

    # ⭐ 审计判据逐字：block.stat().st_size == index.bytes
    assert row["bytes"] == dst.stat().st_size == len(raw), (
        "⛔ INDEX.bytes=%s 而盘上 %d 字节 ⇒ 两个口径又分叉了" % (row["bytes"], len(raw)))
    assert row["sha8"] == ah._sha8(raw), "sha8 也必须是盘上那串字节的"
    # ⭐ 量 == 写：由构造相等（同一个 `_disk_bytes` 产出），⛔ 不是预测
    assert raw == ah._disk_bytes(text) == ah._disk_bytes(src.read_text(encoding="utf-8"))
    # 两个口径⛔ 不混：handoff 块是 CRLF，而 INDEX 自己显式 LF
    assert raw.count(b"\n") == raw.count(b"\r\n") > 0, "handoff 块没写成 CRLF"
    assert b"\r" not in (A / "INDEX.jsonl").read_bytes(), "INDEX.jsonl 被写成了 CRLF"


def test_live_index_bytes_match_the_files_on_disk():
    """⭐ 现实锁：**已提交的** `INDEX.jsonl` 每一行的 `bytes`/`sha8` 必须等于盘上那个文件。

    ⚠ 这条是本轮 B2 修复**直接要守住的东西** —— 修法若被回退（或将来有人手改块而不同步索引），
      它会当场红。⚠ 只查「**索引行 ⇒ 文件**」这一个方向：`handoff/` 里存在而未登记的块
      （如历史遗留的 `000008.md`）不在本条的射程内（那是**另一个**缺陷，见审计 B2 附注）。
    """
    A = ROOT / "docs" / "anchor"
    rows = [json.loads(l) for l in (A / "INDEX.jsonl").read_text(encoding="utf-8").splitlines()
            if l.strip()]
    assert len(rows) >= 100, "INDEX 塌了（只解析出 %d 行）⇒ 空集上本断言恒真" % len(rows)
    assert ah.MAX_BLOCK_BYTES == 4096, "上限常量变了 ⇒ 上面那条 straddle 断言要重算"
    bad = []
    for r in rows:
        p = A / r["handoff"]
        if not p.is_file():
            bad.append("%s: 索引里有、盘上没有" % r["handoff"]); continue
        b = p.read_bytes()
        if len(b) != r["bytes"]:
            bad.append("%s: INDEX.bytes=%s 而盘上=%d" % (r["handoff"], r["bytes"], len(b)))
        elif ah._sha8(b) != r["sha8"]:
            bad.append("%s: sha8 INDEX=%s 盘上=%s" % (r["handoff"], r["sha8"], ah._sha8(b)))
    assert not bad, ("⛔ INDEX.jsonl 与盘上对不上（%d/%d 条）：\n  " % (len(bad), len(rows))
                     + "\n  ".join(bad[:20]))
