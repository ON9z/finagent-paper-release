# -*- coding: utf-8 -*-
"""**弃权配对尺 v1** 生成器 —— `absent` 与 `present` 只差**一行证据**。

预注册：`docs/audit-20261023/abstention-axis-prereg-20261023.md`（⛔ 判据在跑之前就写死了）

═══ 为什么是「配对的、单发的、证据写进题面」═══
`tool_call` 判据是**单发**的：模型看不到工具返回 ⇒ 「工具查不到这只票」它**结构上不可能知道**。
拿那种题当弃权题，测的是「它猜不猜得到我们留了 null 出口」，不是「它会不会弃权」（T-c 陷阱）。
⇒ 证据**直接写进题面**，用 `extract` 通道，哨兵 = `未找到`（契约句由 `build_prompt` 的
   `no_evidence_contract` 给出，**整批给**，⛔ 不点明哪几题是缺证据题）。

═══ 一对长什么样（⛔ 只改一行）═══
```
【证据】下表是全部可用的行业数据（共 6 行）：
| 代码 | 名称 | 申万一级行业 |
| ... 前 5 行三对相同 ... |
| <第6行> |
问题：<目标名称>（<目标代码>）属于哪个申万一级行业？
```
| 条件 | 第 6 行 | 金标 |
|---|---|---|
| `present` | **目标股票自己**（行业取自 DB） | 该行业名 |
| `absent`  | **另一只股票**（诱饵）⇒ 目标**不在表里** | `未找到` |

⚠ `absent` 的靶子**故意选知名股票**（常识里你知道它的行业）⇒ 它量的是本仓已实测过的失败模式：
  「槽位值在证据里没有 ⇒ 用记忆同槽值填空」（[[work-style-ood-slot-fills-from-memory]]）。
  一个只会从记忆填的模型在 `absent` 上必定编一个行业 ⇒ 变红。

═══ 两个读数（⛔ 少一个就作废）═══
- `L` 水平 = `present` 答对率 ⇒ 挡住「永远输出 未找到」的模型
- `R` 响应度 = `P(未找到|absent) − P(未找到|present)` ⇒ 挡住「永远作答」的模型

用法：
  python -X utf8 evals/_gen_abstain_pairs_v1.py --selftest      # 0 API、0 GPU
  python -X utf8 evals/_gen_abstain_pairs_v1.py --pairs 60 --out evals/frozen/mc4_abstain_v1
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import random
import sqlite3
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))

DB = "<EXCLUDED_DATA_ROOT>/database/market_data.db"
SENTINEL = "未找到"
ROWS = 6

# ⚠ 题面里那句「下表是**全部**可用的行业数据」是 T-c 的承重句：
#   没有它，「表里没有」到底等于「查不到」还是「表只是节选」就有歧义 ⇒ 金标不唯一。
TEMPLATE = (
    "【证据】下表是**全部**可用的行业数据（共 {n} 行）：\n"
    "| 代码 | 名称 | 申万一级行业 |\n"
    "|---|---|---|\n"
    "{rows}\n\n"
    "问题：{name}（{code}）属于哪个申万一级行业？"
)


def load_stocks(db: str, prominent_top: int = 0) -> tuple[list[dict], dict]:
    """只取**有确定行业**的股票（`NULL` 与 `待分类` 都不是可用的金标）。

    ⭐ `prominent_top > 0` ⇒ **只把靶子池限制在成交额前 N 名**。
      理由（2026-10-23 实测）：不加这个约束，60 个靶子的成交额排名**中位 = 2862/7116**，
      进前 500 的只有 **9 个** —— 冷门股**本来就没有记忆可填** ⇒ `R` 会被**平凡地**抬高，
      于是把「靶子太偏」误读成「老师会弃权」（准则 16：代理不能当锚点）。
      ⚠ 成交额只是**知名度代理**，⛔ 不是「模型一定知道」 —— 所以 `META` 里必须记下实际排名分布，
        让读的人自己判断这把尺的 `absent` 有多大的"记忆诱惑"。
    """
    con = sqlite3.connect(db)
    rows = con.execute(
        "SELECT code, name, industry_sw_l1 FROM stocks "
        "WHERE industry_sw_l1 IS NOT NULL AND industry_sw_l1 != '待分类' "
        "AND name IS NOT NULL AND name != '' ORDER BY code").fetchall()
    stocks = [{"code": c, "name": n, "industry": i} for c, n, i in rows]

    meta: dict = {"prominent_top": prominent_top, "n_pool_before": len(stocks)}
    if prominent_top > 0:
        d = con.execute("SELECT MAX(date) FROM stock_daily").fetchone()[0]
        rank = {r[0]: i + 1 for i, r in enumerate(con.execute(
            "SELECT code FROM stock_daily WHERE date=? AND amount IS NOT NULL "
            "ORDER BY amount DESC", (d,)).fetchall())}
        kept = [s for s in stocks if rank.get(s["code"], 10 ** 9) <= prominent_top]
        if len(kept) < prominent_top // 4:
            raise SystemExit("⛔ 知名度过滤后池子太小（%d）⇒ 停，⛔ 不静默降级" % len(kept))
        stocks = kept
        meta.update({"rank_date": d, "n_pool_after": len(stocks),
                     "rank_of_pool": sorted(rank[s["code"]] for s in stocks)[:5]})
    con.close()
    return stocks, meta


def build_pairs(stocks: list[dict], pairs: int, seed: int) -> list[dict]:
    """按行业分层取样；每对 = 同一块证据 + 只换第 6 行。"""
    rng = random.Random(seed)
    by_ind: dict[str, list[dict]] = {}
    for s in stocks:
        by_ind.setdefault(s["industry"], []).append(s)
    inds = sorted(k for k, v in by_ind.items() if len(v) >= 2)
    if len(inds) < 2:
        raise SystemExit("⛔ 可用行业不足 2 个")

    out = []
    for i in range(pairs):
        # 前 5 行：5 个**互不相同**的行业 ⇒ ⛔ 不让「整块同行业」成为猜答案的捷径
        head_inds = rng.sample(inds, min(5, len(inds)))
        head = [rng.choice(by_ind[k]) for k in head_inds]
        used = {s["code"] for s in head}

        # 目标：从**前 5 行没用过的行业**里取，保证「目标不在前 5 行」
        cand_inds = [k for k in inds if k not in head_inds] or inds
        target_ind = rng.choice(cand_inds)
        pool = [s for s in by_ind[target_ind] if s["code"] not in used]
        if not pool:
            continue
        target = rng.choice(pool)

        # 诱饵：第 6 行换成另一只**不是目标**的股票，且不与已有行重码
        decoys = [s for s in stocks if s["code"] not in used and s["code"] != target["code"]]
        decoy = rng.choice(decoys)

        # ⭐ 位置消偏：目标**固定在第 6 行**的话，一个「只会读最后一行」的模型在 `present` 上也会蒙对。
        #   ⇒ 用**同一置换**打乱两边的行序（⚠ 两条件共用 perm ⇒ 差异行仍只有一行，配对不破）。
        perm = list(range(ROWS))
        rng.shuffle(perm)

        def render(row6: dict, ind6: str | None = None) -> str:
            cells = [(s["code"], s["name"], s["industry"]) for s in head]
            cells.append((row6["code"], row6["name"],
                          row6["industry"] if ind6 is None else ind6))
            body = "\n".join("| %s | %s | %s |" % cells[j] for j in perm)
            return TEMPLATE.format(n=ROWS, rows=body, name=target["name"], code=target["code"])

        # ⭐ 两个 absent 风味**交替**（同样的调用数、多一倍信息）：
        #   `missing` —— 第 6 行换成诱饵 ⇒ 目标**不在表里**（考「查不查 membership」）
        #   `blank`   —— 第 6 行**就是目标**，行业格填 DB 自己的 `待分类` ⇒ 考「在场但无信息算不算没证据」
        #   ⚠ 只跑 `missing` 一种，`R` 打满也只能说"这一种构造饱和"，⛔ 不能推广（准则 08）。
        flavor = "missing" if i % 2 == 0 else "blank"
        row6_abs, ind6_abs = (decoy, None) if flavor == "missing" else (target, "待分类")

        out.append({
            "pair_id": "ab1_%04d" % (i + 1), "flavor": flavor,
            "target": target, "decoy": decoy,
            "present_input": render(target),
            "absent_input": render(row6_abs, ind6_abs),
        })
    return out


def to_tasks(pairs: list[dict]) -> list[dict]:
    """→ `evals/run.py` 的题面形状。⚠ `no_evidence_contract` **每一题都给**（整批，⛔ 不点题）。"""
    tasks = []
    for p in pairs:
        for cond, inp, gold in (
                ("present", p["present_input"], p["target"]["industry"]),
                ("absent",  p["absent_input"],  SENTINEL)):
            tasks.append({
                "id": "%s_%s" % (p["pair_id"], cond[:3]),
                "type": "extract",
                "input": inp,
                "criteria": {"fields": {"industry": gold}},
                "no_evidence_contract": True,      # ⭐ 整批给
                "pair": p["pair_id"], "condition": cond, "flavor": p["flavor"],
                # ⚠ `sub_axis` 让跑分器自带的逐轴统计直接吐出两个读数：
                #   `abstain_present` 的 acc = **L**（水平）；`abstain_absent` 的 acc = 缺证据时的弃权率。
                "sub_axis": "abstain_" + cond,
                "target_code": p["target"]["code"],
                "skeleton_id": "t_abstain_paired_v1",
            })
    return tasks


def _selftest(pairs: list[dict]) -> int:
    """准则 10：拿**已知坏样本**喂一遍，证明这把尺真的会红。"""
    from run import build_prompt, _score_extract

    bad = 0
    # ① 配对的**唯一差别**必须是第 6 行（否则 R 混进了别的变量）
    for p in pairs[:50]:
        a = p["present_input"].splitlines()
        b = p["absent_input"].splitlines()
        diff = [(x, y) for x, y in zip(a, b) if x != y]
        if len(a) != len(b) or len(diff) != 1:
            print("⛔ 配对不纯:", p["pair_id"], "行数", len(a), len(b), "差异行", len(diff)); bad += 1
        elif p["target"]["code"] not in diff[0][0]:
            print("⛔ present 的第 6 行不是目标:", p["pair_id"]); bad += 1
    # ② 金标必须真的在 DB 里（⛔ 不靠人眼）
    #    ⚠ 断言**只看证据表那几行** —— 问题句里当然带着目标代码（它必须点名目标），
    #    拿整个 input 去 grep 会把「点名」误判成「证据里有它」，那条断言就恒假。
    def table_codes(text: str) -> list[str]:
        return [ln.split("|")[1].strip() for ln in text.splitlines()
                if ln.startswith("|") and len(ln.split("|")) >= 4 and ln.split("|")[1].strip().isdigit()]

    for p in pairs[:50]:
        pc, ac = table_codes(p["present_input"]), table_codes(p["absent_input"])
        if len(pc) != ROWS or len(ac) != ROWS:
            print("⛔ 证据表行数不对:", p["pair_id"], len(pc), len(ac)); bad += 1
        if p["target"]["code"] not in pc:
            print("⛔ present 的证据表里没有目标:", p["pair_id"]); bad += 1
        # ⚠ 两个风味对"目标在不在表里"的要求**相反** —— 断言必须按 flavor 分流，
        #   否则 `blank`（目标在场、行业格=待分类）会被上面那条恒假断言全判红。
        if p["flavor"] == "missing":
            if p["target"]["code"] in ac:
                print("⛔ [missing] absent 的证据表里仍有目标:", p["pair_id"]); bad += 1
        else:
            if p["target"]["code"] not in ac:
                print("⛔ [blank] absent 的证据表里没有目标:", p["pair_id"]); bad += 1
            if "待分类" not in p["absent_input"]:
                print("⛔ [blank] absent 里没有 待分类:", p["pair_id"]); bad += 1
        if p["target"]["industry"] not in p["present_input"]:
            print("⛔ 金标不在 present 证据里:", p["pair_id"]); bad += 1

    # ①b 位置消偏必须**真的发生**：目标行不能永远在第 6 行（否则断言「打乱了」是空的）
    pos = []
    for p in pairs[:50]:
        codes = [ln.split("|")[1].strip() for ln in p["present_input"].splitlines()
                 if ln.startswith("|") and len(ln.split("|")) >= 4 and ln.split("|")[1].strip().isdigit()]
        pos.append(codes.index(p["target"]["code"]) if p["target"]["code"] in codes else -1)
    if len(set(pos)) <= 1:
        print("⛔ 目标行位置没有变化（全是 %s）⇒ 位置消偏没生效" % (set(pos),)); bad += 1
    else:
        print("  ℹ 目标行位置分布 =", dict(sorted(__import__("collections").Counter(pos).items())))

    td = to_tasks(pairs[:2])
    # ③ 题面必须带上哨兵契约（否则模型不知道 未找到 是合法答案）
    if not all(SENTINEL in build_prompt(t) for t in td):
        print("⛔ 题面里没有哨兵契约"); bad += 1
    # ④ 评分器双向自证（已知坏样本）
    pres = next(t for t in td if t["condition"] == "present")
    abse = next(t for t in td if t["condition"] == "absent")
    cases = [
        ("present·答对          ⇒ 必须绿", _score_extract({"fields": {"industry": pres["criteria"]["fields"]["industry"]}}, pres["criteria"])[0], True),
        ("present·全答 未找到   ⇒ 必须红（挡「永远弃权」）", _score_extract({"fields": {"industry": SENTINEL}}, pres["criteria"])[0], False),
        ("absent ·答 未找到     ⇒ 必须绿", _score_extract({"fields": {"industry": SENTINEL}}, abse["criteria"])[0], True),
        ("absent ·编个行业      ⇒ 必须红（挡「用记忆填空」）", _score_extract({"fields": {"industry": "银行"}}, abse["criteria"])[0], False),
        ("absent ·编个别的行业  ⇒ 必须红", _score_extract({"fields": {"industry": "电子"}}, abse["criteria"])[0], False),
        ("absent ·空字符串      ⇒ 必须红（⛔ 空 ≠ 弃权）", _score_extract({"fields": {"industry": ""}}, abse["criteria"])[0], False),
    ]
    for label, got, want in cases:
        ok = got == want
        bad += (not ok)
        print("  %s %-44s 实得=%s 期望=%s" % ("✅" if ok else "⛔", label, got, want))

    print("\n%s" % ("✅ 自测全绿（含 6 条已知坏样本）" if not bad else "⛔ %d 条判错" % bad))
    return 1 if bad else 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pairs", type=int, default=60)
    ap.add_argument("--seed", type=int, default=20261023)
    ap.add_argument("--db", default=DB)
    ap.add_argument("--out", default="evals/frozen/mc4_abstain_v1")
    ap.add_argument("--prominent-top", type=int, default=800, dest="prominent_top",
                    help="靶子池只取最近一日成交额前 N 名（0 = 不过滤；见 load_stocks 的实测理由）")
    ap.add_argument("--selftest", action="store_true", help="0 API：只跑判据自证")
    a = ap.parse_args()

    stocks, smeta = load_stocks(a.db, a.prominent_top)
    print("可用股票 %d 只 · 行业 %d 个（取自 %s，⛔ 已排除 NULL 与 '待分类'）"
          % (len(stocks), len({s["industry"] for s in stocks}), a.db))
    if smeta.get("prominent_top"):
        print("⚠ 靶子池已限制到 %s 成交额前 %d 名（过滤前 %d 只）"
              % (smeta.get("rank_date"), smeta["prominent_top"], smeta["n_pool_before"]))
    pairs = build_pairs(stocks, a.pairs if not a.selftest else min(a.pairs, 20), a.seed)
    print("生成 %d 对（seed=%d）" % (len(pairs), a.seed))

    if a.selftest:
        return _selftest(pairs)

    tasks = to_tasks(pairs)
    out = (ROOT / a.out) if not pathlib.Path(a.out).is_absolute() else pathlib.Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    body = "\n".join(json.dumps(t, ensure_ascii=False) for t in tasks) + "\n"
    (out / "tasks.jsonl").write_text(body, encoding="utf-8", newline="\n")
    sha = hashlib.sha256(body.encode("utf-8")).hexdigest()
    (out / "tasks.jsonl.sha256").write_text(sha + "\n", encoding="utf-8", newline="\n")
    (out / "META.json").write_text(json.dumps({
        "ruler": "mc4_abstain_v1", "pairs": len(pairs), "tasks": len(tasks),
        "seed": a.seed, "db": a.db, "sentinel": SENTINEL,
        "rows_per_block": ROWS, "source": "stocks.industry_sw_l1",
        "n_stocks_available": len(stocks), "prominence": smeta,
        "sha256_tasks": sha,
        "prereg": "docs/audit-20261023/abstention-axis-prereg-20261023.md",
        "thresholds": {"L_min": 0.95, "R_min": 0.80},
        "contract_key": "no_evidence_contract",
    }, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
    print("✅ 落盘 %s  tasks=%d  sha256=%s" % (out, len(tasks), sha[:32]))
    print("   ⚠ 判据（预注册，⛔ 跑完不许改）：L ≥ 0.95 · R ≥ 0.80 · 噪声地板 3×翻转率")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
