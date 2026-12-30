# -*- coding: utf-8 -*-
"""量化面：NF4 vs bf16 的逐题配对差（只读，CPU-only，零 GPU）。

输入（仓内既有产物，2026-10-09 落盘）：
  logs/tmp/_mc4/full_eval_20261009.json        arms: B_nf4, R_nf4
  logs/tmp/_mc4/full_eval_rest_20261009.json   arms: M_nf4, B_bf16, R_bf16, M_bf16
同一 corpus（evals/frozen/tool_contract_v1，n=203）、同一 adapter（logs/tmp/_mc4/full_adapter）。

复算： python -X utf8 docs/research/_lane-lifecycle-20261031/_calc_quant.py
"""
import json
import math
from math import comb

ROOT = "C:/Users/<USER>/finagent/logs/tmp/_mc4"
FILES = [f"{ROOT}/full_eval_20261009.json", f"{ROOT}/full_eval_rest_20261009.json"]

# §9.2.4 的预注册 Z（单侧 α=0.05）
Z80 = 2.4864749


def load():
    arms = {}
    raw = {}
    for p in FILES:
        d = json.load(open(p, encoding="utf-8"))
        raw[p] = d
        for k, v in d["detailed"].items():
            arms[k] = {r["id"]: r for r in v}
    return arms, raw


def exact_mcnemar(b, c):
    """精确双侧 McNemar：m=b+c, b~Bin(m,0.5)。
    双侧 = min(1, 2*P(X<=min(b,c)))。单侧两个尾部都返回。"""
    m = b + c
    if m == 0:
        return 1.0, 1.0, 1.0
    lo = min(b, c)
    p2 = min(1.0, 2 * sum(comb(m, i) for i in range(lo + 1)) / 2 ** m)
    p_left = sum(comb(m, i) for i in range(b + 1)) / 2 ** m   # P(X<=b)
    p_right = sum(comb(m, i) for i in range(b, m + 1)) / 2 ** m  # P(X>=b)
    return p2, p_left, p_right


def pair(arms, x, y):
    ids = sorted(set(arms[x]) & set(arms[y]))
    assert ids, f"{x}/{y} 无共同 id"
    b = sum(1 for i in ids if not arms[x][i]["ok"] and arms[y][i]["ok"])   # y 对 / x 错
    c = sum(1 for i in ids if arms[x][i]["ok"] and not arms[y][i]["ok"])   # x 对 / y 错
    p2, p_left, p_right = exact_mcnemar(b, c)
    n = len(ids)
    xok = sum(arms[x][i]["ok"] for i in ids)
    yok = sum(arms[y][i]["ok"] for i in ids)
    m = b + c
    return dict(
        pair=f"{x} vs {y}", n=n, x=x, y=y, x_ok=xok, y_ok=yok, net=yok - xok,
        both_ok=sum(1 for i in ids if arms[x][i]["ok"] and arms[y][i]["ok"]),
        both_fail=sum(1 for i in ids if not arms[x][i]["ok"] and not arms[y][i]["ok"]),
        b_y_better=b, c_x_better=c, discordant=m,
        pi_obs=m / n,
        exact_p_two_sided=p2, exact_p_left=p_left, exact_p_right=p_right,
        # 仓内公式 δ(题)=Z*sqrt(π n)；π=m/n（§9.2.5，事后诊断口径）
        mde80_obs_pi_q=Z80 * math.sqrt(m),
        mde80_obs_pi_pp=100 * Z80 * math.sqrt(m) / n,
        # 保守默认 π=0.5（§9.2.4，前瞻规划口径）
        mde80_pi_half_q=Z80 * math.sqrt(0.5 * n),
        mde80_pi_half_pp=100 * Z80 * math.sqrt(0.5 * n) / n,
    )


def main():
    arms, raw = load()
    # 先自证：arms 摘要的 n_ok 必须等于逐题 ok 之和（否则取错了字段）
    print("== 取字段自证：summary.n_ok == sum(detailed[*].ok) ==")
    for p, d in raw.items():
        for arm, summ in d["arms"].items():
            s = sum(1 for r in d["detailed"][arm] if r["ok"])
            flag = "OK" if s == summ["n_ok"] else "MISMATCH"
            print(f"  {arm:7s} summary={summ['n_ok']:3d} detailed_ok={s:3d} n={len(d['detailed'][arm])} {flag}")
    print()
    print("== 逐题配对 ==")
    rows = []
    for x, y in [("B_nf4", "B_bf16"), ("R_nf4", "R_bf16"), ("M_nf4", "M_bf16"),
                 ("R_bf16", "M_bf16"), ("R_nf4", "M_nf4")]:
        r = pair(arms, x, y)
        rows.append(r)
        print(f"{r['pair']:22s} x={r['x_ok']:3d} y={r['y_ok']:3d} net={r['net']:+3d} "
              f"b={r['b_y_better']:2d} c={r['c_x_better']:2d} m={r['discordant']:2d} "
              f"pi={r['pi_obs']*100:5.2f}% p2={r['exact_p_two_sided']:.3g} "
              f"MDE80(obsPi)={r['mde80_obs_pi_q']:5.2f}q({r['mde80_obs_pi_pp']:4.1f}pp) "
              f"MDE80(pi=.5)={r['mde80_pi_half_q']:5.2f}q({r['mde80_pi_half_pp']:4.1f}pp)")
    print()
    # 逐类型净差
    print("== 逐类型净差（y - x） ==")
    for x, y in [("R_nf4", "R_bf16"), ("M_nf4", "M_bf16"), ("R_nf4", "M_nf4")]:
        per = {}
        for i in arms[x]:
            t = arms[x][i]["type"]
            per.setdefault(t, [0, 0, 0])
            per[t][0] += 1
            per[t][1] += arms[x][i]["ok"]
            per[t][2] += arms[y][i]["ok"]
        print(f"  {x} vs {y}: " + " | ".join(
            f"{t} n={n} {x}={a} {y}={b} net={b-a:+d}" for t, (n, a, b) in sorted(per.items())))
    # 写 JSON（与文档同目录，便于复核）
    out = "C:/Users/<USER>/finagent/docs/research/_lane-lifecycle-20261031/_calc_quant_out.json"
    json.dump(rows, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("\n落盘:", out)


if __name__ == "__main__":
    main()
