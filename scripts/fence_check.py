# -*- coding: utf-8 -*-
"""围栏奇偶检查 —— 追加文档内容后必须跑（09-18 教训）。

存在理由（用户 09-18 反复追问）:
  我多次在 `docs/*.md` 里追加**含代码块的文本**，而文本里的 ``` 常**不配对**
  （少一个开 / 少一个闭）⇒ 从那处之后**整段被渲染成代码块**。
  09-18 修了 3 次仍未根治 —— **因为根因是「追加后没检查」这个动作缺失**。

用法:
    python scripts/fence_check.py                 # 检查 docs/*.md
    python scripts/fence_check.py --strict        # 有不配对则退出码 1（可挂钩子）
设计: 纯读、零副作用、<0.1s。
"""
from __future__ import annotations

import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

F = "`" * 3
ROOT = Path(__file__).resolve().parent.parent


def check(p: Path) -> tuple[int, int | None]:
    """→ (围栏数, 未闭合的开所在行号 or None)。"""
    try:
        lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return 0, None
    depth = 0
    last_open = None
    n = 0
    for i, l in enumerate(lines, 1):
        if l.strip().startswith(F):
            n += 1
            if depth == 0:
                last_open = i
                depth = 1
            else:
                depth = 0
                last_open = None
    return n, last_open


def main() -> int:
    bad = []
    files = sorted(ROOT.glob("docs/*.md"))
    for p in files:
        n, lo = check(p)
        if n == 0:
            continue
        status = "OK" if n % 2 == 0 else f"ODD (unclosed open at L{lo})"
        if n % 2:
            bad.append((p.name, n, lo))
        print(f"  {p.name:<44} {n:>4} fences  {status}")
    print()
    if bad:
        print(f"❌ {len(bad)} 个文件围栏不配对 —— 从那处之后会被渲染成代码块：")
        for name, n, lo in bad:
            print(f"   · {name}: 未闭合的 ``` 在 L{lo}")
        print("   ⇒ 修法：给那一处补/删一个 ```；改完**重跑本脚本**确认偶数。")
    else:
        print("✅ 全部配对")
    return 1 if (bad and "--strict" in sys.argv) else 0


if __name__ == "__main__":
    sys.exit(main())
