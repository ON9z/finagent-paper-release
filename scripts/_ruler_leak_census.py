# -*- coding: utf-8 -*-
"""尺子 × 训练语料 的**簇级泄漏**普查（只报，不改任何尺/语料）。

## 为什么要有这一件
`hard_ruler_v5/MANIFEST.json` 的 `purpose` 逐字写着
「簇级留出：15 个 v3 没训过的一级行业 + 1 个正控；用于判『学回了映射规则』而不是『背了 16 个词』」。

⚠ 但那句话量的是 **v3 有没有训过**，⛔ 不是 **即将被判的那份语料有没有训过**。
`alias_ladder_corpus/AN`（2026-10-22 01:55 建）比 `hard_ruler_v5`（23:15 建）**早 21 小时**，
而 AN 里已经有「游戏行业有哪些股票？」这一句、目标就是 `传媒` —— 与 v5 的 `传媒←游戏` 簇**逐字相同**。
⇒ 造 v5 的时候**没有人拿它去对过 AN**。这正是「缝缝补补」的同一个形状：
**声明面（MANIFEST.purpose）与通路面（实际被喂进去的训练语料）分离**。

## 本件量什么（单位 = 尺子自己声明的那个单位）
- 单位 = **簇** `(slots.sw, slots.industry)` —— 与 `MANIFEST.clusters` 同粒度（准则 29：判据粒度不得粗于事实粒度）。
- 等级（⛔ 不许合并成「有/没有」一个数）：
  - `L2` = 训练题面**逐字相同** 且 训练目标 == 本簇 `sw`  ⇒ **背题成立**（最硬的泄漏）
  - `L1` = 训练题面逐字相同 但目标不同      ⇒ 模板泄漏（⚠ 仍会抬高分数，⛔ 不等于干净）
  - `L0` = 训练题面里查不到
  - `UNCHECKED` = 语料侧读不出来（缺文件 / 对不上 id）⇒ ⛔ **不许折叠成 L0**

## 它不做什么
⛔ 不改尺、⛔ 不改语料、⛔ 不判「该不该重造尺」。它只把**哪些簇不能再当留出**列出来。

用法：
  python -X utf8 scripts/_ruler_leak_census.py --ruler logs/tmp/_mc4/hard_ruler_v5 \
      --corpus logs/tmp/_mc4/alias_ladder_corpus/AN
  python -X utf8 scripts/_ruler_leak_census.py --selftest
  python -X utf8 scripts/_ruler_leak_census.py --ruler ... --corpus ... --strict   # 有 L2 ⇒ rc=1
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent

L2, L1, L0, UNCHECKED = "L2", "L1", "L0", "UNCHECKED"


# ────────────────────────── 纯函数（可单测） ──────────────────────────
def question_of(text: str) -> str:
    """把一条输入/prompt 剥成**用户那一句**（去掉契约补充前缀与输出契约尾）。

    ⚠ 只做「去壳 + 去空白」两件事，⛔ 不做同义归一 —— 归一化会把 L2 悄悄降成 L1。
    """
    s = str(text or "")
    cut = s.find("输出契约")
    if cut >= 0:
        s = s[:cut]
    i = s.find("[契约补充]")
    if i >= 0:
        k = s.find("\n\n", i)
        if k >= 0:
            s = s[k:]
    return re.sub(r"\s+", "", s)


def load_ruler_clusters(ruler: pathlib.Path) -> tuple[dict, list]:
    """→ ({(sw, colloquial): [ids]}, notes)。缺 slots 的题**逐条列出**，⛔ 不静默丢。"""
    tasks = []
    for line in (ruler / "tasks.jsonl").read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            tasks.append(json.loads(line))
    clusters: dict = {}
    missing = []
    for t in tasks:
        sl = t.get("slots") or {}
        sw, cq = sl.get("sw"), sl.get("industry")
        if not sw or not cq:
            missing.append(t.get("id"))
            continue
        clusters.setdefault((sw, cq), []).append((t.get("id"), question_of(t.get("input"))))
    notes = []
    if missing:
        notes.append("⚠ %d 题没有 slots.sw/industry ⇒ 本件**判不了**它们：%s" % (len(missing), missing[:8]))
    return clusters, notes


def _parse_corpus(corpus: pathlib.Path) -> tuple[list, list]:
    """→ ([(question, target_industry)], notes)。**唯一**的语料解析实现（准则 32）。"""
    notes = []
    pp, yy = corpus / "train_prompts.jsonl", corpus / "y_hard.jsonl"
    for p in (pp, yy):
        if not p.exists():
            return [], ["⛔ 缺 %s ⇒ 语料侧 %s" % (p.name, UNCHECKED)]
    prompts = {}
    for line in pp.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            d = json.loads(line)
            prompts[d.get("id")] = question_of(d.get("prompt"))
    targets = {}
    ind = re.compile(r'"industry"\s*:\s*"([^"]*)"')
    for line in yy.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        d = json.loads(line)
        m = ind.search(json.dumps(d.get("y_hard", d), ensure_ascii=False))
        if m:
            targets[d.get("id")] = m.group(1)
    pairs = [(q, targets[i]) for i, q in prompts.items() if i in targets and q]
    if not pairs:
        return [], ["⛔ 语料侧 0 条可解析（prompt 与 y_hard 对不上）⇒ %s" % UNCHECKED]
    if len(targets) < len(prompts):
        notes.append("⚠ %d 条 prompt 没有 industry 目标（不是本件能判的那类题）⇒ 不参与比对"
                     % (len(prompts) - len(targets)))
    return pairs, notes


def load_corpus(corpus: pathlib.Path) -> tuple[dict, list]:
    """→ ({normalised_question: {target_industries}}, notes)。"""
    pairs, notes = _parse_corpus(corpus)
    by_q: dict = {}
    for q, tgt in pairs:
        by_q.setdefault(q, set()).add(tgt)
    return by_q, notes


def load_corpus_rows(corpus: pathlib.Path) -> tuple[list, list]:
    """→ ([(normalised_question, target_industry)], notes)。给 `--key alias_pair` 用。"""
    return _parse_corpus(corpus)


def census(clusters: dict, by_q: dict) -> tuple[dict, dict]:
    """→ (per_cluster, totals)。⛔ 不把 L1 折进 L0。"""
    per, totals = {}, {L2: 0, L1: 0, L0: 0, UNCHECKED: 0}
    for (sw, cq), items in clusters.items():
        rec = {L2: [], L1: [], L0: []}
        for iid, q in items:
            tgts = by_q.get(q)
            if tgts is None:
                rec[L0].append(iid)
            elif sw in tgts:
                rec[L2].append(iid)
            else:
                rec[L1].append(iid)
        per["%s<-%s" % (sw, cq)] = {k: v for k, v in rec.items()}
        for k in (L2, L1, L0):
            totals[k] += len(rec[k])
    return per, totals


def _spans_of_longer(text: str, name: str, vocab: set) -> list:
    """所有**包含 name 且比它长**的已知行业名在 text 里的区间。"""
    spans = []
    for v in vocab:
        if v != name and name in v:
            i = text.find(v)
            while i >= 0:
                spans.append((i, i + len(v)))
                i = text.find(v, i + 1)
    return spans


def independent(text: str, name: str, vocab: set) -> bool:
    """`name` 是否**作为独立行业词**出现在 text 里（⛔ 不是被更长的行业名包住）。

    ⚠ 裸子串会骗人（本项目实测过）：`地产` 会被 `房地产` 命中、`军工` 会被 `国防军工` 命中。
    ⚠ 但纯边界法也不对：中文没有空格，`白酒类上市公司` 里的 `白酒` 后面紧跟 `类` ⇒ 它是独立的。
    ⇒ 判据 = 该出现位置**不被任何更长的已知行业名覆盖**。词表取**语料自己的金标行业集**
      （⛔ 不连库：本件要能在任何语料目录上跑）。
    """
    i = text.find(name)
    while i >= 0:
        if not any(a <= i and i + len(name) <= b for a, b in _spans_of_longer(text, name, vocab)):
            return True
        i = text.find(name, i + 1)
    return False


def pair_taught(sw: str, cq: str, rows: list, vocab: set | None = None) -> bool:
    """某个 **(正式行业, 口语名)** 对是否**被语料教过**。

    ⚠ 这是本项目里**唯一**的实现（准则 32）：`census_alias` 与 `_decision_ledger` 都调它，
    ⛔ 不许各自再写一份「题面含该词」的裸子串判断 —— 那会把 `房地产` 判成 `地产`。
    """
    if vocab is None:
        vocab = {tgt for _t, tgt in rows}
    return any(tgt == sw and independent(txt, cq, vocab) for txt, tgt in rows)


def census_alias(clusters: dict, rows: list) -> tuple[dict, dict]:
    """按 **(口语名, 正式行业) 对** 判，⛔ 不按题面逐字判。

    为什么需要这一把尺：2026-10-23 实测 v5 × AN —— 逐字普查抓到 6 个簇，
    而这 6 个**恰好**是「该别名对被教过」的那 6 个；另外 10 个别名对在 AN 里**一行都没有**。
    ⇒ 逐字相同只是**上游症状**，真正该守的键是**别名对**（同义改写能绕过逐字比对）。

    判据：某簇 (sw, cq) 记 `L2` 当且仅当语料里存在一行，**题面把 cq 当独立行业词提到** 且 **目标 == sw**。
    """
    vocab = {tgt for _t, tgt in rows}
    per, totals = {}, {L2: 0, L1: 0, L0: 0, UNCHECKED: 0}
    for (sw, cq), items in clusters.items():
        rec = {L2: [], L1: [], L0: []}
        taught = pair_taught(sw, cq, rows, vocab)   # ⚠ 逐簇算一次即可（与 id 无关）
        for iid, _q in items:
            if taught:
                rec[L2].append(iid)   # 该别名对**被教过** ⇒ 不能当留出
            else:
                rec[L0].append(iid)
        per["%s<-%s" % (sw, cq)] = rec
        for k in (L2, L1, L0):
            totals[k] += len(rec[k])
    return per, totals


def declared_key(ruler: pathlib.Path) -> tuple[str | None, str]:
    """读尺子自己声明的留出键。→ (key, note)。

    ⭐ 本件存在的理由：v5 的 `MANIFEST.purpose` 用**散文**写了「簇级留出」，
    而散文量不了 —— 没有任何字段告诉检查器「留出是按什么键算的」。
    ⇒ 没声明 `holdout_key` 一律 **判不了**（rc=2），⛔ 不是「干净」。
    """
    for name in ("MANIFEST.json", "META.json"):
        p = ruler / name
        if p.exists():
            try:
                m = json.loads(p.read_text(encoding="utf-8"))
            except Exception as e:  # noqa: BLE001
                return None, "⛔ %s 读不出来（%s）⇒ 判不了" % (name, e)
            k = m.get("holdout_key")
            if k in ("question", "alias_pair"):
                return k, "%s 声明 holdout_key = %r" % (name, k)
            return None, ("⛔ %s 里**没有** `holdout_key`（现有：%s）⇒ 它只是【散文**声称**】留出过，"
                          "⛔ 判不了" % (name, [x for x in m if "hold" in x.lower() or "cluster" in x.lower()] or "无相关键"))
    return None, "⛔ 尺目录里没有 MANIFEST.json / META.json ⇒ 判不了"


def clean_clusters(per: dict, unchecked: bool) -> list:
    """⛔ 判不了时**不许**返回任何「干净簇」—— 「没量」不等于「没有」。"""
    if unchecked:
        return []
    return sorted(k for k, v in per.items() if not v[L2] and not v[L1])


def verdict(totals: dict, unchecked: bool, key: str = "question") -> tuple[int, str]:
    """→ (rc, 一句话)。⚠ 三档，⛔ 不许把 UNCHECKED 读成干净。

    ⚠ `key` 必须进话术：别名尺**根本没有 L1 这一档**（它判的是「这对映射被教过没有」），
    若沿用逐字尺的「✓ 0 题 L2 / 0 题 L1」= 把**没查**说成**查过且干净**。
    """
    if unchecked:
        return 2, "⛔ 判不了（语料侧读不出来）—— ⛔ 这不是「无泄漏」"
    if totals[L2]:
        what = "逐字背题" if key == "question" else "该(口语名,正式行业)对**被教过**"
        return 1, "⛔ %d 题落在%s上（L2）⇒ 这些题不能当留出" % (totals[L2], what)
    if key != "question":
        return 0, "✓ 0 题 L2（别名对级留出成立）· ⚠ 本尺**不查** L1（措辞模板）"
    if totals[L1]:
        return 0, "⚠ 0 题 L2，但 %d 题共用句式（L1）—— 措辞模板泄漏仍在" % totals[L1]
    return 0, "✓ 0 题 L2 / 0 题 L1"


# ────────────────────────── 自测（喂已知坏样本） ──────────────────────────
def _mk(root: pathlib.Path, name: str, tasks: list, rows: list) -> pathlib.Path:
    d = root / name
    d.mkdir(parents=True, exist_ok=True)
    (d / "tasks.jsonl").write_text("".join(json.dumps(t, ensure_ascii=False) + "\n" for t in tasks),
                                   encoding="utf-8")
    (d / "train_prompts.jsonl").write_text(
        "".join(json.dumps({"id": r[0], "prompt": r[1]}, ensure_ascii=False) + "\n" for r in rows),
        encoding="utf-8")
    (d / "y_hard.jsonl").write_text(
        "".join(json.dumps({"id": r[0], "y_hard": {"tool": "get_industry_stocks",
                                                   "args": {"industry": r[2]}}}, ensure_ascii=False) + "\n"
                for r in rows), encoding="utf-8")
    return d


def selftest() -> int:
    bad = 0
    seen = []   # ⛔ 不手写「N 项」：数出来的，否则它会悄悄漂

    def chk(name, cond, extra=""):
        nonlocal bad
        seen.append(cond)
        print(("  ✓ " if cond else "  ✗ ") + name + ("  " + extra if extra else ""))
        if not cond:
            bad += 1

    with tempfile.TemporaryDirectory() as td:
        T = pathlib.Path(td)
        r_tasks = [
            {"id": "r1", "input": "[契约补充] 说明\n\n游戏行业有哪些股票？", "slots": {"sw": "传媒", "industry": "游戏"}},
            {"id": "r2", "input": "[契约补充] 说明\n\n游戏行业有哪些股票？", "slots": {"sw": "传媒", "industry": "游戏"}},
            {"id": "r3", "input": "[契约补充] 说明\n\n生猪行业有哪些股票？", "slots": {"sw": "农林牧渔", "industry": "生猪"}},
        ]
        # ① 坏样本：训练里逐字有「游戏行业有哪些股票？」，目标 = 传媒 ⇒ L2 必须红
        leaky = _mk(T, "leaky", r_tasks, [("a1", "游戏行业有哪些股票？", "传媒")])
        c, _ = load_ruler_clusters(leaky)
        bq, n = load_corpus(leaky)
        per, tot = census(c, bq)
        rc, msg = verdict(tot, unchecked=bool(n))
        chk("① 逐字+同目标 ⇒ L2=2 题", tot[L2] == 2, str(tot))
        chk("① rc=1（红）", rc == 1, msg)
        chk("① 生猪簇仍是 L0（不是全簇都红）", len(per["农林牧渔<-生猪"][L0]) == 1)

        # ② 同句但目标不同 ⇒ L1，rc=0 但**必须报告**（⛔ 不许折叠成干净）
        other = _mk(T, "other", r_tasks, [("a1", "游戏行业有哪些股票？", "电子")])
        c, _ = load_ruler_clusters(other)
        bq, n = load_corpus(other)
        per, tot = census(c, bq)
        rc, msg = verdict(tot, unchecked=bool(n))
        chk("② 同句异目标 ⇒ L2=0 / L1=2", tot[L2] == 0 and tot[L1] == 2, str(tot))
        chk("② rc=0 但话里点出 L1", rc == 0 and "L1" in msg, msg)

        # ③ 干净样本：必须 **真的** 干净（证明 ② 的绿不平凡）
        clean = _mk(T, "clean", r_tasks, [("a1", "燃气行业有哪些股票？", "公用事业")])
        c, _ = load_ruler_clusters(clean)
        bq, n = load_corpus(clean)
        per, tot = census(c, bq)
        rc, msg = verdict(tot, unchecked=bool(n))
        chk("③ 无重叠 ⇒ L2=0 / L1=0", tot[L2] == 0 and tot[L1] == 0, str(tot))
        chk("③ 且语料侧**真读到了**（0 条可解析就会误判干净）",
            len(bq) == 1, "by_q=%d" % len(bq))

        # ④ 语料侧读不出来 ⇒ UNCHECKED + rc=2（⛔ 不是「无泄漏」）
        bare = T / "bare"
        bare.mkdir()
        (bare / "tasks.jsonl").write_text(json.dumps(r_tasks[0], ensure_ascii=False) + "\n", encoding="utf-8")
        c, _ = load_ruler_clusters(bare)
        bq, n = load_corpus(bare)
        per, tot = census(c, {})
        rc, msg = verdict(tot, unchecked=bool(n))
        chk("④ 缺语料 ⇒ rc=2 且说「判不了」", rc == 2 and "判不了" in msg, msg)
        chk("④ 判不了时**不许**有干净簇", clean_clusters({"x<-y": {L2: [], L1: [], L0: []}}, True) == [])

        # ⑤ 尺子缺 slots ⇒ 逐条列出，⛔ 不静默
        noslot = T / "noslot"
        noslot.mkdir()
        (noslot / "tasks.jsonl").write_text(json.dumps({"id": "x", "input": "?"}, ensure_ascii=False) + "\n",
                                            encoding="utf-8")
        c, notes = load_ruler_clusters(noslot)
        chk("⑤ 缺 slots 的题被列出", bool(notes) and "判不了" in notes[0], notes[0][:40] if notes else "")

        # ⑥ 别名对口径：**措辞不同**但同一对映射 ⇒ 逐字尺看不见、别名尺必须看见
        alt = _mk(T, "alt", [
            {"id": "x1", "input": "[契约补充] 说明\n\n白酒板块的上市公司有哪些？",
             "slots": {"sw": "食品饮料", "industry": "白酒"}},
        ], [("a1", "有哪些白酒类上市公司？", "食品饮料")])
        c, _ = load_ruler_clusters(alt)
        bq, _n = load_corpus(alt)
        _p, tot_q = census(c, bq)
        rows, _n2 = load_corpus_rows(alt)
        _p2, tot_a = census_alias(c, rows)
        chk("⑥ 逐字尺看不见（L2=0）", tot_q[L2] == 0, str(tot_q))
        chk("⑥ 别名尺看得见（L2=1）", tot_a[L2] == 1, str(tot_a))

        # ⑦ 别名尺也会放过：映射根本没教过 ⇒ L2=0（证明 ⑥ 的绿/红都不平凡）
        none = _mk(T, "none", [
            {"id": "x1", "input": "白酒板块的上市公司有哪些？", "slots": {"sw": "食品饮料", "industry": "白酒"}},
        ], [("a1", "有哪些啤酒类上市公司？", "食品饮料")])
        c, _ = load_ruler_clusters(none)
        rows, _n3 = load_corpus_rows(none)
        _p3, tot_n = census_alias(c, rows)
        chk("⑦ 同目标但口语名不同 ⇒ 别名尺 L2=0", tot_n[L2] == 0, str(tot_n))
        # ⑦b 裸子串的坑：目标写成「房地产」，尺子的口语名是「地产」⇒ 必须**不**命中
        bare2 = _mk(T, "bare2", [
            {"id": "x1", "input": "地产行业有哪些股票？", "slots": {"sw": "房地产", "industry": "地产"}},
        ], [("a1", "房地产行业有哪些股票？", "房地产")])
        c, _ = load_ruler_clusters(bare2)
        rows, _n4 = load_corpus_rows(bare2)
        _p4, tot_b = census_alias(c, rows)
        chk("⑦b 「地产」不因 `房地产` 而误命中", tot_b[L2] == 0, str(tot_b))

        # ⑧ 没有 holdout_key ⇒ 判不了（⛔ 不是干净）
        mf = T / "nokey"
        mf.mkdir()
        (mf / "MANIFEST.json").write_text(json.dumps({"purpose": "簇级留出：15 个训练没教过的行业"},
                                                     ensure_ascii=False), encoding="utf-8")
        k, note = declared_key(mf)
        chk("⑧ 散文声称留出但无 holdout_key ⇒ key=None 且说判不了", k is None and "判不了" in note, note[:40])
        k2, _ = declared_key(leaky)   # `leaky` 目录里没有 MANIFEST
        chk("⑧b 尺目录无 MANIFEST ⇒ 也判不了", k2 is None)

        # ⑨ 别名尺**不许**复用逐字尺的「✓ 0 题 L2 / 0 题 L1」话术 ——
        # 别名尺根本没有 L1 这一档，那句话 = 把【没查】说成【查过且干净】。
        _rc9, _m9 = verdict({L2: 0, L1: 0, L0: 3, UNCHECKED: 0}, unchecked=False, key="alias_pair")
        chk("⑨ 别名尺的话术不许声称查过 L1",
            "L1" in _m9 and "不查" in _m9, _m9)

        # ⑩ 别名尺有 L2 时必须红，且话里点明是「配对被教过」而不是「逐字背题」
        _rc10, _m10 = verdict({L2: 3, L1: 0, L0: 0, UNCHECKED: 0}, unchecked=False, key="alias_pair")
        chk("⑩ 别名尺 L2 ⇒ 红且说清是配对不是逐字",
            _rc10 == 1 and "被教过" in _m10 and "逐字" not in _m10, _m10)

        # ⚠ 下界断言：项数只会多不会少（准则：数出来的闸必须断言下界）
        chk("⑪ 自测项数下界 ≥ 13", len(seen) >= 13, "实际 %d" % (len(seen) + 1))

    print("\n自测 %d 项 · 失败 %d" % (len(seen), bad))
    return 0 if bad == 0 else 1


# ────────────────────────── 主入口 ──────────────────────────
def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ruler", help="尺目录（含 tasks.jsonl）")
    ap.add_argument("--corpus", action="append", default=[], help="训练语料目录（可多次给）")
    ap.add_argument("--out", help="把普查写成 JSON")
    ap.add_argument("--strict", action="store_true", help="有 L2 ⇒ rc=1")
    ap.add_argument("--key", choices=("auto", "question", "alias_pair"), default="auto",
                    help="留出键。auto = 读尺子 MANIFEST 自己声明的 holdout_key；"
                         "缺声明 ⇒ 判不了 (rc=2)，⛔ 不猜")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    if not a.ruler or not a.corpus:
        ap.error("要 --ruler 与至少一个 --corpus（或 --selftest）")

    ruler = pathlib.Path(a.ruler)
    if not ruler.is_absolute():
        ruler = ROOT / ruler
    if a.key == "auto":
        key, knote = declared_key(ruler)
        print("留出键: %s  ← %s" % (key or "⚠ 判不了", knote))
        if key is None:
            # ⛔ 没有声明就**不许**默认成 question —— 那是「我替尺子选了一把尺」
            print("⛔ 判不了：尺子没声明 `holdout_key`。显式给 --key question|alias_pair 才继续。")
            return 2
    else:
        key = a.key
        dk, knote = declared_key(ruler)
        print("留出键: %s（--key 强制）· 尺子自称 %s ← %s" % (key, dk or "未声明", knote))

    clusters, notes = load_ruler_clusters(ruler)
    print("尺 = %s · 簇 %d 个 · 题 %d 条" % (ruler.name, len(clusters), sum(len(v) for v in clusters.values())))
    for n in notes:
        print("  " + n)

    report, worst = {}, 0
    for cpath in a.corpus:
        corpus = pathlib.Path(cpath)
        if not corpus.is_absolute():
            corpus = ROOT / corpus
        by_q, cnotes = load_corpus(corpus)
        unchecked = not by_q
        if key == "alias_pair":
            rows, anotes = load_corpus_rows(corpus)
            cnotes = cnotes + [n for n in anotes if n not in cnotes]
            per, tot = census_alias(clusters, rows)
        else:
            per, tot = census(clusters, by_q)
        rc, msg = verdict(tot, unchecked=unchecked, key=key)
        leaked = sorted(k for k, v in per.items() if v[L2])
        clean = clean_clusters(per, unchecked)
        print("\n== %s ==" % corpus.name)
        for n in cnotes:
            print("  " + n)
        if key == "alias_pair":
            print("  L2(该别名对被教过) %d 题 · L0 %d 题 · (L1 本尺不查)" % (tot[L2], tot[L0]))
        else:
            print("  L2(逐字+同目标) %d 题 · L1(同句异目标) %d 题 · L0 %d 题" % (tot[L2], tot[L1], tot[L0]))
        print("  %s" % msg)
        print("  有 L2 的簇 %d/%d：%s" % (len(leaked), len(per), leaked))
        # ⛔ 语料侧读不出来时**不许**打「干净簇」—— 那正是「判不了被读成通过」
        if unchecked:
            print("  ⛔ 干净簇：**不列**（本次判不了，⛔ 不许把 0 泄漏读成干净）")
            clean = []
        else:
            print("  干净簇 %d/%d（⛔ L1 不算干净）：%s" % (len(clean), len(per), clean))
        report[corpus.name] = {"key": key, "per_cluster": per, "totals": tot, "rc": rc, "msg": msg,
                               "unchecked": unchecked, "leaked": leaked, "clean": clean, "notes": cnotes}
        worst = max(worst, rc)

    if a.out:
        out = pathlib.Path(a.out)
        if not out.is_absolute():
            out = ROOT / out
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps({"ruler": str(ruler), "corpora": report}, ensure_ascii=False, indent=1),
                       encoding="utf-8")
        print("\n落盘:", out)
    if a.strict and worst == 1:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
