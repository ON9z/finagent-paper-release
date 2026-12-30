# -*- coding: utf-8 -*-
"""守卫 —— `.githooks/pre-commit` 的【常跑守卫列表】每一项都必须是真测试名 + 真文件。

## 它防的是什么（2026-09-28 实伤）
那个列表写成 shell 续行：
    for _grt in test_a \\
               test_b ; do
⚠ 而我在 `c0a8c38` 里把它写成了 `test_b \\n               test_c` ——
⭐ **shell 里 `\\n` 不是换行，是【转义后的 n】** ⇒ 列表被切成
    `[test_a, test_b, n, test_c]`
⇒ ⚠ **多出一个假元素 `n`**，而下面 `[ -f "$_grroot/tests/$_grt.py" ]` 静默跳过它
⇒ ⭐ **它每一秒都看起来在工作**；⚠ 而**下一次改这个列表时，最后一项会被静默吃掉**。

⚠ 本仓同类：记忆 `work-style-verify-script-mechanics` 第七条（`\\4` 是八进制、`\\b` 是退格
→ 静默吃字 ⇒ 1 个 NUL 就让 grep 把账本判成二进制）。

## 判据（两条，互相独立）
① 每一项必须匹配 `^test_[a-z0-9_]+$`  ⇒ ⭐ **假元素 `n` 过不了这条**
② 每一项必须有对应的 `tests/<项>.py`  ⇒ ⭐ **打错字的项过不了这条**
"""
from __future__ import annotations

import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent
HOOK = ROOT / ".githooks" / "pre-commit"
ENTRY_RE = re.compile(r"^test_[a-z0-9_]+$")
MIN_ENTRIES = 8        # ⚠ 下界：列表塌了也要红（⛔ 不许「0 项 ⇒ 全绿」）


def _guard_list_entries(hook_text: str) -> list[str]:
    """取出 `for _grt in ... ; do` 的列表项（⚠ 自己处理 shell 续行）。

    ⚠ 关键：`\\` + 换行 = 续行(**拼接**) ⇒ 必须先拼再切词。
      ⛔ 若先按空白切词，续行符会变成独立元素，就把 bug 掩盖了。
    """
    lines = hook_text.split("\n")
    start = None
    for i, l in enumerate(lines):
        if re.match(r"\s*for _grt in\b", l):
            start = i
            break
    if start is None:
        return []
    buf = ""
    for l in lines[start:]:
        s = l.strip()
        if s.endswith("\\"):
            buf += " " + s[:-1]
            continue
        buf += " " + s
        break
    buf = re.sub(r"^\s*for _grt in\s*", "", buf)
    buf = re.sub(r";\s*do\s*$", "", buf)
    return buf.split()


def test_every_guard_entry_is_a_real_test_name():
    """⭐ 判据 ①: 形状。假元素（如 `n`）在这里就红。"""
    entries = _guard_list_entries(HOOK.read_text(encoding="utf-8"))
    assert len(entries) >= MIN_ENTRIES, (
        f"⛔ 从钩子里只解析出 {len(entries)} 个守栏目（下界 {MIN_ENTRIES}）"
        f"⇒ 要么列表塌了，要么解析坏了 —— ⛔ 都不算「通过」")
    bad = [e for e in entries if not ENTRY_RE.match(e)]
    assert not bad, (
        "⛔⛔ 钩子的常跑列表里有【不是测试名】的元素：\n"
        + "\n".join(f"    {e!r}" for e in bad)
        + "\n    ⚠ 最常见成因 = 把续行写成了 `\\n`（shell 里那是字面 `n`）"
          "\n    ⇒ 它会被 `[ -f ]` 静默跳过，而且会让【最后一项】在下次编辑时被吃掉。")


def test_every_guard_entry_has_a_test_file():
    """⭐ 判据 ②: 存在性。打错字 / 文件没建 在这里红。"""
    entries = _guard_list_entries(HOOK.read_text(encoding="utf-8"))
    assert len(entries) >= MIN_ENTRIES, "列表塌了 ⇒ 见上一条"
    missing = [e for e in entries if not (ROOT / "tests" / f"{e}.py").is_file()]
    assert not missing, (
        "⛔ 钩子列了这些守栏，但对应测试文件不存在 ⇒ 它们**从未跑过**：\n"
        + "\n".join(f"    tests/{e}.py" for e in missing))


def test_parser_catches_the_known_20260928_bug(tmp_path):
    """⚠ 喂靶: 把【真 hook】的续行退回成 `\\n`，必须被抓到。

    ⭐ 为什么用变异而不是手打样本：那道 `\\n` **真的被提交过并跑了一天**
      （commit `c0a8c38`）⇒ 它**天生是语义级**、⛔ 不是语法级破坏
      ⇒ ⛔ 不需要我另造一个样本来「证明它不是语法错」（⚠ 我上次手打就造坏了）。
    """
    real = HOOK.read_text(encoding="utf-8")
    anchor = "test_ledger_status_marks_are_ambiguous \\\n"
    assert anchor in real, (
        "⛔ 找不到那条续行 ⇒ 钩子被改过 ⇒ 本喂靶失效（⚠ 不是「通过」）")
    bad_hook = real.replace(anchor, "test_ledger_status_marks_are_ambiguous \\n")
    assert bad_hook != real, "没改成 ⇒ 样本无效"

    # ⭐ 「不是语法级破坏」的证明 = 【结构性的】：把 `\`+换行 换成 `\`+`n`
    #    ⚠ 两者都恰好 2 个字符 ⇒ **等长**（⛔ 别断言长度变了）；区别只在【行数少 1】
    #      —— 也就是把「续行」降级成「两个字面字符」 ⇒ 语义级，不是结构性破坏 ✓
    #    ⚠ 这比跑 `bash -n` 可靠 —— 实测 `bash -n` 喂这个样本 rc=1 且 stderr 为空
    #      （⛔ 不是正常语法错的形状 ⇒ 那个工具在这里测不了这件事）。
    assert len(real.split("\n")) == len(bad_hook.split("\n")) + 1, \
        "变异后应【少一行】（续行被降级成两个字面字符）"

    entries = _guard_list_entries(bad_hook)
    good = _guard_list_entries(real)
    bad_entries = [e for e in entries if not ENTRY_RE.match(e)]
    assert bad_entries, (
        f"⛔ 形状判据对已知坏样本全绿 ⇒ 它是哑的（解析得到 {entries}）")
    # ⚠⚠ 一个我实测出来的细节：**本项目这个解析器给出的是 `'\\n'`（两个字符）**，
    #   而 **bash 自己会把反斜杠吃掉 ⇒ bash 那边那个词是 `n`（一个字符）**。
    #   ⇒ ⭐ 两者【不同】，但形状判据对**两个都拒绝** ⇒ 守卫照样抓得到 ✓
    #   （⚠ 所以这里断言的是「有一个不是测试名的项」，⛔ 不写死成 `n`。）
    assert bad_entries[0] in ("\\n", "n"), \
        f"意外形状 {bad_entries[0]!r} —— 该去看解析器是不是变了"
    # ⚠ 关键：假元素是【多出来的】，真项一个不少（⇒ 这确实是「静默多一个」，
    #   而不是「列表塌了」——后者会被下界断言以另一种方式抓到）
    assert set(good).issubset(set(entries)), \
        "变异把真项也弄丢了 ⇒ 样本形状不对（那就不是本次要复现的那个 bug 了）"
