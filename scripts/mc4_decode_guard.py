# -*- coding: utf-8 -*-
"""MC-4 · **推理/解码面**的判据（只读 · 零 GPU · 不训练 · 不改任何冻结件）。

═══ 它判什么（A5 §2.5.1f「推理/解码」面）═══
⛔ 禁止：在【不核对解码常量】的情况下，比较两个臂 / 两个 seed 的准确率。
⭐ 强制：任一跨臂 / 跨 seed 的准确率比较，其两侧产物的
   `(max_new_tokens, decoding, provider)` 必须**逐字相同**；不同 ⇒ 该比较**不得**进判决，
   必须先把差异**报出来**。

═══ 为什么需要它（准则 20：隐患被一个默认值挡着）═══
2026-10-17 实测：`_ruler_runs/*.json` **57/57** 都是 `max_new_tokens=256` ·
`greedy(do_sample=False)` · 同一 provider ⇒ **今天这个不变量成立，而没有任何一处检查它**。
⇒ 「换个 cap / 换 sampling / 换 provider」这一动作**会让所有准确率读数悄悄不可比**，
   而每一个产物看起来都完全正常（它自己带着那个字段，只是没有人读）。
⚠ 本脚本**只报不改判**：它不判决任何实验，它只决定「这两个数**能不能放在一起**」。

═══ 边界（⛔ 别读成它证明了什么）═══
1. ⛔ 它**不**证明 256 token 够用 —— 产物只记 cap，**不记实际生成长度**（冻结评测器没写）。
   ⇒ 「cap 是否 binding」**只在一旧臂的 6 条上测过**（2026-10-13 · (乙)-b · cf4
     ⇒ `gen_tokens 23–57` · `hit_cap=False` 6/6），**⛔ 未在四臂 / 三把现尺 / 7B 上测**；
     本脚本只保证「比较的两侧 cap 相同」。
2. ⛔ 它**不**判模型能力，⛔ 不读 `ok` 字段。
3. `provider` 是自由文本；比较它只是**必要条件**（≠ 证明两边真跑了同一个模型）。

用法：
  python -X utf8 scripts/mc4_decode_guard.py [--dir DIR] [--expect N]
    rc=0 全部同一三元组（可比较）
    rc=2 ⛔ 出现 >1 个三元组 / 字段缺失 / 目录为空 ⇒ 不可比较（把元组与文件都打出来）
    --expect N：同时断言扫到的文件数 == N（⚠ 这个数会随评测增长，⛔ 不当永久下界用）
"""
import argparse
import collections
import glob
import json
import os
import sys

TRIPLE = ("max_new_tokens", "decoding", "provider")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default="logs/tmp/_mc4/_ruler_runs")
    ap.add_argument("--expect", type=int, default=None)
    a = ap.parse_args()

    paths = sorted(glob.glob(os.path.join(a.dir, "*.json")))
    print("dir=%s files=%d" % (a.dir, len(paths)))
    if not paths:
        print("⛔ 目录为空 ⇒ 判不了（⛔ 不当成「全绿」）")
        return 2

    groups = collections.defaultdict(list)
    missing = []
    unreadable = []
    for p in paths:
        try:
            d = json.load(open(p, encoding="utf-8"))
        except Exception as e:                      # noqa: BLE001 - 任何坏件都要露出来
            unreadable.append((os.path.basename(p), repr(e)[:80]))
            continue
        t = tuple(d.get(k) for k in TRIPLE)
        if any(v is None for v in t):
            missing.append((os.path.basename(p), [k for k, v in zip(TRIPLE, t) if v is None]))
        groups[t].append(os.path.basename(p))

    for t, fs in groups.items():
        print("  三元组 %s ⇒ %d 个文件" % (t, len(fs)))

    bad = 0
    if unreadable:
        print("⛔ 解析不了 %d 个：" % len(unreadable))
        for n, e in unreadable[:10]:
            print("     %s  %s" % (n, e))
        bad = 1
    if missing:
        print("⛔ 缺解码常量 %d 个（⇒ 不能证明可比）：" % len(missing))
        for n, ks in missing[:10]:
            print("     %s  缺 %s" % (n, ks))
        bad = 1
    if len(groups) > 1:
        print("⛔ 出现 %d 个不同的解码三元组 ⇒ 这些文件之间⛔ 不可直接比准确率" % len(groups))
        for t, fs in groups.items():
            print("   %s" % (t,))
            for n in fs[:5]:
                print("     %s" % n)
            if len(fs) > 5:
                print("     … 共 %d 个" % len(fs))
        bad = 1

    # ⚠ 分母必须打出来（准则：数出来的闸要让人看见它数了几个）
    print("可比文件 = %d / %d（分母=目录内全部 json）" % (len(paths) - len(unreadable) - sum(len(v) for v in [missing]), len(paths)))

    if a.expect is not None and len(paths) != a.expect:
        print("⛔ 文件数 %d != --expect %d" % (len(paths), a.expect))
        bad = 1

    if bad:
        # ⚠ 2026-10-18 订正：原先四种原因共用一句「解码常量不一致/判不了」⇒ 文件数对不上
        #   会被读成「解码常量不一致」（A5 里那条 `--expect 57` 过期后就是这样）。
        #   原因必须逐项打出来 —— 断言没错，错的是它把自己的理由说成了别人的。
        why = []
        if unreadable:
            why.append("%d 个文件解析不了" % len(unreadable))
        if missing:
            why.append("%d 个文件缺解码常量" % len(missing))
        if len(groups) > 1:
            why.append("出现 %d 个不同三元组" % len(groups))
        if a.expect is not None and len(paths) != a.expect:
            why.append("文件数 %d != --expect %d" % (len(paths), a.expect))
        print("⛔ FAIL —— %s" % " · ".join(why))
        return 2
    print("✅ PASS —— 全部产物同一解码三元组（必要非充分：cap 是否 binding 只在旧臂 6 条上测过，"
          "⛔ 未在四臂/现尺上测）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
