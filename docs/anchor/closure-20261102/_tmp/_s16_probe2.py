# -*- coding: utf-8 -*-
"""§16 量具的三种切法对照：⛔ 只读。

V1 旧口径   = 从最后一个「前提：」标记起数（含前提句自身的日期）—— 已验证 9 条假阳性
V2 前提句尾 = 从前提句【真正结尾】起数（仍含「谁能解／判据」里的日期）
V3 三段块尾 = 从该块【判据：那一句之后】起数 —— 最接近「我读的那一段之后还有没有新材料」
"""
from __future__ import annotations

import pathlib
import re
import types

_SRC = pathlib.Path(__file__).with_name("build_premise_recheck.py").read_text(encoding="utf-8")
_PREFIX = _SRC.split("\nL = []", 1)[0]
B = types.ModuleType("_bprefix")
B.__file__ = str(pathlib.Path(__file__).with_name("build_premise_recheck.py"))
exec(compile(_PREFIX, B.__file__, "exec"), B.__dict__)

_DATE = re.compile(r"20[0-9][0-9]-[0-9][0-9]-[0-9][0-9]")


def v2_end(s: str, i: str) -> int:
    if i in B.SLICE:
        a, b = B.SLICE[i]
        k = s.find(a)
        if b is None:
            return min(k + B.LIMIT, len(s))
        return s.find(b, k) + len(b)
    k = s.rfind("前提：")
    seg = s[k + 3:]
    cuts = [p for p in (seg.find("；谁能解"), seg.find("；判据"), seg.find("\n")) if p > 0]
    return k + 3 + (min(cuts) if cuts else B.LIMIT)


def v3_end(s: str, i: str) -> int:
    """三段块尾 = 最后一个「判据」之后，遇到第一个段落分隔符（⭐⚠✅🔁⇒ 或空行）之前的结尾。"""
    k = s.rfind("前提：")
    if k < 0:
        return v2_end(s, i)
    j = s.find("判据", k)
    if j < 0:
        return v2_end(s, i)
    tail = s[j:]
    # 判据句结束于其后第一个「段落起头」标记
    m = re.search(r"[ 　]*(?:⭐|⚠|✅|🔁|⇒ ⛔ 未|⛔ 未改)", tail)
    return j + (m.start() if m else len(tail))


for name, fn in (("V1", None), ("V2", v2_end), ("V3", v3_end)):
    hits = []
    for i in B.ROWS:
        s = B.RAWBY[i]["status"]
        if fn is None:
            ps = [m.start() for m in re.finditer("前提：", s)]
            if not ps:
                continue
            nd = len(_DATE.findall(s[ps[-1] + 3:]))
        else:
            nd = len(_DATE.findall(s[fn(s, i):]))
        if nd:
            hits.append((i, nd))
    print("%s ⚠ %d 条: %s" % (name, len(hits), ", ".join("%s×%d" % h for h in hits)))

print("\n=== V3 命中行的【该处之后】原文（截 200）===")
for i in B.ROWS:
    s = B.RAWBY[i]["status"]
    e = v3_end(s, i)
    ds = _DATE.findall(s[e:])
    if ds:
        print("  %-6s %d  %r" % (i, len(ds), s[e:e + 200]))
