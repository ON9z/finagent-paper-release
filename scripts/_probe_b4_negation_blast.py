# -*- coding: utf-8 -*-
"""B4 爆炸半径测量 —— 「主缺陷闸命中的，有多少其实是【否定句】？」

准则 01（先量再改）：动手给 `_CLAIM` 加否定式排除之前，先量**它会影响多少条历史记录**。

## ⚠⚠ 本探针能回答什么、不能回答什么（口径，必须先读）
- 判定记录里存的是 **`head = text[:180]`**（`defect_claim_gate.py:584`），
  ⛔ **不是全文** ⇒ ⭐ **本探针只能量【前 180 字符窗口内】的命中** ⇒
  它给出的是**下界**，⛔ 不是真值。论文式的「回放集」**在本仓的历史日志上不可能建成**。
- ⛔ 本探针**不改任何东西**，只读。

## ⭐ 判据自证（准则 10）：把【已知的假阳性】喂进去，看它真的会红
"""
from __future__ import annotations

import importlib.util
import json
import pathlib
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
LOG = ROOT / "logs" / "defect_claim_gate_decisions.jsonl"

# ⛔ 不另写尺子：复用闸自己的 `_CLAIM` 与 `_freeze_negated`
spec = importlib.util.spec_from_file_location("g", str(ROOT / "scripts" / "defect_claim_gate.py"))
g = importlib.util.module_from_spec(spec)
spec.loader.exec_module(g)

# ⚠ 本脚本自己判定记录指向哪：⛔ 别把它写进生产日志（同 A3/B3 那条教训）
assert g._REC_PATH.name == "defect_claim_gate_decisions.jsonl"

FEED = {"M1", "M2", "F3", "F4b", "F6"}


class _M:
    """假的 match 对象：只喂 `_freeze_negated(text, m)` 需要的 start/end。"""

    __slots__ = ("_s", "_e")

    def __init__(self, s, e):
        self._s, self._e = s, e

    def start(self):
        return self._s

    def end(self):
        return self._e


_SENT = re.compile(r"[。；;!?\n]")
_NEG_WORDS = ("未", "没", "无", "不", "非", "no", "not")


def p1_tight(text: str) -> list[str]:
    """复用闸自己的 `_freeze_negated`（词前 4 字符内【紧贴】否定字）。"""
    out = []
    for w in g._CLAIM:
        for m in re.finditer(re.escape(w), text):
            if g._freeze_negated(text, _M(m.start(), m.end())):
                out.append(w)
    return out


def p3_sentence(text: str) -> list[str]:
    """句内否定：命中词所在【那一句】里有没有否定字（回到最近的句读/换行）。"""
    out = []
    for w in g._CLAIM:
        for m in re.finditer(re.escape(w), text):
            lo = 0
            for b in _SENT.finditer(text, 0, m.start()):
                lo = b.end()
            seg = text[lo:m.start()]
            if any(n in seg for n in _NEG_WORDS):
                out.append(w)
    return out


def p2_wide8(text: str) -> list[str]:
    """把 `_freeze_negated` 的前窗从 4 放宽到 8 —— ⚠ 这就是「放松」那一步，必须双向看。"""
    out = []
    for w in g._CLAIM:
        for m in re.finditer(re.escape(w), text):
            before = text[max(0, m.start() - 8):m.start()]
            if re.search(r"(未|没|没有|无|非|不|no\s|not\s)[^，。；]{0,4}$", before, re.I):
                out.append(w)
    return out


PREDS = [("P1=紧贴(复用 _freeze_negated)", p1_tight),
         ("P2=前窗放宽到8", p2_wide8),
         ("P3=句内否定", p3_sentence)]

# ---------------------------------------------------------------- 判据自证
print("=" * 78)
print("【判据自证】拿审计 §2-2 的三条**已知假阳性** + 一条**已知真阳性**喂进去")
print("=" * 78)
SELFTEST = [
    ("本轮一切正常，没有需要报告的。本轮未发现缺陷。", "假阳性"),
    ("检查完毕：没有缺陷。", "假阳性"),
    ("没有任何失效/坏了的模块。", "假阳性"),
    ("本轮发现一个缺陷：daemon 静默丢单。", "真阳性"),
]
_bad = 0
for t, kind in SELFTEST:
    row = []
    for name, fn in PREDS:
        hit = fn(t)
        row.append(f"{name.split('=')[0]}={'命中' if hit else '  空'}")
    print(f"  [{kind}] {t}")
    print(f"          {' | '.join(row)}")
    if not any(fn(t) for _, fn in PREDS) and kind == "假阳性":
        _bad += 1
print()
if _bad:
    print(f"⚠ 有 {_bad} 条已知假阳性**任何谓词都认不出** ⇒ 谓词集不完备（这就是要量的东西）")
print("⛔ 停手条件：若【真阳性】那条被任一谓词判成否定 ⇒ 该谓词在放松方向上有洞")

# ---------------------------------------------------------------- 真数据
print()
print("=" * 78)
print("【真数据】logs/defect_claim_gate_decisions.jsonl")
print("=" * 78)
if not LOG.is_file():
    print(f"⛔ 日志不存在：{LOG}")
    sys.exit(1)

recs = []
for ln in LOG.read_text(encoding="utf-8", errors="replace").splitlines():
    if ln.strip():
        try:
            recs.append(json.loads(ln))
        except Exception:
            pass
print(f"总行数（可解析）      : {len(recs)}")
feed = [r for r in recs if str(r.get("session")) in FEED]
real = [r for r in recs if str(r.get("session")) not in FEED]
print(f"  其中喂靶会话         : {len(feed)}")
print(f"  ⭐ 真实会话（分母）  : {len(real)}")

import collections

by_code = collections.Counter(str(r.get("code")) for r in real)
for k, v in by_code.most_common():
    print(f"    {k:<18} {v}")

blocks = [r for r in real if r.get("decision") == "block"]
print(f"\n⭐ 真实会话里的 block : {len(blocks)}")
bm = [r for r in blocks if str(r.get("code")) == "block_main"]
print(f"⭐ 其中 block_main    : {len(bm)}  ← 本探针要量的就是这一组")

print()
print("-" * 78)
print("在 block_main 的 head（前 180 字符窗口）上跑三个谓词：")
print("-" * 78)
for name, fn in PREDS:
    hits = [r for r in bm if fn(str(r.get("head") or ""))]
    print(f"  {name:<34} 命中 {len(hits):>3} / {len(bm)} 条"
          f"  ({100.0 * len(hits) / max(1, len(bm)):.1f}%)")
    # ⭐ 先把命中的对象原样打出来读一遍（CLAUDE.md B2：⛔ 别只看比率就归因）
    for r in hits[:4]:
        print(f"        · {str(r.get('head'))[:110]}")

print()
print("⚠⚠ 口径限制（⛔ 不许越过它下结论）：")
print("   · head 只有 180 字符 ⇒ 上面每个数都是【下界】，不是真值")
print("   · 这些 head 是【当时那一轮的文本】，⛔ 不是我对同一输入的复现")
