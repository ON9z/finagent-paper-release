# -*- coding: utf-8 -*-
r"""**运行身份闸**：两条 run 在**被拿来比大小之前**，先证明它们吃的是同一份题面。

═══ 为什么要有这一件（2026-10-26 两个真实事故，同一天、方向相反）═══
① 上午：拿 `arm 59/60`（**硬化前**题面）去比 `teacher 29/60`（**硬化前**题面），
   而硬化重跑只覆盖了 240 条语料题 —— 于是「+50pp」是一个**跨题面**的读数。
② 13:39：我为了修 ①，给老师跑了 **hardened3** 题面（58/60），
   却仍拿**硬化前**的 `arm 59/60` 去比 —— **同一个错误，方向反着又犯了一次。**

⭐ 两次都**没有任何命令报错**。原因：run 产物里只记了 `items_file`（一个**路径字符串**），
   ⛔ 不记内容指纹，而**没有任何地方比较过两条 run 的题面**。
⇒ 本件的唯一职责：把「两条 run 能不能比」变成一个**会红**的检查（准则：一条不在自动通路上的断言 = 不存在）。

═══ 判据（⛔ 不看名字、不看时间，只看**输入内容**）═══
`items_sha256` = 该 run 声称吃的那个题面文件的**字节**哈希。
⇒ 路径不同但内容相同 ⇒ 可比（⛔ 不误伤「同一份题面拷了两份」）。
⇒ 路径相同但内容被改过 ⇒ **不可比**（这才是要抓的：题面原地被换过）。

═══ 退出码（⭐ 「判不了」必须红，⛔ 不许装成绿）═══
  0 = 可比      2 = **不可比**（打印逐字段差异）
  4 = **判不了**（缺字段 / 路径不存在 / 认不出产物形状）—— ⛔ 不是通过

用法：
  python -X utf8 scripts/_run_identity.py A.json B.json
  python -X utf8 scripts/_run_identity.py --selftest
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib

REPO = pathlib.Path(__file__).resolve().parent.parent

# ⚠ 已知的「题面入口」字段名（按出现顺序试）。⛔ 不猜路径内容，只认这几个键。
ITEMS_KEYS = ("items_file", "corpus", "tasks_file", "items_dir")
# ⚠ 已知的「会改变读数」的执行条件。只比**两边都记了**的那些。
COND_KEYS = ("snap", "max_new", "max_new_tokens", "decoding", "system_b", "seed")


def _resolve(p: str) -> pathlib.Path | None:
    q = pathlib.Path(p)
    cands = [q] if q.is_absolute() else [REPO / q, q]
    for c in cands:
        if c.is_file():
            return c
        if c.is_dir() and (c / "tasks.jsonl").is_file():
            return c / "tasks.jsonl"
        if c.is_dir() and (c / "items.jsonl").is_file():
            return c / "items.jsonl"
    return None


def identity(run_json: pathlib.Path, assume_sibling: bool = False) -> dict:
    """⇒ {'label', 'items_path', 'items_sha256' 或 None, 'cond': {...}}；缺关键项时 items_sha256=None

    ⚠ `assume_sibling=True` 是**显式开关**：产物没记题面时，按「同目录的 items.jsonl」推定。
      默认 **关**（推定的东西不许默认发生）。打开时一定在结果里标出来，⛔ 不静默。
    """
    try:
        d = json.loads(run_json.read_text(encoding="utf-8"))
    except Exception as e:
        return {"label": run_json.name, "error": "读不了产物：%s" % e, "items_sha256": None}
    if not isinstance(d, dict):
        return {"label": run_json.name, "error": "产物不是对象", "items_sha256": None}

    raw = next((d[k] for k in ITEMS_KEYS if d.get(k)), None)
    out = {"label": run_json.name, "items_raw": raw, "items_sha256": None,
           "cond": {k: d.get(k) for k in COND_KEYS if d.get(k) is not None}}
    if not raw and assume_sibling:
        sib = run_json.parent / "items.jsonl"
        if sib.is_file():
            raw = str(sib)
            out["inferred"] = "⚠ 产物未记题面 ⇒ **推定**为同目录 items.jsonl（⛔ 不是产物自己说的）"
    if not raw:
        out["error"] = ("找不到题面入口（试过 %s）%s"
                        % (", ".join(ITEMS_KEYS),
                           "；也没有同目录 items.jsonl" if assume_sibling else
                           "；⛔ 未开 --assume-sibling-items"))
        return out
    p = _resolve(str(raw))
    if p is None:
        out["error"] = "题面路径解析不到：%s" % raw
        return out
    out["items_path"] = str(p)
    out["items_sha256"] = hashlib.sha256(p.read_bytes()).hexdigest()
    return out


def compare(a: dict, b: dict) -> tuple[int, list[str]]:
    msgs = []
    for x in (a, b):
        if x.get("error") or not x.get("items_sha256"):
            msgs.append("判不了：%s —— %s" % (x["label"], x.get("error", "无 items_sha256")))
    if msgs:
        return 4, msgs
    if a["items_sha256"] != b["items_sha256"]:
        msgs.append("⛔ 题面不同 ⇒ **不可比**")
        msgs.append("   %s → %s" % (a["label"], a.get("items_path")))
        msgs.append("   %s → %s" % (b["label"], b.get("items_path")))
        msgs.append("   sha %s… vs %s…" % (a["items_sha256"][:12], b["items_sha256"][:12]))
        return 2, msgs
    both = set(a.get("cond", {})) & set(b.get("cond", {}))
    diff = {k: (a["cond"][k], b["cond"][k]) for k in both if a["cond"][k] != b["cond"][k]}
    msgs.append("✅ 题面同一份（sha %s…）" % a["items_sha256"][:12])
    if both:
        msgs.append("   同记条件 %s" % sorted(both))
    if diff:
        msgs.append("   ⚠ 执行条件不同（⛔ 不是题面问题，但会让读数不可直接相减）：%s" % diff)
    return 0, msgs


# ── 自证（准则 10：已知坏样本必须红；「没跑」必须也算红）────────────────────
def selftest() -> int:
    import tempfile
    bad = 0
    with tempfile.TemporaryDirectory() as td:
        t = pathlib.Path(td)
        (t / "a.jsonl").write_text('{"id":"x","prompt":"P"}\n', encoding="utf-8")
        (t / "b.jsonl").write_text('{"id":"x","prompt":"P"}\n', encoding="utf-8")
        (t / "c.jsonl").write_text('{"id":"x","prompt":"Q"}\n', encoding="utf-8")

        def wj(name, **kw):
            p = t / name
            p.write_text(json.dumps(kw, ensure_ascii=False), encoding="utf-8")
            return p

        A = wj("A.json", items_file=str(t / "a.jsonl"), snap="s3b", max_new=4096)
        B = wj("B.json", items_file=str(t / "b.jsonl"), snap="s3b", max_new=4096)
        C = wj("C.json", items_file=str(t / "c.jsonl"), snap="s3b", max_new=4096)
        D = wj("D.json", tag="no-items-field")
        E = wj("E.json", items_file=str(t / "nope.jsonl"))

        # ⚠ 标签与用例**逐条配对写**（⛔ 不许两张表按位置 zip —— 我第一版就是这么错的，
        #   行为对而标签错位，自证照样全绿 ⇒ 那种「绿」什么也不证明）
        cases = [
            ("同一个文件比自己 → 绿",            A, A, 0),
            ("同内容不同路径 → 绿（不误伤拷贝）",  A, B, 0),
            ("内容不同 → **红**",                A, C, 2),
            ("缺题面字段 → **红（判不了≠通过）**", A, D, 4),
            ("路径不存在 → **红（判不了≠通过）**", A, E, 4),
            ("坏样本：C 对 C 也必须绿（对照）",     C, C, 0),
        ]
        print("── 自证 ──")
        for name, x, y, want in cases:
            rc, msgs = compare(identity(x), identity(y))
            ok = (rc == want)
            bad += (not ok)
            print("  %-34s rc=%d (要 %d) %s" % (name, rc, want, "✅" if ok else "⛔"))
            if not ok:
                for m in msgs:
                    print("      " + m)

        # ── `assume_sibling` 开关（⚠ 推定必须显式；且必须有「推定不成立时仍红」的对照）──
        sd = t / "sib"; sd.mkdir()
        (sd / "items.jsonl").write_bytes((t / "a.jsonl").read_bytes())  # 内容 = a.jsonl
        nd = t / "nosib"; nd.mkdir()
        F = sd / "F.json"; F.write_text('{"tag":"no-items-field"}', encoding="utf-8")
        G = nd / "G.json"; G.write_text('{"tag":"no-items-field"}', encoding="utf-8")
        sw = [
            ("开关开+同目录有 items → 绿",     F, A, 0, True),
            ("开关开+同目录**无** items → **红**", G, A, 4, True),
            ("开关关（默认）→ **红**",          F, A, 4, False),
        ]
        print("── 自证 · 推定开关 ──")
        for name, x, y, want, assume in sw:
            ix = identity(x, assume_sibling=assume)
            rc, msgs = compare(ix, identity(y, assume_sibling=assume))
            ok = (rc == want)
            # ⭐ 「绿」必须真的把它标成【推断】—— 否则「显式标注」这句是空的
            if want == 0 and not ix.get("inferred"):
                ok = False
                msgs = msgs + ["⛔ 推定生效了却没标 inferred ⇒ 「显式」未实现"]
            bad += (not ok)
            print("  %-34s rc=%d (要 %d) %s" % (name, rc, want, "✅" if ok else "⛔"))
            if not ok:
                for m in msgs:
                    print("      " + m)
    return 1 if bad else 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("a", nargs="?")
    ap.add_argument("b", nargs="?")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--assume-sibling-items", action="store_true",
                    help="产物没记题面时按同目录 items.jsonl 推定（⚠ 结果里会显式标注 inferred）")
    a = ap.parse_args()
    if a.selftest:
        rc = selftest()
        print("rc =", rc)
        return rc
    if not (a.a and a.b):
        print(__doc__)
        return 1
    ia = identity(pathlib.Path(a.a), assume_sibling=a.assume_sibling_items)
    ib = identity(pathlib.Path(a.b), assume_sibling=a.assume_sibling_items)
    for x in (ia, ib):
        if x.get("inferred"):
            print(x["inferred"])
    rc, msgs = compare(ia, ib)
    for m in msgs:
        print(m)
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
