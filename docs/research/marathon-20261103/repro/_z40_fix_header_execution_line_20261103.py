# -*- coding: utf-8 -*-
"""Z40 · 改掉论文第 9 行那句已经**变假**的执行声明（「脚本写在 /tmp，不落仓」）。

    C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe -X utf8 \
        docs/research/marathon-20261103/repro/_z40_fix_header_execution_line_20261103.py [--dry]

## 为什么
Z39 之后，论文引用的**全部**生成器都住在 `docs/research/marathon-20261103/repro/`
（`logs/` 被 `.gitignore:163` 整个排除 ⇒ 原路径对读者等于不存在）。
而第 9 行仍逐字写着「§7 的复算脚本（写在 `/tmp`，不落仓）」—— **这句话与仓里的事实相反**。
⚠ 结论强度：这是**声明层**的错，不是数据错；但它出现在**读者第一段**，杀伤力最大。

## 数从哪来（准则 32）
本件自己扫 `repro/` 与活文档，**不手抄**任何计数；日期从 `datetime.now()` 取。
"""
from __future__ import annotations

import datetime
import pathlib
import sys

R = pathlib.Path("C:/Users/<USER>/finagent")
P = R / "docs/research/marathon-20261103/PAPER-SKELETON-20261103.md"
REPRO = R / "docs/research/marathon-20261103/repro"
DRY = "--dry" in sys.argv

OLD = ("**本轮执行**：零 GPU · 零 API · 只读。唯一\"跑\"过的东西是 "
       "`scripts/mc4_composed_eval_20261103.py selftest`（只读夹具，不写盘、不发 API）"
       "与 §7 的复算脚本（写在 `/tmp`，不落仓）。")


def main() -> int:
    if not REPRO.is_dir():
        raise SystemExit("⛔ repro/ 不存在 ⇒ 停")
    py = sorted(q.name for q in REPRO.glob("*.py"))
    if not py:
        raise SystemExit("⛔ repro/ 里一个 .py 都没有 ⇒ 停")
    n_py = len(py)

    # 活文档里是否仍按 logs/ 引这 9 件（Z39 的反向断言）
    left = 0
    for rel in ("docs/research/marathon-20261103/PAPER-SKELETON-20261103.md",
                "docs/research-marathon-llm-lifecycle-20261102.md",
                "docs/llm-lifecycle-paper-20261029/FACES-COVERAGE-MATRIX-20261101.md",
                "docs/research/marathon-20261102/MATRIX.md"):
        q = R / rel
        if not q.is_file():
            continue
        b = q.read_bytes()
        for n in py:
            left += b.count(("logs/tmp/_mc4/" + n).encode("utf-8"))
    if left:
        raise SystemExit("⛔ 活文档仍按 logs/ 引 %d 处 ⇒ Z39 没做完，⛔ 不写" % left)

    today = datetime.datetime.now().strftime("%Y-%m-%d")
    NEW = ("**本轮执行**：零 GPU · 零 API · 只读。跑过的只有三类："
           "① `scripts/mc4_composed_eval_20261103.py selftest`（只读夹具，不写盘、不发 API）；"
           "② `docs/research/marathon-20261103/repro/` 下的复算件（**已落仓**，共 **%d** 件 .py；"
           "⚠ %s 之前它们住在 `logs/tmp/_mc4/`，而 `.gitignore:163` 把整个 `logs/` 排除 ⇒ "
           "**在盘上但在仓外**，读者拿不到；同日已搬入并改写指针）；"
           "③ `docs/llm-lifecycle-paper-20261029/run_lifecycle_faces.py`（§6-U8 的重跑，只读）。"
           % (n_py, today))

    b = P.read_bytes()
    if b.count(b"\r\n"):
        raise SystemExit("⛔ 进来时就有 CRLF ⇒ 停")
    t = b.decode("utf-8")
    if "在盘上但在仓外" in t:
        print("✅ 幂等跳过")
        return 0
    k = t.count(OLD)
    print("anchor hit =", k, "| repro .py =", n_py)
    if k != 1:
        raise SystemExit("⛔ 命中 %d 次（要求 1）⇒ 不改" % k)
    out = t.replace(OLD, NEW, 1).encode("utf-8")
    if b"\r\n" in out:
        raise SystemExit("⛔ 产出里有 CRLF ⇒ 停")
    if DRY:
        print("\n[dry] 未写盘")
        return 0
    P.write_bytes(out)
    print("ok: %d B -> %d B" % (len(b), len(out)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
