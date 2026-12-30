# -*- coding: utf-8 -*-
"""A 轴（行业名映射）**可复跑普查器** —— 替掉「82 道」这个无法复现的手抄数。

⭐ 为什么要有它：2026-10-26 我在 PREREG §13 写下「A 轴亏损 82 道」，
   ⚠ 但当晚用三种口径重算本仓现存的基线产物，分别得到 **77 / 78 / 72**，
   **没有任何一种口径能复现 82** —— 手抄数失效（准则 [02] 转述必须复算 / [08] 未核就写未核）。
   ⇒ 从此 A 轴的分母**由本件当场打印**，⛔ 不再手抄。

口径（⛔ 事后不改；改口径 = 新建一件，不覆盖本件）：
  · 事实的最小单位 = 一条 **K 层失败记录**（`ok=False` 且 id ∈ K 集合）。
  · A 轴的判据单位   = 该记录 `why` 里 **industry 参数的取值未被接受**，共三种措辞：
        S1 `参数不匹配 args_any 任何一个: ... （实得 {'industry': 'X'}）`
        S2 `参数 'industry' 值错: 期望 'A' 实得 'B'`
        S3 `参数 industry='X' 不可执行（不在建尺白名单内 …）`
    ⚠ `工具错: 期望 [...] 实得 '...'` **不归 A 轴**（那是工具**名**选错，归 B 轴）；
      `缺必填参数 'industry'` 也不归 A（那是漏参，归 P 轴）。这两类只计数，不计入 A。

跑法：
  python -X utf8 scripts/_a_axis_census_20261026.py \
      --res logs/holdout/tc1095_run_20261026/s20261019_tc1095_distill_v2_magnet_v2_arm_7b.json \
      --ks  logs/holdout/tc1095_run_20261026/K_SET_906_20261026.json \
      [--tasks logs/holdout/tc1095_run_20261026/tasks.jsonl] [--json OUT] [--selftest]

退出码：0 = 正常；2 = 输入缺失/结构不符（⚠ 入口不成立时**必须红**，⛔ 不是「没跑就等于通过」）。
"""
from __future__ import annotations

import argparse
import collections
import json
import pathlib
import re
import sys

REPO = pathlib.Path(__file__).resolve().parents[1]

# 申万 31 个一级行业名（⚠ 这是判分器的 allowed 并集，不是我从金标抄的）
L1 = frozenset(
    "农林牧渔 基础化工 钢铁 有色金属 电子 家用电器 食品饮料 纺织服饰 轻工制造 医药生物 "
    "公用事业 交通运输 房地产 商贸零售 社会服务 综合 建筑材料 建筑装饰 电力设备 国防军工 "
    "计算机 传媒 通信 银行 非银金融 汽车 机械设备 煤炭 石油石化 环保 美容护理".split()
)

# ⚠ S1 必须**同时**抓到「可接受集」与「实得值」：只抓实得值时，
#   按**期望名**分桶会全部塌进「(未知期望)」（实测 113/126 塌进去 —— 自证抓到的第二个 bug）。
S1 = re.compile(r"参数不匹配 args_any 任何一个:\s*(\[[^\]]*?\])\s*（实得 \{'industry': '([^']+)'\}")
S1_EXP = re.compile(r"'industry': '([^']+)'")
S2 = re.compile(r"参数 'industry' 值错: 期望 '([^']+)' 实得 '([^']+)'")
S3 = re.compile(r"参数 industry='([^']+)' 不可执行")
TOOL = re.compile(r"工具错: 期望 \[([^\]]*)\]")          # ⚠ `]` 与 `实得` 之间有「之一」
MISSING = re.compile(r"缺必填参数 '(industry)'")


def classify(why: str) -> tuple[str, str, str | None]:
    """→ (axis_code, 实得值, 期望值)。

    axis_code ∈ {A1, A2, A3, TOOLNAME, MISSING_ARG, OTHER}
      A1 = 吐了另一个**合法一级名**（⭐ 规则归一救不了 —— 它是合法值）
      A2 = 吐了细分名且 args_any 不符
      A3 = 吐了**不可执行**的细分名（⭐ 规则归一能救）
    """
    m = S1.search(why)
    if m:
        accepted = S1_EXP.findall(m.group(1)) or []
        got = m.group(2)
        exp = "/".join(accepted) if accepted else None
        return ("A1" if got in L1 else "A2"), got, exp
    m = S2.search(why)
    if m:
        got, exp = m.group(2), m.group(1)
        return ("A1" if got in L1 else "A2"), got, exp
    m = S3.search(why)
    if m:
        return "A3", m.group(1), None
    if TOOL.search(why):
        return "TOOLNAME", "", None
    if MISSING.search(why):
        return "MISSING_ARG", "", None
    return "OTHER", "", None


def load(path: pathlib.Path):
    if not path.exists():
        raise SystemExit(2)  # ⚠ 由 main 打印原因
    return path


def main() -> int:
    ap = argparse.ArgumentParser()
    # ⚠ 不加 required=True：`--selftest` 不需要输入文件，
    #   而 argparse 的 required 会**先于** selftest 分支报错（实测 rc=2，看起来像自证失败）。
    ap.add_argument("--res", default="")
    ap.add_argument("--ks", default="")
    ap.add_argument("--tasks", default="")
    ap.add_argument("--json", default="")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()

    if a.selftest:
        # 已知坏样本：三类措辞各喂一条，必须分别落进 A1/A2/A3；
        # 且「工具错」「缺必填参数」必须**不**落进 A 轴。
        cases = [
            ("参数不匹配 args_any 任何一个: [{'industry': '餐饮'}, {'industry': '社会服务'}]"
             "（实得 {'industry': '食品饮料'}）", "A1", "食品饮料"),
            ("参数 'industry' 值错: 期望 '白酒' 实得 '食品饮料'", "A1", "食品饮料"),
            ("参数 industry='医药' 不可执行（不在建尺白名单内 ⇒ 真工具对该取值返回 0 行）", "A3", "医药"),
            ("工具错: 期望 ['query_iwencai_stocks'] 之一 实得 'search_iwencai'", "TOOLNAME", ""),
            ("缺必填参数 'industry'", "MISSING_ARG", ""),
            ("参数 'symbol' 值错: 期望 '600030' 实得 '600305'", "OTHER", ""),
        ]
        bad = 0
        for why, want_ax, want_got in cases:
            ax, got, _ = classify(why)
            ok = (ax == want_ax and got == want_got)
            bad += (not ok)
            print("%s want=%-11s got=%-11s %s" % ("✅" if ok else "🔴", want_ax, ax, why[:60]))
        print("自证：%d/%d 通过" % (len(cases) - bad, len(cases)))
        return 1 if bad else 0

    if not a.res or not a.ks:
        print("⛔ 缺 --res/--ks（且未给 --selftest）⇒ 判不了")
        return 2
    rp, kp = pathlib.Path(a.res), pathlib.Path(a.ks)
    for p in (rp, kp):
        if not p.exists():
            print("⛔ 输入不存在：%s ⇒ 本件**判不了**（⛔ 不是「A 轴为 0」）" % p)
            return 2
    res = json.loads(rp.read_text(encoding="utf-8"))
    ks = set(json.loads(kp.read_text(encoding="utf-8"))["ids"])
    if "detailed" not in res:
        print("⛔ %s 没有 detailed 段 ⇒ 结构不符" % rp.name)
        return 2
    arm = next(iter(res["detailed"]))
    rows = res["detailed"][arm]

    rows_ok = {r["id"]: bool(r.get("ok")) for r in rows}
    ax_all, ax_k = collections.Counter(), collections.Counter()
    buckets = collections.defaultdict(lambda: collections.Counter())  # 期望名 → 实得值
    ids_A: list[str] = []
    n_fail = n_fail_k = 0
    for r in rows:
        if r.get("ok"):
            continue
        w = r.get("why") or ""
        code, got, exp = classify(w)
        ax_all[code] += 1
        in_k = r["id"] in ks
        n_fail += 1
        if in_k:
            n_fail_k += 1
            ax_k[code] += 1
        if code in ("A1", "A2", "A3"):
            if in_k:
                ids_A.append(r["id"])
            key = exp or "(未知期望)"
            buckets[key][got] += 1

    nA_all = sum(ax_all[c] for c in ("A1", "A2", "A3"))
    nA_k = sum(ax_k[c] for c in ("A1", "A2", "A3"))

    # ⚠⚠ 两个**都成立**的分母，⛔ 不许混用、⛔ 不许相减：
    #   · 题域口径 = K 层里 `criteria` 含 industry 且基线判错（= 82，由 _regression_subset_builder 产出）
    #   · 病因口径 = 上面这个 78（判分器把失败归因到 industry 值）
    #   我 2026-10-26 23:5x 曾拿「全部层的农药15/光模块11」去比「K 层的剂量表」，
    #   得出「漏了 26 行」的**假警报** —— 那是把两个域相减。
    n_domain_k = None
    if a.tasks:
        tp = pathlib.Path(a.tasks)
        if tp.exists():
            n_domain_k = 0
            for t in (json.loads(l) for l in tp.open(encoding="utf-8") if l.strip()):
                if t["id"] not in ks or rows_ok.get(t["id"]):
                    continue
                c = t.get("criteria") or {}
                has = (isinstance(c.get("args"), dict) and "industry" in c["args"]) or any(
                    isinstance(x, dict) and "industry" in x for x in (c.get("args_any") or []))
                if has:
                    n_domain_k += 1
    normable_k = ax_k["A3"]          # ⭐ 只有这一类能被「输出侧别名归一」救
    legal_wrong_k = ax_k["A1"]       # ⛔ 这一类规则救不了（合法但错）

    print("源：%s（arm=%s）· K 集合 %d 道" % (rp.name, arm, len(ks)))
    print("分母：全部失败 %d / K 层失败 %d" % (n_fail, n_fail_k))
    print("A 轴口径：industry 取值未被接受（S1/S2/S3 三措辞之并）")
    if n_domain_k is not None:
        print("  分母对照：题域口径 K=%d · 病因口径 K=%d   ⛔ 两者都对，别混用、别相减"
              % (n_domain_k, nA_k))
    print("  ⭐ **A 轴（病因口径）= %d 道（全部）/ %d 道（K 层）**" % (nA_all, nA_k))
    print("     A1 吐了另一个合法一级名 : %3d (K %3d)   ⛔ 规则归一救不了" % (ax_all["A1"], ax_k["A1"]))
    print("     A2 吐了细分名(args_any不符): %3d (K %3d)" % (ax_all["A2"], ax_k["A2"]))
    print("     A3 吐了不可执行细分名    : %3d (K %3d)   ⭐ 规则归本能救" % (ax_all["A3"], ax_k["A3"]))
    print("  非 A（只计数）：工具名错 %d (K %d) · 缺 industry %d (K %d) · 其他 %d (K %d)"
          % (ax_all["TOOLNAME"], ax_k["TOOLNAME"], ax_all["MISSING_ARG"], ax_k["MISSING_ARG"],
             ax_all["OTHER"], ax_k["OTHER"]))
    print("\n按**期望的**行业名（全部层，含实得值）：")
    for name, c in sorted(buckets.items(), key=lambda kv: -sum(kv[1].values()))[:16]:
        tgt = "" if name in L1 else ""
        print("  %-10s %3d  ← %s %s" % (name, sum(c.values()),
                                        ", ".join("%s×%d" % (g or "?", n) for g, n in c.most_common(3)),
                                        tgt))

    # ⚠ 按期望名分桶必须**分两层各出一份**：题域/病因两个分母已在上面分开，
    #   分桶再混用就又是一次「全部层 vs K 层」（work-style-two-denominators-both-correct）。
    bucketsK = collections.defaultdict(lambda: collections.Counter())
    for r in rows:
        if r.get("ok") or r["id"] not in ks:
            continue
        code, got, exp = classify(r.get("why") or "")
        if code in ("A1", "A2", "A3"):
            bucketsK[exp or "(未知期望)"][got] += 1

    doc = {
        "_what": "A 轴普查（可复跑；⛔ 取代手抄的「82 道」）",
        "_source": rp.name,
        "_arm": arm,
        "_rule": "A = industry 取值未被接受（S1/S2/S3）；工具名错与缺参**不**归 A",
        "n_all": len(rows), "n_K": len(ks),
        "n_fail": n_fail, "n_fail_K": n_fail_k,
        "A_all": nA_all, "A_K": nA_k,
        "A1_K": ax_k["A1"], "A2_K": ax_k["A2"], "A3_K": ax_k["A3"],
        "A3_K_is_the_only_normalizable": normable_k,
        "A1_K_legal_but_wrong": legal_wrong_k,
        "by_expected_name": {k: dict(v) for k, v in buckets.items()},
        "by_expected_name_K": {k: dict(v) for k, v in bucketsK.items()},
        "A_ids_K": sorted(ids_A),
        "other_axes_K": {"toolname": ax_k["TOOLNAME"], "missing_industry": ax_k["MISSING_ARG"],
                         "other": ax_k["OTHER"]},
    }
    if a.json:
        pathlib.Path(a.json).write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n",
                                        encoding="utf-8")
        print("\n→ %s" % a.json)
    return 0


if __name__ == "__main__":
    sys.exit(main())
