# -*- coding: utf-8 -*-
"""⭐ Fuyao 原始输出 dump（⚠ 找正确的 thscode 与数据结构）。"""
import json
import os
import pathlib
import subprocess
import sys

sys.stdout.reconfigure(encoding="utf-8")
ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
CLI = pathlib.Path(r"C:/Users/<USER>\Financial-API\python\toolkit\fuyao\scripts\fuyao.py")
PY = r"C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe"


def key() -> str:
    for line in (ROOT / ".env").read_text(encoding="utf-8", errors="replace").splitlines():
        if line.strip().startswith("HITHINK_FINANCE_API_KEY") and "=" in line:
            return line.split("=", 1)[1].strip().strip('"').strip("'")
    return ""


def raw(args: list, k: str, n: int = 1400) -> str:
    env = dict(os.environ)
    env["HITHINK_FINANCE_API_KEY"] = k
    p = subprocess.run([PY, "-X", "utf8", str(CLI)] + args, capture_output=True,
                       text=True, encoding="utf-8", errors="replace", timeout=120,
                       env=env, cwd=r"C:/Users/<USER>\Financial-API")
    return ((p.stdout or "").strip() + " || ERR:" + (p.stderr or "").strip()[:200])[:n]


K = key()
print("  ⭐ key 长度 = %d" % len(K))
print()
for nm, args in (("futures-varieties", ["futures-varieties"]),
                 ("futures-main", ["futures-main"]),
                 ("futures-latest-basis", ["futures-latest-basis"]),
                 ("futures-contracts", ["futures-contracts", "--limit", "2"])):
    print("══ %s ══" % nm)
    print(raw(args, K))
    print()
