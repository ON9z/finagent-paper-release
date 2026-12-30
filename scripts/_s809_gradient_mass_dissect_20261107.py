# -*- coding: utf-8 -*-
"""S809 —— 解剖台：把**正在训的那份语料**的目标函数逐 token 拆开，算「梯度质量」落在哪里。

## 为什么要这个
盘上已有的都是**行为读数**（43/601、63/601…）。⛔ 没有一条回答：
「这一轮训练，**梯度被哪个 token 类吃掉了**」——而那是目标函数的**微分结构**。

## 口径（⛔ 不重写任何东西）
1. 损失遮罩、token 化、截断：**import 冻结训练器的 `encode()` 本人**（准则 32）。
2. 语料行来源：**import 冻结训练器的 `load_corpus()` 本人**。
3. ⚠⚠ **「梯度质量份额」有两个口径，必须都报**（本文件第一版只报错的那一个，已订正）：
   - `naive` = 该类 token 数 / 总 loss token 数。**只在所有序列等长时**才等于质量份额。
   - ✅ **真份额** = 对每个序列先算**该序列内的**类别占比，再对序列取平均。
     **理由**：训练器是 **batch=1 + `reduction='mean'`**（`mc4_qlora_train.py:493`），
     每个序列的 loss **对自己的** loss token 取平均，再 `/grad_accum` 累加
     ⇒ **每个序列对 θ 的更新等权**，长句的 per-token 权重被 `1/n_i` 压掉。
     本语料序列长度差 **40×** ⇒ 两个口径**结论相反**。
4. 字符→token 的对齐用 tokenizer 的 `offset_mapping`（⭐ 不是按字符数估算）。

    python -X utf8 scripts/_s809_gradient_mass_dissect_20261107.py --selftest
    python -X utf8 scripts/_s809_gradient_mass_dissect_20261107.py --corpus <dir>
"""
from __future__ import annotations

import argparse
import collections
import json
import pathlib
import re
import sys

REPO = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "scripts"))
sys.path.insert(0, str(REPO / "evals"))

import mc4_qlora_train as T                                          # noqa: E402

# ⭐ 一个「算出新数」的落点：`=33.43` / `→ 15.26` / `/20 = 15.2585`
NEW_NUM = re.compile(r"(?:=|→|->)\s*(-?\d+(?:\.\d+)?)")


def classify(astr: str, offsets, n_tok: int, y: dict) -> list[str]:
    """把 assistant 段的每个 token 归一类（长度 = n_tok，不含 <|im_end|>）。"""
    cls = ["json_struct"] * n_tok
    # 1) 所有「算出新数」的字符区间
    arith = [(m.start(1), m.end(1)) for m in NEW_NUM.finditer(astr)]
    # 2) reasoning 整段区间（若存在）
    rng = None
    if isinstance(y, dict) and "reasoning" in y:
        key = '"reasoning": "'
        i = astr.find(key)
        if i < 0:
            raise SystemExit("⛔ 找不到 reasoning 字段头（口径漂了）")
        rng = (i + len(key), len(astr) - astr[::-1].find('"', 0, len(astr) - i - len(key)) * 0 - 0)
        # 直接用 json.dumps 再切：更稳的是找 ', "fields"' 起点
        j = astr.find('", "fields"')
        if j < 0:
            j = astr.find('"}')
        rng = (i + len(key), j)
    # 3) answer 值区间（fields.answer 或 tool/args 的终端值）
    ans = []
    for k in ("answer", "label", "message", "reason"):
        m = re.search(r'"%s": "([^"]*)"' % k, astr)
        if m:
            ans.append((m.start(1), m.end(1)))
    if not ans:
        for m in re.finditer(r'"(?:symbol|tool|factor|provider|tier|alert_type|level|'
                             r'asset|benchmark|direction|destination|side|bar_time)": "([^"]*)"', astr):
            ans.append((m.start(1), m.end(1)))

    def mark(a, b, name):
        for i in range(n_tok):
            s, e = offsets[i]
            if s < b and e > a:
                cls[i] = name

    if rng:
        mark(rng[0], rng[1], "reasoning_copy")
        for a, b in arith:
            if a >= rng[0] and b <= rng[1]:
                mark(a, b, "reasoning_arith")
    for a, b in ans:
        mark(a, b, "answer_value")
    return cls


def run(corpus: pathlib.Path) -> int:
    from transformers import AutoTokenizer
    snap = T.resolve_snap("7b")
    tok = AutoTokenizer.from_pretrained(snap, local_files_only=True)
    rows = T.load_corpus(corpus)
    print("语料 =", corpus)
    print("行数 =", len(rows), "| tokenizer =", snap)

    tot = collections.Counter()
    chain_tok = collections.Counter()
    per_row = []
    per_ex = []                      # ⭐ 每行的类别计数 —— 算「按序列等权」的口径
    dropped = 0
    for r in rows:
        e = T.encode(tok, r, 2048)
        if e is None:
            dropped += 1
            continue
        ids, labels = e
        n_loss = sum(1 for x in labels if x != -100)
        astr = json.dumps(r["answer"], ensure_ascii=False)
        enc = tok(astr, add_special_tokens=False, return_offsets_mapping=True)
        offs = enc["offset_mapping"]
        if len(offs) != n_loss - 1:
            raise SystemExit("⛔ %s：assistant token %d != 预期 %d（eos 之外）"
                             % (r["id"], len(offs), n_loss - 1))
        cs = classify(astr, offs, len(offs), r["answer"]) + ["eos"]
        c = collections.Counter(cs)
        tot.update(c)
        per_ex.append(c)
        if "reasoning" in (r["answer"] if isinstance(r["answer"], dict) else {}):
            chain_tok.update(c)
            per_row.append((r["id"], n_loss, c))

    # ⭐⭐ 两个口径**都要报**，因为训练器是 **batch=1 + `reduction='mean'`**：
    #   每个序列的 loss 先对**自己的** loss token 取平均，再 /grad_accum 累加
    #   ⇒ **每个序列对更新等权**（长句的 per-token 权重被 1/n_i 压掉）。
    #   `naive`（总 token 占比）只在**所有序列等长**时才等于质量份额；本语料长度差 40× ⇒ 不等。
    eq = collections.Counter()
    for c in per_ex:
        n = sum(c.values())
        for k, v in c.items():
            eq[k] += v / n

    N = sum(tot.values())
    print("\n══ 全语料 1412 行：两种口径 ══")
    print("  %-18s %10s %9s | %12s" % ("类", "token", "naive占比", "按序列等权占比"))
    for k in sorted(tot, key=lambda k: -tot[k]):
        print("  %-18s %10d %8.2f%% | %11.3f%%"
              % (k, tot[k], 100.0 * tot[k] / N, 100.0 * eq[k] / len(per_ex)))
    print("  %-18s %10d" % ("合计", N), "| 丢样本", dropped)
    print("  ⚠⚠ `naive` 列**不是**梯度质量份额（本语料长度差 40×）。"
          "训练器 batch=1 + reduction='mean' ⇒ **按序列等权那一列才是**。")

    print("\n══ 只看 200 条真链行（每行一条链）══")
    M = sum(chain_tok.values())
    for k, v in chain_tok.most_common():
        print("  %-18s %7d  %6.2f%%" % (k, v, 100.0 * v / M))
    print("  %-18s %7d" % ("合计/200 行", M), "| 每行均", round(M / max(1, len(per_row)), 1))

    if per_row:
        shares = [100.0 * c["answer_value"] / sum(c.values()) for _, _, c in per_row]
        shares.sort()
        print("\n  ⭐ 单行内「答案值」占该行 loss 的份额："
              "min %.2f%% · p50 %.2f%% · p90 %.2f%% · max %.2f%%"
              % (shares[0], shares[len(shares) // 2],
                 shares[int(len(shares) * 0.9)], shares[-1]))

    # 依赖深度：链里「算出新数」的个数
    steps = []
    for r in rows:
        y = r["answer"]
        if isinstance(y, dict) and "reasoning" in y:
            steps.append(len(NEW_NUM.findall(y["reasoning"])))
    if steps:
        s = sorted(steps)
        print("  ⭐ 链内「算出新数」步数：min %d · p50 %d · p90 %d · max %d · 合计 %d"
              % (s[0], s[len(s) // 2], s[int(len(s) * 0.9)], s[-1], sum(s)))
        print("  ⭐ 若每步正确率 p ⇒ 整链正确率 p^k（k=中位步数）：")
        k = s[len(s) // 2]
        for p in (0.999, 0.995, 0.99, 0.98, 0.97, 0.95):
            print("     p=%.3f ⇒ p^%d = %.1f%%" % (p, k, 100.0 * p ** k))
    return 0


def selftest() -> int:
    bad = 0

    def chk(name, got, want):
        nonlocal bad
        ok = (got == want)
        bad += 0 if ok else 1
        print("  %-50s got=%-18s want=%-18s %s"
              % (name, str(got)[:18], str(want)[:18], "OK" if ok else "⛔FAIL"))

    # 判据双向：已知好样本 / 已知坏样本
    astr = '{"reasoning": "a=1+2=3", "fields": {"answer": "3"}}'
    y = {"reasoning": "a=1+2=3", "fields": {"answer": "3"}}
    offs = [(i, i + 1) for i in range(len(astr))]
    cs = classify(astr, offs, len(astr), y)
    ia = astr.index('"3"') + 1
    chk("answer 值那个字符被判成 answer_value", cs[ia], "answer_value")
    chk("reasoning 中间的字符被判成 reasoning_*",
        cs[astr.index("a=1")] in ("reasoning_copy", "reasoning_arith"), True)
    chk("结构字符被判成 json_struct", cs[astr.index("{")], "json_struct")
    chk("NEW_NUM 找到算出新数", NEW_NUM.findall("x=33.43; → 15.26"), ["33.43", "15.26"])
    chk("NEW_NUM 不把纯文本数字当新数", NEW_NUM.findall("16.28, 17.15"), [])
    print()
    print("⛔ 失败 %d 条" % bad if bad else "✓ 全部通过")
    return 0 if bad == 0 else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--corpus", default="logs/tmp/_mc4/mc4_corpus_v9dose_teacher200_20261106")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    return run(pathlib.Path(a.corpus).resolve())


if __name__ == "__main__":
    sys.exit(main())
