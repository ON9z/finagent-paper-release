# -*- coding: utf-8 -*-
"""B-3 喂靶：证明 `test_hook_does_not_gain_cjk_lines` 【真的会红】（准则 10）。

⛔ 本脚本**不改真实 hook**：它在内存里给 hook 文本**加一行 CJK**，再跑那条谓词。
⚠ 「接线 ≠ 生效」（准则 09）：所以先量 core.hooksPath，再喂靶。
"""
import importlib.util
import pathlib
import subprocess
import sys

sys.stdout.reconfigure(encoding="utf-8")
ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")

print("=" * 70)
print("① hook 真的会跑吗？（接线 ≠ 生效 —— 先看它有没有被挂上）")
print("=" * 70)
for k in ("core.hooksPath", "core.hooksPath "):
    r = subprocess.run(["git", "config", "--get", k.strip()], cwd=ROOT,
                       capture_output=True, text=True)
    print(f"  git config {k.strip():<16} = {r.stdout.strip() or '(未设置)'}")
hp = subprocess.run(["git", "config", "--get", "core.hooksPath"], cwd=ROOT,
                    capture_output=True, text=True).stdout.strip()
print(f"  ⇒ 生效的 pre-commit = {ROOT / hp / 'pre-commit' if hp else ROOT / '.git/hooks/pre-commit'}")
print(f"     该文件存在: {(ROOT / hp / 'pre-commit').is_file() if hp else (ROOT / '.git/hooks/pre-commit').is_file()}")

print()
print("=" * 70)
print("② 喂靶：给 hook 文本【加一行 CJK】⇒ 那条断言必须变红")
print("=" * 70)
spec = importlib.util.spec_from_file_location(
    "t", str(ROOT / "tests" / "test_precommit_blocked_branches_are_escapable.py"))
t = importlib.util.module_from_spec(spec)
spec.loader.exec_module(t)

real = t._text()
print(f"  真实 hook：行数 = {len(real.split(chr(10)))}, CJK 行数 = "
      f"{sum(1 for l in real.split(chr(10)) if t.re.compile(chr(91) + chr(0x3000) + chr(45) + chr(0x9FFF) + chr(0xFF00) + chr(45) + chr(0xFFEF) + chr(93)).search(l))}")
print(f"  CJK_BASELINE = {t.CJK_BASELINE}")

# 真实的那条（应通过）
try:
    t.test_hook_does_not_gain_cjk_lines()
    print("  ✅ 真实 hook 上：通过（与基线一致，符合预期）")
except AssertionError as e:
    print(f"  ⛔ 真实 hook 上就红了 ⇒ 现状已违规：{str(e)[:120]}")

# 喂靶：注入一行 CJK
_bad = real + "\n# \u8fd9\u662f\u4e00\u884c\u4e2d\u6587\u6ce8\u91ca\n"
_orig = t._text
t._text = lambda: _bad
try:
    t.test_hook_does_not_gain_cjk_lines()
    print("  ❌ 喂靶结果 = 仍通过 ⇒ **判据对该方向失明**，B-3 的接线只是摆设")
    sys.exit(2)
except AssertionError as e:
    print("  ✅ 喂靶结果 = 变红（有分辨力）")
    print("     失败信息首行:", str(e).split("\n")[0][:100])
finally:
    t._text = _orig

print()
print("=" * 70)
print("③ 反向：判据会不会被【换掉一行】骗过（对称性检查）")
print("=" * 70)
_lines = real.split("\n")
_cjk_re = t.re.compile("[\u3000-\u9fff\uff00-\uffef]")
_idx = [i for i, l in enumerate(_lines) if _cjk_re.search(l)]
print(f"  真实 CJK 行索引（前 5）= {_idx[:5]}  （共 {len(_idx)}）")
if _idx:
    _swap = list(_lines)
    _swap[_idx[0]] = "# \u6362\u6210\u53e6\u4e00\u884c\u4e2d\u6587"   # 换内容，不改行数
    t._text = lambda: "\n".join(_swap)
    try:
        t.test_hook_does_not_gain_cjk_lines()
        print("  ⚠ 【换掉一行】也能通过 —— 该判据只数行数、⛔ 不比内容")
        print("     ⇒ 这是它【已知的】盲区（单向断言）；⚠ 不是本轮的缺陷，是设计取舍")
    except AssertionError:
        print("  换行也变红了（比预期更强）")
    finally:
        t._text = _orig
