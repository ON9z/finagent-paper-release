# -*- coding: utf-8 -*-
"""冻结 **§23 族级判据**（α、检验、判决规则、族间重叠）—— ⭐ 在 v3 任何读数之前。

为什么要这一步：`_s23_family_verdict_20261027.py` 目前**只出数不出判决**
（它自己最后一行写着「⛔ 不出显著」）。而 §23.3 的预注册判据是**相对**的：
「F 在这 84 道上应显著 > 其余」。⇒ 必须先把**α 与检验**写死，否则出数那天
「显著」会变成一句可以两边解释的散文（`work-style-a-switch-is-an-after-the-fact-choice`）。

⚠ 本件**不改**任何族定义 —— 族来自 `FROZEN_S23_FAMILIES_20261027.json`，
本件只补三样：① 检验与 α；② 每族的判决规则（照抄 §23.3 表格的措辞）；
③ 族间重叠（§23.4 说「⛔ 不可相加」，这里把它量出来）。

⚠ 本件只读族件 + 写**一个新的**判据件；⛔ 不碰语料、⛔ 不碰任何评估件。
用法：`python -X utf8 scripts/_freeze_s23_criterion_20261027.py [--write]`
"""
from __future__ import annotations

import hashlib
import itertools
import json
import pathlib
import sys

REPO = pathlib.Path(__file__).resolve().parents[1]
FAM = REPO / "logs/tmp/_mc4/FROZEN_S23_FAMILIES_20261027.json"
OUT = REPO / "logs/tmp/_mc4/FROZEN_S23_CRITERION_20261027.json"

# ⛔ 这是**判据**，不是参数：写死在这里，运行期不许覆盖
ALPHA = 0.05
TEST = "Fisher 精确检验·双侧·在 F(=b+c) 计数上，族 vs 其余"

RULES = {
    "schema": {
        "predict": "应该动",
        "verbatim": "F 在这 84 道上应显著 > 其余",
        "pass": "F 率显著高于其余（p < α）且 net > 0 ⇒ 如预注册",
        "fail_if": "F 率不显著高于其余，或显著但 net ≤ 0（动了却更差）",
    },
    "sym6": {
        "predict": "不该动（留出靶）",
        "verbatim": "动了 ⇒ 说明有别的通路在泄漏（⛔ 不是好消息，要查）",
        "pass": "F 率不显著高于其余 ⇒ 如预注册（留出靶保持沉默）",
        "fail_if": "F 率显著高于其余 ⇒ 标记「泄漏嫌疑」，⛔ 不许读成好消息",
    },
    "optparam": {
        "predict": "最可能不动",
        "verbatim": "若不动 ⇒ 下次要专门加这一族，⛔ 不能归因成「模型笨」",
        "pass": "F 率不显著高于其余 ⇒ 如预注册",
        "fail_if": "F 率显著高于其余 ⇒ 预注册没想到（要查是哪个 T 注入带出来的）",
    },
    "round": {
        "predict": "无预注册",
        "verbatim": "（§23 未对该族下预测）",
        "pass": "只报数",
        "fail_if": "只报数",
    },
}


def sha(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_text(encoding="utf-8").encode("utf-8")).hexdigest()


def build() -> dict:
    fam_doc = json.loads(FAM.read_text(encoding="utf-8"))
    fams = {k: set(v["ids"]) for k, v in fam_doc["families"].items()}

    overlap = {}
    for a, b in itertools.combinations(sorted(fams), 2):
        n = len(fams[a] & fams[b])
        if n:
            overlap["%s∩%s" % (a, b)] = n

    # 每族的「独占子集」（= 不属于任何别的族）——⭐ 判归因时先看这个
    exclusive = {}
    for k, s in fams.items():
        others = set().union(*[v for kk, v in fams.items() if kk != k]) if len(fams) > 1 else set()
        exclusive[k] = {"n": len(s - others), "n_shared": len(s & others)}

    multi = sum(1 for i in set().union(*fams.values())
                if sum(i in s for s in fams.values()) > 1)

    return {
        "frozen_at_note": "2026-10-27 03:0x · v3/v5 出数之前冻结（v3 训练 02:49 起，评估未开始）",
        "purpose": "把 §23.3 的『显著』写死：α + 检验 + 逐族判决规则；⛔ 运行期不可覆盖",
        "source_families": str(FAM.relative_to(REPO)).replace("\\", "/"),
        "source_families_sha256": sha(FAM),
        "alpha": ALPHA,
        "test": TEST,
        "count_used": "F = b + c（**动了几道**）—— ⚠ 主判据用 F 而非 net，因为 §23 的原文写的是『F 应显著 > 其余』",
        "net_role": "net 只用于『动了但方向错』的二次判读（schema 要求 net>0；sym6 方向不影响『泄漏』标记）",
        "complement": "其余 = 全部 1095 − 该族，⚠ 含与其他族的**重叠**题；重叠量见 overlaps",
        "overlaps": overlap,
        "exclusive": exclusive,
        "n_multi_family": multi,
        "rules": RULES,
        "known_caveats": [
            "族间重叠 ⇒ 各族的 F 相加 ⛔ 不等于全体的 F（§23.4）",
            "若某族的效应**全部**落在重叠子集里，归因不能只写该族（先看 exclusive）",
            "Fisher 是**独立性**近似；同族题的翻转可能相关 ⇒ p 值偏乐观，只作门槛不作强度",
        ],
    }


def main() -> int:
    doc = build()
    txt = json.dumps(doc, ensure_ascii=False, indent=2)
    if "--write" in sys.argv:
        if OUT.exists():
            print("⛔ %s 已存在 ⇒ ⛔ 不覆盖（冻结件只能写一次）" % OUT)
            return 2
        OUT.write_text(txt + "\n", encoding="utf-8")
        print("✅ 写入 %s（%d B）" % (OUT, len(txt.encode())))
        print("   families sha = %s…" % doc["source_families_sha256"][:12])
        print("   重叠：%s · 多族覆盖 = %d 题" % (doc["overlaps"], doc["n_multi_family"]))
    else:
        print(txt)
        print("\n（未写盘；加 --write 才落盘）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
