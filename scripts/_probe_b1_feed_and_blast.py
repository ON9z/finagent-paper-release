# -*- coding: utf-8 -*-
"""B-1 的**两件证据**：① 喂靶（新测试对旧实现真的会红吗）　② 真数据爆炸半径（改了谁）

## 为什么需要它（准则 10 / 05）
- 「机制要能自证」：新写的 9 条断言，必须拿**已知坏版本**（HEAD 里 B-1 之前的闸）喂一遍，
  证明它**真的会红**。⛔ 不喂 ⇒ 无法排除「9 条断言恒真」。
- 「断言必须双向夹逼」：B-1 是**放松型**改动（把某些命中判成否定）⇒ 必须量**放松**那一侧：
  真实记录里**有多少条**真断言会被洗白。只量「假阳性少了多少」是单向的。

## ⚠⚠ 口径限制（⛔ 不许越过它下结论）
- 判定记录只存 **`head = text[:180]`**（`_record_decision`）⇒ ② 组每个数都是**下界**，⛔ 不是真值。
- ② 组量的是「**当时的文本**」，⛔ 不是「我对同一输入的复现」。
- ⛔ 本探针只读 + 只写临时目录，**不碰生产日志、不碰活的 STATE**。

## 口径
- 旧谓词 = **逐字** `[w for w in _CLAIM if w in text]`（⛔ 不是我的转述，是从 HEAD 的那一行抄的语义）
- 新谓词 = 当前树的 `_claim_words`（⭐ 直接 import 它自己的函数，⛔ 不另写尺子）
"""
from __future__ import annotations

import importlib.util
import io
import json
import pathlib
import subprocess
import sys
import tempfile

sys.stdout.reconfigure(encoding="utf-8")

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
GATE = ROOT / "scripts" / "defect_claim_gate.py"
LOG = ROOT / "logs" / "defect_claim_gate_decisions.jsonl"
TESTF = ROOT / "tests" / "test_defect_gate_negation.py"
FEED = {"M1", "M2", "F3", "F4b", "F6"}


def _load_module(path: pathlib.Path, name: str):
    spec = importlib.util.spec_from_file_location(name, str(path))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    # ⚠ 安全闸：⛔ 别把判定写进生产日志（同 A3 / B-3 那条教训）
    assert m._REC_PATH.name == "defect_claim_gate_decisions.jsonl"
    return m


# ══════════════════════════════════════════════════════════════════
print("=" * 78)
print("① 喂靶：把【HEAD 里 B-1 之前的那一版闸】塞给新测试 ⇒ 它必须变红")
print("=" * 78)
head_src = subprocess.run(["git", "show", "HEAD:scripts/defect_claim_gate.py"],
                          cwd=ROOT, capture_output=True, text=True,
                          encoding="utf-8").stdout
if "def _claim_negated" in head_src:
    print("⚠⚠ HEAD 里已经有 `_claim_negated` ⇒ 失去「坏版本」资格（可能已提交过）")
tmpd = pathlib.Path(tempfile.mkdtemp(prefix="b1_oldgate_"))
old_path = tmpd / "defect_claim_gate.py"
# ⚠ 行尾按二进制写，⛔ 不让 Python 归一化（否则 HEAD 的那份被改过）
old_path.write_bytes(head_src.encode("utf-8"))

spec = importlib.util.spec_from_file_location("_t_neg", str(TESTF))
t = importlib.util.module_from_spec(spec)
spec.loader.exec_module(t)

_tests = [getattr(t, n) for n in dir(t) if n.startswith("test_")]

print(f"  坏版本来源        : `git show HEAD:scripts/defect_claim_gate.py`"
      f"（{len(head_src)} 字符，含 `_claim_negated`: {'_claim_negated' in head_src}）")
print(f"  新测试条数        : {len(_tests)}")
print()
red = []
green = []
for fn in _tests:
    t.GATE = old_path                        # ⭐ 把测试的被测对象换成坏版本
    try:
        fn()
        green.append(fn.__name__)
    except Exception as e:
        # ⚠ 裸 `assert x`（无消息）⇒ `str(e)` 是空串 ⇒ 先兜住，⛔ 别让探针自己被 IndexError 打断
        first = (str(e).splitlines() or [""])[0][:90]
        red.append((fn.__name__, f"{type(e).__name__}: {first}"))
    finally:
        t.GATE = GATE                        # 还原，⛔ 别让后面继续用坏版本
print(f"  ⇒ 对坏版本：红 {len(red)} / 绿 {len(green)}   （共 {len(_tests)}）")
for n, msg in red:
    print(f"     ⛔ 红 {n}: {msg}")
for n in green:
    print(f"     ✅ 绿 {n}  ⚠ 这条对 B-1 无分辨力（它测的不是本改动）")
print()
if not red:
    print("❌ 全部为绿 ⇒ **这 9 条断言对 B-1 恒真**，等于没测。停手上报。")
    sys.exit(2)
print(f"✅ 有 {len(red)} 条变红 ⇒ 新断言**对 B-1 有分辨力**（不是恒真）")

# ══════════════════════════════════════════════════════════════════
print()
print("=" * 78)
print("② 真数据爆炸半径：新旧谓词在同一条 head 上，结论变了多少（双向）")
print("=" * 78)
g_new = _load_module(GATE, "g_new")
g_old = _load_module(old_path, "g_old")      # ⚠ 旧版没有 `_claim_words` ⇒ 只借它的 `_CLAIM`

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
feed = [r for r in recs if str(r.get("session")) in FEED]
real = [r for r in recs if str(r.get("session")) not in FEED]
blk = [r for r in real if r.get("decision") == "block" and str(r.get("code")) == "block_main"]
print(f"  日志总行 {len(recs)} · 喂靶会话 {len(feed)} · 真实会话 {len(real)} · 其中 block_main {len(blk)}")
print("  ⚠ 口径：每个数都建在 `head = text[:180]` 上 ⇒ 是**下界**")

assert list(g_new._CLAIM) == list(g_old._CLAIM), "⛔ 新旧 `_CLAIM` 词表不同 ⇒ 比不了（先查为什么）"


def old_pred(text: str) -> list[str]:
    """⭐ 与 HEAD 那一行**语义逐字相同**：`[w for w in _CLAIM if w in text]`。"""
    return [w for w in g_old._CLAIM if w in text]


def blast(rows, label):
    relax, tighten = [], []
    for r in rows:
        h = str(r.get("head") or "")
        o, n = old_pred(h), g_new._claim_words(h)
        if o and not n:
            relax.append((h, o))
        elif n and not o:
            tighten.append((h, n))
    print(f"\n  ── {label}（n={len(rows)}）")
    print(f"     ⚠ 放松（旧拦→新放行，**风险方向**）: {len(relax)}")
    print(f"     收紧（旧放行→新拦）             : {len(tighten)}")
    for h, w in relax[:8]:
        print(f"        · 放松 {w} ← {h[:120]!r}")
    for h, w in tighten[:8]:
        print(f"        · 收紧 {w} ← {h[:120]!r}")
    return relax, tighten


bl = blast(blk, "真实会话的 block_main（真正被拦下来的那一批）")
al = blast(real, "真实会话全部记录")
print()
print("⚠⚠ 判读（⛔ 别越过）：")
print("   · 若【放松】> 0 ⇒ 逐条人读上面打出来的原文：那是**真的放掉了真断言**，还是本就该放")
print("   · 「收紧」在 B-1 的构造上**应当为 0**（新谓词只把命中判成否定，⛔ 不会凭空造命中）")
print("   · 上面每个数都是 **head 窗口内的下界**，⛔ 不是全文真值")
