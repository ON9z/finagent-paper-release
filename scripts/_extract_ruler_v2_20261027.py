# -*- coding: utf-8 -*-
"""抽取尺 **v2** = v1 + 两个放松口子的补丁（**只叠加、不复制**）。

⛔ 为什么不改 v1：两臂启动时都已把 v1 `exec_module` 进各自进程 ——
   改盘上文件会让「后重启的那一臂」换尺，两臂口径不同（决定件 §2/§13.1）。
⭐ 本件是**严格叠加层**：`score_v2` 先跑 v1，再把「v1 判绿但语义上该红」的两类翻红。
   ⇒ 性质：**v2 只会把绿变红，绝不会把红变绿**（可自证，见 `--selftest`）。

修的正是决定件 §13 的 H1 / H2：
  H1 `{"fields":{…}}` 时 `fields` **内层**的额外键原来不拦（顶层拦、内层不拦）；
  H2 金标 `依据语句 is None`（本文没有可引的那句）时，答**任意一句真原文**原来判绿。

用法：
  python -X utf8 scripts/_extract_ruler_v2_20261027.py --selftest
"""
from __future__ import annotations

import importlib.util
import json
import pathlib
import sys

REPO = pathlib.Path(__file__).resolve().parents[1]
V1 = REPO / "scripts/_extract_ruler_20261027.py"


def _load_v1():
    spec = importlib.util.spec_from_file_location("_extract_ruler_v1", V1)
    m = importlib.util.module_from_spec(spec)
    sys.modules["_extract_ruler_v1"] = m
    spec.loader.exec_module(m)
    return m


R1 = _load_v1()


def _inner(cand):
    """取出真正装字段的那一层（`{"fields":{…}}` 或裸对象）。"""
    if isinstance(cand, dict) and isinstance(cand.get("fields"), dict):
        return cand["fields"]
    return cand


def score_v2(gold: dict, cand: dict, doc_text: str) -> tuple[bool, dict]:
    ok, why = R1.score(gold, cand, doc_text)
    if not ok:
        return False, why          # ⭐ v1 已经红 ⇒ v2 不可能变绿（严格叠加）
    why = dict(why)
    inner = _inner(cand)

    # ── H1：`fields` 内层的多余键也要 default-deny（v1 只拦顶层）──
    if isinstance(inner, dict):
        extra = sorted(set(inner) - set(gold))
        if extra:
            why["_多余字段"] = "多了 %s（v2：内层同样 default-deny）" % extra

    # ── H2：金标 `依据语句` 为 null（本文没有可引句）⇒ 答了任何非 null 都算编 ──
    if isinstance(inner, dict) and gold.get("依据语句") is None and inner.get("依据语句") is not None:
        why["依据语句"] = "金标为 null（本文无可引句）但答了 %r（v2：判编）" % inner.get("依据语句")

    return all(v == "ok" for v in why.values()), why


def selftest() -> int:
    """喂靶：已知坏样本必须红、合法写法必须绿，且证明 v2 ⊆ v1（只会更严）。"""
    doc = ("证券代码：600519  证券简称：贵州茅台\n\n"
           "本公司拟以自有资金投入。\n")
    gold = {"证券代码": "600519", "证券简称": "贵州茅台", "公告类型": "其它",
            "是否关联交易": False, "首个金额_元": None, "金额单位原文": None,
            "依据语句": None}
    # ⚠ H2 必须用**代码也为 null** 的金标：否则「依据语句要含证券代码」那条会先把题判红，
    #   测到的就不是 H2 了（第一版我就这么写，实测 v1=False，等于这条喂靶没测到东西）。
    gold_null = {"证券代码": None, "证券简称": None, "公告类型": "其它",
                 "是否关联交易": False, "首个金额_元": None, "金额单位原文": None,
                 "依据语句": None}
    # ⚠ 每例**自带金标**：第一版所有例共用同一个 gold（含代码），
    #   于是 H2 的两例都被「依据语句要含证券代码」那条先判红 ⇒ **根本没测到 H2**。
    cases = [
        ("合法：裸对象、依据 null", gold, dict(gold), True),
        ("合法：包 fields、依据 null", gold, {"fields": dict(gold)}, True),
        ("H1 坏：fields 内层多一个键", gold, {"fields": dict(gold, 瞎编字段="1")}, False),
        ("H1 合法：裸对象本来就被 v1 拦", gold, dict(gold, 瞎编字段="1"), False),
        ("H2 坏：三字段全 null 却答了一句真原文", gold_null,
         {"fields": dict(gold_null, 依据语句="本公司拟以自有资金投入。")}, False),
        ("H2 对照：同样输入但依据也 null（应绿）", gold_null, {"fields": dict(gold_null)}, True),
        ("对照：代码答错（v1 就红）", gold, {"fields": dict(gold, 证券代码="000519")}, False),
    ]
    bad = []
    print("=" * 84)
    print("抽取尺 v2 · 喂靶（%d 例）" % len(cases))
    print("=" * 84)
    for name, g, cand, want in cases:
        ok2, why2 = score_v2(g, cand, doc)
        ok1, _ = R1.score(g, cand, doc)
        flag = "✅" if ok2 == want else "⛔"
        strict = "v2⊆v1 ✓" if (not ok2 or ok1) else "⛔ v2 把红变绿了"
        print("  %s %-34s v1=%-5s v2=%-5s 期望=%-5s  %s"
              % (flag, name, ok1, ok2, want, strict))
        if ok2 != want or (ok2 and not ok1):
            bad.append(name)
            print("       why=%s" % json.dumps(why2, ensure_ascii=False))
    print()
    print("不符合预期 %d 例 / %d 例" % (len(bad), len(cases)))
    return 0 if not bad else 2


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if "--selftest" in sys.argv:
        sys.exit(selftest())
    print("用法：--selftest")
    sys.exit(2)
