# -*- coding: utf-8 -*-
"""MC-4 · 硬尺 v3 = **magnet_collq 240 题 / 16 簇**（CPU · 确定性 · 新目录）。

═══ 它是什么（用户 2026-10-17 裁决 item 14 的落地）═══
「先花 CPU 造 240 题 / ≥16 簇的 magnet_collq 尺并预注册冻结，再开四臂 GPU 运行。」

⭐ **它不是主出口的尺**：主出口（trend 4! 置换 ∧ 16 簇符号翻转 ∧ 6/6 同向）继续用
`hard_ruler_v1` 的 48 题 / 8 簇（`four_arm_verdict.py` 的 `RULER`，一字不改）。
本尺**只**给 **δ 三支**（次出口 `Δ(A3−A0)` / OT 等价 / LOSE−Δ）当仪器 ——
因为 `MDE(48)=0.330 > δ=0.15` 而 `MDE(240)=0.1477 ≤ δ`（G8，算自
`a5_llm_instantiation.py` 的 `Z_SUM_AEFF / PI_MAX`）。

═══ 构造（⛔ 先写死，再生成）═══
  · **16 簇** = 16 个申万一级行业；每簇**恰好 15 题** ⇒ **240 题**。
  · 前 8 簇 = `hard_ruler_v1` 已有的 8 簇（沿用其 **held-out 口语名**，与 v1/v2 语料零暴露）；
    后 8 簇 = **新簇**，各配一个【训练语料里一次都没出现过】的口语名（见 §LEAK，生成时当场断言）。
  · 每簇 1 个口语名 × **15 个不同句式**（前 4 个 = v1 的 4 句式，后 11 个为新句式）。
    ⇒ 与训练语料的**句式重叠 4/15 = 26.7% < 50%**（F7 不触发）。
  · 每题：`gold_tool=get_industry_stocks`；`criteria.args_any=[{口语名},{申万一级名}]`
    （= 与 v1 同一读法：lenient 接受回显；**strict 口径另按 `slots.sw` 判**）。
  · ⛔ **不造 formal_twin / 捷径轴**：本尺只作 δ 仪器；轴合法性沿用 v1/v2（⛔ 不在本件重复论证）。

═══ 自证（准则 10：拿**已知坏**样本喂一遍，它必须红）═══
  `--selftest` 跑 5 条已知坏：
    ① 重复 id ② 15 簇（下界不足）③ 某簇 14 题 ④ 口语名落回训练语料（用真实训练别名「软件」）
    ⑤ 句式重叠 >50%（8 个训练句式）
  并跑 1 条**已知该绿**（真构造）⇒ 全部按预期红/绿，否则 rc=2。

⛔ 只读冻结语料（v2 META + 三份 jsonl）· ⛔ 不联网 · ⛔ 不写生产库 · ⛔ 不碰冻结件
⛔ 输出只落本脚本自己的 `OUT_DIR`；本脚本**从不 glob** `OUT_DIR`（准则 31）。
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
from run import build_prompt  # noqa: E402

SEED = 20261017
OUT_DIR = ROOT / "logs" / "tmp" / "_mc4" / "hard_ruler_v3"
CORPUS_V2 = ROOT / "logs" / "tmp" / "_mc4" / "magnet_corpus_v2"

N_CLUSTERS = 16
PER_CLUSTER = 15
N_ITEMS = N_CLUSTERS * PER_CLUSTER          # 240

# ── 契约补件：与 v1 逐字相同（同一份 prompt 契约，⛔ 不换一套）────────────────
PREFIX = ("[契约补充] 参数表里 `*` = 必填；⚠ 但**用户请求中显式给出了取值的可选参数也必须传入**"
          "（如「最近 N 天」→ days=N、「给我 N 只」→ limit=N），⛔ 不要因为它是可选的就忽略。\n\n")
EXCL_LIST = ("问『某行业有哪些股票』= 要该行业成分股**全集** ⇒ `get_industry_stocks`"
             "（描述逐字『查询某申万一级行业的所有股票』）；`query_iwencai_stocks` 是『按**自然语言条件**选股』，"
             "需要一个**筛选条件**，不是列全集 ⇒ 竞争工具错在『没有筛选条件可筛』。")

# ── 16 簇：(申万一级名, 口语名, 来源标签) ────────────────────────────────────
#   前 8 = v1 的 8 簇（口语名 = v1 用过的 held-out 名）
#   后 8 = 新簇（口语名在 v2 训练语料三份件里 **0 次出现** —— 生成时当场断言）
CLUSTERS = [
    ("食品饮料", "白酒", "v1-heldout"),
    ("电子", "半导体", "v1-heldout"),
    ("电力设备", "光伏", "v1-heldout"),
    ("国防军工", "军工", "v1-heldout"),
    ("非银金融", "券商", "v1-heldout"),
    ("房地产", "地产", "v1-heldout"),
    ("医药生物", "医药", "v1-heldout"),
    ("家用电器", "家电", "v1-heldout"),
    ("有色金属", "锂矿", "v3-new"),
    ("建筑材料", "玻璃", "v3-new"),
    ("机械设备", "机床", "v3-new"),
    ("煤炭", "动力煤", "v3-new"),
    ("交通运输", "物流", "v3-new"),
    ("社会服务", "餐饮", "v3-new"),
    ("商贸零售", "百货", "v3-new"),
    ("轻工制造", "包装", "v3-new"),
]

# ── 15 句式（前 4 = v1 的 ph1；后 11 新写，且**不是**训练语料的 4 个句式）────
PHRASES = [
    "{N}行业有哪些股票？",
    "列出{N}行业的所有成分股。",
    "{N}这个行业包含哪些标的？",
    "{N}行业下的所有个股。",
    "帮我把{N}板块的成分股都列出来。",
    "{N}行业一共有哪些上市公司？",
    "看看{N}行业都有哪些股票。",
    "给我一份{N}行业全部股票的清单。",
    "现在{N}行业里面有哪些标的？",
    "把{N}行业的股票全名单给我。",
    "{N}行业的成分股名单。",
    "我想了解{N}行业包括哪些股票。",
    "{N}板块下所有的股票有哪些？",
    "请列出属于{N}行业的所有公司。",
    "{N}行业里所有的上市公司都是哪些？",
]

# ⚠ 训练语料自己用过的句式（用于 F7 句式重叠率 —— 生成时**当场从语料抽**，不靠这里手写）
TRAIN_PHRASES_KNOWN = [
    "{N}行业有哪些股票？",
    "列出{N}行业的所有成分股。",
    "列出『{N}』行业的全部成分股。",
    "{N}这个行业包含哪些标的？",
    "{N}行业下的所有个股。",
]

NAME_TOKENS = None    # 由 _name_tokens() 从 v2 META 读（31 正式名 + 全部训练别名 + 本尺口语名）


class RulerInvalid(Exception):
    pass


# ══════════════════════════════ 语料侧读数（只读）
def corpus_paths():
    return [CORPUS_V2 / "tasks.jsonl", CORPUS_V2 / "y_hard.jsonl",
            CORPUS_V2 / "train_prompts.jsonl"]


def corpus_texts() -> list[str]:
    out = []
    for p in corpus_paths():
        if not p.exists():
            raise RulerInvalid("缺语料件（⛔ 泄漏审计做不了）：%s" % p)
        out.append(p.read_bytes().decode("utf-8"))
    return out


def official_labels() -> set[str]:
    p = CORPUS_V2 / "META.json"
    if not p.exists():
        raise RulerInvalid("缺 %s（⛔ 拿不到 31 个申万一级名）" % p)
    d = json.loads(p.read_text(encoding="utf-8"))
    labs = set(d.get("labels") or [])
    if len(labs) < 31:
        raise RulerInvalid("v2 META 的 labels 只有 %d 个（<31）" % len(labs))
    return labs


def _name_tokens() -> list[str]:
    """所有可能出现在句式里的行业名（⛔ 按【长度降序】替换，否则「新能源」会先被「能源」吃掉）。"""
    global NAME_TOKENS
    if NAME_TOKENS is not None:
        return NAME_TOKENS
    toks = set(official_labels())
    toks |= {c for c, _, _ in CLUSTERS}
    # 训练别名：从语料里抽（口径 = 出现在 get_industry_stocks 题的 args_any 里的非正式名）
    for line in corpus_paths()[0].read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        r = json.loads(line)
        if r.get("type") != "tool_call":
            continue
        c = r.get("criteria") or {}
        if c.get("tool") != "get_industry_stocks":
            continue
        for a in (c.get("args_any") or [c.get("args") or {}]):
            if isinstance(a, dict) and isinstance(a.get("industry"), str):
                toks.add(a["industry"])
        # ⚠ 实测（2026-10-17）：训练别名的题是 `criteria.args={正式名}` 而
        #   口语名只活在 `slots.industry` 里（如 饮料/软件/风电…）⇒ 只读 args_any 会**漏掉**
        #   这些 token，使句式归一化不足、F7 重叠率被**系统性低估**（2/15 而非 4/15）。
        sl = r.get("slots") or {}
        for k in ("industry", "sw"):
            if isinstance(sl.get(k), str):
                toks.add(sl[k])
        # ⛔ 不要「从题面里 行业/板块 之前的那一段」抽名字当兜底（2026-10-17 实测已删）：
        #   那样会抽出「列出食品饮料」「列出『食品饮料』」这类**把动词一起吞进去**的假 token，
        #   归一化时先把「列出」吃掉 ⇒ 真句式 `列出{N}行业的所有成分股。` 变成
        #   `{N}行业的所有成分股。` ⇒ F7 重叠率被**系统性低估**（4/15 算成 3/15）。
        #   ⚠ 少算重叠 = 泄漏方向的失明，比多算更危险。上面 slots/args_any 两条已覆盖全部别名。
    NAME_TOKENS = sorted(toks, key=len, reverse=True)
    return NAME_TOKENS


def normalize_phrase(s: str) -> str:
    """把输入里的行业名抹成 `{N}`，用于**句式**比较（⛔ 不比较名字）。"""
    for t in _name_tokens():
        s = s.replace(t, "{N}")
    return s


def training_phrase_set() -> set[str]:
    """训练语料里**所有** get_industry_stocks 题的句式（归一化后）。"""
    out = set()
    for line in corpus_paths()[0].read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        r = json.loads(line)
        if r.get("type") != "tool_call":
            continue
        c = r.get("criteria") or {}
        if c.get("tool") != "get_industry_stocks":
            continue
        s = (r.get("input") or "")
        if s.startswith(PREFIX):              # 训练语料没有 PREFIX；稳妥起见
            s = s[len(PREFIX):]
        out.add(normalize_phrase(s))
    return out


# ══════════════════════════════ 构造
def build_items(clusters=None, phrases=None) -> list[dict]:
    clusters = CLUSTERS if clusters is None else clusters
    phrases = PHRASES if phrases is None else phrases
    out = []
    k = 0
    for ci, (sw, collq, src) in enumerate(clusters):
        for pi, ph in enumerate(phrases):
            k += 1
            out.append({
                "id": "hr3_tc_%04d" % k,
                "type": "tool_call",
                "input": PREFIX + ph.format(N=collq),
                "criteria": {"tool": "get_industry_stocks",
                             "args_any": [{"industry": collq}, {"industry": sw}]},
                "skeleton_id": "t_ind_list_collq_p%02d" % (pi + 1),
                "slots": {"industry": collq, "sw": sw, "phrase": "p%02d" % (pi + 1),
                          "cluster_src": src},
                "pair": "P1_行业成分",
                "gold_tool": "get_industry_stocks",
                "distractor_tool": "query_iwencai_stocks",
                "exclusion_rule": EXCL_LIST,
                "sub_axis": "magnet_collq",
            })
    return out


# ══════════════════════════════ 校验（可以喂坏样本）
def validate(items: list[dict], *, clusters=None, phrases=None,
             corpus: list[str] | None = None) -> list[str]:
    """返回**失败原因列表**（空 = 通过）。⚠ 每条失败都写清「哪个下界/哪条断言」。"""
    clusters = CLUSTERS if clusters is None else clusters
    phrases = PHRASES if phrases is None else phrases
    errs: list[str] = []
    n_exp = len(clusters) * len(phrases)

    # ① 计数（下界 + 分母都打出来）
    if len(items) != n_exp:
        errs.append("题数 %d ≠ 期望 %d" % (len(items), n_exp))
    if len(clusters) < N_CLUSTERS:
        errs.append("簇数 %d < 下界 %d（1/2^%d 需 ≥ α 判定）"
                    % (len(clusters), N_CLUSTERS, N_CLUSTERS))
    if len(items) != N_ITEMS:
        errs.append("题数 %d ≠ 规格 %d" % (len(items), N_ITEMS))

    # ② 簇结构：每簇恰好 PER_CLUSTER 题
    per = {}
    for r in items:
        sw = ((r.get("slots") or {}).get("sw"))
        per[sw] = per.get(sw, 0) + 1
    for sw, _c, _s in clusters:
        if per.get(sw, 0) != PER_CLUSTER:
            errs.append("簇 %s 题数 %d ≠ %d" % (sw, per.get(sw, 0), PER_CLUSTER))

    # ③ id / input 唯一
    ids = [r["id"] for r in items]
    if len(ids) != len(set(ids)):
        dup = sorted({i for i in ids if ids.count(i) > 1})
        errs.append("重复 id：%s" % dup[:5])
    ins = [r["input"] for r in items]
    if len(ins) != len(set(ins)):
        errs.append("重复 input %d 条" % (len(ins) - len(set(ins))))

    # ④ 正式名 ∈ 31 个申万一级
    labs = official_labels()
    for sw, _c, _s in clusters:
        if sw not in labs:
            errs.append("正式名 %s 不在 v2 META 的 31 个 label 里" % sw)

    # ⑤ 泄漏：口语名在三份语料里必须 **0 次**
    texts = corpus if corpus is not None else corpus_texts()
    for sw, collq, src in clusters:
        if src == "v3-new":
            cnt = sum(t.count(collq) for t in texts)
            if cnt != 0:
                errs.append("⛔ 新口语名「%s」在训练语料出现 %d 次（必须 0）" % (collq, cnt))

    # ⑥ prompt 可构造 + 唯一（⭐ 准则 32：题面只能经 build_prompt）
    try:
        prompts = [build_prompt(r) for r in items]
        if len(prompts) != len(set(prompts)):
            errs.append("build_prompt 产出有重复 %d 条" % (len(prompts) - len(set(prompts))))
    except Exception as e:                              # noqa: BLE001
        errs.append("build_prompt 抛错：%s" % e)

    # ⑦ F7 句式重叠（**独立谓词**：便于单独喂靶，⛔ 不让计数错误替它红）
    errs.extend(check_template_overlap(phrases, train_ph=None))

    return errs


def check_template_overlap(phrases: list[str], train_ph: set[str] | None = None) -> list[str]:
    """本尺句式中**命中训练语料句式**的比例必须 < 50%（F7）。

    ⚠ 单独成函数的理由（准则 10 / 「喂靶先红的那条不一定是你要证的那条」）：
    自证时必须能**只**让这一条红，⛔ 不能靠「题数/簇题数」顺手把它带红。
    """
    train_ph = training_phrase_set() if train_ph is None else train_ph
    seen = [p for p in phrases if p in train_ph]
    frac = len(seen) / max(1, len(phrases))
    if frac >= 0.5:
        return ["句式重叠 %d/%d=%.1f%% ≥ 50%%（F7 触发）: %s"
                % (len(seen), len(phrases), 100 * frac, seen[:4])]
    return []


# ══════════════════════════════ 自证（已知坏必须红）
def selftest() -> int:
    fails = []
    print("=" * 78)
    print("已知坏 ① 重复 id")
    items = build_items()
    items[1]["id"] = items[0]["id"]
    e = validate(items)
    ok = any("重复 id" in x for x in e)
    print("  %s 期望红 → %s" % ("✅" if ok else "❌", (e[:2] or "（没红！）")))
    if not ok:
        fails.append("①重复id")

    print("已知坏 ② 15 簇（下界 16）")
    items = build_items(clusters=CLUSTERS[:15], phrases=PHRASES[:16])
    e = validate(items, clusters=CLUSTERS[:15], phrases=PHRASES[:16])
    ok = any("簇数 15" in x for x in e)
    print("  %s 期望红 → %s" % ("✅" if ok else "❌", (e[:2] or "（没红！）")))
    if not ok:
        fails.append("②15簇")

    print("已知坏 ③ 某簇 14 题")
    items = build_items()
    items = [r for r in items if not (r["slots"]["sw"] == "电子" and r["slots"]["phrase"] == "p15")]
    e = validate(items)
    ok = any("簇 电子 题数 14" in x for x in e)
    print("  %s 期望红 → %s" % ("✅" if ok else "❌", (e[:3] or "（没红！）")))
    if not ok:
        fails.append("③14题")

    print("已知坏 ④ 新口语名落回训练语料（软件 = 真实训练别名）")
    bad = list(CLUSTERS)
    bad[8] = ("有色金属", "软件", "v3-new")
    items = build_items(clusters=bad)
    e = validate(items, clusters=bad)
    ok = any("软件" in x and "必须 0" in x for x in e)
    print("  %s 期望红 → %s" % ("✅" if ok else "❌", (e[:2] or "（没红！）")))
    if not ok:
        fails.append("④泄漏")

    print("已知坏 ⑤ 句式重叠 >50%（**只**喂重叠谓词：8/8 个训练句式）")
    e5 = check_template_overlap(TRAIN_PHRASES_KNOWN[:4] + TRAIN_PHRASES_KNOWN[:4],
                               train_ph=training_phrase_set())
    ok = bool(e5)
    print("  %s 期望红 → %s" % ("✅" if ok else "❌", (e5 or "（没红！）")))
    if not ok:
        fails.append("⑤句式重叠")

    print("已知该绿：真构造（16 簇 × 15 句式）+ 重叠谓词单独喂真句式")
    e = validate(build_items())
    eo = check_template_overlap(PHRASES)
    ok = (e == [] and eo == [])
    _tp = training_phrase_set()
    _seen = [q for q in PHRASES if q in _tp]
    print("  %s 期望绿 → %s" % ("✅" if ok else "❌",
          ((e + eo)[:3] or "PASS（句式重叠 %d/%d=%.1f%%）"
           % (len(_seen), len(PHRASES), 100 * len(_seen) / len(PHRASES)))))
    if not ok:
        fails.append("⑥真构造")

    print("=" * 78)
    if fails:
        print("SELFTEST FAIL：%s" % fails)
        return 2
    print("SELFTEST PASS —— 5 条已知坏全红 + 1 条已知该绿全绿")
    return 0


# ══════════════════════════════ 写出
def write_out(items: list[dict]) -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "tasks.jsonl").write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in items) + "\n", encoding="utf-8")


def write_meta(items: list[dict]) -> None:
    train_ph = training_phrase_set()
    seen = [p for p in PHRASES if p in train_ph]
    mde_n = _mde(N_ITEMS)
    meta = {
        "seed": SEED,
        "n": len(items),
        "n_clusters": len({r["slots"]["sw"] for r in items}),
        "per_cluster": PER_CLUSTER,
        "by_axis": {"magnet_collq": len(items)},
        "clusters": [{"sw": sw, "colloquial": c, "source": s}
                     for sw, c, s in CLUSTERS],
        "phrases": PHRASES,
        "template_overlap_with_training": {
            "seen": seen, "n_seen": len(seen), "n_phrases": len(PHRASES),
            "fraction": round(len(seen) / len(PHRASES), 4),
            "F7_ok": (len(seen) / len(PHRASES)) < 0.5,
        },
        "role": ("⛔ 不作主出口的尺。主出口继续用 hard_ruler_v1 的 48 题 / 8 簇；"
                 "本尺只给 δ 三支（次出口 Δ(A3−A0) / OT 等价 / LOSE−Δ）当仪器。"),
        "mde": {"n": N_ITEMS, "value": round(mde_n, 6), "delta": 0.15,
                "decidable": mde_n <= 0.15},
        "caliber": ("主判 = strict（命中的 industry == slots.sw）；lenient（接受口语名回显）"
                    "只作敏感性读数 —— 与 four_arm_verdict.py 规矩 7 同口径。"),
        "gold_contract": ("gold = get_industry_stocks(industry=申万一级名)；"
                          "args_any 同时收口语名（lenient 读法），strict 另按 slots.sw 判。"),
        "leak_audit": {
            "method": ("对 v2 语料三份件（tasks/y_hard/train_prompts）逐字符 count 每个"
                       "【v3-new】口语名，断言 == 0"),
            "corpus": "logs/tmp/_mc4/magnet_corpus_v2（1212 行 · 四臂训练语料的来源）",
        },
        "rejected": ("⛔ 不造 formal_twin / magnet_ctrl_cond：本尺只作 δ 仪器，"
                     "轴合法性沿用 hard_ruler_v1/v2（⛔ 不在本尺重复论证）。"),
        "freeze": "docs/mc4-ruler240-prereg-20261017.md（+ .sha256 旁挂）",
    }
    (OUT_DIR / "META.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _mde(n: int) -> float:
    """MDE 公式**从生产者取**（`a5_llm_instantiation.py`），⛔ 不在这里重写。"""
    import importlib.util
    import math
    spec = importlib.util.spec_from_file_location(
        "_a5_for_ruler3", ROOT / "docs" / "marathon" / "a5_llm_instantiation.py")
    m = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules["_a5_for_ruler3"] = m
    spec.loader.exec_module(m)
    return m.Z_SUM_AEFF * math.sqrt(m.PI_MAX / n)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return selftest()

    try:
        items = build_items()
        errs = validate(items)
    except RulerInvalid as e:
        print("⛔ %s" % e)
        return 2
    if errs:
        print("⛔ 校验失败 %d 条：" % len(errs))
        for x in errs:
            print("   ·", x)
        return 2

    write_out(items)
    write_meta(items)
    per = {}
    for r in items:
        per[r["slots"]["sw"]] = per.get(r["slots"]["sw"], 0) + 1
    print("✅ 写出 %s/tasks.jsonl · %d 题 / %d 簇（每簇 %d）"
          % (OUT_DIR.relative_to(ROOT), len(items), len(per), PER_CLUSTER))
    print("   簇：%s" % " · ".join("%s←%s" % (sw, c) for sw, c, _ in CLUSTERS))
    print("   MDE(%d)=%.4f ≤ δ=0.15 ⇒ %s" % (N_ITEMS, _mde(N_ITEMS),
                                               _mde(N_ITEMS) <= 0.15))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
