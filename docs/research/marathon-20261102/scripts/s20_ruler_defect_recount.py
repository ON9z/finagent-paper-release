# -*- coding: utf-8 -*-
r"""S20 · 论文素材「判据有效性」一节 · 逐数复算（零 GPU · 只读）

目的：team-lead 要求「凡引用必须复算一遍并标 yes/未核」。本脚本把 §26–§29 里
将被我引进论文草稿的每一个数，从**原始工件**重算一遍。

只读的是：
  logs/holdout/tc1095_run_20261026/tasks.jsonl                  (n=1095)
  logs/holdout/tc1095_run_20261026/K_SET_906_20261026.json      (K 集)
  logs/holdout/tc1095_run_20261026/deepseek-flash_teacher.json  (老师 raw)
  logs/tmp/_mc4/evals_s3_20261102/s20261019_s3_t070_v6_d{0,1,2}.json (学生三次采样)
  evals/run.py                                                  (只读源码)
  <EXCLUDED_DATA_ROOT>/database/market_data.db                        (mode=ro)
⛔ 不写任何东西（除本脚本自己的 stdout）。

口径（全部随数打印）：
  · 多数票@3：3 票中严格多数（2 或 3 票为真）
  · G1 = 配对定义 gold_tool=='get_industry_stocks' ∧ distractor_tool=='query_iwencai_stocks'
  · G3 有两套：falsy（not distractor_tool，含空串） / is None
  · b = 学生对、老师错；c = 老师对、学生错；单侧精确 McNemar（二项尾）
返回码 0 = 全部跑完（读数照印，是否与审计一致由人比）。
"""
from __future__ import annotations

import collections
import json
import pathlib
import re
import sqlite3
import sys
from math import comb

R = pathlib.Path(__file__).resolve().parents[4]
HOLDOUT = R / "logs/holdout/tc1095_run_20261026"
S3 = R / "logs/tmp/_mc4/evals_s3_20261102"
DB = pathlib.Path("<EXCLUDED_DATA_ROOT>/database/market_data.db")

DEFECT_IDS = ["hc0007", "hc0008", "hc0036", "hc0037", "hc0044", "hc0045",
              "hc0046", "hc0056", "hc0064", "hc0065", "pr4_p5_08"]


def head(t: str) -> None:
    print()
    print("=" * 96)
    print(t)
    print("=" * 96)


def maj(v):
    return sum(1 for x in v if x) * 2 > len(v)


def p_tail(x: int, n: int) -> float:
    """P(X >= x | n, 0.5)，精确整数分子"""
    return sum(comb(n, k) for k in range(x, n + 1)) / 2 ** n


def stats(ids, smaj, tmaj):
    b = sum(1 for i in ids if smaj[i] and not tmaj[i])
    c = sum(1 for i in ids if tmaj[i] and not smaj[i])
    s = sum(smaj[i] for i in ids)
    t = sum(tmaj[i] for i in ids)
    n = len(ids)
    return dict(n=n, s=s, t=t, sp=100 * s / n, tp=100 * t / n,
                net=100 * (s - t) / n, b=b, c=c,
                p_student_gt=p_tail(b, b + c), p_teacher_gt=p_tail(c, b + c))


def show(tag, st):
    print(f"  {tag:<26} n={st['n']:<4} 学生 {st['s']:>3} = {st['sp']:6.2f}% · "
          f"老师 {st['t']:>3} = {st['tp']:6.2f}% · 净 {st['net']:+6.2f}pp · "
          f"b={st['b']:<3} c={st['c']:<3} · p(生>师)={st['p_student_gt']:.4g} · "
          f"p(师>生)={st['p_teacher_gt']:.4g}")


def main() -> int:
    print(f"解释器 {sys.version.split()[0]} · {sys.executable}")

    tasks = {}
    for line in (HOLDOUT / "tasks.jsonl").read_text(encoding="utf-8").splitlines():
        if line.strip():
            r = json.loads(line)
            tasks[r["id"]] = r
    K = json.loads((HOLDOUT / "K_SET_906_20261026.json").read_text(encoding="utf-8"))
    kids = K["ids"]

    teacher = json.loads((HOLDOUT / "deepseek-flash_teacher.json").read_text(encoding="utf-8"))
    tmaj = {r["id"]: maj(r["ok_votes"]) for r in teacher["recs"]}
    votes = collections.defaultdict(list)
    for d in ("d0", "d1", "d2"):
        j = json.loads((S3 / f"s20261019_s3_t070_v6_{d}.json").read_text(encoding="utf-8"))
        for it in j["detailed"]["R_nf4"]:
            votes[it["id"]].append(bool(it["ok"]))
    smaj = {i: maj(v) for i, v in votes.items()}

    head("§1  工件自检（n 与 K 集自报值）")
    print(f"  tasks {len(tasks)} · K 集 ids {len(kids)} · 自报 n={K['n']} teacher_ok={K['teacher_ok']}")
    print(f"  学生 id {len(smaj)}（每题票数 {dict(collections.Counter(len(v) for v in votes.values()))}）"
          f" · 老师 recs {len(teacher['recs'])}")
    print(f"  K 集学生/老师并集覆盖：{len(set(kids) & set(smaj))}/{len(kids)} · "
          f"{len(set(kids) & set(tmaj))}/{len(kids)}")

    head("§2  K 层主判据（§25.2）")
    kst = stats(kids, smaj, tmaj)
    show("K 全部 906", kst)
    print(f"  ⇒ 学生 {kst['s']}/906 = {kst['sp']:.2f}% · 老师 {kst['t']} = {kst['tp']:.2f}% · "
          f"b={kst['b']} c={kst['c']} · 单侧 p={kst['p_student_gt']:.4g}")
    print(f"  ⇒ 高于带上界 810 的余量：{kst['s'] - 810} 题")

    head("§3  分组（§29.2：两套 G3 口径）")
    g1, g2f, g3f, g3n = [], [], [], []
    for i, r in tasks.items():
        dt = r.get("distractor_tool")
        if r.get("criteria", {}).get("tool") == "get_industry_stocks" and dt == "query_iwencai_stocks":
            g1.append(i)
            continue
        if not dt:
            g3f.append(i)
            if dt is None:
                g3n.append(i)
        else:
            g2f.append(i)
    print(f"  G1（配对定义）          {len(g1)}")
    print(f"  G2 falsy                 {len(g2f)}   G3 falsy {len(g3f)}   和 {len(g1)+len(g2f)+len(g3f)}")
    print(f"  G2 is-None               {len(g2f) + (len(g3f) - len(g3n))}   G3 is-None {len(g3n)}   "
          f"空串 {len(g3f) - len(g3n)}")
    print(f"  distractor_tool 分布："
          f"{dict(collections.Counter('empty' if r.get('distractor_tool') == '' else ('none' if r.get('distractor_tool') is None else 'nonempty') for r in tasks.values()))}")

    head("§4  K 层子集（§25.3）")
    k1 = [i for i in kids if i in set(g1)]
    k2 = [i for i in kids if i in set(g2f)]
    k3 = [i for i in kids if i in set(g3f)]
    kg1 = [i for i in kids if i not in set(g1)]
    show("K 全部", kst)
    show("K∩G1", stats(k1, smaj, tmaj))
    show("K∩G2", stats(k2, smaj, tmaj))
    show("K∩G3", stats(k3, smaj, tmaj))
    show("K−G1", stats(kg1, smaj, tmaj))

    head("§5  缺陷族普查（§27.5 / §28.2）")
    tool_items = [r for r in tasks.values() if r.get("criteria", {}).get("tool") == "get_industry_stocks"]
    any_items = [r for r in tool_items if "args_any" in r["criteria"]]
    args_items = [r for r in tool_items if "args" in r["criteria"]]
    print(f"  get_industry_stocks 金标题 {len(tool_items)} · 用 args_any {len(any_items)} · "
          f"用 args 单值 {len(args_items)}")
    ex = [r for r in any_items if "exec_check" in r["criteria"]]
    print(f"  其中 args_any 同时带 exec_check：{len(ex)}（审计写 +532）")

    dom = set()
    try:
        con = sqlite3.connect(f"file:///{DB.as_posix()}?mode=ro", uri=True)
        rows = con.execute("SELECT DISTINCT industry_sw_l1 FROM stocks WHERE industry_sw_l1 IS NOT NULL").fetchall()
        dom = {r[0] for r in rows}
        cnt = {r[0]: r[1] for r in con.execute(
            "SELECT industry_sw_l1, COUNT(*) FROM stocks WHERE industry_sw_l1 IN ('白酒','半导体','食品饮料','电子','社会服务') GROUP BY 1")}
        con.close()
        print(f"  生产库 industry_sw_l1 去重 {len(dom)} 值；命中计数 {cnt}")
        print(f"  域内? 白酒={'白酒' in dom} 半导体={'半导体' in dom} 食品饮料={'食品饮料' in dom} "
              f"电子={'电子' in dom} 社会服务={'社会服务' in dom}")
    except Exception as e:  # 只读失败就照印，别把「没读到」写成「域内」
        print(f"  ⛔ 生产库只读失败：{e!r} ⇒ 下面的域判定为**未核**")
        dom = None

    out = [r for r in args_items if r["criteria"]["args"].get("industry") and dom is not None
           and r["criteria"]["args"]["industry"] not in dom]
    inb = [r for r in args_items if r["criteria"]["args"].get("industry") and dom is not None
           and r["criteria"]["args"]["industry"] in dom]
    if dom is not None:
        print(f"  args 单值 {len(args_items)} 拆：取值在域内 {len(inb)} · 域外 **{len(out)}**")
        print(f"  域外题（全列，非抽样）：{sorted(r['id'] for r in out)}")
        print(f"  与 team-lead 给的 11 个 id 集合相同？{sorted(r['id'] for r in out) == sorted(DEFECT_IDS)}")
        print(f"  这 11 题是否都无 args_any / exec_check："
              f"{all('args_any' not in r['criteria'] and 'exec_check' not in r['criteria'] for r in out)}")

    head("§6  那 11 题：逐题逐采样（§27.6 / §29.1）")
    recs = []
    for d in ("d0", "d1", "d2"):
        j = json.loads((S3 / f"s20261019_s3_t070_v6_{d}.json").read_text(encoding="utf-8"))
        m = {it["id"]: it for it in j["detailed"]["R_nf4"]}
        for i in DEFECT_IDS:
            recs.append((d, i, m[i]["ok"], m[i]["why"]))
    kind = collections.Counter()
    vals = collections.Counter()
    for _, _, ok, why in recs:
        if why.startswith("工具错"):
            kind["tool"] += 1
            vals["<" + why.rsplit("实得 '", 1)[-1].rstrip("'") + ">"] += 1
        elif "值错" in why:
            kind["param"] += 1
            vals[why.rsplit("实得 '", 1)[-1].rstrip("'")] += 1
        else:
            kind["other"] += 1
    print(f"  11 题 × 3 采样 = {len(recs)} · 学生答对 {sum(1 for r in recs if r[2])}")
    print(f"  分型：{dict(kind)}")
    print(f"  实得取值分布：{dict(vals)}")
    print(f"  其中等于正确父类（白→食品饮料 / 半→电子）："
          f"{vals['食品饮料'] + vals['电子']} · 其它词表内：{sum(v for k, v in vals.items() if k not in ('食品饮料','电子') and not k.startswith('<'))} · "
          f"工具名：{sum(v for k, v in vals.items() if k.startswith('<'))}")

    tstat = {r["id"]: r for r in teacher["recs"] if r["id"] in set(DEFECT_IDS)}
    t_ok = sum(1 for r in tstat.values() if maj(r["ok_votes"]))
    t_majtool, t_reason = [], []
    for i in DEFECT_IDS:
        r = tstat[i]
        if maj(r["ok_votes"]):
            continue
        # 口径 A：多数票【工具名】—— ⛔ 不是「多数票是否为非金标」那种布尔多数（两种多数不等价）
        top = collections.Counter(r["tools_votes"]).most_common(1)[0][0]
        t_majtool.append((i, top, "get_industry_stocks" if top == "get_industry_stocks" else "工具选错"))
        # 口径 B：runner 记下来的 why（= 与多数票同侧的第一票的解释，见 mc4-ruler-run.py:119-121）
        t_reason.append((i, "工具选错" if r["why"].startswith("工具错") else
                         ("参数值错" if "值错" in r["why"] else "其它"), r["why"]))
    print(f"  老师 11 题：对 {t_ok}/11 · 错 {11 - t_ok}")
    print("  ⚠ 两个口径都要报（同一批原始数据，读数不同）：")
    cA = collections.Counter(x[2] for x in t_majtool)
    cB = collections.Counter(x[1] for x in t_reason)
    print(f"    口径 A【多数票工具名】：{dict(cA)}  题：{[x[0] for x in t_majtool]}")
    print(f"    口径 B【记录下来的 why】：{dict(cB)}")
    for i, top, why in t_majtool:
        print(f"      A {i:<12} 多数票工具={top}")
    for i, kind, why in t_reason:
        print(f"      B {i:<12} {kind} · why={why}")
    print("  ⚠ hc0008 是两口径的分歧点：3 票里 2 票工具错、1 票工具对但把 半导体→电子；"
          "runner 的 why 取【与多数票同侧的第一票】⇒ B 把它记成参数错。")
    print("  老师逐字 raw（前 60 字）：")
    for i in DEFECT_IDS:
        print(f"    {i:<12} {tstat[i].get('raw', '')[:60]}")

    head("§7  敏感性：剔除 11 题（§29.3）")
    dset = set(DEFECT_IDS)
    k_no = [i for i in kids if i not in dset]
    k3_no = [i for i in k3 if i not in dset]
    kg1_no = [i for i in kg1 if i not in dset]
    show("K 全部", kst)
    show("K 剔除 11", stats(k_no, smaj, tmaj))
    show("K∩G3 原", stats(k3, smaj, tmaj))
    show("K∩G3 剔除 11", stats(k3_no, smaj, tmaj))
    show("K−G1 原", stats(kg1, smaj, tmaj))
    show("K−G1 剔除 11", stats(kg1_no, smaj, tmaj))
    print(f"  11 题里落在 K 层的：{len(dset & set(kids))} 题")

    head("§8  保护率（§28.2）：args 单值形式的槽位")
    slots = collections.Counter()
    guarded = collections.Counter()
    for r in tasks.values():
        cr = r.get("criteria", {})
        if "args" in cr and isinstance(cr["args"], dict):
            for a in cr["args"]:
                key = (cr.get("tool"), a)
                slots[key] += 1
                if "exec_check" in cr or "args_any" in cr:
                    guarded[key] += 1
    print(f"  (tool,arg) 对 {len(slots)} · 槽位 {sum(slots.values())} · "
          f"有保护 {sum(guarded.values())} ⇒ 保护率 {100 * sum(guarded.values()) / sum(slots.values()):.1f}%")
    for k, v in slots.most_common():
        print(f"    {str(k[0]):<24} {str(k[1]):<12} {v:>4}  保护 {guarded[k]}")

    head("§9  打分器自己的声明（evals/run.py:125-140，只读）")
    src = (R / "evals/run.py").read_text(encoding="utf-8").splitlines()
    for n in range(124, 141):
        print(f"  {n + 1:>4}| {src[n]}")
    print(f"  :87 逐字：{src[86].strip()}")
    print(f"  :154 逐字：{src[153].strip()}")

    head("§11 机制诊断（§26.3 / §26.4）：K−G1 上学生 46 条错按类型拆")
    per = {}
    for d in ("d0", "d1", "d2"):
        j = json.loads((S3 / f"s20261019_s3_t070_v6_{d}.json").read_text(encoding="utf-8"))
        per[d] = {it["id"]: it for it in j["detailed"]["R_nf4"]}
    kg1_wrong = [i for i in kg1 if not maj([per[d][i]["ok"] for d in ("d0", "d1", "d2")])]
    kinds = collections.Counter()
    pnames = collections.Counter()
    mentions = 0
    for i in kg1_wrong:
        # 口径：取【判错的那一票】的 why（§26.2；⛔ 不取 d0）
        why = next(per[d][i]["why"] for d in ("d0", "d1", "d2") if not per[d][i]["ok"])
        if "值错" in why:
            kinds["参数值错"] += 1
            m = re.search(r"参数 '([^']+)' 值错", why)
            pnames[m.group(1) if m else "?"] += 1
        elif "缺必填参数" in why:
            kinds["缺必填参数"] += 1
            m = re.search(r"缺必填参数 '([^']+)'", why)
            pnames["<缺>" + (m.group(1) if m else "?")] += 1
        elif why.startswith("工具错"):
            kinds["工具错"] += 1
        elif "不调用工具" in why or "不调却调" in why:
            kinds["该不调却调"] += 1
        else:
            kinds["其它"] += 1
        txt = " ".join(per[d][i]["why"] for d in ("d0", "d1", "d2") if not per[d][i]["ok"])
        if "get_industry_stocks" in txt:
            mentions += 1
    print(f"  K−G1 n={len(kg1)} · 学生错 {len(kg1_wrong)}（=417−371）")
    print(f"  分型：{dict(kinds)} · 合计 {sum(kinds.values())}")
    print(f"  参数名分布（含缺必填，以 <缺> 标）：{dict(pnames)}")
    print(f"  46 条错的 why 文本里出现 get_industry_stocks 的：{mentions} 条")
    ind = [i for i in kg1_wrong
           if "参数 'industry' 值错" in next(per[d][i]["why"] for d in ("d0", "d1", "d2")
                                             if not per[d][i]["ok"])]
    print(f"  industry 参数值错 {len(ind)} 条的方向（逐条）：")
    for i in ind:
        print(f"    {i:<12} {next(per[d][i]['why'] for d in ('d0','d1','d2') if not per[d][i]['ok'])}")

    head("§12 第二处域外取值（§28.4 / §28.5）：channel 与 index_code")
    try:
        con = sqlite3.connect(f"file:///{DB.as_posix()}?mode=ro", uri=True)
        codes = [r[0] for r in con.execute("SELECT DISTINCT code FROM index_daily ORDER BY 1")]
        con.close()
        print(f"  index_daily 去重代码 {len(codes)} 个：{codes}")
        print(f"  '000905' 在域内？{'000905' in codes}")
    except Exception as e:
        print(f"  ⛔ index_daily 只读失败：{e!r} ⇒ 此项**未核**")
        codes = None
    hit = [(i, tasks[i]["criteria"]["args"]) for i, r in tasks.items()
           if (r.get("criteria", {}).get("args") or {}).get("index_code") == "000905"]
    print(f"  index_code='000905' 的题：{hit}")
    T = {r["id"]: r for r in teacher["recs"]}
    for i, _ in hit:
        print(f"    {i} 学生多数票={maj([per[d][i]['ok'] for d in ('d0','d1','d2')])} · "
              f"老师多数票={maj(T[i]['ok_votes'])} ⇒ 两臂都判对（打分是字面相等，⛔ 不执行）")
    ch = [(i, r["criteria"]["args"].get("channel")) for i, r in tasks.items()
          if (r.get("criteria", {}).get("args") or {}).get("channel") == "ir"]
    print(f"  channel='ir' 的题：{[i for i, _ in ch]} ⇒ 题面自己的契约里声明了 ir（§28.4），⛔ 不计缺陷")

    head("§13 判决（本脚本的自我声明）")
    print("  本脚本只复算，⛔ 不改任何判据 / 分母 / 题集 / 冻结件；"
          "读数与审计不一致时以本脚本输出为准并回报。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
