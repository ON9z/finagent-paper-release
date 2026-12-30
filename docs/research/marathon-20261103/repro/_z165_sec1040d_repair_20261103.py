# -*- coding: utf-8 -*-
"""Z165 · 修 `_z164` 落到稿子上的**两个我自己的错**（⛔ 不静默改，留痕）。

## 错 1：`（%s）` 原样进了正文
`_z164` 里 `now` 算出来了，但新块是**普通字符串拼接**、末尾没有 `% now`
⇒ 稿子里留下字面量 `订正（%s）`。⚠ 这正是「占位符长得像读数」的同族：
对读者它**不是**一个缺失值，而是一个**看起来像格式化失败**的字符串。

## 错 2：续行重复了一次
`_z164` 用 `lines[i:i+1] = new`（3 行）替换了**第 1 行**，而 `new` 的第 3 行
就是原来 `lines[i+1]` 那句 ⇒ 同一句在稿子里出现**两次**。
⚠ 根因：**替换窗口取的是 1 行，新块写的是 2 行** —— 我数错了窗口，而 `_z164` 的四道闸
没有一道在数「这一段里某句话出现了几次」。

## 本件的闸（都喂过已知坏样本，见 `--fixture`）
① 幂等（既无 `%s` 又只剩 1 句 ⇒ rc=0，**在锚点闸之前**）。
② `订正（%s）` 恰好 1 处。③ 那句续行**恰好 2 处且相邻**（否则不猜）。
④ 改完后：整份稿子里 `%s`/`%d` 占位符 0 处、那句续行恰好 1 处。
⑤ 孤立 LF 不变；字节增量 == 块长。
"""
from __future__ import annotations
import datetime, os, pathlib, re, sys, tempfile

REPO = pathlib.Path(r"C:/Users/<USER>\finagent")
PAPER = REPO / "docs" / "research" / "marathon-20261103" / "PAPER-SKELETON-20261103.md"

PH = "（%s）"
HEAD = "   ⚠⚠ **订正（"
CONT = "   评测上仍翻动 40 道（净 −6）。⇒ ⭐ **这一族的分数会动，而语料里一个行业字都没加。**"
PLACEHOLDER = re.compile(r"%[sd](?![0-9a-zA-Z_])")


def repair(path: pathlib.Path) -> tuple[int, str]:
    t = path.read_bytes().decode("utf-8")
    lines = t.split("\r\n")
    i_ph = [k for k, ln in enumerate(lines) if PH in ln]                      # ── 闸②
    i_ct = [k for k, ln in enumerate(lines) if ln == CONT]
    if not i_ph and len(i_ct) == 1:                                          # ── 闸①
        print("✅ 无占位符、续行仅 1 处 ⇒ 幂等退出"); return 0, "idem"
    if len(i_ph) != 1:
        print("⛔ 闸② 「（%%s）」命中 %d 处 ≠ 1" % len(i_ph)); return 2, "g2"
    if len(i_ct) != 2 or i_ct[1] - i_ct[0] != 1:                             # ── 闸③
        print("⛔ 闸③ 续行 %d 处（要求 2 且相邻），不猜" % len(i_ct)); return 2, "g3"
    k = i_ph[0]
    if not lines[k].startswith(HEAD):
        print("⛔ 闸② L%d 不是订正段的开头：%r" % (k + 1, lines[k][:40])); return 2, "g2b"

    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    lines[k] = lines[k].replace(PH, "（%s）" % now, 1)
    del lines[i_ct[1]]                                                       # 删重复的那一句
    out = "\r\n".join(lines)

    if PH in out or PLACEHOLDER.search(lines[k]):                            # ── 闸④
        print("⛔ 闸④ 改完仍有占位符"); return 2, "g4a"
    if sum(1 for ln in lines if ln == CONT) != 1:
        print("⛔ 闸④ 续行不是恰好 1 处"); return 2, "g4b"
    lone0 = t.count("\n") - t.count("\r\n"); lone1 = out.count("\n") - out.count("\r\n")
    if lone1 != lone0:                                                       # ── 闸⑤
        print("⛔ 闸⑤ 孤立 LF %d → %d" % (lone0, lone1)); return 2, "g5"
    b0 = path.read_bytes(); new_b = out.encode("utf-8")
    tmp = path.with_suffix(".tmp"); tmp.write_bytes(new_b); os.replace(tmp, path)
    after = path.read_bytes()
    if len(after) - len(b0) != len(new_b) - len(b0):
        print("⛔ 闸⑤ 增量不符"); return 2, "g5b"
    print("→ 修好：%d → %d B（%+d）· 时间戳 %s" % (len(b0), len(after), len(after) - len(b0), now))
    return 0, "ok"


def fixture() -> int:
    bad = 0
    src = pathlib.Path(__file__).read_bytes().decode("utf-8")

    def run(tag, body: str):
        d = pathlib.Path(tempfile.mkdtemp(prefix="z165fx_")); p = d / ("%s.md" % tag)
        p.write_bytes(body.encode("utf-8"))
        patched = src.replace(
            'PAPER = REPO / "docs" / "research" / "marathon-20261103" / "PAPER-SKELETON-20261103.md"',
            'PAPER = pathlib.Path(r"%s")' % p, 1)
        assert str(p) in patched
        ns = {"__name__": "__fixture__", "__file__": str(pathlib.Path(__file__))}
        exec(compile(patched, "z165fx", "exec"), ns)          # noqa: S102
        return ns["repair"](p)[0], p.read_bytes().decode("utf-8")

    good = ("# fx\r\n\r\n" + HEAD + "%s）—— 正文\r\n" + CONT + "\r\n" + CONT + "\r\n   尾巴\r\n")
    rc1, p1 = run("F1_good", good)
    if rc1 != 0: print("⛔ F1 正控 rc=%d ≠ 0" % rc1); bad += 1
    if "%s" in p1: print("⛔ F1 改完仍有 %s"); bad += 1
    if p1.count(CONT) != 1: print("⛔ F1 续行不是 1 处"); bad += 1
    if "2026-" not in p1: print("⛔ F1 没写进真实时间戳"); bad += 1

    rc2, p2 = run("F2_dup3", good.replace(CONT + "\r\n", CONT + "\r\n" + CONT + "\r\n", 1))
    if rc2 != 2: print("⛔ F2 三处续行 rc=%d ≠ 2 ⇒ 闸③ 失明" % rc2); bad += 1

    rc3, p3 = run("F3_noph", good.replace("%s", "2026-01-01 00:00"))
    if rc3 != 2: print("⛔ F3 无占位符（且续行重复）rc=%d ≠ 2 ⇒ 闸② 失明" % rc3); bad += 1

    rc4, p4 = run("F4_idem", good.replace("%s", "2026-01-01 00:00").replace(CONT + "\r\n" + CONT, CONT))
    if rc4 != 0: print("⛔ F4 已修好的稿子 rc=%d ≠ 0 ⇒ 幂等失效" % rc4); bad += 1

    print("\n%s %d 项不符" % ("✅ 全绿" if bad == 0 else "⛔", bad))
    return 0 if bad == 0 else 2


if __name__ == "__main__":
    if "--fixture" in sys.argv:
        sys.exit(fixture())
    rc, _ = repair(PAPER)
    sys.exit(rc)
