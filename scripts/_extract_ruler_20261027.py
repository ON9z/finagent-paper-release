# -*- coding: utf-8 -*-
"""第二能力面（金融文本结构化抽取）· **判据**与**喂靶**。

⭐ 本件只做两件事：
  1. 从公告原文**确定性地**算出金标（⛔ 不用 LLM 判、⛔ 不用相似度）；
  2. `--selftest` 拿 **7 个已知坏样本 + 1 个好样本** 喂同一把尺，证明它**真的会红**
     （准则 10「机制要能自证」——没喂过靶的闸不算闸）。

⛔ 本件不跑模型、不调 API、不写语料。`--selftest` 用**自造的假文档**（不碰真实公告）。
⚠ 真实文档 → 任务的构建在 `--build`（下一步），本件只保证**尺子本身**可信。

用法：
  python -X utf8 scripts/_extract_ruler_20261027.py --selftest
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import re
import sys

REPO = pathlib.Path(__file__).resolve().parents[1]
SCHEMA = REPO / "logs/tmp/_mc4/extract_face_20261027/EXTRACT_SCHEMA_FROZEN_20261027.json"
# ⚠ 判据域的锚：2026-10-27 起 `content IS NOT NULL AND length>800` **不再**等于冻结域（379）
#   —— 那天把 6,744 篇无正文公告回补进了 `content`。⇒ 域由本文件的 379 个 PK 锚定。
PINS = REPO / "logs/tmp/_mc4/extract_face_20261027/EVAL_DOMAIN_PINS_20261027.json"

ENUM = ["关联交易", "资产重组", "业绩与财务", "风险提示", "董事会决议", "对外投资", "产品与资质", "其它"]
KW = {
    "关联交易": ("关联交易", "关联方"),
    "资产重组": ("重组", "购买资产", "重大资产", "收购"),
    "业绩与财务": ("业绩", "年度报告", "季度报告", "半年度报告", "财报", "利润分配", "分红"),
    "风险提示": ("风险提示", "异常波动", "退市风险", "警示"),
    "董事会决议": ("董事会决议", "监事会决议", "股东大会决议"),
    "对外投资": ("对外投资", "投资设立", "增资"),
    "产品与资质": ("注册证书", "批准", "认证", "资质", "许可"),
}
AMOUNT = re.compile(r"(?:人民币)?\s*([0-9][0-9,]*(?:\.[0-9]+)?)\s*(万元|亿元|元)")
MULT = {"万元": 10000, "亿元": 100000000, "元": 1}


def _norm_ws(s: str) -> str:
    return re.sub(r"\s+", "", s or "")


_ST_PREFIX = {"ST", "*ST", "S", "S*", "SST", "*S"}


def _name_of(doc: str) -> str | None:
    """取证券简称。

    ⚠ 2026-10-27 勘误（冻结件 `_fields[1].gold` 那条正则 `证券简称[:：]?\\s*(\\S+)` 是**错的**）：
      实测 `证券简称：*ST 岭南` ⇒ 切成 `*ST`（105 题受影响）；`证券简称为“海能达”` ⇒ 切成 `为`。
      冻结件自己声明的规则是「**中文名**」⇒ 声明的规矩压过我的正则（准则 19）。
      ⇒ 三种真实排版都要覆盖：`证券简称：X` · `证券简称为：X` · `证券简称为“X”`；ST 名中间的空格要粘回去。
    """
    for pat in (r"证券简称\s*为?\s*[:：]\s*([^\s\n，,。；;]{1,20})",
                r"证券简称\s*为\s*[“\"「]?\s*([^\s，,。；;\n”\"」]{2,10})"):
        m = re.search(pat, doc)
        if not m:
            continue
        v = m.group(1)
        for ch in "“”\"「」' 　\t":
            v = v.replace(ch, "")
        v = v.strip()
        if not v:
            continue
        if v in _ST_PREFIX:                     # `*ST 岭南` ⇒ 粘回 `*ST岭南`
            nxt = doc[m.end():m.end() + 12]
            n2 = re.match(r"\s*([^\s，,。；;\n”\"」]{1,10})", nxt)
            if n2:
                v = v + n2.group(1)
        return v
    return None


def gold_of(title: str, content: str) -> dict:
    """确定性地算金标。⚠ 任何一处靠猜，都必须在 schema 里写明。"""
    doc = title + "\n" + content
    m = re.search(r"证券代码[:：]?\s*(\d{6})", doc)
    code = m.group(1) if m else None
    name = _name_of(doc)

    typ = "其它"
    for cand in ENUM:
        if any(k in title for k in KW.get(cand, ())):
            typ = cand
            break

    is_rel = ("关联交易" in title) or ("关联交易" in content)

    first = AMOUNT.search(content)
    if first:
        num = float(first.group(1).replace(",", ""))
        unit = first.group(2)
        amount = int(round(num * MULT[unit]))
        unit_raw = unit
        token = first.group(0).strip()
        sentence = None
        for s in re.split(r"[。；\n]", content):
            if token.replace(" ", "") in _norm_ws(s) or token in s:
                sentence = s.strip()
                break
        if sentence is None:
            sentence = content[max(0, first.start() - 60): first.end() + 60].strip()
    else:
        amount = None
        unit_raw = None
        sentence = None
        if code:
            for s in re.split(r"[。；\n]", doc):
                if code in s:
                    sentence = s.strip()
                    break

    return {"证券代码": code, "证券简称": name, "公告类型": typ,
            "是否关联交易": is_rel, "首个金额_元": amount,
            "金额单位原文": unit_raw, "依据语句": sentence}


def _amount_forms(gold: dict, doc_text: str | None = None) -> list[str]:
    """金标金额在原文里可能的写法（去逗号/去空格后的串）。⛔ 只认这几个，不靠「像不像数」。

    ⚠ **2026-10-27 修订（v2.1）**：原实现**只**从换算后的数值重建写法 ⇒
      `8.06 元` → `8元`、`5,000.00 万元` → `5000万元`，而原文里**根本没有这两种写法**
      ⇒ **逐字抄原文的正确答案被判红**。实测（准则 10）：把 `gold_of` 自己产出的金标再喂回本尺，
      **379 题里 75 题红**（原因全是 `不含金标金额`）⇒ 这 75 题对任何模型都**不可答**。
      修法：把**文档里那个金额的逐字 token** 也放进可接受集合（`doc_text` 缺省时行为同旧版）。
    """
    out = []
    v, u = gold.get("首个金额_元"), gold.get("金额单位原文")
    if v is None or not u:
        return out
    n = v / MULT[u]
    for s in (("%f" % n).rstrip("0").rstrip("."), ("%r" % n).rstrip("0").rstrip("."), str(int(n)) if n == int(n) else None):
        if s:
            out.append(_norm_ws(s) + u)
    if doc_text:
        # ⚠ 只接受**换算后确实等于金标**的 token（⛔ 不是「文档里第一个金额」就算）——
        #   否则标题/正文里更早出现的**另一个**金额会被当成可接受写法，等于把红放成绿。
        # ⚠ 扫**全部**匹配而不是只取第一个：标题里可能有更早的、**不同**的金额（实测人造样本），
        #   只取第一个会漏掉正文里那个真正的逐字写法 ⇒ 又回到「逐字抄原文被判红」。
        seen = {x.replace(",", "") for x in out}
        for m in AMOUNT.finditer(doc_text):
            try:
                if int(round(float(m.group(1).replace(",", "")) * MULT[m.group(2)])) != v:
                    continue
            except (ValueError, KeyError):
                continue
            tok = _norm_ws(m.group(0)).replace(",", "")
            if tok and tok not in seen:
                out.append(tok)
                seen.add(tok)
    return out


def doc_of(task_input: str) -> str:
    """模型**实际看到**的「文档」= 标题 + 正文（⛔ 不含规则文本）。

    ⚠ 为什么必须有这一个函数（2026-10-27 实测）：金标里 **3 道**无金额题的 `依据语句`
      是**标题行**（例 `000811冰轮环境投资者关系管理信息20260928`，它含证券代码）。
      调用方各自用 `input.split("=== 公告正文 ===")[-1]` 切出**只有正文**的串 ⇒
      金标自己那句**不在**被判的文本里 ⇒ 这 3 题对任何模型都不可答。
      ⇒ 判据文本 = 模型看到的文本，两处必须**同一个函数**产出（⛔ 不许各切各的）。
    """
    body = task_input.split("=== 公告正文 ===", 1)[-1].lstrip("\n")
    head = task_input.split("=== 公告标题 ===", 1)[-1].split("=== 公告正文 ===", 1)[0]
    return head.strip("\n").strip() + "\n" + body


def score(gold: dict, cand: dict, doc_text: str) -> tuple[bool, dict]:
    """逐字段判。返回 (全字段都对?, 每字段对错 + 原因)。

    ⚠ 响应形状**对齐 harness**：`{"fields": {…}}` 或裸 `{字段: 值}` 都接受。
    ⚠ 多余字段 = 红（沿用 `evals/run.py::_score_extract` 的 default-deny：
      判据的危险方向是**放松** —— 「模型开始瞎编字段」若永不发红，就是一条静默退化）。
    """
    why: dict = {}
    if not isinstance(cand, dict):
        return False, {"_整体": "输出不是 JSON 对象"}
    if isinstance(cand.get("fields"), dict):
        extra = sorted(set(cand) - {"fields"})
        if extra:
            why["_顶层多余键"] = "多了 %s" % extra
        cand = cand["fields"]
    else:
        extra = sorted(set(cand) - set(gold))
        if extra:
            why["_多余字段"] = "多了 %s" % extra
    for f in ("证券代码", "证券简称", "金额单位原文"):
        g, c = gold.get(f), cand.get(f)
        ok = (g is None and c is None) or (isinstance(c, str) and isinstance(g, str) and c.strip() == g.strip())
        why[f] = "ok" if ok else "金标 %r 实得 %r" % (g, c)
    g = gold.get("公告类型")
    c = cand.get("公告类型")
    why["公告类型"] = "ok" if (c in ENUM and c == g) else (
        "枚举外取值 %r（允许 %s）" % (c, ENUM) if c not in ENUM else "金标 %r 实得 %r" % (g, c))
    g, c = gold.get("是否关联交易"), cand.get("是否关联交易")
    why["是否关联交易"] = "ok" if (c is True or c is False) and c == g else "金标 %r 实得 %r" % (g, c)
    g, c = gold.get("首个金额_元"), cand.get("首个金额_元")
    ok = (g is None and c is None) or (isinstance(c, int) and not isinstance(c, bool) and c == g)
    why["首个金额_元"] = "ok" if ok else "金标 %r 实得 %r（⚠ 万元×10000 / 亿元×1e8）" % (g, c)
    g, c = gold.get("依据语句"), cand.get("依据语句")
    if g is None and c is None:
        why["依据语句"] = "ok"
    elif not isinstance(c, str) or not c.strip():
        why["依据语句"] = "缺字段或空"
    elif _norm_ws(c) not in _norm_ws(doc_text):
        why["依据语句"] = "不是原文子串（幻觉）"
    elif gold.get("首个金额_元") is not None:
        # ⚠ 必须含**那个金额**（数字+单位），⛔ 不只是单位 —— 否则「自有资金 500 万元」那句也会绿
        forms = _amount_forms(gold, doc_text)
        if not forms:
            why["依据语句"] = "判不了：金标金额换算不出原文写法（运行器问题）"
        elif not any(f.replace(",", "") in _norm_ws(c).replace(",", "") for f in forms):
            why["依据语句"] = "不含金标金额（可接受写法 %s）" % forms
        else:
            why["依据语句"] = "ok"
    elif gold.get("证券代码"):
        # ⚠ 无金额时，必须含**证券代码**（schema 原话：「没有金额 = 逐字包含证券代码的那一句」）。
        #   ⛔ 不加这层 ⇒ 147 道无金额题的「依据语句」只要抄任意一段原文就绿 = 白送一个字段。
        if _norm_ws(gold["证券代码"]) not in _norm_ws(c):
            why["依据语句"] = "无金额题不含证券代码 %r" % gold["证券代码"]
        else:
            why["依据语句"] = "ok"
    else:
        why["依据语句"] = "ok"
    return all(v == "ok" for v in why.values()), why


# ⚠ 标题是【独立输入】（库里 `title` 是单独一列），⛔ 不是正文首行 —— 正文首行是表头。
SELFTEST_TITLE = "贵州茅台关于与关联方共同投资设立子公司的公告"
SELFTEST_BODY = (
    "证券代码：600519  证券简称：贵州茅台  公告编号：2026-001\n"
    "贵州茅台股份有限公司关于与关联方共同投资设立子公司的公告\n"
    "本公司拟以人民币 1,234.56 万元参与投资，其中自有资金 500 万元。\n"
    "本次交易构成关联交易，已获董事会审议通过。\n"
)
SELFTEST_DOC = SELFTEST_TITLE + "\n" + SELFTEST_BODY


def selftest() -> int:
    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    fields = [f["name"] for f in schema["_fields"]]
    print("=" * 96)
    print("抽取尺 · 喂靶自证（准则 10：没喂过靶的闸不算闸）")
    print("=" * 96)
    print("schema: %s（sha256 %s）" % (SCHEMA.name,
          hashlib.sha256(SCHEMA.read_bytes()).hexdigest()[:16]))
    print("字段 %d 个: %s" % (len(fields), fields))
    print()
    title, content = SELFTEST_TITLE, SELFTEST_BODY
    g = gold_of(title, content)
    print("假文档金标:", json.dumps(g, ensure_ascii=False))
    print()

    good = dict(g)
    bads = [
        ("空对象", {}),
        ("缺字段（无 依据语句）", {k: v for k, v in g.items() if k != "依据语句"}),
        ("类型错（证券代码给 int）", {**g, "证券代码": 600519}),
        ("幻觉值（代码改一位）", {**g, "证券代码": "600518"}),
        ("越界枚举（公告类型=重大合同）", {**g, "公告类型": "重大合同"}),
        ("枚举内但取错值（=资产重组）", {**g, "公告类型": "资产重组"}),
        ("依据语句不在原文（改一个字）", {**g, "依据语句": g["依据语句"].replace("1,234.56", "1,234.57")}),
        ("金额未换算（万元没×10000）", {**g, "首个金额_元": 123456}),
        ("bool 给了字符串 'true'", {**g, "是否关联交易": "true"}),
        ("取了【第二个】金额（500 万）", {**g, "首个金额_元": 5000000}),
        # ⭐ 专门打 `_score_extract` 的放松口子：`_norm` 把 6 位码数值化 ⇒ 这两个在那边判等
        ("代码丢位（600519→519）", {**g, "证券代码": "519"}),
        ("多了 schema 外的键", {**g, "公司地址": "贵州"}),
        # ⚠ 原文里另一句、同单位但【不同金额】 ⇒ 必须红（只查单位会放过它）
        ("依据语句取了另一个金额那句", {**g, "依据语句": "其中自有资金 500 万元"}),
    ]
    # ⚠ 反方向也要夹逼（准则 05）：尺子过严 = 另一种坏法
    goods2 = [
        ("依据语句带句号（合法写法）", {**g, "依据语句": g["依据语句"] + "。"}),
        ("证券代码带首尾空白", {**g, "证券代码": " " + g["证券代码"] + " "}),
    ]

    fails = 0
    print("%-34s %-6s %s" % ("喂进去的样本", "判定", "红在哪一栏"))
    print("-" * 96)
    ok, why = score(g, good, SELFTEST_DOC)
    print("%-34s %-6s %s" % ("✅ 好样本（应判绿）", "绿" if ok else "红", "" if ok else why))
    if not ok:
        fails += 1
        print("   ⛔ 好样本被判红 ⇒ 尺子过严，不许用")

    for name, payload in bads:
        ok, why = score(g, payload, SELFTEST_DOC)
        red = [k for k, v in why.items() if v != "ok"]
        print("%-34s %-6s %s" % (name, "红" if not ok else "⛔绿!", ",".join(red) or "-"))
        if ok:
            fails += 1
            print("   ⛔ 已知坏样本被判绿 ⇒ 这条判据在该方向上失明")

    for name, payload in goods2:
        ok, why = score(g, payload, SELFTEST_DOC)
        red = [k for k, v in why.items() if v != "ok"]
        print("%-34s %-6s %s" % (name + "（应判绿）", "绿" if ok else "⛔红!", ",".join(red) or "-"))
        if not ok:
            fails += 1
            print("   ⛔ 合法写法被判红 ⇒ 尺子过严，同样会造假阴性")

    # ── 为什么**不**复用 `evals/run.py::_score_extract` —— 当场跑出对照，⛔ 不写推测 ──
    print()
    print("对照：`evals/run.py::_score_extract` 在本面的一个放松口子上")
    try:
        sys.path.insert(0, str(REPO / "evals"))
        from run import _score_extract  # noqa: E402
        z = "000519"
        ok_old, why_old = _score_extract({"fields": {"证券代码": "519"}},
                                         {"fields": {"证券代码": z}})
        ok_new, why_new = score({"证券代码": z, "证券简称": None, "公告类型": "其它",
                                 "是否关联交易": False, "首个金额_元": None,
                                 "金额单位原文": None, "依据语句": None},
                                {"fields": {"证券代码": "519"}}, z)
        print("  金标 %r vs 答 %r ⇒ _score_extract: %s（%s）" % (z, "519", "绿" if ok_old else "红", why_old))
        print("                              ⇒ 本件: %s（%s）" % (
            "绿" if ok_new else "红", why_new.get("证券代码")))
        print("  ⚠ 根因：`_norm` 把「两边都能解析成数」的值数值化 ⇒ 前导零被丢掉。")
        print("  ⚠ 范围：只对 **0 开头**的 6 位码成立（600519 vs 519 那边也是红的，已实测）。")
        print("  ⇒ 决定：本面用自己的 `score()`；⚠ 响应形状仍对齐 `{\"fields\": {…}}`。")
    except Exception as e:
        print("  ⚠ 对照没跑成（%s: %s）⇒ 不许据此声称两者有差别" % (type(e).__name__, e))
        fails += 1

    # ── 第二组夹具：**无金额**文档（147/379 道就是这种）──
    print()
    print("第二组夹具：无金额文档（金额=null 的题占 147/379）")
    t2 = "华纺股份：股票交易风险提示公告"
    b2 = ("证券代码： 600448\n\n证券简称： 华纺股份\n\n"
          "本公司董事会及全体董事保证本公告内容不存在任何虚假记载、误导性陈述。\n")
    d2 = t2 + "\n" + b2
    g2 = gold_of(t2, b2)
    print("  金标:", json.dumps(g2, ensure_ascii=False))
    ok2, why2 = score(g2, dict(g2), d2)
    print("  %-30s %s" % ("好样本（应判绿）", "绿" if ok2 else "⛔红! " + str(why2)))
    if not ok2:
        fails += 1
    b2c = {**g2, "依据语句": "本公司董事会及全体董事保证本公告内容不存在任何虚假记载、误导性陈述"}
    ok3, why3 = score(g2, b2c, d2)
    print("  %-30s %s %s" % ("依据语句抄了别句（应判红）", "红" if not ok3 else "⛔绿!",
                             why3.get("依据语句") if not ok3 else ""))
    if ok3:
        fails += 1

    n_good = 4 + len(goods2)
    n_bad = len(bads) + 1
    print("-" * 96)
    print("喂靶 %d 例（%d 应绿 + %d 应红）· 不符合预期 %d 例" % (n_bad + n_good, n_good, n_bad, fails))
    if fails:
        print("⛔ 结论：尺子不可用于判决。")
        return 2
    print("✅ 结论：%d 条已知坏样本全部判红、%d 条合法写法全部判绿 ⇒ 两个方向都有分辨率。" % (n_bad, n_good))
    print("⚠ 范围限定：只证了这 %d 个方向；⛔ 不证「所有坏法都能抓到」（准则 18：单向守卫）。" % (n_bad + n_good))
    return 0


FIELD_RULE_TEXT = """你要从一份 A 股上市公司公告里抽取 7 个字段，输出一个 JSON 对象：
{"fields": {"证券代码": ..., "证券简称": ..., "公告类型": ..., "是否关联交易": ...,
            "首个金额_元": ..., "金额单位原文": ..., "依据语句": ...}}

逐字段规则（⛔ 不要输出这 7 个键之外的任何键）：
1. 证券代码：文档开头「证券代码：」后的 6 位数字（**字符串**，保留前导零）；找不到填 null。
2. 证券简称：「证券简称：」后的中文名；找不到填 null。
3. 公告类型：只能取这 8 个值之一：关联交易 / 资产重组 / 业绩与财务 / 风险提示 / 董事会决议 / 对外投资 / 产品与资质 / 其它。
   判定依据 = **【公告标题】**里出现的第一个命中词，命中顺序按上面这个列表的顺序；都不命中 = 其它。
4. 是否关联交易：**布尔值 true / false**，⛔ 不是字符串。标题或正文出现「关联交易」= true，否则 false。
5. 首个金额_元：正文按**出现顺序**的第一个「数字 + 万元/亿元/元」的金额，换算成【元】的整数；没有 = null。
   ⚠ 必须换算：万元 ×10000、亿元 ×100000000、元 ×1。⚠ 取**第一个出现的**，⛔ 不是最大的。
6. 金额单位原文：与该金额一起出现的单位词，逐字：万元 / 亿元 / 元；没有金额 = null。
7. 依据语句：公告正文中【逐字存在】的一句话（去空白后必须是原文的子串），且**必须包含第 5 个字段那个金额（数字+单位）**；
   没有金额 = 逐字包含证券代码的那一句。⛔ 不许改写、概括或补字。
"""


def build(cap: int, out_dir: pathlib.Path, allow_domain_change: bool = False) -> int:
    import sqlite3
    db = pathlib.Path("<EXCLUDED_DATA_ROOT>/database/market_data.db")
    if not db.exists():
        print("⛔ 库不在：%s" % db)
        return 2
    con = sqlite3.connect("file:%s?mode=ro" % db.as_posix(), uri=True)
    rows = list(con.execute(
        "SELECT symbol, ann_date, title, url, content FROM apocdata_announcements "
        "WHERE content IS NOT NULL AND length(content) > 800 ORDER BY ann_date, symbol, url"))
    # ── 域锚闸（2026-10-27 加）──────────────────────────────────────────────
    # ⚠ 隐患形状：本函数用【库查询】定义判据域，而 2026-10-27 今天回补了 6,744 篇正文
    #   ⇒ 同一个 `--build` 会静默产出 ~17 倍的题集，且其中包含将来的训练文档（评测污染）。
    #   ⛔ 这个变化**没有任何报错**，产出的题集看起来完全正常 ⇒ 必须显式挡。
    if PINS.exists():
        _pins = json.loads(PINS.read_text(encoding="utf-8"))
        want = {(p["symbol"], p["ann_date"], p["url"]) for p in _pins["pins"]}
        got = {(r[0], r[1], r[3]) for r in rows}
        if got != want:
            extra, gone = got - want, want - got
            print("⛔ **判据域变了**：库现在给出 %d 篇（`content>800`），冻结锚定 %d 篇"
                  "（新增 %d / 消失 %d）" % (len(got), len(want), len(extra), len(gone)))
            for s, d, u in sorted(extra)[:5]:
                print("     + %s %s %s" % (s, d, u[:70]))
            for s, d, u in sorted(gone)[:5]:
                print("     - %s %s %s" % (s, d, u[:70]))
            print("   ⇒ ⛔ 本函数**不再**是判据域的权威定义（见 %s）。" % PINS.name)
            print("   ⇒ 冻结题集 = `tasks_extract_20261027.jsonl`（sha256 %s…），⛔ 别重推。"
                  % _pins.get("tasks_sha256", "?")[:16])
            print("   ⇒ 真要换域：显式 `--allow-domain-change` 并**另起新文件名**，⛔ 不许覆盖旧题集。")
            if not allow_domain_change:
                return 4
    else:
        print("⚠ 没有域锚文件 %s ⇒ 本跑**无法证明**它产出的域就是冻结域。" % PINS.name)
        if not allow_domain_change:
            return 4
    out_dir.mkdir(parents=True, exist_ok=True)
    tasks, trunc_n, bad = [], 0, 0
    for i, (sym, dt, title, url, content) in enumerate(rows, 1):
        body = content[:cap]
        if len(content) > cap:
            trunc_n += 1
        text = title + "\n\n" + body
        g = gold_of(title, body)
        if g["依据语句"] is None or g["证券代码"] is None:
            bad += 1        # 记下来，但仍然出题（判据允许 null）
        tasks.append({
            "id": "exd_%04d" % i,
            "type": "extract",
            # ⚠ 标记必须与 FIELD_RULE_TEXT 里出现的字样**不撞**（2026-10-27 实伤：
            #   规则正文里含「【公告标题】」⇒ 抽样复核时切片切到规则上，看起来像「标题=规则」）
            "input": FIELD_RULE_TEXT + "\n=== 公告标题 ===\n" + title + "\n\n=== 公告正文 ===\n" + body,
            "criteria": {"fields": g},
            "doc": {"symbol": sym, "ann_date": dt, "url": url,
                    "truncated": len(content) > cap,
                    "content_sha256": hashlib.sha256(body.encode("utf-8")).hexdigest()},
        })
        _ = text
    tp = out_dir / "tasks_extract_20261027.jsonl"
    tp.write_text("".join(json.dumps(t, ensure_ascii=False) + "\n" for t in tasks), encoding="utf-8")
    print("写入 %s（%d 题 · 截断 %d 篇 · 依据语句或代码为 null %d 篇）" % (tp.name, len(tasks), trunc_n, bad))
    print("tasks sha256 =", hashlib.sha256(tp.read_bytes()).hexdigest())
    import collections
    print("证券代码 distinct =", len({t["criteria"]["fields"]["证券代码"] for t in tasks}))
    print("公告类型 分布 =", collections.Counter(t["criteria"]["fields"]["公告类型"] for t in tasks).most_common())
    print("依据语句 null =", sum(1 for t in tasks if t["criteria"]["fields"]["依据语句"] is None))
    print("首个金额 null =", sum(1 for t in tasks if t["criteria"]["fields"]["首个金额_元"] is None))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--build", action="store_true")
    ap.add_argument("--cap", type=int, default=8000, help="正文截断字数（金标按截断后的文本算）")
    ap.add_argument("--out", default=str(REPO / "logs/tmp/_mc4/extract_face_20261027"))
    ap.add_argument("--allow-domain-change", action="store_true",
                    help="⛔ 明知会改判据域（或没有域锚文件）时才用；默认拒绝")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    if a.build:
        return build(a.cap, pathlib.Path(a.out), a.allow_domain_change)
    print("用法：--selftest | --build [--cap 8000]")
    return 2


if __name__ == "__main__":
    sys.exit(main())
