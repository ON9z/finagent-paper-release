# -*- coding: utf-8 -*-
r"""R+1.B · v6 语料构建（**剂量两臂**）：v5 + 108 行「显式取值必须传」条款。

⛔ 本件**不动 v5**（`magnet_corpus_v5_axes_20261026/` 只读），产物落**新目录**。
⛔ 本件**不跑模型**。

## 两臂（预注册 §2.2 + 修订 1 §6）

- `v6a`：`v5 + 108 行【训练自己的措辞】`
  `[契约] 用户点明的**天数**要写进 days，点明的**条数**要写进 limit；⛔ 不要因为参数可省略就不传。`
- `v6b`：`v5 + 108 行【评测的措辞逐字】`（评测两种写法，按 532:233 的比例分配）
- ⭐ 两臂**共享同一批 108 个槽位**，只差那 108 行的文字 ⇒ 配对实验。
  本脚本**自证**这一点（`--verify`：两臂 task 集合逐个 id 相同，且除那 108 行外逐字节相同）。

## 槽位判据（⚠ 粒度必须与事实一致 —— 记忆 `work-style-...`：判据不得粗于事实）

「槽位」= 题面里**显式给出了数值**、且该数值在工具参数里有对应字段的位置：

| 类型 | 正则 | 参数 |
|---|---|---|
| `days` | `(最近|近|过去|前)\s*N\s*(个)?(交易日|天|日|周|月)` | `days` |
| `limit` | `N\s*(只\|条)` | `limit` |

⚠ 2026-10-27 实伤：第一版把 `N 个` 也算进 `limit`，被 `8 个交易日` 打中 ⇒ 208 条假槽位（真实 55）。
  ⇒ **`个` 不算**，只认 `只`/`条`。

用法：
  python -X utf8 scripts/_v6_corpus_build_20261027.py --report     # 只报槽位池
  python -X utf8 scripts/_v6_corpus_build_20261027.py --dry        # 报将要写什么，不写
  python -X utf8 scripts/_v6_corpus_build_20261027.py --write      # 真写
  python -X utf8 scripts/_v6_corpus_build_20261027.py --verify     # 自证两臂只差 108 行
"""
from __future__ import annotations

import argparse
import collections
import glob
import hashlib
import os
import json
import pathlib
import random
import re
import shutil
import sys

REPO = pathlib.Path(__file__).resolve().parents[1]
V5 = REPO / "logs/tmp/_mc4/magnet_corpus_v5_axes_20261026"
OUT = REPO / "logs/tmp/_mc4/magnet_corpus_v6_20261027"

N_SLOTS = 108
SEED = 20261027

# ⚠ 训练侧措辞：**逐字**取自 v5 里的 50 行（⛔ 不要改写 —— 改一个字就是换了一个变量）
#   顾问裁决（预注册修订 3）：新增行必须**保持 v5 的标记混合**，
#   否则 `[契约]` 占比从 24% 变 76%，「剂量」与「标记」完全共变，主效应不可归因。
_CLAUSE_A_BODY = (" 用户点明的**天数**要写进 days，点明的**条数**要写进 limit；"
                  "⛔ 不要因为参数可省略就不传。")
CLAUSE_A_BY_MARKER = {
    "[契约]": "[契约]" + _CLAUSE_A_BODY,
    "〔附注〕": "〔附注〕" + _CLAUSE_A_BODY,
    "【补充说明】": "【补充说明】" + _CLAUSE_A_BODY,
    "[规则]": "[规则]" + _CLAUSE_A_BODY,
}
# v5 的实际标记频数（13:0x 实测，见预注册 §6.5）
V5_MARKER_COUNTS = {"[契约]": 12, "〔附注〕": 13, "【补充说明】": 13, "[规则]": 12}
CLAUSE_A = CLAUSE_A_BY_MARKER["[契约]"]          # 兼容旧引用
# ⚠ 评测侧两种写法：**逐字**取自 `logs/holdout/tc1095_run_20261026/tasks.jsonl`
CLAUSE_B_OMIT = ("[契约补充] 参数表里 `*` = 必填；⚠ 但**用户请求中显式给出了取值的可选参数也必须传入**"
                 "（如「最近 N 天」→ days=N、「给我 N 只」→ limit=N），⛔ 不要因为它是可选的就忽略。")
CLAUSE_B_SKIP = ("[契约补充] 参数表里 `*` = 必填；⚠ 但**用户请求中显式给出了取值的可选参数也必须传入**"
                 "（如「最近 N 天」→ days=N、「给我 N 只」→ limit=N），⛔ 不要因为它是可选的就省略。")
# 评测两种写法的实际占比（532 : 233，今日实测）
B_RATIO = (532, 233)

# ⭐ v6c_b = **长度对照臂**（顾问追问裁决 §1）：内容与 days/limit/参数**完全无关**，
#    只在 token 长度上与对应的 v6b 行对齐（|Δtok| ≤ 1，逐措辞分别对齐）。
#    ⚠ 内容刻意避开「抽取 7 字段」与「工具参数」两侧：否则对照臂会顺带教别的东西。
#    实测（Qwen2.5 tokenizer，CPU，add_special_tokens=False）：
#      正文 68 tokens ⇔ 配对 `CLAUSE_B_OMIT`（68）    正文 69 tokens ⇔ 配对 `CLAUSE_B_SKIP`（69）
CLAUSE_C_MATCH_OMIT = (
    "[契约补充] 回答一律使用简体中文，避免使用第一人称；⚠ 不要输出表情符号或颜文字；"
    "⛔ 不要在正文里重复用户的问题；段落之间空一行，要点前不加序号；"
    "金额与百分比不在括号里重复；以上各条均须遵守。")
CLAUSE_C_MATCH_SKIP = (
    "[契约补充] 回答一律使用简体中文，避免使用第一人称；⚠ 不要输出表情符号或颜文字；"
    "⛔ 不要在正文里重复用户的问题；段落之间空一行，要点前不加序号；"
    "专有名词保留原文写法；金额与百分比不在括号里重复；")
CLAUSE_C_PAIR = {CLAUSE_B_OMIT: CLAUSE_C_MATCH_OMIT, CLAUSE_B_SKIP: CLAUSE_C_MATCH_SKIP}
TOK_TOL = 1                     # |tok(v6c) − tok(v6b)| ≤ 1，逐措辞分别成立

CN_DIGIT = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6,
            "七": 7, "八": 8, "九": 9, "十": 10, "两": 2}
DAY = re.compile(r"(最近|近|过去|前)\s*([一二三四五六七八九十百两0-9]+)\s*(?:个)?(交易日|天|日|周|月)")
CNT = re.compile(r"([一二三四五六七八九十百两0-9]+)\s*(只|条)")


def cn2int(s: str):
    if s.isdigit():
        return int(s)
    if s in CN_DIGIT:
        return CN_DIGIT[s]
    if "十" in s:
        if len(s) == 2:
            return 10 + CN_DIGIT.get(s[1], 0) if s[0] == "十" else CN_DIGIT.get(s[0], 0) * 10
        if len(s) == 3:
            return CN_DIGIT.get(s[0], 0) * 10 + CN_DIGIT.get(s[2], 0)
    return None


def slots_of(task: dict) -> set[str]:
    """返回 {'days','limit'} 的子集。"""
    s = task.get("input") or ""
    out = set()
    m = DAY.search(s)
    if m and cn2int(m.group(2)) is not None:
        out.add("days")
    m2 = CNT.search(s)
    if m2 and cn2int(m2.group(1)) is not None:
        out.add("limit")
    return out


def load_v5():
    tk = [json.loads(l) for l in (V5 / "tasks.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    tp = [json.loads(l) for l in (V5 / "train_prompts.jsonl").read_text(encoding="utf-8").splitlines()
          if l.strip()]
    return tk, tp


def has_clause(text: str) -> bool:
    """是否已含「天数写进 days」条款。

    ⚠⚠ 2026-10-27 实伤（同一天踩第二次）：直接搜 `天数要写进 days` 得 **0**，
       因为原文是 `点明的**天数**要写进 days` —— markdown 强调符插在词中间。
       ⇒ 必须先剥 `*` 与 `` ` ``。第一版漏了这一步，导致「已带条款 = 0」，
         于是那 12 条已被条款题被当成槽位题重新抽样 ⇒ **剂量会从 120 变成 132 且重复挂条款**。
    """
    # ⚠ 顾问裁决 §4：剂量字段是 **`rule_clause_count`**（按语义句数，⛔ 不按前缀）
    #   ⇒ 检测器必须同时认【训练措辞】与【评测措辞】，否则 v6b 的条款会被数成 0
    t = re.sub(r"[*`]", "", text or "")
    return ("天数要写进 days" in t) or ("可选参数也必须传入" in t) or ("不要因为参数可省略就不传" in t)


def sha(p: pathlib.Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def select(rows, n=N_SLOTS, hard_ids=None):
    """⭐ 固定种子 + 分层（按槽位类型分层，比例 = 池内比例），保证两臂同批。

    ⚠ 2026-10-27 实伤：第一版用 `round(n*len/total)` 逐层取整，
       各层取整误差叠加后**总数 ≠ n**，补齐分支又撞上 `sample larger than population`。
       ⇒ 改用**最大余数法**（largest remainder），先保证 Σwant = n，再逐层抽样。
    """
    pool = [r for r in rows if r["type"] == "tool_call" and slots_of(r) and not has_clause(r["input"])]
    if hard_ids is not None:
        # ⚠ hard-slot 是**过滤**不是重加权：层规模在过滤后的池内按最大余数**重算**（顾问 §1 末条）
        pool = [r for r in pool if r["id"] in hard_ids]
    pool.sort(key=lambda r: r["id"])               # ⚠ 先排序再抽 ⇒ 与文件行序解耦
    strata = collections.defaultdict(list)
    for r in pool:
        strata["+".join(sorted(slots_of(r)))].append(r)
    total = len(pool)
    if n is None:                      # ⭐ 「全用」：顾问 §2 的配额公式在 N = n_hard 时退化为 q_h = n_h
        n = total
    if total < n:
        raise SystemExit("⛔ 池只有 %d 条 < %d ⇒ 剂量不够，必须缩 design 或扩池" % (total, n))

    # ── 最大余数法分配配额 ──
    keys = sorted(strata)
    quota = {k: n * len(strata[k]) // total for k in keys}
    rem = n - sum(quota.values())
    order = sorted(keys, key=lambda k: (-(n * len(strata[k]) % total), k))
    for k in order[:rem]:
        quota[k] += 1
    # ⚠ 配额不得超过该层题数
    for k in keys:
        quota[k] = min(quota[k], len(strata[k]))
    short = n - sum(quota.values())
    if short > 0:                                    # 只在某层被夹到上限时才需要
        for k in order:
            room = len(strata[k]) - quota[k]
            add = min(room, short)
            quota[k] += add
            short -= add
            if short == 0:
                break
    if short != 0:
        raise SystemExit("⛔ 配额补不齐（还差 %d）" % short)

    picked = []
    for k in keys:
        rnd = random.Random("%s|%s" % (SEED, k))
        picked.extend(rnd.sample(strata[k], quota[k]))
    picked.sort(key=lambda r: r["id"])
    assert len(picked) == n, len(picked)
    return picked, pool, strata


def alloc_by(counts: dict, n: int) -> dict:
    """按给定频数比例把 n 件分配到各类（**最大余数法**，Σ = n）。

    ⚠ 顾问裁决要求新增行保持 v5 的标记混合比例 ⇒ 这里必须**精确**，⛔ 不能各自 round。
    """
    tot = sum(counts.values())
    keys = sorted(counts)
    q = {k: n * counts[k] // tot for k in keys}
    rem = n - sum(q.values())
    order = sorted(keys, key=lambda k: (-(n * counts[k] % tot), k))
    for k in order[:rem]:
        q[k] += 1
    assert sum(q.values()) == n
    return q


def build_arm(tasks, stamp: dict, wording: str) -> list:
    """返回**新**的 tasks 列表（⛔ 不改入参）。"""
    out = []
    for r in tasks:
        r2 = json.loads(json.dumps(r, ensure_ascii=False))   # deep copy
        if r["id"] in stamp:
            r2["input"] = r2["input"].rstrip() + "\n" + stamp[r["id"]]
        out.append(r2)
    return out


def main() -> int:
    global OUT                        # ⚠ 必须在任何用到 OUT 的语句之前声明（py3 的 `used prior to global`）
    ap = argparse.ArgumentParser()
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--verify", action="store_true")
    ap.add_argument("--n", type=int, default=0,
                    help="要挂条款的行数；0 = 自动（给了 --hardslot ⇒ 用光 hard 池，否则 = %d）" % N_SLOTS)
    ap.add_argument("--hardslot", default="",
                    help="hard-slot 探针产物（v6_hardslot_20261027.json）；给了就只在该池内抽")
    ap.add_argument("--tokcheck", action="store_true",
                    help="用真 tokenizer 验证 v6c_b 与 v6b 等长（|Δtok|≤1，逐措辞）—— 需要 venv python")
    # ⚠ 只为**喂靶**而存在：正常构建永远用默认 OUT；写盘前的三道闸/九项自查在这条路上**一样跑**。
    ap.add_argument("--out", default="",
                    help="覆盖落盘目录（仅自证用）；默认 %s" % OUT)
    a = ap.parse_args()
    if a.out:
        OUT = pathlib.Path(a.out).resolve()

    tk, tp = load_v5()
    tool = [r for r in tk if r["type"] == "tool_call"]
    with_clause = [r for r in tool if has_clause(r["input"])]
    hard_ids = None
    if a.hardslot:
        hj = json.loads(pathlib.Path(a.hardslot).read_text(encoding="utf-8"))
        # ⛔ 探针跑了一半也照样会落一个文件，里面的池子只是「已跑那部分的池」——
        #    若这里不拦，N 会自动缩到那个假数，**每一步都报绿**，而「原设计不可识别」的判据被静默绕过。
        if hj.get("_complete") is False:
            raise SystemExit("⛔ 探针文件自报 `_complete=false`（%d/%d 题）⇒ 这不是合法 hard 池，拒绝建语料"
                             % (hj.get("_n", -1), hj.get("_n_slot_tasks", -1)))
        if hj.get("_n_hard") != len(hj.get("_hard_ids") or []):
            raise SystemExit("⛔ 探针文件内部不一致：`_n_hard`=%s 而 `_hard_ids` 有 %d 条"
                             % (hj.get("_n_hard"), len(hj.get("_hard_ids") or [])))
        hard_ids = set(hj["_hard_ids"])
        print("hard-slot 池：%d（探针 %s · 完整=%s）"
              % (len(hard_ids), pathlib.Path(a.hardslot).name, hj.get("_complete", "未标")))
    # ⭐ `--n 0`（默认）= 自动：把**过滤后**的池全用光 ⇒ 与顾问追问裁决的 N = n_hard 一致。
    #    ⚠ 曾经写成「默认 108」⇒ 池只有 93，直接 raise —— 那个 108 是**修订 2 已作废**的数。
    picked, pool, strata = select(tk, n=(None if a.n <= 0 else a.n), hard_ids=hard_ids)
    if hard_ids is not None:
        # ⚠ 2026-10-27 14:0x 喂靶实测：给一个 id 对不上的探针，`select` 返回 0 题，
        #   而**全部自查在空集上恒绿**（0 == 0）⇒ 会写出一份「零剂量」语料。这里必须拦。
        print("hard 池 %d 条 ⇒ 可抽池内命中 %d 条" % (len(hard_ids), len(pool)))
        if len(pool) < max(1, len(hard_ids) // 2):
            print("⛔ 命中率 < 50% ⇒ 探针与 v5 的 id 口径或「未带条款」过滤不一致，拒绝往下建")
            return 5

    print("=" * 84)
    print("v6 语料构建 · 槽位池（判据：题面显式给出 N 天/周/月 或 N 只/条）")
    print("=" * 84)
    print("v5 总行 %d · tool_call %d · 已带该条款 %d" % (len(tk), len(tool), len(with_clause)))
    print("可抽池（未带条款的槽位题）%d" % len(pool))
    for k in sorted(strata):
        print("   分层 %-10s %4d 题   （本次抽 %d）"
              % (k, len(strata[k]), sum(1 for r in picked if "+".join(sorted(slots_of(r))) == k)))
    print("选中 %d 题（种子 %s，按 id 排序后抽取，⛔ 与文件行序无关）" % (len(picked), SEED))

    if a.report:
        return 0

    # ── 两臂的 N 行 ──
    ids = [r["id"] for r in picked]
    # ⛔ 空集上所有自查都是恒真（`len(diff)==len(ids)` 两边都是 0）—— 必须在这里断死
    if not ids:
        print("⛔ 选中 0 题 ⇒ 拒绝构建（空集自查会全绿，那份语料等于零剂量）")
        return 4
    # v6a：**保持 v5 的标记混合**（顾问裁决 §4）—— ⛔ 不许全用 `[契约]`
    mk_alloc = alloc_by(V5_MARKER_COUNTS, len(ids))
    stamp_a, k = {}, 0
    for mk in sorted(mk_alloc):
        for _ in range(mk_alloc[mk]):
            stamp_a[ids[k]] = CLAUSE_A_BY_MARKER[mk]
            k += 1
    assert k == len(ids)
    # v6b：按评测 532:233 精确分配（顾问裁决 §3）⇒ 75 / 33
    nb_omit = len(ids) * B_RATIO[0] // sum(B_RATIO)
    stamp_b = {i: (CLAUSE_B_OMIT if q < nb_omit else CLAUSE_B_SKIP) for q, i in enumerate(ids)}
    print("v6a 标记分配（保持 v5 混合）：%s ⇒ [契约] 总数 %d"
          % (json.dumps(mk_alloc, ensure_ascii=False), V5_MARKER_COUNTS["[契约]"] + mk_alloc["[契约]"]))
    print("v6b 措辞分配：532 型 %d 行 · 233 型 %d 行（比例 %s）"
          % (nb_omit, len(ids) - nb_omit, B_RATIO))

    # ⭐ v6c_b：与 v6b **同一个 id、同一种措辞**，只把文本换成等长的无关系约
    stamp_c = {i: CLAUSE_C_PAIR[stamp_b[i]] for i in ids}

    arm_a = build_arm(tk, stamp_a, "A")
    arm_b = build_arm(tk, stamp_b, "B")
    arm_c = build_arm(tk, stamp_c, "C")

    # ── 长度匹配（顾问追问裁决 §1：**逐措辞** |Δtok| ≤ 1，⛔ 不许用字符数、⛔ 不许用全局百分比）──
    # ⚠ 这条检查必须在**构建路径上**，⛔ 不能只是我一次性量过的记忆（准则：不在自动通路上的断言 = 不存在）
    if a.tokcheck:
        try:
            from transformers import AutoTokenizer
        except Exception as e:
            print("⛔ --tokcheck 需要 transformers（请用 venv python）：%s" % e)
            return 3
        snaps = [d for d in glob.glob(r"D:\hf-cache\hub\models--Qwen--Qwen2.5-7B-Instruct\snapshots\*")
                 if os.path.isfile(os.path.join(d, "config.json"))]
        if not snaps:
            print("⛔ 未找到 tokenizer snapshot")
            return 3
        snaps.sort(key=lambda d: os.path.getmtime(os.path.join(d, "config.json")))
        tkz = AutoTokenizer.from_pretrained(snaps[-1])
        tokl = lambda s: len(tkz.encode(s, add_special_tokens=False))
        print("\n长度匹配（Qwen2.5 tokenizer）：")
        tok_ok = True
        for lab, src, dst in (("532 型", CLAUSE_B_OMIT, CLAUSE_C_MATCH_OMIT),
                              ("233 型", CLAUSE_B_SKIP, CLAUSE_C_MATCH_SKIP)):
            nb, nc = tokl(src), tokl(dst)
            ok = abs(nc - nb) <= TOK_TOL
            tok_ok &= ok
            print("  %s：v6b %d tokens · v6c %d tokens · |Δ|=%d %s"
                  % (lab, nb, nc, abs(nc - nb), "✅" if ok else "⛔"))
        if not tok_ok:
            print("⛔ 长度匹配失败 ⇒ 不写盘")
            return 2
    else:
        tok_ok = False
        print("\n⚠ 未做长度匹配检查（缺 --tokcheck）⇒ 这份构建**不足以**当长度对照")

    # ── 自查（⚠ 每次构建都跑，⛔ 不是只在 --verify 时跑）──
    # ⚠ 2026-10-27 实伤：第一版写成 `zip(ids, arm_a, arm_b)` —— ids 是字符串表、arm_* 是整表（1212 行）
    #   ⇒ 逐位错配，只报出 30「不同」。必须**按 id 取**。
    _A = {r["id"]: r for r in arm_a}
    _B = {r["id"]: r for r in arm_b}
    _C = {r["id"]: r for r in arm_c}
    diff_ids = [i for i in ids if _A[i] != _B[i]]
    diff_bc = [i for i in ids if _B[i] != _C[i]]
    same_ids = (([x["id"] for x in arm_a] == [x["id"] for x in arm_b])
                and ([x["id"] for x in arm_b] == [x["id"] for x in arm_c])
                and ([x["id"] for x in arm_c] == [x["id"] for x in tk]))
    print("\n自查：")
    print("  ① 行序与 id 集合与 v5 一致 ⇒ %s" % ("✅" if same_ids else "⛔"))
    print("  ② v6a/v6b 只在 %d 个 id 上不同 ⇒ %s（应为 %d）"
          % (len(diff_ids), "✅" if len(diff_ids) == len(ids) else "⛔", len(ids)))
    print("  ②' v6b/v6c 只在 %d 个 id 上不同 ⇒ %s（应为 %d）"
          % (len(diff_bc), "✅" if len(diff_bc) == len(ids) else "⛔", len(ids)))
    changed = [r["id"] for r, o in zip(arm_a, tk) if r != o]
    print("  ③ v6a 相对 v5 只改了 %d 行 ⇒ %s（应为 %d）"
          % (len(changed), "✅" if len(changed) == len(ids) else "⛔", len(ids)))
    # ④ 那 108 行之外逐字节相同
    untouched = all(x == o for x, o in zip(arm_a, tk) if x["id"] not in set(ids))
    print("  ④ 108 行之外逐字节不变 ⇒ %s" % ("✅" if untouched else "⛔"))
    # ⑤ 原有 12 条条款行未被改写
    keep = [r["id"] for r, o in zip(arm_a, tk) if has_clause(o["input"])]
    kept_ok = all(next(x for x in arm_a if x["id"] == i)["input"]
                  == next(o for o in tk if o["id"] == i)["input"] for i in keep)
    print("  ⑤ 原有 %d 条条款题逐字节不变 ⇒ %s" % (len(keep), "✅" if kept_ok else "⛔"))
    # ⑥ 条款行数
    print("  ⑥ 条款行数：v5 %d → v6a %d / v6b %d / v6c %d（前两臂应各 +%d；v6c **必须不变**）"
          % (len(with_clause), sum(has_clause(r["input"]) for r in arm_a),
             sum(has_clause(r["input"]) for r in arm_b),
             sum(has_clause(r["input"]) for r in arm_c), len(ids)))
    # ⑦ v6c 相对 v5 也只改那 N 行，且**不改 id 集合**
    changed_c = [r["id"] for r, o in zip(arm_c, tk) if r != o]
    untouched_c = all(x == o for x, o in zip(arm_c, tk) if x["id"] not in set(ids))
    print("  ⑦ v6c 相对 v5 只改了 %d 行 ⇒ %s；其余逐字节不变 ⇒ %s"
          % (len(changed_c), "✅" if len(changed_c) == len(ids) else "⛔",
             "✅" if untouched_c else "⛔"))
    clause_c_ok = sum(has_clause(r["input"]) for r in arm_c) == len(with_clause)
    print("  ⑧ v6c **没有**引入该条款 ⇒ %s（⛔ 否则它就不是对照臂，而是第二把剂量臂）"
          % ("✅" if clause_c_ok else "⛔"))
    if not (same_ids and len(diff_ids) == len(ids) and len(diff_bc) == len(ids)
            and len(changed) == len(ids) and untouched and kept_ok
            and len(changed_c) == len(ids) and untouched_c and clause_c_ok):
        print("⛔ 自查未过 ⇒ 不写盘")
        return 2
    if a.write and not a.tokcheck:
        print("⛔ --write 必须带 --tokcheck：长度对照的判据不许只活在我的记忆里")
        return 3

    if a.verify:
        print("\n--verify：自查已通过（以上就是证据）")
        return 0

    if not a.write:
        print("\nDRY —— 未写盘。加 --write 才写。")
        print("将写到：%s/{v6a,v6b,v6c}/" % OUT)
        for i in ids[:5]:
            print("  例 %s ← %r..." % (i, stamp_a[i][:60]))
        return 0

    # ── 真写 ──
    sys.path.insert(0, str(REPO / "evals"))
    import run as H                                   # build_prompt（与训练器同源）
    OUT.mkdir(parents=True, exist_ok=True)
    for name, arm, stamp in (("v6a", arm_a, stamp_a), ("v6b", arm_b, stamp_b),
                             ("v6c", arm_c, stamp_c)):
        d = OUT / name
        d.mkdir(exist_ok=True)
        (d / "tasks.jsonl").write_text(
            "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in arm), encoding="utf-8")
        (d / "train_prompts.jsonl").write_text(
            "".join(json.dumps({"id": r["id"], "prompt": H.build_prompt(r)}, ensure_ascii=False) + "\n"
                    for r in arm), encoding="utf-8")
        # ⭐ `y_hard.jsonl`：训练器 `load_corpus` 三件缺一不可（⛔ 缺了直接 SystemExit）。
        #    标签与 v5 **完全相同**（挂条款只改题面，不改答案）⇒ 原样拷贝，并当场断言 id 集合相等。
        ysrc = V5 / "y_hard.jsonl"
        yids = {json.loads(l)["id"] for l in ysrc.read_text(encoding="utf-8").splitlines() if l.strip()}
        if yids != {r["id"] for r in arm}:
            print("⛔ y_hard 的 id 集合与语料不一致：只有 y_hard 有 %d 个、只有语料有 %d 个"
                  % (len(yids - {r["id"] for r in arm}), len({r["id"] for r in arm} - yids)))
            return 6
        shutil.copyfile(ysrc, d / "y_hard.jsonl")
        (d / "MANIFEST.json").write_text(json.dumps({
            "_what": "v6 %s：v5 + %d 行（%s）" % (
                name, len(ids),
                "训练措辞条款" if name == "v6a"
                else ("评测逐字措辞条款" if name == "v6b" else "**无关**且**等长**的对照条款")),
            "_tok_match_checked": bool(a.tokcheck),
            "_tok_tol": TOK_TOL,
            "_base": str(V5.relative_to(REPO)).replace("\\", "/"),
            "_base_sha256_tasks": sha(V5 / "tasks.jsonl"),
            "_base_sha256_train_prompts": sha(V5 / "train_prompts.jsonl"),
            "_n_rows": len(arm), "_n_added_clause_rows": len(ids),
            "_seed": SEED, "_slot_ids": ids,
            "_wording_sample": stamp[ids[0]],
            "_builder": "scripts/_v6_corpus_build_20261027.py",
            "_prompt_builder": "evals/run.py::build_prompt",
            "_sha256_tasks": sha(d / "tasks.jsonl"),
            "_sha256_train_prompts": sha(d / "train_prompts.jsonl"),
        }, ensure_ascii=False, indent=1), encoding="utf-8")
        print("写盘 %s：%d 行" % (d, len(arm)))
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
