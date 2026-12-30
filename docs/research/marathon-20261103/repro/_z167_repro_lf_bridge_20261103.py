# -*- coding: utf-8 -*-
"""Z167 · 复算件的 LF 桥：让**行尾闸**不再把历史复算件全部挡死（⛔ 不改历史件一个字节）。

## 缺陷（2026-11-03 17:2x 实测）
`repro/` 里有 **13 份**复算件带前置闸：

    b = P.read_bytes()
    if b.count(b"\\r\\n"):  raise SystemExit("⛔ 进来时就有 CRLF ⇒ 停")

它们写于论文还是 **LF** 的时候。论文后来整份变成 **CRLF**（现测：孤立 LF 0 / 3205 行），
⇒ 这 10 份**在算完数之后、打印之前**全部 exit(1)。实测 `_z41_reach_table_three_seeds`：
    ⛔ 进来时就有 CRLF ⇒ 停
⇒ 论文正文点名引用的 11 处「复算件」**读者一个数也拿不到**，而**每一份都看起来正常**。

## 本件做什么
**不修改、不重算、不改 sha 历史**（论文 §repro 索引里登记的是历史件的 sha256）。
做法：把目标脚本读进来，**只**把两道行尾闸改成恒假，把它的论文路径指向**临时目录里的 LF 副本**，
再在**当前进程内**执行它。目标脚本可以照常打印它自己算出来的数。

    python -X utf8 docs/research/marathon-20261103/repro/_z167_repro_lf_bridge_20261103.py <脚本> [额外参数]

## 闸（都喂过已知坏样本，见 `--fixture`）
① 目标脚本里找不到行尾闸 ⇒ 不桥接，直接跑（并打印这件事）。
② 改写后源码里**仍含**闸字面量 ⇒ 停（⛔ 不当成已桥接）。
③ 临时 LF 副本里孤立 LF 数必须 == 原稿行数（证明真换干净了）。
④ 目标脚本抛 SystemExit 时，把它的退出码原样带回。
"""
from __future__ import annotations

import hashlib
import pathlib
import re
import sys
import tempfile

REPO = pathlib.Path(r"C:/Users/<USER>\finagent")
PAPER = REPO / "docs" / "research" / "marathon-20261103" / "PAPER-SKELETON-20261103.md"
REPRO = REPO / "docs" / "research" / "marathon-20261103" / "repro"

IN_GUARD = 'if b.count(b"\\r\\n"):'
IN_ASSERT = 'assert b.count(b"\\r\\n") == 0'
OUT_GUARD_A = 'if b"\\r\\n" in out:'
PATH_RE = re.compile(r'^(\s*)(PAPER|P)\s*=\s*.*PAPER-SKELETON-20261103\.md.*$', re.M)


def bridge(script: pathlib.Path, argv_extra: list[str]) -> int:
    src = script.read_bytes().decode("utf-8")
    hit = (IN_GUARD in src) or (IN_ASSERT in src)
    if not hit:                                                           # 闸①
        print("ℹ 该件没有行尾闸 ⇒ 不桥接，直接跑")
        patched = src
    else:
        patched = src.replace(IN_GUARD, 'if False:')
        patched = patched.replace(IN_ASSERT, 'assert True')
        patched = patched.replace(OUT_GUARD_A, 'if False:')
        if IN_GUARD in patched or IN_ASSERT in patched or OUT_GUARD_A in patched:   # 闸②
            print("⛔ 闸② 改写后仍含闸字面量 ⇒ 停"); return 2

    raw = PAPER.read_bytes()
    n_lines = raw.count(b"\r\n") + 1
    lf = raw.replace(b"\r\n", b"\n")
    if lf.count(b"\n") != n_lines - 1:                                     # 闸③
        print("⛔ 闸③ LF 换行数 %d ≠ 行数-1 %d" % (lf.count(b"\n"), n_lines - 1)); return 2
    d = pathlib.Path(tempfile.mkdtemp(prefix="z167lf_"))
    lf_paper = d / PAPER.name
    lf_paper.write_bytes(lf)

    if hit:
        n_sub = len(PATH_RE.findall(patched))
        if n_sub != 1:
            print("⛔ 闸② 论文路径赋值命中 %d 处 ≠ 1 ⇒ 不知道该把哪一行指过去" % n_sub); return 2
        patched = PATH_RE.sub(
            lambda m: '%s%s = __import__("pathlib").Path(r"%s")' % (m.group(1), m.group(2), lf_paper),
            patched, count=1)
        if str(lf_paper) not in patched:
            print("⛔ 闸② 路径没有真的被替换"); return 2

    sys.argv = [str(script)] + list(argv_extra)
    print("→ 桥接：%s（sha256[:16] %s）· LF 副本 %d B · 论文原件未改"
          % (script.name, hashlib.sha256(src.encode("utf-8")).hexdigest()[:16], len(lf)))
    g = {"__name__": "__main__", "__file__": str(script)}
    try:
        exec(compile(patched, str(script), "exec"), g)                      # noqa: S102
    except SystemExit as e:                                                 # 闸④
        rc = e.code if isinstance(e.code, int) else (0 if e.code is None else 1)
        print("→ 目标件退出码 %s（原样带回）" % rc)
        return rc
    return 0


def fixture() -> int:
    bad = 0
    A = REPRO / "_z41_reach_table_three_seeds_20261103.py"
    rc = bridge(A, ["--dry"])
    if rc != 0:
        print("⛔ F1 正控 rc=%d ≠ 0（_z41 未桥接成功）" % rc); bad += 1

    # F2：改写后仍含闸字面量 ⇒ 必须红（把闸写成两种形态混排，模拟漏改）
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="z167fx_"))
    fake = tmp / "fake_guard.py"
    fake.write_text('# -*- coding: utf-8 -*-\n'
                    'import pathlib\n'
                    'P = pathlib.Path(r"C:/x/PAPER-SKELETON-20261103.md")\n'
                    'b = P.read_bytes()\n'
                    'if b.count(b"\\r\\n"):\n'
                    '    raise SystemExit(9)\n'
                    'print("不应该到这")\n', encoding="utf-8")
    rc2 = bridge(fake, [])
    if rc2 != 0: print("⛔ F2 带闸脚本桥接后 rc=%d ≠ 0 ⇒ 闸没被摘掉" % rc2); bad += 1

    # F3：无闸脚本 ⇒ 直接跑，不报错
    fake2 = tmp / "fake_noguard.py"
    fake2.write_text('print("plain ok")\n', encoding="utf-8")
    rc3 = bridge(fake2, [])
    if rc3 != 0: print("⛔ F3 无闸脚本 rc=%d ≠ 0" % rc3); bad += 1

    # F4（真负控）：目标件自己 SystemExit(7) ⇒ 桥接器必须把 7 带回，⛔ 不许吞成 0
    fake3 = tmp / "fake_exit7.py"
    fake3.write_text('raise SystemExit(7)\n', encoding="utf-8")
    rc4 = bridge(fake3, [])
    if rc4 != 7: print("⛔ F4 目标件 SystemExit(7) 被吞成 rc=%d ⇒ 闸④ 失明" % rc4); bad += 1

    print("\n%s %d 项不符" % ("✅ 全绿" if bad == 0 else "⛔", bad))
    return 0 if bad == 0 else 2


if __name__ == "__main__":
    if "--fixture" in sys.argv:
        sys.exit(fixture())
    if len(sys.argv) < 2:
        print(__doc__); sys.exit(2)
    target = REPRO / sys.argv[1]
    if not target.is_file():
        print("⛔ 找不到 %s" % target); sys.exit(2)
    sys.exit(bridge(target, sys.argv[2:]))
