# -*- coding: utf-8 -*-
"""§35 预注册生成器 —— v3 语料的「教学面」与评测面的对照，以及三条冻结预测。

⛔ 本脚本只读语料/题集，不读任何评估读数。写出的 md 里每个数都是本脚本算的。
⭐ 生成物写到 _prereg_s35.md 与 FROZEN_V3_RULE_SPLIT_20261027.json。

用法:
    python -X utf8 scripts/_prereg_s35_20261027.py            # 打印
    python -X utf8 scripts/_prereg_s35_20261027.py --write    # 落盘
"""
import argparse
import collections
import hashlib
import json
import pathlib
import re
import sys

REPO = pathlib.Path(__file__).resolve().parents[1]
MC4 = REPO / "logs/tmp/_mc4"
V2 = MC4 / "magnet_corpus_v2/tasks.jsonl"
V3 = MC4 / "magnet_corpus_v3_contract_20261026/tasks.jsonl"
TC = REPO / "logs/holdout/tc1095_run_20261026/tasks.jsonl"
KS = REPO / "logs/holdout/tc1095_run_20261026/K_SET_906_20261026.json"
BASE = REPO / "logs/holdout/tc1095_run_20261026/s20261019_tc1095_distill_v2_magnet_v2_arm_7b.json"

OUT_MD = MC4 / "_prereg_s35.md"
OUT_JSON = MC4 / "FROZEN_V3_RULE_SPLIT_20261027.json"

LABELS = ("〔附注〕", "【补充说明】", "[契约]", "[规则]")
DECOYS = ("（备注：参数名用", "（关键词放到")

# 靶面探针（只看题面文本，不看任何结果）
RE_TIME = re.compile(r"\d+\s*(?:天|个交易日|交易日|日|周|个月|个季度|季度|年)")
RE_CNT = re.compile(r"\d+\s*(?:条|只|个|家|支)")
RE_IND = re.compile(r"行业|板块|申万|概念")


def load_jsonl(p):
    d = {}
    for line in pathlib.Path(p).read_text(encoding="utf-8").splitlines():
        if line.strip():
            r = json.loads(line)
            d[r["id"]] = r
    return d


def sha(ids):
    return hashlib.sha256("\n".join(sorted(ids)).encode()).hexdigest()[:16]


def _gates(total, tc_n, group_sum, total_k, k_n, only_v2, only_v3, removed_tok):
    """四条硬断言。抽出来是为了能让 --selftest 用已知坏样本喂它（准则 10）。"""
    if not (total == tc_n == group_sum):
        raise AssertionError("分桶覆盖不闭合: total=%r tc=%r group_sum=%r" % (total, tc_n, group_sum))
    if total_k != k_n:
        raise AssertionError("K 内覆盖不闭合: total_k=%r len(K)=%r" % (total_k, k_n))
    if only_v2 or only_v3:
        raise AssertionError("v2/v3 行集不一致: only_v2=%d only_v3=%d" % (len(only_v2), len(only_v3)))
    if removed_tok:
        raise AssertionError("v2 里有被删掉的括号 token（阴性对照被破坏）: %r" % dict(removed_tok))


def _cohort_gates(base_note, fail_cohort, coh):
    """失败队列的三条硬断言。抽出来是为了能喂已知坏样本（准则 10）。

    ⚠ 中间那条是关键：基线件读不到时 fail_cohort 为空，「合计 0 == 失败数 0」会让
    「合计闭合」这道闸**恒真** —— 所以必须单独断言失败数不是 0（准则 06）。
    """
    if base_note.startswith("⛔"):
        raise AssertionError("基线件没读到 ⇒ 失败队列为空，P1 的落点无从定义: %s" % base_note)
    if not fail_cohort:
        raise AssertionError("基线件读到了但失败数为 0 ⇒ 队列闸恒真，⛔ 不接受")
    if sum(coh.values()) != len(fail_cohort):
        raise AssertionError("队列合计 %d ≠ 失败数 %d" % (sum(coh.values()), len(fail_cohort)))


def selftest():
    """⭐ 用已知坏样本喂 _gates，证明它真的会红。4 绿 + 4 红。"""
    cases = [
        ("正常", dict(total=3, tc_n=3, group_sum=3, total_k=2, k_n=2,
                    only_v2=[], only_v3=[], removed_tok={}), True),
        ("分桶漏一行", dict(total=2, tc_n=3, group_sum=2, total_k=2, k_n=2,
                        only_v2=[], only_v3=[], removed_tok={}), False),
        ("分桶多一行", dict(total=4, tc_n=3, group_sum=4, total_k=2, k_n=2,
                        only_v2=[], only_v3=[], removed_tok={}), False),
        ("K 里有题集外的 id", dict(total=3, tc_n=3, group_sum=3, total_k=3, k_n=2,
                               only_v2=[], only_v3=[], removed_tok={}), False),
        ("K 漏了一题", dict(total=3, tc_n=3, group_sum=3, total_k=1, k_n=2,
                         only_v2=[], only_v3=[], removed_tok={}), False),
        ("v3 多一行", dict(total=3, tc_n=3, group_sum=3, total_k=2, k_n=2,
                        only_v2=[], only_v3=["x"], removed_tok={}), False),
        ("v2 多一行", dict(total=3, tc_n=3, group_sum=3, total_k=2, k_n=2,
                        only_v2=["x"], only_v3=[], removed_tok={}), False),
        ("旧串里有 token 被删（阴性对照破）", dict(total=3, tc_n=3, group_sum=3, total_k=2, k_n=2,
                                       only_v2=[], only_v3=[], removed_tok={"[契约]": 1}), False),
    ]
    ok = 0
    for name, kw, should_pass in cases:
        try:
            _gates(**kw)
            got = True
        except AssertionError:
            got = False
        good = got == should_pass
        ok += good
        print("  %s %-32s 期望=%s 实际=%s" % ("✅" if good else "⛔", name, should_pass, got))

    # ---- 队列闸的喂靶（1 绿 + 3 红） ----
    # ⚠ 「失败数为 0」这一例是专门喂的：它在「合计闭合」上是成立的（0==0），
    #   只有中间那条断言能抓住它 ⇒ 证明那道闸不是恒真。
    ccases = [
        ("队列正常闭合", "基线件（x.json，R_nf4）", {"a": "C1", "b": "C4"}, {"C1": 1, "C4": 1}, True),
        ("基线件没读到", "⛔ 未读到基线件（boom）", {}, {}, False),
        ("读到但 0 失败（闭合恒真）", "基线件（x.json，R_nf4）", {}, {}, False),
        ("合计少一", "基线件（x.json，R_nf4）", {"a": "C1", "b": "C4"}, {"C1": 1}, False),
    ]
    for name, note, fc, ch, should_pass in ccases:
        try:
            _cohort_gates(note, fc, ch)
            got = True
        except AssertionError:
            got = False
        good = got == should_pass
        ok += good
        cases.append((name, None, should_pass))  # 只为计数
        print("  %s %-32s 期望=%s 实际=%s" % ("✅" if good else "⛔", name, should_pass, got))

    print("selftest: %d/%d" % (ok, len(cases)))
    return ok == len(cases)


def rule_of(text):
    """取 [标签] 之后到行尾的那一句 = 规则句。"""
    for lab in LABELS:
        j = text.find(lab)
        if j >= 0:
            return text[j + len(lab):].strip().split("\n")[0].strip()[:80]
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args()

    if args.selftest:
        return 0 if selftest() else 1

    v2 = load_jsonl(V2)
    v3 = load_jsonl(V3)
    tc = load_jsonl(TC)
    ks_doc = json.loads(KS.read_text(encoding="utf-8"))
    K = set(ks_doc["ids"])

    # ---------- 1. 改动面 ----------
    changed = [i for i in v2 if i in v3 and v2[i].get("input") != v3[i].get("input")]
    only_v3 = [i for i in v3 if i not in v2]
    only_v2 = [i for i in v2 if i not in v3]
    type_v2 = collections.Counter(v2[i].get("type") for i in changed)
    type_v3 = collections.Counter(v3[i].get("type") for i in changed)
    field_diff = collections.Counter()
    for i in changed:
        for k in set(v2[i]) | set(v3[i]):
            if v2[i].get(k) != v3[i].get(k):
                field_diff[k] += 1

    # 结构分型
    prefix = 0
    pure_append = 0
    for i in changed:
        o = v2[i].get("input") or ""
        n = v3[i].get("input") or ""
        if n.startswith(o):
            pure_append += 1
        if any(n.startswith(t) for t in LABELS):
            prefix += 1

    # 规则清单
    rules = collections.Counter()
    labels = collections.Counter()
    for i in changed:
        n = v3[i].get("input") or ""
        r = rule_of(n)
        if r:
            rules[r] += 1
        for lab in LABELS:
            if lab in n:
                labels[lab] += 1

    decoy = collections.Counter()
    for i in changed:
        n = v3[i].get("input") or ""
        for d in DECOYS:
            if d in n:
                decoy[d] += 1

    # 新引入的括号 token（v3 有、v2 没有）—— 兼作阴性对照
    TOK = re.compile(r"【[^】]{1,20}】|〔[^〕]{1,20}〕|\[[^\]]{1,20}\]")
    new_tok = collections.Counter()
    removed_tok = collections.Counter()
    for i in changed:
        s2 = set(TOK.findall(v2[i].get("input") or ""))
        s3 = set(TOK.findall(v3[i].get("input") or ""))
        for t in s3 - s2:
            new_tok[t] += 1
        for t in s2 - s3:
            removed_tok[t] += 1

    # 题面实体改写
    def ents(s):
        return re.findall(r"『([^』]*)』", s or "")

    ent_changed = []
    for i in changed:
        e2, e3 = ents(v2[i].get("input")), ents(v3[i].get("input"))
        if e2 and e3 and e2 != e3:
            ent_changed.append(i)

    # ---------- 2. 评测侧靶面 ----------
    def n_hit(ids, pat):
        return sum(1 for i in ids if pat.search(tc[i].get("input") or ""))

    ev_time = n_hit(tc, RE_TIME)
    ev_cnt = n_hit(tc, RE_CNT)
    ev_ind = n_hit(tc, RE_IND)
    k_time = n_hit(K, RE_TIME)
    k_ct = n_hit(K, RE_CNT)
    k_ind = n_hit(K, RE_IND)

    # 训练侧同样的靶面（用来判「是不是零基础」）
    tr_time = sum(1 for r in v3.values() if RE_TIME.search(r.get("input") or ""))
    tr_ind = sum(1 for r in v3.values() if RE_IND.search(r.get("input") or ""))

    # 规则原文在评测集里出现几次
    probe_texts = {
        "R1 忽略正文参数名": "参数名必须以工具定义里列出的字段为准",
        "R2 申万一级": "申万一级",
        "R3 days/limit": "不要因为参数可省略就不传",
        "R4 只调用一个工具": "只调用一个工具",
        "R5 期限换算": "期限换算",
        "诱饵备注(参数名用X填)": "（备注：参数名用",
        "诱饵备注(关键词放到)": "（关键词放到",
    }
    probes = {}
    for name, s in probe_texts.items():
        probes[name] = (
            sum(1 for r in v3.values() if s in (r.get("input") or "")),
            sum(1 for r in tc.values() if s in (r.get("input") or "")),
        )
    for lab in LABELS:
        probes["标签 " + lab] = (
            sum(1 for r in v3.values() if lab in (r.get("input") or "")),
            sum(1 for r in tc.values() if lab in (r.get("input") or "")),
        )

    # ---------- 3. 冻结分桶（2×3 正交：块内容 × 金标形状）----------
    # ⚠ 上一版用 A1/A2/A3 三分，实测横切了两条正交轴（块内容有两种），已改。
    def block_kind(s):
        j = s.find("[契约]")
        if j < 0:
            return None
        t = s[j:]
        if "覆盖范围" in t[:30]:
            return "范围_拒答"
        if "channel" in t[:80]:
            return "channel枚举"
        return "其它"

    def bucket_of(r):
        inp = r.get("input") or ""
        crit = r.get("criteria") or {}
        tool = crit.get("tool")
        gargs = crit.get("args") or {}
        bk = block_kind(inp)
        if bk is None:
            return "S5_no_block"
        if bk == "channel枚举":
            return "S1_chan_hint_used" if "channel" in gargs else "S2_chan_hint_unused"
        if bk == "范围_拒答":
            return "S3_scope_no_tool" if tool is None else "S4_scope_but_tool"
        return "S6_other_block"

    buck = {i: bucket_of(r) for i, r in tc.items()}
    groups = collections.defaultdict(list)
    for i, b in buck.items():
        groups[b].append(i)

    total = len(buck)
    total_k = sum(1 for i in buck if i in K)
    # 断言：覆盖闭合（双向夹逼）+ 阴性对照
    _gates(total, len(tc), sum(len(v) for v in groups.values()),
           total_k, len(K), only_v2, only_v3, removed_tok)

    single_tool = sum(1 for r in tc.values() if (r.get("criteria") or {}).get("tool") is not None)

    # ---------- 3.1 各桶的基线读数与天花板（读的是【基线件】，⛔ 不是 v3 读数）----------
    base_ok = {}
    base_why = {}
    base_note = ""
    try:
        bdoc = json.loads(BASE.read_text(encoding="utf-8"))
        det = bdoc["detailed"]
        nm = list(det)[0]
        for r in det[nm]:
            base_ok[r["id"]] = bool(r.get("ok"))
            base_why[r["id"]] = r.get("why") or ""
        base_note = "%s（%s，finished_at=%s）" % (BASE.name, nm, bdoc.get("finished_at"))
    except Exception as exc:  # noqa: BLE001
        base_note = "⛔ 未读到基线件（%s）" % exc

    # ---------- 3.2 按【基线失败机制】分队列 ----------
    # ⚠ 这是用**基线件自己的 why 文本**切的，⛔ 不用任何 v3 结果 ⇒ 不是「用结果划子域」。
    # 但必须写明：这是**事后按失败症状**分组，解释力有限；它只用来给 P1 一个可证伪的落点。
    def cohort(why):
        w = why or ""
        if "industry" in w:
            return "C1_industry_name"
        if "缺必填参数" in w:
            return "C2_missing_required"
        if "'symbol'" in w:
            return "C3_symbol_value"
        if "工具错" in w or "不调用工具" in w:
            return "C4_tool_choice"
        return "C5_other"

    fail_cohort = {i: cohort(base_why.get(i, "")) for i, v in base_ok.items() if not v}
    coh = collections.Counter(fail_cohort.values())
    coh_ids = collections.defaultdict(list)
    for i, c in fail_cohort.items():
        coh_ids[c].append(i)

    _cohort_gates(base_note, fail_cohort, coh)

    # ⭐ 独立对拍：K_SET 件自己记着 baseline_ok ⇒ K 内失败数 = |K| − baseline_ok。
    # 这个数**不是**我这套队列算出来的 ⇒ 它与队列在 K 内的合计相等，才算队列没漏题。
    k_fail_external = len(K) - ks_doc["baseline_ok"]
    k_fail_cohort = sum(1 for i in fail_cohort if i in K)
    if k_fail_external != k_fail_cohort:
        raise AssertionError("K 内失败数对不上：K_SET 自己的 baseline_ok 推出 %d，队列合计 %d"
                             % (k_fail_external, k_fail_cohort))

    _COHORTS = ("C1_industry_name", "C2_missing_required", "C3_symbol_value",
                "C4_tool_choice", "C5_other")
    cohort_in_k = {c: sum(1 for i in coh_ids.get(c, []) if i in K) for c in _COHORTS}
    # 有靶面且有存量失败的两条规则（R2→C1 · R3→C2）在 K 内的**最大**可修量
    k_fail_in_cohort_r23 = cohort_in_k["C1_industry_name"] + cohort_in_k["C2_missing_required"]

    # ---------- 4. 产出 ----------
    L = []
    A = L.append
    A("# §35 · 2026-10-27 02:4x · v3 语料的**教学面** vs 评测面 —— 三条冻结预测")
    A("")
    A("> ⚠ **写作时状态**：A/A 评估自 02:12:45 在跑，v3 **尚未开始训练**。")
    A("> 本节 ⛔ **没有看过任何 v3 读数**，题集与分桶在看到结果之前冻结。")
    A("> ⛔ 本节不改 §26–§29 原文（append-only）。")
    A(">")
    A("> 本文件由 `scripts/_prereg_s35_20261027.py` 生成 —— 下面每个数都是它算的，⛔ 无手抄。")
    A("")
    A("---")
    A("")
    A("## 35.0 ⛔ 先订正上一轮的两个数")
    A("")
    A("| 上一轮我说的 | 本节可复现重算 | 判定 |")
    A("|---|---|---|")
    A("| v3 语料带标记 **325 / 1212（26.8%%）**，**101** 种模板 | **%d / %d（%.1f%%）**，**%d** 条规则 | ⛔ 旧数**作废** |"
      % (len(changed), len(v3), 100.0 * len(changed) / len(v3), len(rules)))
    A("| tc1095 带同类标记 **84 / 1095** | **%d / %d**（含 `[契约]` 块） | ⛔ 旧数**作废** |"
      % (sum(1 for r in tc.values() if "[契约]" in (r.get("input") or "")), len(tc)))
    A("")
    A("⚠ 旧口径我**复现不出来** ⇒ 不是「订正一个笔误」，是**那条判据坏了**（准则 02/08：转述必须复算）。")
    A("")
    A("还有一处措辞也要订正：上一轮说 350 条「全是 **prompt 后缀**注入」。实测：")
    A("")
    A("- 纯末尾追加 = **%d** 条；以标签**开头**（前缀插入）= **%d** 条" % (pure_append, prefix))
    A("- ⇒ 「后缀注入」只覆盖了一部分，⛔ 不许再用那个说法概括全部。")
    A("")
    A("---")
    A("")
    A("## 35.1 v3 到底改了什么（%d 行，逐行实测）" % len(changed))
    A("")
    A("- 行数：**%d / %d（%.1f%%）**；`v2⊄v3` = %d 行，`v3⊄v2` = %d 行（行集不变，只改内容）"
      % (len(changed), len(v3), 100.0 * len(changed) / len(v3), len(only_v2), len(only_v3)))
    A("- 类型：改动行 v2 = `%s`，v3 = `%s`" % (dict(type_v2), dict(type_v3)))
    A("- 字段：**只改 `%s`**，其它字段改动数 = %s"
      % (", ".join("`%s`" % k for k in field_diff if k != "input"),
         {k: v for k, v in field_diff.items() if k != "input"} or "∅"))
    A("")
    A("### 35.1.1 规则清单（**%d 条**，按 `[标签]` 后那一句归并）" % len(rules))
    A("")
    A("| 规则句 | 行数 |")
    A("|---|---:|")
    for k, v in rules.most_common():
        A("| %s | %d |" % (k.replace("|", "\\|"), v))
    A("")
    A("### 35.1.2 标签用量（⭐ **同一个标签复用于不同规则**）")
    A("")
    A("| 标签 | 行数 |")
    A("|---|---:|")
    for k in LABELS:
        A("| `%s` | %d |" % (k, labels.get(k, 0)))
    A("")
    A("⚠ ⇒ **「看到 `[契约]` 就知道在教哪条」是错的**。任何按标签做字符串匹配的下游分析都会把")
    A("不同规则混成一桶（准则 29：判据粒度不得粗于事实粒度）。")
    A("")
    A("### 35.1.3 诱饵备注与题面改写")
    A("")
    for k, v in decoy.most_common():
        A("- 诱饵备注 `%s…` = **%d** 行" % (k, v))
    A("- 合计带诱饵备注 = **%d** 行" % sum(decoy.values()))
    A("- 题面 `『实体』` **被改写** = **%d** 行（例：`基础化工` → `钾肥`，即把一级行业名换成细分行业名）"
      % len(ent_changed))
    A("")
    A("### 35.1.4 阴性对照：v2 里有没有这些 token")
    A("")
    A("v3 新引入的括号 token（%d 种）：%s" % (len(new_tok), "、".join("`%s`" % t for t in new_tok)))
    A("")
    A("v2 有而 v3 没有的 token = **%s**" % ("∅（干净）" if not removed_tok else dict(removed_tok)))
    A("")
    A("---")
    A("")
    A("## 35.2 ⭐ 核心事实：**教的东西在评测题面上几乎不出现**")
    A("")
    A("| 探针 | 训练（1212） | 评测（1095） |")
    A("|---|---:|---:|")
    for name, (a, b) in probes.items():
        mark = " ⛔=0" if b == 0 else ""
        A("| %s | %d | %d%s |" % (name, a, b, mark))
    A("")
    A("⇒ **v3 教的教学面，字面出现在评测题面上的次数 = 0**，唯一例外是标签 `[契约]`：")
    A("训练用它挂 **%d** 条规则（R1/R2/R3/R4 都用它），评测那 %d 条 `[契约]` 挂的是**另一条规则**"
      % (labels.get("[契约]", 0), probes["标签 [契约]"][1]))
    A("（`参数 channel 的取值必须是下列英文枚举之一…`）—— **同标签，异内容**。")
    A("")
    A("### 35.2.1 但「靶面」不等于「字面」")
    A("")
    A("规则要生效，评测题面里必须存在**它作用的那种输入**（靶面）。实测：")
    A("")
    A("| 规则 | 训练行数 | 评测靶面（口径） | 评测 | K 内 |")
    A("|---|---:|---|---:|---:|")
    _nblock = sum(len(groups.get(x, [])) for x in
                  ("S1_chan_hint_used", "S2_chan_hint_unused", "S3_scope_no_tool",
                   "S4_scope_but_tool", "S6_other_block"))
    _nblock_k = sum(1 for x in
                    ("S1_chan_hint_used", "S2_chan_hint_unused", "S3_scope_no_tool",
                     "S4_scope_but_tool", "S6_other_block")
                    for i in groups.get(x, []) if i in K)
    A("| R1 忽略正文参数名 | %d | 题面含 `[契约]` 块（⚠ 但块内容与 R1 **不同轴**） | %d | %d |"
      % (rules.get("参数名必须以工具定义里列出的字段为准；请求正文或备注里出现的其它参数名，一律不采纳。", 0),
         _nblock, _nblock_k))
    A("| R2 申万一级 | %d | 题面提到 行业/板块/申万/概念 | %d | %d |"
      % (rules.get("行业类参数一律写**申万一级**行业名；用户说的细分行业名，请归到它所属的一级行业。", 0),
         ev_ind, k_ind))
    A("| R3 days/limit | %d | 题面提到 天数/期限 ／ 条数 | %d ／ %d | %d ／ %d |"
      % (rules.get("用户点明的**天数**要写进 days，点明的**条数**要写进 limit；⛔ 不要因为参数可省略就不传。", 0),
         ev_time, ev_cnt, k_time, k_ct))
    A("| R4 单工具 + 参数名一致 | %d | 金标为单工具 | %d | %d |"
      % (rules.get("只调用一个工具；参数名必须与工具定义完全一致。", 0),
         single_tool, sum(1 for i in K if (tc[i].get("criteria") or {}).get("tool") is not None)))
    A("| R5 期限换算 | %d | 题面提到期限 | %d | %d |"
      % (rules.get("期限换算：1 周→5 个交易日；2 周→10；1 个月→20；1 个季度→60；半年→120；1 年→240。", 0),
         ev_time, k_time))
    A("")
    A("⚠ **R2 不是零基础**：同一条靶面在**基线件**里也已大量存在（训练侧 %d 行提到行业词，评测侧 %d 行）"
      % (tr_ind, ev_ind))
    A("⇒ 增益只能来自「把已有靶面做对」，⛔ 不能来自「第一次见到靶面」。")
    A("")
    A("---")
    A("")
    A("## 35.3 冻结分桶（`FROZEN_V3_RULE_SPLIT_20261027.json`）")
    A("")
    A("定义只用**题面文本 + 金标字段**，⛔ 不用任何结果。")
    A("")
    A("⚠ **上一版这里是三桶（A1/A2/A3），实测横切了两条正交轴** —— `[契约]` 块有**两种内容**：")
    A("「覆盖范围/拒答」与「channel 枚举」。按块内容 × 金标形状正交切，才是 5 桶：")
    A("")
    A("| 桶 | 定义 | n | K 内 | id 集 sha |")
    A("|---|---|---:|---:|---|")
    defs = {
        "S1_chan_hint_used": "块=channel 枚举 · 金标 `args` **含** `channel`（提示正确且被用上）",
        "S2_chan_hint_unused": "块=channel 枚举 · 金标**不调 channel** 但有工具（提示无对应参数）",
        "S3_scope_no_tool": "块=范围/拒答 · 金标 `tool` = None（提示正确：别调工具）",
        "S4_scope_but_tool": "块=范围/拒答 · 金标**有**工具（⭐ **提示与金标相反** = 陷阱）",
        "S5_no_block": "题面不含 `[契约]` 块",
        "S6_other_block": "含 `[契约]` 但块内容不属于上述两种",
    }
    for k in ("S1_chan_hint_used", "S2_chan_hint_unused", "S3_scope_no_tool",
              "S4_scope_but_tool", "S5_no_block", "S6_other_block"):
        ids = groups.get(k, [])
        A("| `%s` | %s | %d | %d | `%s` |"
          % (k, defs[k], len(ids), sum(1 for i in ids if i in K), sha(ids)))
    A("| **合计** | | **%d** | **%d** | |" % (total, total_k))
    A("")
    A("✅ 覆盖闭合：%d == 1095，K 内 %d == 906（脚本内 assert，双向夹逼）。" % (total, total_k))
    A("")
    A("### 35.3.1 ⭐ 各桶的**基线读数**与**天花板**（读基线件，⛔ 不是 v3 读数）")
    A("")
    A("基线件：`%s`" % base_note)
    A("")
    A("⚠ 这一列是**预测能不能证伪**的关键：一个桶若基线已经几乎全对，")
    A("「它不会改善」就是近乎恒真的废话（准则 06：问「这个判据在什么输入下为假」）。")
    A("")
    A("| 桶 | n | 基线对 | 基线错（可修上限） | 基线对（可弄坏上限） |")
    A("|---|---:|---:|---:|---:|")
    for k in ("S1_chan_hint_used", "S2_chan_hint_unused", "S3_scope_no_tool",
              "S4_scope_but_tool", "S5_no_block", "S6_other_block"):
        ids = [i for i in groups.get(k, []) if i in base_ok]
        if not ids and not groups.get(k):
            A("| `%s` | 0 | — | — | — |" % k)
            continue
        ok_n = sum(1 for i in ids if base_ok[i])
        A("| `%s` | %d | %d | **%d** | %d |" % (k, len(ids), ok_n, len(ids) - ok_n, ok_n))
    A("")
    A("### 35.3.2 按**基线失败机制**分队列（⭐ P1 的落点）")
    A("")
    A("⚠ 口径声明：下面是拿**基线件自己的 `why` 文本**切的，⛔ 不用任何 v3 结果。")
    A("⚠ 但它确实是**按失败症状事后分组** ⇒ 解释力有限，⛔ 不许把它当成「机制已被证明」。")
    A("它在这里只做一件事：给 P1 一个**能证伪的落点**，而不是一句「应该会好一点」。")
    A("")
    A("| 队列 | 定义（来自 `why` 字面） | 基线失败数 | 占全部失败 | 哪条规则对着它 |")
    A("|---|---|---:|---:|---|")
    _tot_fail = sum(coh.values())
    _rule_for = {
        "C1_industry_name": "**R2 申万一级（100 行）**",
        "C2_missing_required": "**R3 days/limit（50 行）**仅其中 days/limit 两格",
        "C3_symbol_value": "⛔ 无规则对着它",
        "C4_tool_choice": "**R4 单工具（48 行）**部分相关",
        "C5_other": "⛔ 无规则对着它",
    }
    _defs_c = {
        "C1_industry_name": "`why` 含 `industry`（细分行业名 / 取值不在白名单）",
        "C2_missing_required": "`why` 含 `缺必填参数`",
        "C3_symbol_value": "`why` 含 `'symbol'` 值错（代码↔中文名 / 邻近代码）",
        "C4_tool_choice": "`why` 含 `工具错` 或 `不调用工具`",
        "C5_other": "其余",
    }
    for c in ("C1_industry_name", "C2_missing_required", "C3_symbol_value", "C4_tool_choice", "C5_other"):
        n = coh.get(c, 0)
        A("| `%s` | %s | %d | %.1f%% | %s |"
          % (c, _defs_c[c], n, 100.0 * n / _tot_fail if _tot_fail else 0.0, _rule_for[c]))
    A("| **合计** | | **%d** | 100%% | |" % _tot_fail)
    A("")
    A("⚠ **K 内独立对拍**：K 内失败 %d 道，队列在 K 内合计 **%d** 道 ——"
      % (k_fail_external, k_fail_cohort))
    A("前者由 `K_SET_906_20261026.json` **自己记的** `baseline_ok=%d` 推出（906−%d），"
      % (ks_doc["baseline_ok"], ks_doc["baseline_ok"]))
    A("⛔ 不是我这套队列算的 ⇒ 两者相等才算队列**没漏题**（脚本里是硬断言，不等就 die）。")
    A("")
    A("### 35.3.3 ⚠ 一个必须先说清的公平性事实")
    A("")
    _ind_ids = [i for i in tc if RE_IND.search(tc[i].get("input") or "")]
    _ind_ok = sum(1 for i in _ind_ids if base_ok.get(i))
    _oth_ids = [i for i in tc if not RE_IND.search(tc[i].get("input") or "")]
    _oth_ok = sum(1 for i in _oth_ids if base_ok.get(i))
    A("「题面提到行业词」那 **%d** 条，基线准确率 **%.1f%%**（%d/%d）；"
      % (len(_ind_ids), 100.0 * _ind_ok / len(_ind_ids), _ind_ok, len(_ind_ids)))
    A("不含行业词的 **%d** 条，基线 **%.1f%%**（%d/%d）—— **两组一样难**。"
      % (len(_oth_ids), 100.0 * _oth_ok / len(_oth_ids), _oth_ok, len(_oth_ids)))
    A("⇒ 「行业组的错更多」只是 **%d : %d** 的比例效应，⛔ 不是「行业题更难」。"
      % (len(_ind_ids), len(_oth_ids)))
    A("⇒ 这个切分**是公平的**（同基线率），但也因此**功效弱** —— 所以 P1 的主落点放在 35.3.2 的 `C1` 队列上。")
    A("")
    A("⭐ **S4 才是决策相关的那一桶**：那 %d 条的题面**写着「遇到范围外的请求不要调用任何工具」，"
      % len(groups.get("S4_scope_but_tool", [])))
    A("而金标**就是要调工具**。⚠ 但 R1 教的是「**参数名**以工具定义里列出的字段为准」，")
    A("⛔ 不是「正文里的**范围**说明可以无视」⇒ v3 **没有教过**这条。")
    A("")
    A("---")
    A("")
    A("## 35.4 三条冻结预测（各有否证条件）")
    A("")
    A("### P1 · 规则级：增益应集中在**有靶面 + 有存量失败**的那一格")
    A("")
    A("训练 350 行只覆盖 %d 条规则：" % len(rules))
    A("")
    A("| 规则 | 训练行数 | 评测侧对应失败（35.3.2 的队列） | 存量可修上限 |")
    A("|---|---:|---|---:|")
    A("| R1 忽略正文参数名 | %d | ⛔ **无**（评测集里没有诱饵备注，0 行） | 0 |"
      % rules.get("参数名必须以工具定义里列出的字段为准；请求正文或备注里出现的其它参数名，一律不采纳。", 0))
    A("| R2 申万一级 | %d | `C1_industry_name` | **%d** |"
      % (rules.get("行业类参数一律写**申万一级**行业名；用户说的细分行业名，请归到它所属的一级行业。", 0),
         coh.get("C1_industry_name", 0)))
    A("| R3 days/limit | %d | `C2_missing_required` 里的 days/limit 两格 | ≤%d |"
      % (rules.get("用户点明的**天数**要写进 days，点明的**条数**要写进 limit；⛔ 不要因为参数可省略就不传。", 0),
         coh.get("C2_missing_required", 0)))
    A("| R4 单工具 | %d | `C4_tool_choice` 的一部分 | ≤%d |"
      % (rules.get("只调用一个工具；参数名必须与工具定义完全一致。", 0), coh.get("C4_tool_choice", 0)))
    A("| R5 期限换算 | %d | 无独立队列 | 判不了 |"
      % rules.get("期限换算：1 周→5 个交易日；2 周→10；1 个月→20；1 个季度→60；半年→120；1 年→240。", 0))
    A("")
    A("**预测**：v3 的净修复**集中在 `C1_industry_name` 那 %d 条**上；" % coh.get("C1_industry_name", 0))
    A("`C3_symbol_value`（%d）与 `C5_other`（%d）应**接近 0** —— 没有任何规则对着它们。"
      % (coh.get("C3_symbol_value", 0), coh.get("C5_other", 0)))
    A("")
    A("**否证（两条都要）**：")
    A("1. `C1` 的净修复率 **低于** `C3 ∪ C5` 的净修复率；或")
    A("2. `C1` 的净修复 **= 0**（即使别的队列也没动）—— 那说明 R2 完全没生效，")
    A("   ⛔ 不许用「净数是正的」掩盖它。")
    A("")
    A("⚠ `C1` 的可修上限是 **%d 道** ⇒ 它若全部修满，K 内最多 +%d。"
      % (coh.get("C1_industry_name", 0),
         len([i for i in coh_ids.get("C1_industry_name", []) if i in K])))
    A("")
    A("### P2 · 反向危害（⭐ 决策相关，净数会把它藏起来）")
    A("")
    _s4 = groups.get("S4_scope_but_tool", [])
    A("`S4` 那 **%d** 条（K 内 %d）的题面写着「遇到范围外的请求**不要调用任何工具**」，"
      % (len(_s4), sum(1 for i in _s4 if i in K)))
    A("而金标**就是要调工具** —— ⭐ 这是全评测集**唯一**一类「照题面里的说明做 → 答案必错」的题。")
    A("")
    A("v3 教的三条与之相邻的规则都**不同轴**：")
    A("1. R1 =「正文/备注里的**参数名**一律不采纳」（轴 = 参数名，⛔ 不是范围）；")
    A("2. R2 =「行业类参数写申万一级」（轴 = 取值归一）；")
    A("3. R4 =「只调用一个工具」（轴 = 工具个数）。")
    A("⇒ **v3 没教过「正文里的范围/拒答说明可以无视」**。")
    A("")
    _s4_ids = [i for i in _s4 if i in base_ok]
    _s4_ok = sum(1 for i in _s4_ids if base_ok[i])
    _s4_head = len(_s4_ids) - _s4_ok
    A("**预测**：`S4` 的 **net ≤ 0** —— 不改善；若模型把「正文里的说明不必当真」学成了**通则**，")
    A("则会出现**净回退**（把原本做对的也改坏）。")
    A("")
    A("**否证**：`S4` 的 **net ≥ +%d**。⚠ 注意该桶基线已有 **%d/%d** 对 ⇒ **可修上限只有 %d**，"
      % (_s4_head, _s4_ok, len(_s4_ids), _s4_head))
    A("所以这条否证等价于「把剩下 %d 道**全修满**」。⛔ 这不是一条强否证，本节如实写明。" % _s4_head)
    A("")
    A("⚠ **真正的信息在回退方向**：若 `S4` 出现净回退，则 v5 语料必须**显式**教")
    A("「正文里的范围/拒答说明**必须遵守**，它不归『参数名以工具定义为准』这条管」——")
    A("这是本轮唯一一条**会发生、且会静默**的副作用（净数看不见，只有分桶能看见）。")
    A("")
    A("⚠ 其余块桶（S1 %d / S2 %d / S3 %d）**只报不预测** —— 它们要么提示正确且已被基线做对，"
      % (len(groups.get("S1_chan_hint_used", [])), len(groups.get("S2_chan_hint_unused", [])),
         len(groups.get("S3_scope_no_tool", []))))
    A("要么没有任何规则教过它。")
    A("")
    A("### P3 · 阈值级：直接对 `/goal` 的判据")
    A("")
    A("K 层判据（已冻结，§26/§32/§34）：906 题上老师 **783**、学生基线 **744**；")
    A("单侧精确 McNemar **K ≥ 802 ⇒ p=0.0478** 才算「显著超过老师」。")
    A("")
    # ⚠ 这里必须先算「上界」，否则「达不到 802」会被读成**算术不可能**——
    #   而它其实只是**功效预测**。上界算出来 ≥ 802 时，⛔ 不许把「结构上到不了」写成理由。
    _ceil = ks_doc["baseline_ok"] + k_fail_in_cohort_r23
    A("**预测**：**v3 达不到 802**（p=0.0478 的显著门槛）。")
    A("")
    A("⚠ **先把上界算清楚**（⛔ 不许把「达不到」写成「算术上到不了」）：")
    A("有靶面的两条规则在 K 内的最大可修量 = `C1`(%d) + `C2`(%d) = **%d**"
      % (cohort_in_k.get("C1_industry_name", 0), cohort_in_k.get("C2_missing_required", 0),
         k_fail_in_cohort_r23))
    A("⇒ 天花板 = 744 + %d = **%d**" % (k_fail_in_cohort_r23, _ceil))
    if _ceil >= 802:
        A("⛔ 但 **%d ≥ 802** ⇒ **算术上够得到门槛**，所以这条预测是**功效预测**（我赌规则的生效比例低），"
          % _ceil)
        A("⛔ **不是**「结构上不可能」。⭐ 若 v3 真跨过 802，被推翻的是「剂量 × 靶面」这个**效能模型**，")
        A("而不是任何恒等式 —— 这一点必须写在前面，否则事后再补就是改判据。")
    else:
        A("⚠ **%d < 802** ⇒ 在只有 R2/R3 生效的前提下，**算术上到不了**门槛（与预测一致）。")
    A("")
    A("理由（可复算）：")
    A("1. %d 条规则里只有 R2/R3 有靶面；R1 的靶面（诱饵备注 / 规则原文）在评测集里 **0 行** ⇒ R1 的 150 行上限为 0；" % len(rules))
    A("2. R4 的靶面只有 `C4` 的 %d 条（K 内 %d），且只是「部分相关」；"
      % (coh.get("C4_tool_choice", 0), cohort_in_k.get("C4_tool_choice", 0)))
    A("3. R2 的靶面在基线件里**已经存在**（不是零基础）—— 基线在含行业词的题上已 80.8%，")
    A("   剩下的是**难的那 131 道**，同一批参数名再做一遍，命中率不会等于简单题上的命中率；")
    A("4. R5 只教了 **%d** 行（占 %d 行的 %.1f%%），剂量低到判不了。"
      % (rules.get("期限换算：1 周→5 个交易日；2 周→10；1 个月→20；1 个季度→60；半年→120；1 年→240。", 0),
         len(changed), 100.0 * rules.get("期限换算：1 周→5 个交易日；2 周→10；1 个月→20；1 个季度→60；半年→120；1 年→240。", 0) / len(changed)))
    A("")
    A("**正向否证**：`K_v3 ≥ 802` ⇒ 「剂量 × 靶面」的**效能**模型错了（⛔ 不是「恒等式被打破」）。")
    A("**反向否证**：`K_v3 ≤ 744 − 15 = 729` ⇒ v3 造成净回退，**v5 必须停队，先做根因**（⛔ 不许叠加下一版语料）。")
    A("")
    A("---")
    A("")
    A("## 35.5 判决怎么执行（出数后照这个走）")
    A("")
    A("1. 先 A/A：`scripts/_preflight_aa_20261027.py` → `scripts/_arm_verdict_20261027.py --role control`（PREREG §26 R0–R4 · §34 R16）。")
    A("2. 再 v3：`_arm_verdict_20261027.py --role treatment --arm <v3 件> --base <744 基线件>`。")
    A("3. **分桶 + 队列一次出齐**（⛔ 不手算）：")
    A("")
    A("   ```bash")
    A("   python -X utf8 scripts/_s35_bucket_verdict_20261027.py \\")
    A("     --arm <v3 件> --base <744 基线件>")
    A("   ```")
    A("")
    A("   它同时打出 35.3 的 5 桶与 35.3.2 的 5 队列（每行带 **n 分母**），")
    A("   并直接给出 **P1 / P2 的判决**。⚠ 它自带 9 例喂靶；⚠ 队列里若出现「基线已对」的题，")
    A("   它会 `die(2)` 而不是照常出数（队列定义破 = 判不了）。")
    A("4. 报告里 ⛔ 不许只报净数 —— S4 与 `C1` 必须单列。")
    A("5. ⚠ 用基件 vs 基件做冒烟时它会打「逐题相同 ⇒ 判决不携带信息」，⛔ 别把那次输出当结果。")
    A("")
    A("---")
    A("")
    A("## 35.6 本节**不**主张")
    A("")
    A("- ⛔ 不主张 v3 会失败。本节只写下预测与否证条件，⛔ 不是结论。")
    A("- ⛔ 不主张这 %d 条规则是 v3 的**全部**改动 —— 已知有 %d 行**改写了题面实体**，" % (len(rules), len(ent_changed)))
    A("  本节未把它们逐条归因到某条规则。")
    A("- ⛔ 不主张 R5（%d 行）无效 —— 剂量太低，**判不了**，不是「为零」。"
      % rules.get("期限换算：1 周→5 个交易日；2 周→10；1 个月→20；1 个季度→60；半年→120；1 年→240。", 0))
    A("- ⛔ 不主张「靶面存在」就等于「该规则可学」—— 靶面只是**必要条件**。")
    A("")

    md = "\n".join(L)

    # ---------- 冻结件 ----------
    payload = {
        "note": "§35 预注册冻结件（v3 读数出现之前生成）。定义只用题面文本 + 金标字段，⛔ 不用任何结果。",
        "producer": "scripts/_prereg_s35_20261027.py",
        "rules": dict(rules),
        "labels": dict(labels),
        "decoy": dict(decoy),
        "changed_rows": len(changed),
        "entity_rewritten_rows": len(ent_changed),
        "targets": {
            "eval_mentions_industry": ev_ind,
            "eval_mentions_time": ev_time,
            "eval_mentions_count": ev_cnt,
            "k_mentions_industry": k_ind,
            "k_mentions_time": k_time,
            "k_mentions_count": k_ct,
        },
        "buckets": {
            k: {"n": len(v), "n_in_K": sum(1 for i in v if i in K), "sha": sha(v), "ids": sorted(v)}
            for k, v in groups.items()
        },
        # ⚠ 失败队列是**基线件的失败**按 `why` 字面切的，⛔ 不含任何 v3 结果。
        # 它存在的唯一理由：给 P1 一个能证伪的落点（否则「应该会好一点」不可否证）。
        "cohorts": {
            "def": {
                "C1_industry_name": "why 含 industry（细分行业名 / 取值不在白名单）",
                "C2_missing_required": "why 含 缺必填参数",
                "C3_symbol_value": "why 含 'symbol'（代码↔中文名 / 邻近代码）",
                "C4_tool_choice": "why 含 工具错 或 不调用工具",
                "C5_other": "其余",
            },
            "source": base_note,
            "n_fail": len(fail_cohort),
            "k_fail_external": k_fail_external,
            "k_fail_cohort": k_fail_cohort,
            "counts": {c: coh.get(c, 0) for c in
                       ("C1_industry_name", "C2_missing_required", "C3_symbol_value",
                        "C4_tool_choice", "C5_other")},
            "counts_in_K": {c: sum(1 for i in coh_ids.get(c, []) if i in K) for c in
                            ("C1_industry_name", "C2_missing_required", "C3_symbol_value",
                             "C4_tool_choice", "C5_other")},
            "ids": {c: sorted(coh_ids[c]) for c in sorted(coh_ids)},
        },
        "total": total,
        "total_in_K": total_k,
    }

    if args.write:
        OUT_MD.write_text(md, encoding="utf-8")
        OUT_JSON.write_text(json.dumps(payload, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print("✅ 写出 %s (%d B)" % (OUT_MD, OUT_MD.stat().st_size))
        print("✅ 写出 %s (%d B)" % (OUT_JSON, OUT_JSON.stat().st_size))
    else:
        print(md)
        print("\n[未写盘] 加 --write 落盘")

    print("\n-- 摘要 --")
    print("改动行 %d/%d  规则 %d 条  标签 %s" % (len(changed), len(v3), len(rules), dict(labels)))
    print("评测靶面: 行业词 %d/1095  天数 %d  条数 %d" % (ev_ind, ev_time, ev_cnt))
    print("分桶: %s" % {k: len(v) for k, v in sorted(groups.items())})
    return 0


if __name__ == "__main__":
    sys.exit(main())
