# -*- coding: utf-8 -*-
"""对【落盘后的报告】做独立复核（⛔ 不 import builder，⛔ 不写任何东西）。

准则 09「接线 ≠ 生效」：这里量的是**盘上那一份**里的字，⛔ 不是「builder 跑过了」。
"""
from __future__ import annotations

import io
import pathlib
import re
import sys

P = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else
                 r"C:/Users/<USER>/finagent/docs/anchor/closure-20261102/PREMISE-RECHECK-20261102.md")
raw = P.read_bytes()
t = raw.decode("utf-8")
fail = []
n_ck = 0


def ck(cond, msg):
    global n_ck
    n_ck += 1
    print(("  ✅ " if cond else "  ⛔ ") + msg)
    if not cond:
        fail.append(msg)


print("=== A) 文件完整性 ===")
ck(raw.count(b"\r\n") == t.count("\n"), "CRLF 数 == 行尾数（无孤立 LF/CR）")
ck(raw.count(b"\r\r") == 0, "无双重 CR（`\\r\\r`）")
ck(len(re.findall(rb"\r(?!\n)", raw)) == 0, "无孤立 CR")
print("  bytes=%d lines=%d" % (len(raw), t.count("\n")))

print("\n=== B) §1 表 ===")
s1 = t.split("## 1 · ", 1)[1].split("## 2 · ", 1)[0]
rows = [x for x in s1.splitlines() if x.startswith("| `") and x.count("|") >= 6]
ck(len(rows) == 77, "§1 数据行 = 77（实测 %d）" % len(rows))
ck(all(len(x.split("|")) - 2 == 5 for x in rows), "每行 5 格")
ids = [x.split("|")[1].strip().strip("`") for x in rows]
ck(len(set(ids)) == 77, "id 无重复")

print("\n=== C) 四值：从【表里的判定格】重新数，⛔ 不信名单行 ===")
BUCKET = {"已不成立": [], "前提为假": [], "判不了": [], "仍成立": []}
for x in rows:
    c = x.split("|")
    i = c[1].strip().strip("`")
    v = c[4].strip()
    k = next((b for b in BUCKET if v.startswith(b) or v.startswith("**" + b)), None)
    if k is None:
        fail.append("判不出四值: %s -> %r" % (i, v[:40]))
    else:
        BUCKET[k].append(i)
print("  实测：" + " · ".join("%s=%d" % (k, len(v)) for k, v in BUCKET.items()))
ck(sum(len(v) for v in BUCKET.values()) == 77, "四桶之和 = 77")
# ⚠ 这两个名单是**冻结的期望值**，只在【裁决改变判决】时手工更新（⛔ 不是拿来凑数的）：
#   2026-11-02 team-lead 裁决后：`16` 已不成立 → 前提为假（半①，半② 仍成立）；`N5` 仍成立 → 前提为假（半①）。
#   ⇒ 已不成立 8 → 7、前提为假 4 → 6、仍成立 59 → 58。
ck(BUCKET["已不成立"] == ["1", "14", "52", "A133", "#80", "W10", "W29"],
   "已不成立 = %s" % BUCKET["已不成立"])
ck(BUCKET["前提为假"] == ["N5", "16", "106", "115", "A131", "A144"], "前提为假 = %s" % BUCKET["前提为假"])

print("\n=== D) §2 名单行与闭合断言 ===")
s2 = t.split("## 2 · ", 1)[1].split("## 3 · ", 1)[0]
for k, v in BUCKET.items():
    ln = [x for x in s2.splitlines() if x.startswith("**%s（" % k)]
    ck(len(ln) == 1, "名单行存在且唯一：%s" % k)
    if ln:
        got = re.findall(r"`([^`]+)`", ln[0])
        ck(got == v, "名单行内容 == 表里重数出来的那一桶（%s：%d 个）" % (k, len(got)))
m = re.search(r"\*\*闭合断言（四值）\*\*：(\d+) \+ (\d+) \+ (\d+) \+ (\d+) = (\d+) == 77", s2)
ck(bool(m), "闭合断言行存在")
if m:
    a, b, c, d, s = map(int, m.groups())
    ck((a, b, c, d) == (len(BUCKET["已不成立"]), len(BUCKET["前提为假"]),
                        len(BUCKET["判不了"]), len(BUCKET["仍成立"])), "断言里的四个数与重数一致")
    ck(a + b + c + d == s == 77, "四数相加 == 打印出来的和 == 77")
ck("74 == 77" not in s2, "「74 == 77」这个恒真句式已不在")

print("\n=== E) §16 ===")
s16 = t.split("## 16 · ", 1)[1].split("## 17 · ", 1)[0]
r16 = [x for x in s16.splitlines() if x.startswith("| **") and x.count("|") >= 6]
ck(len(r16) == 77, "§16 行数 = 77（实测 %d）" % len(r16))
ck(all(len(x.split("|")) - 2 == 6 for x in r16), "§16 每行 6 格")
rb = [x for x in r16 if "✅ 是（该段" in x]
ck(len(rb) == 13, "「我回读了吗 = ✅ 是」= 13（实测 %d）" % len(rb))
ck("规则产出（rule-derived）" in s16, "表头写明「规则产出」")
ck("不是我已经替你读过了" in s16, "表头写明「判读 ≠ 我读过」")

print("\n=== F) §17 ===")
s17 = t.split("## 17 · ", 1)[1]
r17 = [x for x in s17.splitlines() if x.startswith("| **") and x.count("|") >= 6]
ck(len(r17) == 9, "§17 行数 = 9")
ck(all(len(x.split("|")) - 2 == 7 for x in r17), "§17 每行 7 格（含两条被点名要的列）")
ck("该处之后还有几处日期戳" in s17 and "我回读了没有" in s17, "§17 两列表头在")
ck("### 17.4" in s17, "§17.4 记录了两列读数")

print("\n=== G) 三处指定内容 ===")
def row_of(i):
    for x in rows:
        if x.split("|")[1].strip().strip("`") == i:
            return x
    return ""
a131 = row_of("A131")
ck("前提为假（半②）· 半① 仍成立" in a131, "A131 判词 = 前提为假（半②）· 半① 仍成立")
ck("01:59:08" in a131 or "01:59:08" in t, "A131 记了库 mtime 01:59:08")
ck("59" in a131 and "0" in a131, "A131 两个数（59 / 0）都在")
a144 = row_of("A144")
ck("已不成立" not in a144, "A144 的格内不再出现「已不成立」")
a140 = row_of("A140")
ck("vt.get" in a140 and "6.589e-08" in a140, "A140 含 b/c/p 一致性那段")

print("\n=== 结论 ===")
if fail:
    print("⛔ %d 项不通过：" % len(fail))
    for f in fail:
        print("   -", f)
    sys.exit(1)
print("✅ 全部通过（%d 项检查）" % n_ck)
