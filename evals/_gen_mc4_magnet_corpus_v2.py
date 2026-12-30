# -*- coding: utf-8 -*-
"""MC-4 · **磁铁配平语料 v2**（全 31 申万一级覆盖）生成器（CPU · 确定性 · 新目录）。

═══ 它是什么 · 为什么有 v2（读它自己的规矩，准则 19）═══
v1（`_gen_mc4_magnet_corpus.py` → `magnet_corpus_v1`）只教了 **22 个**申万一级标签；
尺子考的 8 个标签（食品饮料/电子/电力设备/非银金融/家用电器/国防军工/房地产/医药生物）
在训练里**一个别名都没有** ⇒ 学生只能靠「语形迁移」碰运气。
一手实测（2026-10-15/16）：v1 语料**确实教会了契约技能**（strict 从底模 1/48 → magnet 20/48，
**且 20 > 老师 17**），但冻结判据 A 走的是 **lenient** 口径（接受口语名回显）⇒ 判 LOSE。
⇒ v2 的动作：**把 8 个目标标签的【别名】也教进去**（用【别的】口语名），
   使测试尺上的 18 个口语名成为**真正 held-out 的别名泛化**测试，⛔ 不是「碰巧见过这个标签」。

═══ ⭐ 契约（先读对象自己声明的规矩 —— `evals/run.py::tools_hint()`）═══
    - get_industry_stocks(industry*, limit)   # 查询某【申万一级行业】的所有股票。
⇒ gold 的 `industry` **一律用申万一级名**（⛔ 不是透传口语名）。

═══ 与 v1 的【唯一】差异 ═══
  · v1: 44 个口语名（含 22 目标名）· 22 个正式名 · 目标 8 标签**零训练别名**
  · v2: 70 个口语名（**含 8 目标标签的各 3 个别名**）· **31 个**正式名（全标签透传）·
        目标 8 标签**各有 3 个训练别名**，而尺子的 18 个名**仍然一个不教**
  · ⛔ 句式、混入正式名、混入【口语名+筛选条件→query_iwencai_stocks】（防捷径）**全部保留**
  · ⛔ 冻结语料 `distill_v2_corpus_mix71`（871 行）**逐行原样复制**，⛔ 不改它本身

⛔ 只读冻结语料 · ⛔ 不联网 · ⛔ 不写生产库 · 输出只落本脚本自己的新目录
⛔ 生成物【不落在它自己扫描的命名空间里】：本脚本只【写】OUT_DIR，从不 glob 它。
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
from run import build_prompt  # noqa: E402

FROZEN = ROOT / "logs" / "tmp" / "_mc4" / "distill_v2_corpus_mix71"
OUT_DIR = ROOT / "logs" / "tmp" / "_mc4" / "magnet_corpus_v2"

# ⛔ 尺子（`hard_ruler_v2`）用的 18 个口语名 —— 一个都不许进训练
HELD_OUT = {"白酒", "酒类", "半导体", "芯片", "面板", "新能源", "光伏", "锂电", "电池",
            "军工", "券商", "保险", "地产", "医药", "中药", "家电", "电商", "信创"}

# 8 个【目标标签】的训练口语别名（⛔ 与 HELD_OUT 不相交；用【别的】词教同一个标签）
TARGET8 = {
    "食品饮料": ["饮料", "乳制品", "调味品"],
    "电子":     ["集成电路", "消费电子", "PCB"],
    "电力设备": ["风电", "储能", "电网"],
    "非银金融": ["信托", "期货", "多元金融"],
    "家用电器": ["厨电", "白电", "黑电"],
    "国防军工": ["航天", "船舶", "兵器"],
    "房地产":   ["物业", "园区", "保障房"],
    "医药生物": ["生物制品", "医疗器械", "CXO"],
}
# 其余 23 个标签的训练口语别名（沿用 v1 的 44 个 + 补 环保/综合 使覆盖达 31）
OTHER = {
    "农林牧渔": ["猪产业", "养殖", "种业", "饲料"],
    "基础化工": ["化工", "化肥"],
    "钢铁":     ["钢铁"],
    "有色金属": ["有色", "稀土", "铜", "黄金"],
    "纺织服饰": ["纺织", "服装"],
    "轻工制造": ["家居", "造纸"],
    "公用事业": ["电力", "燃气", "水务"],
    "交通运输": ["快递", "航空", "港口"],
    "商贸零售": ["零售", "超市", "免税"],
    "社会服务": ["旅游", "酒店", "教育"],
    "建筑装饰": ["基建", "园林"],
    "建筑材料": ["水泥", "建材"],
    "计算机":   ["软件", "云计算"],
    "传媒":     ["影视", "游戏", "出版"],
    "通信":     ["通信股"],
    "银行":     ["银行股"],
    "汽车":     ["整车", "汽车零部件"],
    "机械设备": ["工程机械"],
    "煤炭":     ["煤炭股"],
    "石油石化": ["石化"],
    "美容护理": ["医美"],
    "环保":     ["污水", "固废", "环卫"],
    "综合":     ["综合类"],
}
CONDS = ["市盈率低于 30", "连续三年 ROE 大于 15%", "破净", "主力资金净流入为正",
         "股息率大于 5%", "机构持股比例上升", "近一个月涨幅超过 20%", "研发费用率大于 10%"]

PH_LIST = ["{N}行业有哪些股票？", "列出{N}行业的所有成分股。", "{N}这个行业包含哪些标的？",
           "{N}行业下的所有个股。"]
PH_COND = ["{N}行业里{COND}的股票有哪些？", "帮我筛出{N}板块中{COND}的个股。"]
PH_GEN = ["筛出{COND}的股票。", "用问财找出{COND}的个股。"]

_CTR = {"mc": 0}


def _row(inp: str, crit: dict, y: dict, skel: str, slots: dict) -> tuple[dict, dict, dict]:
    _CTR["mc"] += 1
    tid = "mc_%04d" % _CTR["mc"]
    task = {"id": tid, "type": "tool_call", "input": inp, "criteria": crit,
            "skeleton_id": skel, "slots": slots}
    return task, {"id": tid, "y_hard": y}, {"id": tid, "prompt": build_prompt(task)}


def gen() -> list[tuple[dict, dict, dict]]:
    out = []
    ALL_FORMAL = sorted(set(TARGET8) | set(OTHER))          # 31 个申万一级名
    # ── A 行业成分（口语名）⇒ get_industry_stocks，arg = 申万一级名（契约口径）──
    #    ⭐ 8 个【目标标签】的别名走 4 句式（这是本语料的承重面）；其余别名走 2 句式
    for sw, aliases in TARGET8.items():
        for collq in aliases:
            for ph in PH_LIST:
                inp = ph.format(N=collq)
                out.append(_row(inp, {"tool": "get_industry_stocks", "args": {"industry": sw}},
                                {"tool": "get_industry_stocks", "args": {"industry": sw}},
                                "mc_ind_collq_target", {"industry": collq, "sw": sw}))
    for sw, aliases in OTHER.items():
        for collq in aliases:
            for ph in PH_LIST[:2]:
                inp = ph.format(N=collq)
                out.append(_row(inp, {"tool": "get_industry_stocks", "args": {"industry": sw}},
                                {"tool": "get_industry_stocks", "args": {"industry": sw}},
                                "mc_ind_collq", {"industry": collq, "sw": sw}))
    # ── B 行业成分（正式名）⇒ 同一工具（逼学通用规则 · 现覆盖全部 31 个标签）──
    for sw in ALL_FORMAL:
        for ph in PH_LIST[:2]:
            inp = ph.format(N=sw)
            out.append(_row(inp, {"tool": "get_industry_stocks", "args": {"industry": sw}},
                            {"tool": "get_industry_stocks", "args": {"industry": sw}},
                            "mc_ind_formal", {"industry": sw, "sw": sw}))
    # ── C 口语名 + 显式筛选条件 ⇒ query_iwencai_stocks（防捷径轴 · ⭐ 覆盖 8 目标标签）──
    ci = 0
    for sw, aliases in TARGET8.items():
        for collq in aliases:
            for j, ph in enumerate(PH_COND):
                cond = CONDS[(ci * 2 + j) % len(CONDS)]
                inp = ph.format(N=collq, COND=cond)
                q = "%s行业 %s" % (collq, cond)
                out.append(_row(inp, {"tool": "query_iwencai_stocks"},
                                {"tool": "query_iwencai_stocks", "args": {"query": q}},
                                "mc_screen_collq", {"industry": collq, "cond": cond}))
            ci += 1
    # ── C2 其余标签口语名 + 条件（v1 同形，扩到 OTHER）──
    for i, (sw, aliases) in enumerate(OTHER.items()):
        collq = aliases[0]
        cond = CONDS[(i * 2) % len(CONDS)]
        ph = PH_COND[i % len(PH_COND)]
        inp = ph.format(N=collq, COND=cond)
        q = "%s行业 %s" % (collq, cond)
        out.append(_row(inp, {"tool": "query_iwencai_stocks"},
                        {"tool": "query_iwencai_stocks", "args": {"query": q}},
                        "mc_screen_collq", {"industry": collq, "cond": cond}))
    # ── D 一般筛选（无行业）⇒ query_iwencai_stocks ──
    for ph in PH_GEN:
        for cond in CONDS:
            inp = ph.format(COND=cond)
            out.append(_row(inp, {"tool": "query_iwencai_stocks"},
                            {"tool": "query_iwencai_stocks", "args": {"query": cond}},
                            "mc_screen_gen", {"cond": cond}))
    return out


def _mask_official(s: str, official: list[str]) -> str:
    """把【申万一级正式名】从字符串里抹掉（⛔ 除它之外的口语名不许被掩盖）。"""
    for o in sorted(official, key=len, reverse=True):
        s = s.replace(o, "«»")
    return s


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--gen", action="store_true")
    ap.add_argument("--out", default=str(OUT_DIR))
    a = ap.parse_args()

    official = sorted(set(TARGET8) | set(OTHER))
    new = gen()
    # 自证 1：id 不撞
    ids = [t[0]["id"] for t in new]
    assert len(set(ids)) == len(ids), "id 撞号"
    # 自证 2：**留出口语名零泄漏** —— 先把【正式名】抹掉再查（否则「家电」会被「家用电器」误报）
    for t, _, _ in new:
        blob = _mask_official(json.dumps(t, ensure_ascii=False), official)
        for bad in HELD_OUT:
            if bad in blob:
                print("⛔ 泄漏：训练行含留出名 %r ⇒ %s" % (bad, t["input"]))
                return 2
    print("✅ 自证1/2：id 唯一 · %d 个留出口语名零泄漏（已抹正式名后查）· 新行 %d"
          % (len(HELD_OUT), len(new)))

    # 自证 3：每条 y_hard 喂【真 SCORERS】必须绿
    from run import SCORERS
    bad = []
    for t, y, _ in new:
        ok, why = SCORERS[t["type"]](y["y_hard"], t["criteria"])
        if not ok:
            bad.append((t["id"], why))
    if bad:
        print("⛔ 自证3 失败：")
        for b in bad[:10]:
            print("   ", b)
        return 2
    print("✅ 自证3：%d 条 y_hard 全绿（真 SCORERS）" % len(new))

    # 自证 4：gold 的 arg 必须是申万一级名（契约口径的机器化检查）
    legal = set(official)
    for t, y, _ in new:
        yh = y["y_hard"]
        if yh.get("tool") == "get_industry_stocks":
            ind = (yh.get("args") or {}).get("industry")
            if ind not in legal:
                print("⛔ 自证4：gold arg %r 不在申万一级集合内 ⇒ %s" % (ind, t["input"]))
                return 2
    print("✅ 自证4：所有 get_industry_stocks 的 gold arg ∈ 申万一级名集合（%d 个）" % len(legal))

    # 自证 5：训练口语别名 ∩ 留出口语名 = ∅（硬断言）
    train_aliases = {n for al in TARGET8.values() for n in al} | {n for al in OTHER.values() for n in al}
    inter = train_aliases & HELD_OUT
    if inter:
        print("⛔ 自证5：训练别名与留出名相交 ⇒ %s" % sorted(inter))
        return 2
    print("✅ 自证5：%d 个训练口语别名 ∩ %d 个留出名 = ∅ · 覆盖 %d 个申万一级标签"
          % (len(train_aliases), len(HELD_OUT), len(official)))

    ft = [json.loads(l) for l in (FROZEN / "tasks.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    fy = [json.loads(l) for l in (FROZEN / "y_hard.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    fp = [json.loads(l) for l in (FROZEN / "train_prompts.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    print("   冻结语料 %d 行 + 新磁铁 %d 行 = %d（新占 %.1f%%）"
          % (len(ft), len(new), len(ft) + len(new), 100.0 * len(new) / (len(ft) + len(new))))
    if a.gen:
        outdir = pathlib.Path(a.out)
        outdir.mkdir(parents=True, exist_ok=True)
        for name, rows in (("tasks.jsonl", ft + [t[0] for t in new]),
                           ("y_hard.jsonl", fy + [t[1] for t in new]),
                           ("train_prompts.jsonl", fp + [t[2] for t in new])):
            with open(outdir / name, "w", encoding="utf-8") as f:
                for r in rows:
                    f.write(json.dumps(r, ensure_ascii=False) + "\n")
        (outdir / "META.json").write_text(json.dumps({
            "n_total": len(ft) + len(new), "n_new_magnet": len(new), "n_frozen_copied": len(ft),
            "frozen_src": str(FROZEN.relative_to(ROOT)).replace("\\", "/"),
            "held_out_names": sorted(HELD_OUT),
            "n_labels_covered": len(official), "labels": official,
            "contract": "get_industry_stocks(industry*) 的自述 =『查询某【申万一级行业】的所有股票』"
                        "（evals/run.py::tools_hint() 取自 registry）⇒ gold 的 industry 必须是申万一级名",
            "design": "v2 = v1 + 8 个目标标签各 3 个【训练别名】+ 全 31 标签正式名透传；"
                      "尺度上的 18 个口语名仍一个不教 ⇒ 测的是【别名泛化】⛔ 不是碰运气",
            "v1_vs_v2": "v1 目标 8 标签零训练别名(22/31 覆盖)；v2 全 31 标签覆盖且目标标签用【别的】口语名教",
            "target_ruler": "logs/tmp/_mc4/hard_ruler_v2（主判 sub_axis=contract_collq · args_any=[{申万一级名}]）",
        }, ensure_ascii=False, indent=2), encoding="utf-8")
        print("   落盘:", outdir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
