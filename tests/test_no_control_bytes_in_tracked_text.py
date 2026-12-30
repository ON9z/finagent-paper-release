# -*- coding: utf-8 -*-
"""守卫**类别**：进入仓库的**文本类文件**里，⛔ 不许有控制字节（`\\n` `\\r` `\\t` 除外）。

## 为什么有它（2026-09-25 实伤）

账本 `docs/backlog-master-20260917.md` 与 `docs/task-board.md` 里混进了
`0x00 x1 · 0x04 x4 · 0x05 x4 · 0x08 x2` 共 11 个控制字节。

**根因**：把含反斜杠的**文本**嵌进 Python 字符串字面量时，
`\\\\4f971e89` 被写成 `\\4f971e89` ⇒ Python 按**八进制转义**吃 `\\4` = 0x04，
**并吃掉那个 `4`**。`\\5`->0x05、`\\0`->0x00、`\\b`->0x08 同理。

⚠ **它与既有教训「f-string 禁反斜杠」同族，但更难发现**：
那条会 `SyntaxError`（响亮），这条**完全不报错**，只把字符悄悄换成一个控制字节。

**后果不是「文件坏了」，是「静默改变工具行为」**：
一个 NUL 就让 `grep` 把账本判成**二进制** ⇒ 此后任何 grep 式检查
输出 `Binary file ... matches`，**行号与内容全被压掉**。
⇒ 属于「**静默失败与正常不可区分**」那一类。

## 为什么扫【已跟踪】文件而不是扫全树

⛔ 全树里**合法地**存在控制字节：`logs/` 下的日志有 ANSI 转义（0x1b）、
`_ledger_before_*.md` 这类我自己的临时快照**也带着同一个缺陷**。
**进入历史的才是要守的东西** —— 所以判据面 = `git ls-files`。

## 自证

`test_guard_is_not_vacuous` 拿**已知坏样本**喂一遍 ⇒ 必须报出来。
⛔ 否则「零命中」与「守卫没跑」不可区分。
⚠ 并且 `test_git_enumeration_is_not_silently_empty` 断言**枚举面本身非空** ——
`git ls-files` 若因环境问题返回空，本守卫会「全部通过」，那正是最坏的一种假绿。
"""
from __future__ import annotations

import pathlib
import subprocess

ROOT = pathlib.Path(__file__).resolve().parent.parent

# 只守文本类：二进制资产（.pt / .png / .db ...）本来就含控制字节
TEXT_SUFFIXES = {
    ".md", ".py", ".json", ".txt", ".yaml", ".yml", ".bat", ".sh", ".cmd",
    ".csv", ".cfg", ".ini", ".toml", ".html", ".js", ".ts", ".sql", ".xml",
}
ALLOWED = {0x09, 0x0A, 0x0D}   # \t \n \r


def control_bytes(data: bytes) -> list[tuple[int, int]]:
    """返回 `(字节位置, 字节值)` —— 所有非 \\t\\n\\r 的控制字节。"""
    return [(i, b) for i, b in enumerate(data) if b < 0x20 and b not in ALLOWED]


def tracked_text_files() -> list[str]:
    r = subprocess.run(["git", "ls-files", "-z"], cwd=str(ROOT),
                       capture_output=True)
    if r.returncode != 0:
        # ⛔ 默认拒绝：枚举不到就报错，⛔ 不许静默跳过（跳过 = 恒真的假绿）
        raise AssertionError("git ls-files 失败 ⇒ 本守卫无法枚举，拒绝静默通过：%r"
                             % (r.stderr[:200],))
    names = r.stdout.decode("utf-8", "replace").split("\x00")
    return [n for n in names if n and pathlib.Path(n).suffix.lower() in TEXT_SUFFIXES]


def test_git_enumeration_is_not_silently_empty():
    """⚠ 空泛性自证：枚举面本身必须非空，否则下面的断言恒真。"""
    files = tracked_text_files()
    assert len(files) > 100, (
        "枚举到的文本类已跟踪文件只有 %d 个 ⇒ 判据面异常，"
        "本守卫会变成恒真的假绿" % len(files))


def test_no_control_bytes_in_tracked_text():
    """⛔ 主判据：已跟踪的文本类文件里，除 \\t\\n\\r 外不许有控制字节。"""
    bad = []
    for name in tracked_text_files():
        p = ROOT / name
        if not p.exists():
            continue
        for pos, byte in control_bytes(p.read_bytes()):
            line = (p.read_bytes()[:pos].count(b"\n") + 1)
            bad.append("%s:%d  0x%02X" % (name, line, byte))
            if len(bad) >= 40:
                break
    assert not bad, (
        "以下位置含控制字节（常见根因：把含反斜杠的文本写进了 Python 字符串字面量，\n"
        "    `\\4`/`\\5`/`\\0`/`\\b` 被当成八进制/转义吃掉了，并吃掉后面那个字符）：\n  "
        + "\n  ".join(bad)
        + "\n⇒ 修法：把该字符还原成 `反斜杠 + 它吃掉的字符`；"
          "写这类文本时用【原始字符串 r\"...\"】或把反斜杠写成双反斜杠。")


def test_guard_is_not_vacuous():
    """⚠ **自证**：拿已知坏样本喂一遍 ⇒ 必须被报出来（且好样本不误报）。"""
    bad_samples = {
        0x00: b"a" + bytes([0]) + b"..3",          # \\0  被吞
        0x04: b"scheme>" + bytes([4]) + b"f971e89",  # \\4  被吞
        0x05: b"f971e89" + bytes([5]) + b"ca83367",  # \\5  被吞
        0x08: b"'s/" + bytes([8]) + b"19de3fe",      # \\b  被吞
    }
    for byte, data in bad_samples.items():
        got = control_bytes(data)
        assert got and got[0][1] == byte, (
            "自证失败：0x%02X 的坏样本没被报出来（实际 %r）" % (byte, got))
    # 正例：换行/制表/回车**不许**误报
    good = "行一\t带制表\r\n行二\n".encode("utf-8")
    assert control_bytes(good) == [], "自证失败：\\t\\n\\r 被误报为控制字节"
