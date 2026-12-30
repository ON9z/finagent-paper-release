# -*- coding: utf-8 -*-
"""订正 §11 开头那句把【本文件】的尺寸写成【审计件】的标注。

⛔ 只改这一个字节区间；改后逐字节核：尾部不变、增量 = 新旧串长度差、CRLF 仍为 0。
审计件的尺寸在【这条命令里】当场量（时刻同源）。
"""
from __future__ import annotations

import hashlib
import pathlib
import subprocess
import sys

sys.stdout.reconfigure(encoding="utf-8")

REPO = pathlib.Path(r"C:/Users/<USER>/finagent")
DOC = REPO / "docs/research/marathon-20261102/EVAL-VALIDITY-20261102.md"
AUD = REPO / "docs/audit-20261102/RULER-SCOPE-tc1095.md"

OLD = ("追加前实测：审计件 **28880 B / 396 行 / sha256 前16位 `25478d592fae1a54`**"
       "（2026-11-02 05:57:28）。写作期间审计件已继续追加 §50（headroom 口径），")


def stat(b: bytes) -> str:
    return (f"{len(b)} B / {len(b.splitlines())} 行 / "
            f"sha256 前16位 `{hashlib.sha256(b).hexdigest()[:16]}`")


def main() -> int:
    ts = subprocess.run(["date", "+%Y-%m-%d %H:%M:%S"], capture_output=True, text=True, check=True).stdout.strip()
    doc = DOC.read_bytes()
    aud = AUD.read_bytes()
    old = OLD.encode("utf-8")
    if doc.count(old) != 1:
        print(f"⛔ 旧串出现 {doc.count(old)} 次，不动")
        return 2

    new = (f"追加前当场实测：**本文件 {stat(doc)}；同刻审计件 "
           f"{stat(aud)}**（{ts}）。写作期间审计件仍在继续追加（§50 起），").encode("utf-8")

    after = doc.replace(old, new)
    DOC.write_bytes(after)
    chk = DOC.read_bytes()
    print(f"旧串 {len(old)} B → 新串 {len(new)} B")
    print(f"文件 {len(doc)} B → {len(chk)} B（差 {len(chk)-len(doc):+d}，应 = {len(new)-len(old):+d}）")
    print(f"末尾 5000 B 逐字节未变：{chk.endswith(doc[-5000:])}")
    print(f"CRLF 数 = {chk.count(bytes([13, 10]))} / 末字节 = {chk[-1:]}")
    print(f"新句：{new.decode('utf-8')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
