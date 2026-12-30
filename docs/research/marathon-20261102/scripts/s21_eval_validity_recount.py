# -*- coding: utf-8 -*-
r"""S21 · 论文节「评测效度（二）」的逐数复算（零 GPU · 只读）

复算对象 = docs/audit-20261102/RULER-SCOPE-tc1095.md §40–§44 里将被我引用进
EVAL-VALIDITY-20261102.md 的读数。⛔ 不新造判据、⛔ 不改冻结件、⛔ 不写盘（只 stdout）。

口径全部复用官方聚合器 `logs/tmp/_mc4/_s3_aggregate_20261102.py`
（load_corpus_ids / load_teacher / load_draws / binom_two_sided），⛔ 不另写一套 b/c。
学生 = 3 次采样多数票（maj3）；老师 = 3 次采样多数票（maj3）。
规则句正则与 §41.2 逐字相同：只[^。\n]{0,6}行业名|不要照抄|标准行业名
返回码 0 = 全部跑完。
"""
from __future__ import annotations

import collections
import importlib.util
import json
import pathlib
import re
import sys

REPO = pathlib.Path(r"C:/Users/<USER>/finagent")
AGG = REPO / "logs/tmp/_mc4/_s3_aggregate_20261102.py"
spec = importlib.util.spec_from_file_location("agg", AGG)
agg = importlib.util.module_from_spec(spec)
spec.loader.exec_module(agg)

RX = re.compile(r"只[^。\n]{0,6}行业名|不要照抄|标准行业名")
CLQ = {("P1_行业成分", "magnet_collq"), ("P1_行业成分", "contract_collq"),
       ("P1_行业成分", "lenient_collq")}
N2C = {("NAME2CODE", "P3_name2code")}


def head(t):
    print()
    print("=" * 100)
    print(t)
    print("=" * 100)


ids = agg.load_corpus_ids()
tch = agg.load_teacher()
kset = set(json.loads(agg.KSET.read_text(encoding="utf-8"))["ids"])
tasks = {}
for line in (agg.CORPUS / "tasks.jsonl").read_text(encoding="utf-8").splitlines():
    if line.strip():
        r = json.loads(line)
        tasks[r["id"]] = r


def maj3(draws, i):
    return sum(1 for d in range(agg.DRAWS) if draws[d][i]) * 2 > agg.DRAWS


def t_ok(i):
    return sum(tch[i]) >= 2


def st(draws, sel):
    b = sum(1 for i in sel if maj3(draws, i) and not t_ok(i))
    c = sum(1 for i in sel if t_ok(i) and not maj3(draws, i))
    s = sum(1 for i in sel if maj3(draws, i))
    t = sum(1 for i in sel if t_ok(i))
    p = agg.binom_two_sided(min(b, c), b + c) if (b + c) else 1.0
    return dict(n=len(sel), b=b, c=c, net=b - c, s=s, t=t,
                sp=100 * s / len(sel) if sel else float("nan"),
                tp=100 * t / len(sel) if sel else float("nan"), p=p)


def show(tag, x):
    print(f"  {tag:34s} n={x['n']:4d} b={x['b']:4d} c={x['c']:4d} 净={x['net']:+4d} "
          f"师={x['tp']:6.2f}% 生={x['sp']:6.2f}% p={x['p']:.4g}")


def per_sample_why(arm):
    """{id: [why_d0, why_d1, why_d2]} —— 直接从采样件读，⛔ 不从聚合件反推"""
    seed = agg.ARMS[arm][0]
    out = {}
    for d in range(agg.DRAWS):
        p = agg.S3 / f"s{seed}_s3_t070_{arm}_d{d}.json"
        j = json.loads(p.read_text(encoding="utf-8"))
        for it in j["detailed"]["R_nf4"]:
            out.setdefault(it["id"], []).append((bool(it["ok"]), it.get("why", "")))
    return out


print(f"解释器 {sys.version.split()[0]} · {sys.executable}")
print(f"题集 {len(ids)} · K 集 {len(kset)} · 老师 {len(tch)}")

head("§A  §41.1/41.3  规则句二分（同一把尺子，两个作用域、两条臂）")
v6 = agg.load_draws("v6", 0.7)
r2 = agg.load_draws("r2", 0.7)
assert v6 is not None and r2 is not None, "采样件不全"
mag = [i for i in ids if tasks[i].get("sub_axis") == "magnet_collq"]
rule = [i for i in ids if RX.search(tasks[i]["input"])]
norule_all = [i for i in ids if not RX.search(tasks[i]["input"])]
print(f"  全题集：有规则 {len(rule)} · 无规则 {len(norule_all)}")
for arm, dr in (("v6", v6), ("r2", r2)):
    for scope, sel_ids in (("全1095", ids), ("K-906", [i for i in ids if i in kset])):
        for tag, sel in (("有规则", [i for i in sel_ids if RX.search(tasks[i]["input"])]),
                         ("无规则", [i for i in sel_ids if not RX.search(tasks[i]["input"])])):
            show(f"{arm} {scope} {tag}", st(dr, sel))
print("  magnet_collq 内部：")
for tag, sel in (("hr5(无)", [i for i in mag if i[:3] == "hr5"]),
                 ("hr7(有)", [i for i in mag if i[:3] == "hr7"]),
                 ("hr8(有)", [i for i in mag if i[:3] == "hr8"])):
    print(f"    {tag:10s} n={len(sel):3d} · 规则句命中 {sum(1 for i in sel if RX.search(tasks[i]['input']))}")

head("§B  §41.4  同一个口语名「白酒」：两侧对照（本件重建口径）")
w_all = [i for i in ids if (tasks[i].get("slots") or {}).get("industry") == "白酒"]
w_mag = [i for i in w_all if tasks[i].get("sub_axis") == "magnet_collq"]
print(f"  slots.industry=白酒 全题集 {len(w_all)} · magnet_collq {len(w_mag)}")
for tag, sel in (("magnet_collq 全部", w_mag), ("全题集 全部", w_all)):
    for side, cond in (("有规则", True), ("无规则", False)):
        s = [i for i in sel if bool(RX.search(tasks[i]["input"])) == cond]
        x = st(v6, s)
        print(f"    {tag} / {side:6s} n={len(s):3d} 师={x['tp']:.3f} 生={x['sp']:.3f} b={x['b']} c={x['c']}")
terms = ["把白酒", "一份白酒", "列出属于白酒"]
for side, cond in (("有规则", True), ("无规则", False)):
    s = [i for i in w_mag if bool(RX.search(tasks[i]["input"])) == cond]
    print(f"    {side}: 把白酒 {sum(1 for i in s if '把白酒' in tasks[i]['input'])} · "
          f"一份白酒 {sum(1 for i in s if '一份白酒' in tasks[i]['input'])} · "
          f"列出属于白酒 {sum(1 for i in s if '列出属于白酒' in tasks[i]['input'])} · "
          f"裸词(不含三者) {sum(1 for i in s if not any(t in tasks[i]['input'] for t in terms))}")
bare = [i for i in w_mag if not any(t in tasks[i]["input"] for t in terms)]
for side, cond in (("有规则", True), ("无规则", False)):
    s = [i for i in bare if bool(RX.search(tasks[i]["input"])) == cond]
    x = st(v6, s)
    print(f"    裸词 {side:6s} n={len(s):3d} 师={x['tp']:.3f} 生={x['sp']:.3f} b={x['b']} c={x['c']}")

head("§C  §41.12  规则 × 干扰工具 2×2（falsy 口径：字段缺失与空串都算无干扰）")
for side, cond in (("有规则", True), ("无规则", False)):
    for dtag, dcond in (("有干扰", True), ("无干扰", False)):
        sel = [i for i in ids if bool(RX.search(tasks[i]["input"])) == cond
               and bool(tasks[i].get("distractor_tool")) == dcond]
        x = st(v6, sel)
        show(f"{side}+{dtag}", x)

head("§D  §41.17  「无规则+有干扰」445 道的构成；collq 族里 distractor 是否恒真")
n445 = [i for i in ids if not RX.search(tasks[i]["input"]) and bool(tasks[i].get("distractor_tool"))]
c445 = [i for i in n445 if (tasks[i].get("pair"), tasks[i].get("sub_axis")) in CLQ]
o445 = [i for i in n445 if (tasks[i].get("pair"), tasks[i].get("sub_axis")) not in CLQ]
show("445 全部", st(v6, n445))
show("445 ∩ collq 族", st(v6, c445))
show("445 ∩ 非 collq", st(v6, o445))
print(f"  非 collq 的 sub_axis 分布：{dict(collections.Counter(tasks[i].get('sub_axis') for i in o445))}")
allc = [i for i in ids if (tasks[i].get("pair"), tasks[i].get("sub_axis")) in CLQ]
print(f"  collq 全族 {len(allc)} · distractor_tool 为真 {sum(1 for i in allc if tasks[i].get('distractor_tool'))}")

head("§E  §42.1/42.3  两条臂全文读数（C1/C2/翻转/K-906）")
for arm, dr in (("v6", v6), ("r2", r2)):
    hits = {i: sum(1 for d in range(agg.DRAWS) if dr[d][i]) for i in ids}
    s1 = sum(hits.values()) / (agg.DRAWS * len(ids))
    s2 = sum(1 for i in ids if hits[i] * 2 > agg.DRAWS) / len(ids)
    flip = sum(1 for i in ids if 0 < hits[i] < agg.DRAWS)
    t1 = sum(1 for i in ids if tch[i][0]) / len(ids)
    tm = sum(1 for i in ids if t_ok(i)) / len(ids)
    xk = st(dr, [i for i in ids if i in kset])
    print(f"  {arm}: C1 学生 {s1:.4f}（师 pass@1 {t1:.4f}）· C2 学生 {s2:.4f}（师 maj3 {tm:.4f}）· "
          f"翻转 {flip}/{len(ids)} = {100*flip/len(ids):.2f}%")
    print(f"       K-906 b={xk['b']} c={xk['c']} 净={xk['net']:+d} · 学生 {xk['sp']:.4f} / 老师 {xk['tp']:.4f}")
    print(f"       K-906 学生 C1 = {sum(1 for d in range(agg.DRAWS) for i in ids if i in kset and dr[d][i])/(agg.DRAWS*len(kset)):.4f}")

head("§F  §42.7  K-906 分解：口语族 / P3 / 其余（两臂）")
for arm, dr in (("v6", v6), ("r2", r2)):
    kk = [i for i in ids if i in kset]
    show(f"{arm} K 全部", st(dr, kk))
    show(f"{arm} 口语族", st(dr, [i for i in kk if (tasks[i].get('pair'), tasks[i].get('sub_axis')) in CLQ]))
    show(f"{arm} P3", st(dr, [i for i in kk if (tasks[i].get('pair'), tasks[i].get('sub_axis')) in N2C]))
    show(f"{arm} 其余", st(dr, [i for i in kk if (tasks[i].get('pair'), tasks[i].get('sub_axis')) not in CLQ
                               and (tasks[i].get('pair'), tasks[i].get('sub_axis')) not in N2C]))

head("§G  §42.9  「其余 417」按 sub_axis 拆（两臂净差）")
rest = [i for i in ids if i in kset and (tasks[i].get("pair"), tasks[i].get("sub_axis")) not in CLQ
        and (tasks[i].get("pair"), tasks[i].get("sub_axis")) not in N2C]
g = collections.defaultdict(list)
for i in rest:
    g[tasks[i].get("sub_axis")].append(i)
for k, v in sorted(g.items(), key=lambda kv: -len(kv[1])):
    a, b = st(v6, v), st(r2, v)
    print(f"  {str(k):26s} n={len(v):3d} v6 净={a['net']:+3d}(b{a['b']}/c{a['c']}) "
          f"r2 净={b['net']:+3d}(b{b['b']}/c{b['c']}) 师/生 v6={a['tp']:.3f}/{a['sp']:.3f}")

head("§H  §44.1  S7_tool 48 道 × 3 采样：失败按 why 归类")
for arm in ("v6", "r2"):
    why = per_sample_why(arm)
    s7 = [i for i in ids if tasks[i].get("sub_axis") == "S7_tool"]
    kinds = collections.Counter()
    detail = []
    for i in s7:
        for ok, w in why[i]:
            if ok:
                continue
            if "缺必填参数" in w:
                kinds["缺参数"] += 1
            elif "参数 'symbol' 值错" in w:
                kinds["symbol 值错"] += 1
            elif "参数 'query' 值错" in w:
                exp = w.rsplit("期望 ", 1)[-1].split(" 实得")[0].strip("'")
                got = w.rsplit("实得 ", 1)[-1].strip("'")
                kinds["query 仅空白差" if exp.replace(" ", "") == got.replace(" ", "") else "query 其它"] += 1
            else:
                kinds["其它"] += 1
            detail.append((i, w))
    print(f"  {arm}: 失败 {len(detail)} 次 · {dict(kinds)}")
    for i, w in detail[:6]:
        print(f"      {i}: {w}")

head("§I  §43  无 sub_axis 的题")
noax = [i for i in ids if not tasks[i].get("sub_axis")]
print(f"  全题集 {len(noax)}/{len(ids)} = {100*len(noax)/len(ids):.1f}% · K 内 {sum(1 for i in noax if i in kset)}/{len(kset)}")
print(f"  前缀 {dict(collections.Counter(i[:2] for i in noax))} · type {dict(collections.Counter(tasks[i].get('type') for i in noax))}")
print(f"  键集合种类：{len({tuple(sorted(tasks[i].keys())) for i in noax})}")

head("§J  §40.4/40.5  配对实验与名字→代码两格")
for ax in ("contract_collq", "lenient_collq", "S7_tool", "P3_name2code"):
    sel = [i for i in ids if tasks[i].get("sub_axis") == ax]
    x = st(v6, sel)
    show(ax, x)
ct = [tasks[i]["input"] for i in ids if tasks[i].get("sub_axis") == "contract_collq"]
ln = [tasks[i]["input"] for i in ids if tasks[i].get("sub_axis") == "lenient_collq"]
print(f"  contract 题面集合 == lenient 题面集合？{sorted(ct) == sorted(ln)} · 交集 {len(set(ct) & set(ln))}")


head("§K  §41.11  「白酒」两侧判据是否同一套")
w_ids = [i for i in w_mag]
for side, cond in (("有规则", True), ("无规则", False)):
    s = [i for i in w_ids if bool(RX.search(tasks[i]["input"])) == cond]
    aa = {json.dumps(tasks[i]["criteria"].get("args_any"), ensure_ascii=False) for i in s}
    allowed = {json.dumps((tasks[i]["criteria"].get("exec_check") or {}).get("allowed"), ensure_ascii=False) for i in s}
    inall = {("白酒" in ((tasks[i]["criteria"].get("exec_check") or {}).get("allowed") or [])) for i in s}
    print(f"  {side}: n={len(s)} · args_any 种类 {len(aa)} · allowed 种类 {len(allowed)} · 白酒在 allowed? {inall}")
    print(f"    args_any 样例 {list(aa)[:1]}")
    print(f"    allowed 个数 {[len(json.loads(a)) for a in list(allowed)[:1]]}")

head("§L  本脚本的自我声明")
print("  ⛔ 只读复算，不改题集/判据/预注册/冻结件；读数与 §40–§44 不一致处由人判。")
return0 = 0
sys.exit(return0)
