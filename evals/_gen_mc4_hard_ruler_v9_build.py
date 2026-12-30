# -*- coding: utf-8 -*-
"""`hard_ruler_v9_l3map` —— **申万三级名 → 申万一级名**（330 题），带**契约规模阶梯**。

## 为什么造这一把（前情，逐字引用）
`docs/audit-20261023/teacher-headroom-census-20261023.md`
· §21.5：「在我这一轮查过的全部非 collq 轴（11 条 · 276 题）里，扣分点几乎全在我这一侧
  （预算 / 壳 / 自相矛盾的题面 / 与 schema 冲突的金标 / 缺契约）；老师真正的、可复现的
  能力缺口只有一类」
· §25.6：用户的四种「超越」在当前预注册下**全部不可判或已关闭**
⇒ **剩下的唯一没被量过的变量是「契约本身有多大」**，不是「题目有多难」。

## 本尺要回答的唯一问题
「把同一份契约**完整地**交给老师，老师还会不会错？」
  · 会 ⇒ 找到一个**同信息口径下**仍然合法的靶子（本程序第一次）
  · 不会 ⇒ 「知识面」这条路上不存在超越，剩余杠杆只有成本/鲁棒性

⇒ 所以本尺**不是一个判据，是一条曲线**：同一个 330 题的评测集 × 5 档契约。

## 契约阶梯（`MANIFEST.json.contracts`，逐字落盘）
| 档 | 给老师什么 | 它量的是什么 |
|---|---|---|
| `C0_bare` | 只有题面 | 纯先验 |
| `C1_rule` | + 91 字命名规则（与 v3 那次**同一字节串**） | 一句过程规则能修多少 |
| `C2_l1` | + 31 个申万一级名（**词表**，不含映射） | 词表能修多少 |
| `C3_l1l2` | + 一级 + 130 个二级名 | 层级词汇能修多少 |
| `C4_full` | + **三级 → 一级 完整映射表**（= 答案本身） | ⭐ **同信息对照**：告诉了会不会 |
| `C5_many_shot` | `C3` + 200 条已解示例（**例子替代表**） | 例子能不能顶替映射表（2305.16938 的公平对照形态） |

⭐ `C4_full` 是**公平性对照**，⛔ 不是靶子：它把答案交到手里。
   若 C4 → 100%，则本构念在「同信息」下**没有余量**，这是结论，不是我失败。
   （这正是 `2305.16938` Findings of ACL 2023 实测的：控制住样例数与参数量后，
     微调与上下文学习**泛化得差不多** ⇒ 想赢只能靠「契约大到给不进去」或成本。）

## 金标（⛔ 不由我判、⛔ 不由老师判）
`market_data.db::stocks` 自带的 `industry_sw_l3 / industry_sw_l2 / industry_sw_l1` 三列，同一个数据源给出。
⇒ 题面与金标**不可能自相矛盾**（这一条是 §19.2 / §24 那些事故的直接对症药）。
排除项（逐条给理由，⛔ 不静默丢）：
  · 父级为 `待分类` 的 —— 那不是申万一级，是数据质量缺口
  · 同一个三级名映射到**多个**一级名的（实测 5 个）—— 金标不唯一
  · `trivial = true`（三级名 == 一级名，或三级名以一级名开头）—— 这是白送，单列，⛔ 不进主分母

## 自证（准则 10：入口不成立也必须红）
① 正解绿 330/330 ② 填三级名必须红 330/330 ③ args 空必须红 ④ 换别的 L1 必须红
⑤ 换别的工具必须红 ⑥ `C4_full` 必须**逐题**含「三级名 → 一级名」那一行（证明对照真的给了答案）
⑦ `C0/C1/C2/C3` 必须**不含**任何一题的三级名（证明前四档真的没给答案）
"""
from __future__ import annotations

import collections
import hashlib
import json
import pathlib
import sqlite3
import sys
import time

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
sys.path.insert(0, str(ROOT))

from evals.run import _score_tool_call  # noqa: E402

DB = pathlib.Path(r"<EXCLUDED_DATA_ROOT>/database/market_data.db")
OUT = ROOT / "logs" / "tmp" / "_mc4" / "hard_ruler_v9_l3map"
RULE_SRC = ROOT / "logs" / "tmp" / "_mc4" / "_teacher_v3_rule.json"
TOOL = "get_industry_stocks"

PREAMBLE = (
    "你可以调用下列工具的一种，用 JSON 回答，格式："
    '{"tool": "<工具名>", "args": {...}}\n'
    "· get_industry_stocks(industry)：查询某申万一级行业的全部成分股\n"
    "· query_iwencai_stocks(query)：按自然语言条件选股\n"
)


def load_pairs() -> tuple[list[dict], dict]:
    c = sqlite3.connect(DB)
    cur = c.cursor()
    cur.execute(
        "SELECT industry_sw_l3, industry_sw_l2, industry_sw_l1, COUNT(*) FROM stocks "
        "WHERE industry_sw_l3 IS NOT NULL AND industry_sw_l3<>'' "
        "AND industry_sw_l1 IS NOT NULL AND industry_sw_l1<>'' "
        "GROUP BY 1,2,3"
    )
    rows = cur.fetchall()
    c.close()

    by_l3: dict[str, set] = collections.defaultdict(set)
    head: dict[str, tuple] = {}
    for l3, l2, l1, n in rows:
        by_l3[l3].add((l1, l2))
        # 取该三级名下股票数最多的那一条作为代表（仅在唯一父级时才用它）
        if l3 not in head or n > head[l3][3]:
            head[l3] = (l1, l2, l3, n)

    pairs, excluded = [], {"daifenlei": [], "ambiguous": [], "trivial": []}
    for l3 in sorted(by_l3):
        parents = by_l3[l3]
        real = sorted({(l1, l2) for l1, l2 in parents if l1 != "待分类"})
        if any(l1 == "待分类" for l1, _ in parents):
            excluded["daifenlei"].append(l3)
        if len(real) > 1:
            excluded["ambiguous"].append({"l3": l3, "parents": real})
            continue
        if not real:
            continue
        l1, l2 = real[0]
        trivial = (l3 == l1) or l3.startswith(l1)
        pairs.append({"l3": l3, "l1": l1, "l2": l2, "trivial": trivial})
        if trivial:
            excluded["trivial"].append(l3)
    return pairs, excluded


def split_of(idx: int) -> str:
    """确定性的 ev/ex 划分 —— 按 `id` 的 sha256 取模，⛔ 不是按顺序切（会取到字母表一段）。"""
    h = int(hashlib.sha256(("hr9l3_%03d" % idx).encode()).hexdigest()[:8], 16) % 8
    return "ev" if h < 3 else "ex"


def contract_blocks(pairs: list[dict]) -> dict[str, str]:
    rule = json.loads(RULE_SRC.read_text(encoding="utf-8"))["rule_block"]
    if len(rule) != 91:
        raise SystemExit("⛔ 规则块长度 %d ≠ 91 ⇒ 拒跑" % len(rule))
    l1s = sorted({p["l1"] for p in pairs})
    l2s = sorted({p["l2"] for p in pairs})
    l3rows = "\n".join("%s → %s" % (p["l3"], p["l1"]) for p in pairs)
    base = {
        "C0_bare": "",
        "C1_rule": "\n\n" + rule,
        "C2_l1": "\n\n" + rule + "\n申万一级行业名共 %d 个：%s" % (len(l1s), "、".join(l1s)),
        "C3_l1l2": "\n\n" + rule
        + "\n申万一级行业名共 %d 个：%s" % (len(l1s), "、".join(l1s))
        + "\n申万二级行业名共 %d 个：%s" % (len(l2s), "、".join(l2s)),
        "C4_full": "\n\n" + rule
        + "\n申万一级行业名共 %d 个：%s" % (len(l1s), "、".join(l1s))
        + "\n申万二级行业名共 %d 个：%s" % (len(l2s), "、".join(l2s))
        + "\n申万三级行业名 → 所属一级行业：\n" + l3rows,
    }
    # ⭐ C5 = **C3_l1l2 + 全部 ex 题的已解示例**（many-shot），⛔ 不含 C4 那张全表。
    #    理由：C4 已经**把每道题的答案逐行交出去了** ⇒「C4 + 示例」在信息上等于 C4，加了个空档。
    #    C5 才是一个真正不同的档：**用例子替代映射表**（这才是 2305.16938 的公平对照形态）。
    #    它在信息量上介于 C3 与 C4 之间 ⇒ 曲线从 C3→C5→C4 单调，能看出「例子能不能顶替表」。
    #    ⚠ C5 的分母**只算 split == 'ev' 的题**（那 200 条 ex 是提示里的示例，必须剔出去，否则是抄答案）。
    ex = [p for i, p in enumerate(pairs) if split_of(i) == "ex"]
    exrows = "\n".join("例：%s → %s" % (p["l3"], p["l1"]) for p in ex)
    base["C5_many_shot"] = base["C3_l1l2"] + "\n\n以下是 %d 个已解示例（三级名 → 一级名）：\n%s" % (len(ex), exrows)
    return base


def contract_blocks_meta(n_main: int) -> dict:
    """写进 MANIFEST 的逐档说明（⛔ 不复制契约正文，正文在 contracts.json）。"""
    return {
        "C0_bare": "只有题面，无任何契约 —— 纯先验",
        "C1_rule": "+ 91 字命名规则（与 v3 那次同一字节串）",
        "C2_l1": "+ 31 个申万一级名（词表，无映射）",
        "C3_l1l2": "+ 一级 + 二级名（层级词汇，无映射）",
        "C4_full": "⭐ 同信息对照：+ 三级→一级 完整映射表 = 把答案交到手里。⛔ 不是靶子",
        "C5_many_shot": "C3 + 200 条已解示例（例子替代映射表）。分母只算 split=='ev' 的题",
    }


def build(pairs: list[dict]) -> list[dict]:
    tasks = []
    for i, p in enumerate(pairs):
        tasks.append({
            "id": "hr9l3_%03d" % i,
            "type": "tool_call",
            "input": "%s\n\n用户问：「%s」这个细分行业的股票有哪些？" % (PREAMBLE, p["l3"]),
            "criteria": {"tool": TOOL, "args": {"industry": p["l1"]}},
            "slots": {"l3": p["l3"], "l2": p["l2"], "sw": p["l1"],
                      "trivial": p["trivial"], "split": split_of(i)},
            "pair": "P_l3map",
            "sub_axis": "l3_to_sw",
        })
    return tasks


def _resp(ind: str) -> dict:
    return {"tool": TOOL, "args": {"industry": ind}}


def selftest(tasks: list[dict], blocks: dict[str, str]) -> int:
    n = len(tasks)
    bad = 0
    print("① 正解绿                 %d/%d" % (sum(_score_tool_call(_resp(t["slots"]["sw"]), t["criteria"])[0] for t in tasks), n))
    bad += sum(_score_tool_call(_resp(t["slots"]["sw"]), t["criteria"])[0] for t in tasks) != n

    print("② 填三级名必须红         %d/%d" % (sum(not _score_tool_call(_resp(t["slots"]["l3"]), t["criteria"])[0] for t in tasks), n))
    bad += sum(not _score_tool_call(_resp(t["slots"]["l3"]), t["criteria"])[0] for t in tasks) != n

    print("③ args 空必须红          %d/%d" % (sum(not _score_tool_call({"tool": TOOL, "args": {}}, t["criteria"])[0] for t in tasks), n))
    bad += sum(not _score_tool_call({"tool": TOOL, "args": {}}, t["criteria"])[0] for t in tasks) != n

    sws = sorted({t["slots"]["sw"] for t in tasks})
    ok = 0
    for t in tasks:
        other = next(s for s in sws if s != t["slots"]["sw"])
        ok += not _score_tool_call(_resp(other), t["criteria"])[0]
    print("④ 换别的 L1 必须红       %d/%d" % (ok, n))
    bad += ok != n

    ok = sum(not _score_tool_call({"tool": "query_iwencai_stocks", "args": {"industry": t["slots"]["sw"]}},
                                  t["criteria"])[0] for t in tasks)
    print("⑤ 换别的工具必须红       %d/%d" % (ok, n))
    bad += ok != n

    full = blocks["C4_full"]
    ok = sum(1 for t in tasks if ("%s → %s" % (t["slots"]["l3"], t["slots"]["sw"])) in full)
    print("⑥ C4_full 含每题的答案行  %d/%d" % (ok, n))
    bad += ok != n

    ok = 0
    for k in ("C0_bare", "C1_rule", "C2_l1", "C3_l1l2"):
        blk = blocks[k]
        leak = sum(1 for t in tasks if t["slots"]["l3"] in blk)
        print("⑦ %-9s 泄漏三级名        %d/%d（必须 0）" % (k, leak, n))
        ok += leak
    bad += ok != 0

    # ⑧ C5 双夹逼（准则 05：单向断言对「放松」方向失明）
    c5 = blocks["C5_many_shot"]
    ex = [t for t in tasks if t["slots"]["split"] == "ex"]
    ev = [t for t in tasks if t["slots"]["split"] == "ev"]
    have = sum(1 for t in ex if ("%s → %s" % (t["slots"]["l3"], t["slots"]["sw"])) in c5)
    print("⑧a C5 含全部 ex 示例      %d/%d" % (have, len(ex)))
    bad += have != len(ex)
    leak = sum(1 for t in ev if ("%s → %s" % (t["slots"]["l3"], t["slots"]["sw"])) in c5)
    print("⑧b C5 泄漏 ev 答案行     %d/%d（必须 0）" % (leak, len(ev)))
    bad += leak != 0
    # ⑧c 反向：C5 ⛔ 不许含 C4 那张全表（否则 C5 退化回 C4，等于没加这一档）
    full_only = sum(1 for t in ev if ("%s → %s" % (t["slots"]["l3"], t["slots"]["sw"])) in blocks["C4_full"])
    print("⑧c C4 含全部 ev 答案行    %d/%d（对照，必须满）" % (full_only, len(ev)))
    bad += full_only != len(ev)
    return bad


def prune_leaks(pairs: list[dict]) -> tuple[list[dict], list[str]]:
    """把「三级名本身出现在 C0–C3 任何一档里」的题**整题删掉**（⛔ 不靠事后挑分母）。

    实测第一版：C3_l1l2 里泄漏 10 条 —— 因为有些三级名同时也是二级名（如「半导体」）。
    那 10 题在 C3 档就是白送。⇒ 只保留**五档一致干净的共同分母**，循环到稳定。
    """
    dropped: list[str] = []
    for _ in range(4):
        blocks = contract_blocks(pairs)
        leak = [p["l3"] for p in pairs if any(p["l3"] in blocks[k] for k in ("C0_bare", "C1_rule", "C2_l1", "C3_l1l2"))]
        if not leak:
            return pairs, dropped
        dropped += leak
        pairs = [p for p in pairs if p["l3"] not in set(leak)]
    raise SystemExit("⛔ 泄漏剔除 4 轮未收敛 ⇒ 设计有问题，不落盘")


def main() -> int:
    pairs, excluded = load_pairs()
    pairs, leaked_dropped = prune_leaks(pairs)
    if leaked_dropped:
        excluded["leaked_in_c0c3"] = leaked_dropped
    tasks = build(pairs)
    blocks = contract_blocks(pairs)
    assert len({t["slots"]["l3"] for t in tasks}) == len(tasks), "三级名必须互不相同"
    if selftest(tasks, blocks):
        print("⛔ 自证不全绿 ⇒ 不落盘")
        return 2

    OUT.mkdir(parents=True, exist_ok=True)
    p = OUT / "tasks.jsonl"
    p.write_text("\n".join(json.dumps(t, ensure_ascii=False) for t in tasks) + "\n", encoding="utf-8")
    sha = hashlib.sha256(p.read_bytes()).hexdigest()

    n_main = sum(1 for t in tasks if not t["slots"]["trivial"])
    (OUT / "MANIFEST.json").write_text(json.dumps({
        "n": len(tasks),
        "n_main": n_main,
        "n_trivial": len(tasks) - n_main,
        "sha256": sha,
        "built_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "source": "market_data.db::stocks 的 industry_sw_l1/l2/l3 三列（同一数据源）",
        "purpose": "契约规模阶梯：同一题集 × 6 档契约。问「把契约完整交给老师，它还会不会错」",
        "arms": ["C0_bare", "C1_rule", "C2_l1", "C3_l1l2", "C4_full", "C5_many_shot"],
        "arm_meta": contract_blocks_meta(n_main),
        "split": {
            "ev": sum(1 for t in tasks if t["slots"]["split"] == "ev"),
            "ex": sum(1 for t in tasks if t["slots"]["split"] == "ex"),
            "rule": "split_of(i) = sha256('hr9l3_%03d')[:8] % 8 < 3 ⇒ ev（约 3/8）；⛔ 不按顺序切",
            "用途": "C5 的提示里只能用 ex；C5 的分母只能是 ev。C0–C4 不吃这个划分（分母仍是全量）",
        },
        "C4_full_is_control_not_target": "C4 把三级→一级的答案本身交给老师，它是**同信息对照**，⛔ 不是靶子",
        "excluded": excluded,
        "not_independent": "⛔ 同一三级名不许加措辞变体充当新样本",
        "main_denominator": "n_main = 非 trivial 的题；trivial 单列，⛔ 不进主分母",
    }, ensure_ascii=False, indent=1), encoding="utf-8")

    (OUT / "contracts.json").write_text(json.dumps(
        {k: {"len": len(v), "sha256": hashlib.sha256(v.encode()).hexdigest(), "text": v}
         for k, v in blocks.items()}, ensure_ascii=False, indent=1), encoding="utf-8")

    print("\n落盘 %s（%d 题 / 主分母 %d / trivial %d）sha256=%s"
          % (p, len(tasks), n_main, len(tasks) - n_main, sha))
    for k, v in blocks.items():
        print("   %-9s %6d 字" % (k, len(v)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
