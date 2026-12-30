# -*- coding: utf-8 -*-
"""MC-4 尺的两个有效性问题 + ②「超越老师」的可测性 —— 可复跑判据（纯只读 · 0 GPU）。

产出（= mc4-ruler-contamination-and-2objective-20261014.md §1/§2）：
  ① 评测尺 ∩ 训练语料 的重叠（严格 / slots 值集合 两口径）+ 逐骨架覆盖
  ② 逐骨架 eval-wrapper vs corpus-wrapper 一致性
  ③ 逐层切面表：全尺 / 记忆面 / 留出面 / 留出∩契约干净 ★ / 留出∩契约缺陷 / 旧公平面
     老师 = deepseek-full288 r1,r2；学生 = 7B 对照臂 4 seed × cf7。

⛔ 只读；⛔ 不写任何结果件；只打印。
用法：
  python -X utf8 docs/audit-20261014/mc4-ruler-contamination.py
  python -X utf8 docs/audit-20261014/mc4-ruler-contamination.py --selftest   # 准则 10 自证
"""
import argparse
import collections
import json
import sys
from pathlib import Path

D = Path("logs/tmp/_mc4")
EVAL = D / "confirm_v7_eval_dir/tasks.jsonl"
CORPUS = D / "distill_v2_corpus_mix71/tasks.jsonl"
YHARD = D / "distill_v2_corpus_mix71/y_hard.jsonl"
TEACHER = [D / "deepseek_full288_cf7.json", D / "deepseek_full288_cf7_r2.json"]
STU_ARM = D / "distill_v2_scale71_arm_7b"
SEEDS = ["s20261011", "s20261012", "s20261013", "s20261014"]
# 契约缺陷骨架（题面缺输出契约 ⇒ 老师零样本≈0）= 在册那 25 条所在的 5 个骨架
CONTRACT_DEFECT = {
    "sk2_tc_iwencai_report", "sk2_tc_iwencai_announcement",
    "sk2_tc_iwencai_investor", "sk2_tc_iwencai_news", "sk2_tc_no_tool",
}


def _rows(p):
    """容忍两种形状：整文件 JSON 数组（老师结果件）· 行分隔 JSONL（题集/语料）。"""
    txt = p.read_text(encoding="utf-8")
    try:
        obj = json.loads(txt)
        if isinstance(obj, list):
            return obj
    except Exception:
        pass
    return [json.loads(l) for l in txt.splitlines() if l.strip()]


def core(t):
    """题面核心 = slots 全部字符串值的有序元组（跨骨架可比）。"""
    return tuple(sorted(str(v) for v in t.get("slots", {}).values()))


def wrap(t):
    """wrapper = input 中题面核心串之前的前缀。"""
    p = ""
    if t.get("slots"):
        p = str(list(t["slots"].values())[0])
    return t["input"].split(p)[0] if (p and p in t["input"]) else t["input"]


def load_all():
    ev, co = _rows(EVAL), _rows(CORPUS)
    yh = {r["id"]: r["y_hard"] for r in _rows(YHARD)}
    t = [{r["id"]: r["ok"] for r in _rows(f)} for f in TEACHER]
    stu = collections.defaultdict(list)
    for s in SEEDS:
        d = json.loads((STU_ARM / f"{s}_evalcf7.json").read_text(encoding="utf-8"))
        for r in d["detailed"]["R_nf4"]:
            stu[r["id"]].append(int(r["ok"]))
    return ev, co, yh, t, stu


def analyze(ev, co, t1, t2, stu, out=print):
    cocore = set(core(x) for x in co)
    memo = {x["id"]: (core(x) in cocore) for x in ev}
    sk = {x["id"]: x.get("skeleton_id", "no_sk") for x in ev}

    # ① 重叠（两口径）
    coset_k = collections.Counter(
        (x.get("skeleton_id") or ("TYPE:" + x["type"]),
         json.dumps(x.get("slots", {}), sort_keys=True, ensure_ascii=False)) for x in co)
    strict = sum(1 for x in ev if coset_k[(x.get("skeleton_id") or ("TYPE:" + x["type"]),
                  json.dumps(x.get("slots", {}), sort_keys=True, ensure_ascii=False))] > 0)
    out(f"① 重叠：严格(骨架+slots)={strict}/{len(ev)} · slots值(跨骨架)={sum(memo.values())}/{len(ev)}")
    bysk = collections.defaultdict(lambda: [0, 0])
    for x in ev:
        bysk[sk[x["id"]]][1] += 1
        bysk[sk[x["id"]]][0] += memo[x["id"]]
    for k, (h, n) in sorted(bysk.items(), key=lambda kv: -kv[1][1]):
        flag = "记忆" if h == n else ("留出" if h == 0 else "混合")
        out(f"   {k:30s} [{flag}] {h:3d}/{n:3d}  {100*h/n:3.0f}%")

    # ② 模板一致性
    ew, cw = {}, {}
    for x in ev:
        ew.setdefault(x["skeleton_id"], wrap(x))
    for x in co:
        if x.get("skeleton_id"):
            cw.setdefault(x["skeleton_id"], wrap(x))
    same = sum(1 for k in set(ew) & set(cw) if ew[k] == cw[k])
    tot = len(set(ew) & set(cw))
    out(f"② 模板一致性：相同 {same}/{tot} · 不同 {tot-same}/{tot}")

    # ③ 切面
    ids = list(t1)
    held = [i for i in ids if not memo[i]]
    clean = [i for i in held if sk[i] not in CONTRACT_DEFECT]
    planes = [
        ("全尺 288", ids),
        ("A 记忆面(训练行)", [i for i in ids if memo[i]]),
        ("B 留出面", held),
        ("C 留出 ∩ 契约干净 ★", clean),
        ("D 留出 ∩ 契约缺陷", [i for i in held if sk[i] in CONTRACT_DEFECT]),
        ("E 旧公平面(剔契约缺陷骨架)", [i for i in ids if sk[i] not in CONTRACT_DEFECT]),
    ]
    out("③ 切面表：")
    out("   %-30s %4s | %-18s | %-14s | %s" % ("plane", "n", "teacher r1/r2", "student", "Δ(生-师avg)"))
    for name, sel in planes:
        n = len(sel)
        if n == 0:
            out("   %-30s   0 <FATAL 空切面>" % name)
            continue
        a = sum(t1[i] for i in sel) / n * 100
        b = sum(t2[i] for i in sel) / n * 100
        s = sum(sum(stu[i]) / len(stu[i]) for i in sel) / n * 100
        out("   %-30s %4d | %5.1f%% %5.1f%%      | %5.1f%%         | %+7.2fpp"
            % (name, n, a, b, s, s - (a + b) / 2))
    return {"strict": strict, "memo": sum(memo.values()), "clean_n": len(clean),
            "same_wrap": same, "tot_wrap": tot}


def families(ev, out=print):
    """§1.4：失败是【全族坍缩】还是【门被跳过 / 定义边界】？逐题 + 混淆矩阵。"""
    import re
    stu = collections.defaultdict(list)
    for s in SEEDS:
        d = json.loads((STU_ARM / f"{s}_evalcf7.json").read_text(encoding="utf-8"))
        for r in d["detailed"]["R_nf4"]:
            stu[r["id"]].append(r)
    bysk = collections.defaultdict(list)
    for x in ev:
        bysk[x.get("skeleton_id")].append(x)
    for sk in ("sk2_cl_factor", "sk2_cl_tsign"):
        rows = sorted(bysk.get(sk, []), key=lambda z: z["id"])
        if not rows:
            out("[families] %s: 无题" % sk); continue
        out("\n[families] %s（%d 条）" % (sk, len(rows)))
        conf = collections.Counter()
        for x in rows:
            g = (x.get("criteria") or {}).get("expect")
            rs = stu[x["id"]]; ok = sum(1 for r in rs if r["ok"]); preds = set()
            for r in rs:
                if r["ok"]:
                    conf[(g, g)] += 1; preds.add("OK")
                else:
                    m = re.search(r"实得\s*'([^']*)'", r.get("why") or "")
                    conf[(g, m.group(1) if m else "?")] += 1
                    preds.add(m.group(1) if m else "?")
            out("   %-14s gold=%-5s %d/%d  预测=%s" %
                (x["id"], str(g), ok, len(rs), sorted(preds)))
        K = (rows[0].get("criteria") or {}).get("labels") or sorted({k[0] for k in conf})
        out("   混淆(金\\预): " + "".join("%8s" % k for k in K))
        for g in K:
            row = collections.Counter({p: c for (gg, p), c in conf.items() if gg == g})
            out("   %-8s" % g + "".join("%8d" % row.get(k, 0) for k in K))


def wrapper_via_build_prompt(ev, co, out=print):
    """§1.2：用【真正喂进模型的那份】build_prompt(task) 比 eval vs corpus（**严格口径** skeleton_id+slots）。"""
    try:
        sys.path.insert(0, "scripts"); sys.path.insert(0, "evals")
        from run import build_prompt
    except Exception as e:
        out("[wrapper] 跳过（无 evals/run.py: %s）" % e); return

    def k(t):
        return (t.get("skeleton_id") or ("TYPE:" + t["type"]),
                json.dumps(t.get("slots", {}), sort_keys=True, ensure_ascii=False))
    coset = collections.defaultdict(list)
    for x in co:
        coset[k(x)].append(x)
    idn = same_contract = contract_only = 0
    for x in ev:
        m = coset.get(k(x))
        if not m:
            continue
        pe, pc = build_prompt(x), build_prompt(m[0])
        if pe == pc:
            idn += 1
        elif ("[契约补充]" in pe) != ("[契约补充]" in pc):
            contract_only += 1
        else:
            same_contract += 1
    out("[wrapper·严格口径] 逐字节同=%d · 契约块同/仅措辞不同=%d · eval多[契约补充]前缀=%d"
        % (idn, same_contract, contract_only))


def selftest():
    """准则 10：拿已知好/已知坏喂它 ⇒ 真红、且入口不成立时也红。"""
    ok = True
    # 合成：3 题，corpus 覆盖其中 2 题 ⇒ C 面 = 1（未被覆盖 + 非契约缺陷）
    ev = [{"id": "a", "type": "classify", "skeleton_id": "skX", "slots": {"p": "x"}, "input": "wrap x"},
          {"id": "b", "type": "classify", "skeleton_id": "skX", "slots": {"p": "y"}, "input": "wrap y"},
          {"id": "c", "type": "classify", "skeleton_id": "sk2_tc_no_tool", "slots": {"p": "z"}, "input": "wrap z"}]
    co = [{"id": "a2", "skeleton_id": "skX", "slots": {"p": "x"}, "input": "wrap x"},
          {"id": "b2", "skeleton_id": "skX", "slots": {"p": "y"}, "input": "wrap y"}]
    t1 = {"a": 1, "b": 1, "c": 0}
    t2 = {"a": 1, "b": 1, "c": 0}
    stu = {"a": [1], "b": [1], "c": [1]}
    buf = []
    r = analyze(ev, co, t1, t2, stu, out=buf.append)
    # 期望：memo=2 ⇒ 留出={c} ⇒ C 面应剔掉契约缺陷骨架 skDEF ⇒ C 空 ⇒ clean_n=0
    ok &= (r["memo"] == 2)
    ok &= (r["clean_n"] == 0)
    # 反向：若把契约缺陷集设为空 ⇒ C 面 = 1（c）
    global CONTRACT_DEFECT
    saved = CONTRACT_DEFECT
    CONTRACT_DEFECT = set()
    buf2 = []
    r2 = analyze(ev, co, t1, t2, stu, out=buf2.append)
    ok &= (r2["clean_n"] == 1)
    CONTRACT_DEFECT = saved
    print("selftest: %s" % ("PASS" if ok else "FAIL"))
    print("  memo=%d (期望2) · clean@DEFECT=%d (期望0) · clean@∅DEFECT=%d (期望1)"
          % (r["memo"], r["clean_n"], r2["clean_n"]))
    return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        sys.exit(selftest())
    for p in [EVAL, CORPUS, YHARD] + TEACHER:
        if not p.exists():
            print(f"[FATAL] 入口条件不成立：缺 {p}"); sys.exit(2)
    ev, co, yh, (t1, t2), stu = load_all()
    print(f"eval={len(ev)} corpus={len(co)} teacher封={len(t1)} 学生seed={len(SEEDS)}")
    # 入口：若留出∩契约干净 为空 ⇒ 本判据不可判，响亮退出
    memo_ids = {x["id"] for x in ev if core(x) in set(core(y) for y in co)}
    held = [x["id"] for x in ev if x["id"] not in memo_ids]
    clean = [i for i in held if {x["id"]: x.get("skeleton_id") for x in ev}[i] not in CONTRACT_DEFECT]
    if not clean:
        print("[FATAL] 留出∩契约干净 为空 ⇒ 无留出题可判（入口条件不成立）"); sys.exit(2)
    analyze(ev, co, t1, t2, stu)
    wrapper_via_build_prompt(ev, co)
    families(ev)


if __name__ == "__main__":
    main()
