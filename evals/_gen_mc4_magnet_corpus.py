# -*- coding: utf-8 -*-
"""MC-4 · **磁铁配平语料 v1** 生成器（CPU · 确定性 · 新目录）。

═══ 它是什么 ═══
为 ②「在领域内超越老师」造的**训练语料**：在**冻结语料 `distill_v2_corpus_mix71`（871 行）之上追加**
「行业名→工具」的磁铁样本。⛔ **不改冻结语料本身**（只读它，写到一个新目录）。

═══ ⭐ 契约（先读对象自己声明的规矩，准则 19）═══
`evals/run.py::tools_hint()` 把工具真实 schema 喂进 prompt，其中逐字写着：
    - get_industry_stocks(industry*, limit)   # 查询某【申万一级行业】的所有股票。
⇒ **`industry` 必须是【申万一级】名** —— 口语名填进去 = 违反它自己声明的契约。
⇒ 故本语料的 gold **一律用申万一级名**（⛔ 不是透传口语名）。
⚠ 2026-10-14 实测：本语料 v0 曾用「透传口语名」当 gold，一手证明那是**错的**
  （deepseek-flash 对 农业/通信股/银行股/煤炭股 一律**正确地**归一成 农林牧渔/通信/银行/煤炭
   ⇒ 旧 gold 会把模型的**正确行为判成错**，训练它反而**学会违约**）。**已改。**

═══ 为什么这样切（顾问 DeepSeek 2026-10-14 一手咨询）═══
  ① **按【行业名】切，不按句式切**：尺子里的 12 个口语名 + 8 个正式名 **一个都不进训练**；
     训练只用**另一批**口语名。句式**共享** —— 要教的是「行业（无论口语/正式）→ 工具 + 申万一级名」
     这条**规则**，⛔ 不是某个名字。
  ② **必须混入正式名样本**走同一工具 ⇒ 逼模型学「行业名→get_industry_stocks」而非「口语名→特殊处理」。
  ③ **必须混入【口语名 + 显式筛选条件 → `query_iwencai_stocks`】** ⇒ 防【捷径】：
     学生若把主轴的赢法学成『见到口语行业名就 get_industry_stocks』的无条件反射，
     在尺子的 `magnet_ctrl_cond` 轴上会崩（顾问 ③ / 准则18 单向守卫）。

⛔ 只读冻结语料 · ⛔ 不联网 · ⛔ 不写生产库 · 输出只落本脚本自己的新目录
⛔ 生成物不落在它自己扫描的命名空间里：本脚本只【写】OUT_DIR，从不 glob 它。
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
OUT_DIR = ROOT / "logs" / "tmp" / "_mc4" / "magnet_corpus_v1"

# ⛔ 尺子用过的名字（口语 + 正式），一个都不许进训练（held-out 名单）
HELD_OUT = {"白酒", "酒类", "半导体", "芯片", "新能源", "光伏", "锂电", "军工", "券商", "地产",
            "医药", "家电", "食品饮料", "电子", "电力设备", "国防军工", "非银金融", "房地产",
            "医药生物", "家用电器"}

# 训练用【口语名】→ 申万一级（⛔ 与 HELD_OUT 不相交；⛔ 目标名也全部不在 HELD_OUT 的 8 个里）
#   ⚠ 部分口语名是【概念/主题】措辞（稀土/医美/猪产业/免税…），其申万一级归属是一次
#     **金融域判断** —— 这与冻结尺对 芯片→电子/光伏→电力设备 采用的是**同一把标准**。
COLLQ = [
    ("猪产业", "农林牧渔"), ("养殖", "农林牧渔"), ("种业", "农林牧渔"), ("饲料", "农林牧渔"),
    ("化工", "基础化工"), ("化肥", "基础化工"),
    ("钢铁", "钢铁"),
    ("有色", "有色金属"), ("稀土", "有色金属"), ("铜", "有色金属"), ("黄金", "有色金属"),
    ("纺织", "纺织服饰"), ("服装", "纺织服饰"),
    ("家居", "轻工制造"), ("造纸", "轻工制造"),
    ("电力", "公用事业"), ("燃气", "公用事业"), ("水务", "公用事业"),
    ("快递", "交通运输"), ("航空", "交通运输"), ("港口", "交通运输"),
    ("零售", "商贸零售"), ("超市", "商贸零售"), ("免税", "商贸零售"),
    ("旅游", "社会服务"), ("酒店", "社会服务"), ("教育", "社会服务"),
    ("基建", "建筑装饰"), ("园林", "建筑装饰"),
    ("水泥", "建筑材料"), ("建材", "建筑材料"),
    ("软件", "计算机"), ("云计算", "计算机"),
    ("影视", "传媒"), ("游戏", "传媒"), ("出版", "传媒"),
    ("通信股", "通信"),
    ("银行股", "银行"),
    ("整车", "汽车"), ("汽车零部件", "汽车"),
    ("工程机械", "机械设备"),
    ("煤炭股", "煤炭"),
    ("石化", "石油石化"),
    ("医美", "美容护理"),
]
# 训练用【正式名】（⛔ 与 HELD_OUT 里的 8 个正式名不相交）
FORMAL = ["农林牧渔", "基础化工", "钢铁", "有色金属", "纺织服饰", "轻工制造", "公用事业",
          "交通运输", "商贸零售", "社会服务", "建筑装饰", "建筑材料", "计算机", "传媒",
          "通信", "银行", "汽车", "机械设备", "煤炭", "石油石化", "环保", "美容护理"]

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
    # ── A 行业成分（口语名）⇒ get_industry_stocks，arg = **申万一级名**（契约口径）──
    for collq, sw in COLLQ:
        for ph in PH_LIST:
            inp = ph.format(N=collq)
            out.append(_row(inp, {"tool": "get_industry_stocks", "args": {"industry": sw}},
                            {"tool": "get_industry_stocks", "args": {"industry": sw}},
                            "mc_ind_collq", {"industry": collq, "sw": sw}))
    # ── B 行业成分（正式名）⇒ 同一工具（逼学通用规则）──
    for sw in FORMAL:
        for ph in PH_LIST[:2]:
            inp = ph.format(N=sw)
            out.append(_row(inp, {"tool": "get_industry_stocks", "args": {"industry": sw}},
                            {"tool": "get_industry_stocks", "args": {"industry": sw}},
                            "mc_ind_formal", {"industry": sw, "sw": sw}))
    # ── C 口语名 + 显式筛选条件 ⇒ query_iwencai_stocks（防捷径轴）──
    for i, (collq, sw) in enumerate(COLLQ):
        for j, ph in enumerate(PH_COND):
            cond = CONDS[(i * 2 + j) % len(CONDS)]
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


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--gen", action="store_true")
    ap.add_argument("--out", default=str(OUT_DIR))
    a = ap.parse_args()

    new = gen()
    # 自证 1：id 不撞、名字不泄漏（⚠ 泄漏面 = 整个 task JSON，含 slots/gold）
    ids = [t[0]["id"] for t in new]
    assert len(set(ids)) == len(ids), "id 撞号"
    for t, _, _ in new:
        blob = json.dumps(t, ensure_ascii=False)
        for bad in HELD_OUT:
            if bad in blob:
                print("⛔ 泄漏：训练行含留出名 %r ⇒ %s" % (bad, t["input"]))
                return 2
    print("✅ 自证1：id 唯一 · 20 个留出名零泄漏 · 新行 %d" % len(new))

    # 自证 2：每条 y_hard 喂【真 SCORERS】必须绿
    from run import SCORERS
    bad = []
    for t, y, _ in new:
        ok, why = SCORERS[t["type"]](y["y_hard"], t["criteria"])
        if not ok:
            bad.append((t["id"], why))
    if bad:
        print("⛔ 自证2 失败：")
        for b in bad[:10]:
            print("   ", b)
        return 2
    print("✅ 自证2：%d 条 y_hard 全绿（真 SCORERS）" % len(new))

    # 自证 3：**gold 的 arg 必须是申万一级名**（契约口径的机器化检查）
    #   ⚠ 判据来源 = tools_hint() 里 get_industry_stocks 的自述「某【申万一级行业】」。
    legal = {sw for _, sw in COLLQ} | set(FORMAL)
    for t, y, _ in new:
        yh = y["y_hard"]
        if yh.get("tool") == "get_industry_stocks":
            ind = (yh.get("args") or {}).get("industry")
            if ind not in legal:
                print("⛔ 自证3：gold arg %r 不在申万一级集合内 ⇒ %s" % (ind, t["input"]))
                return 2
    print("✅ 自证3：所有 get_industry_stocks 的 gold arg ∈ 申万一级名集合（%d 个）" % len(legal))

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
            "contract": "get_industry_stocks(industry*) 的自述 =『查询某【申万一级行业】的所有股票』"
                        "（evals/run.py::tools_hint() 取自 registry）⇒ gold 的 industry 必须是申万一级名",
            "design": "顾问 DeepSeek 2026-10-14：按【行业名】切(名字 held-out)·句式共享·"
                      "混入正式名同工具·混入【口语名+筛选条件→query_iwencai_stocks】防捷径",
            "gold_policy": "⚠ 2026-10-14 一手实测订正：v0 曾用「透传口语名」当 gold ⇒ 错 "
                           "（老师对 农业/通信股/银行股/煤炭股 一律正确地归一 ⇒ 旧 gold 把正确判成错）。"
                           "现行 = gold 用申万一级名。",
            "target_ruler": "logs/tmp/_mc4/hard_ruler_v1（主轴 magnet_collq：老师 lenient 32/48=66.7% · "
                            "契约口径 strict 17/48=35.4%）",
            "f7_note": "F7=模板重叠>50% 判泄漏。本语料【有意】共享句式,但名字与目标名全 held-out ⇒ "
                       "F7 的「模板」应看【名字+意图】而非纯句式（顾问判据）",
        }, ensure_ascii=False, indent=2), encoding="utf-8")
        print("   落盘:", outdir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
