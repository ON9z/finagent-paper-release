# -*- coding: utf-8 -*-
"""**语料面（LLM 生命周期第 4 面）的正式判据** —— `docs/lifecycle-formalism-conformance-20261026.md`
把这一面记成 `C-M20 / judge=none / producer=none / diff=none`。

⭐ 为什么它值得单独造：**这一周每一个假设都是语料剂量假设**，而两次实伤都发生在这一面：
  ① 「82 vs 78」—— 两个分母都对，我判成「原来那个错了」；
  ② 「漏了 26 行（农药 15 / 光模块 11）」—— 拿【全部 1095 层】的亏损去比【K 906 层】的剂量表 ⇒ 假警报。
  ⇒ 本件把这两类错**做成机器拦得住的判据**，不再靠「下次注意」。

产出的是**字段**，不是散文（work-style-review-output-must-be-a-field）。

判据（⛔ 事后不改；改口径 = 新建一件，本件不覆盖）：
  J1 `corpus_sha256_16` —— ⭐ **逐字复用链自己的公式**（`_chain_v5_20261026.py:174-180`：
     sha256 依序喂 `tasks.jsonl / y_hard.jsonl / train_prompts.jsonl / META.json` 的**原始字节**，
     取 hexdigest 前 16 位）。⇒ 对 v5 语料必须复现 `6e8f09c440f930ba`，否则是我的量具错了。
  J2 三份 shard 的 id 集合**相等**，且 `len(ids) == META.n_total`。
  J3 `sum(META.axes.values()) == META.replaced`。
  J4 ⭐ **有亏损却零剂量 = 0**（除非在豁免表里，且豁免表每条必须**带理由**）。
  J5 ⚠ **跨层禁令**：亏损表必须自带 `by_expected_name_K`；只给 `by_expected_name`（全部 1095 层）
     ⇒ 本件 **rc=2「判不了」**，⛔ 不许拿它和 K 层剂量相减（这正是那次假警报的形状）。
  J6 `--expect-sha` 给了就必须相等（provenance 不靠记忆）。

跑法：
  python -X utf8 scripts/_corpus_face_judge_20261026.py \
      --corpus logs/tmp/_mc4/magnet_corpus_v5_axes_20261026 \
      --loss-json logs/tmp/_mc4/_a_axis_census_20261026_baseline.json \
      [--expect-sha 6e8f09c440f930ba] [--json OUT] [--selftest]

退出码：0 = 全绿；1 = 有判据红；2 = 判不了（入口不成立 / 跨层 / 缺输入）。
⚠ 入口不成立时**必须红**：⛔ 「没跑」不等于「通过」。
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import pathlib
import sys

REPO = pathlib.Path(__file__).resolve().parents[1]

# ⚠ 必须与 _chain_v5_20261026.py:175 的顺序**逐字一致**（顺序变了 sha 就变）
SHA_FILES = ("tasks.jsonl", "y_hard.jsonl", "train_prompts.jsonl", "META.json")

# 亏损 > 0 但**故意不教**的名字。每条必须带理由，且理由要能指向 `META.forbidden` 或题面契约。
# ⛔ 这张表**不许悄悄变长**：J4 会把它整表打印出来，多一行就得有人解释。
EXEMPT = {
    "白酒": "正解就是 食品饮料 ⇒ 加白酒行会抬高偷走餐饮 21 题的同一个桶（META.forbidden）",
    "券商": "DB 无包含名，不可导出 ⇒ 本臂不攻（META.forbidden）",
    "银行": "亏损本身就是一级名（不是细分名映射问题）⇒ 不归 A 轴",
    "电子": "亏损本身就是一级名 ⇒ 不归 A 轴",
    "非银金融": "亏损本身就是一级名 ⇒ 不归 A 轴",
    "食品饮料": "亏损本身就是一级名 ⇒ 不归 A 轴",
    "(未知期望)": "判分器 why 里取不到期望名 ⇒ 无法定位剂量（⛔ 不是「没剂量」）",
}


def corpus_sha16(d: pathlib.Path) -> str:
    h = hashlib.sha256()
    for n in SHA_FILES:
        h.update((d / n).read_bytes())
    return h.hexdigest()[:16]


def read_jsonl(p: pathlib.Path) -> list[dict]:
    return [json.loads(l) for l in p.open(encoding="utf-8") if l.strip()]


def accepted_inds(crit: dict | None) -> set[str]:
    """一条题面接受的全部 industry 取值（`args.industry` ∪ 每个 `args_any[*].industry`）。"""
    out: set[str] = set()
    if not isinstance(crit, dict):
        return out
    a = crit.get("args")
    if isinstance(a, dict) and isinstance(a.get("industry"), str):
        out.add(a["industry"])
    for x in (crit.get("args_any") or []):
        if isinstance(x, dict) and isinstance(x.get("industry"), str):
            out.add(x["industry"])
    return out


def judge(corpus: pathlib.Path, loss: dict, expect_sha: str) -> tuple[int, dict]:
    res: dict = {"corpus": str(corpus), "bans": {}, "red": []}

    def ban(k: str, ok: bool, detail) -> None:
        res["bans"][k] = {"ok": bool(ok), "detail": detail}
        if not ok:
            res["red"].append(k)

    # ---------- 入口 ----------
    missing = [n for n in SHA_FILES if not (corpus / n).exists()]
    if missing:
        res["fatal"] = "缺文件 %s ⇒ 判不了（⛔ 不是通过）" % missing
        return 2, res

    # ---------- J1 sha（复刻链的公式） ----------
    sha = corpus_sha16(corpus)
    res["corpus_sha256_16"] = sha
    if expect_sha:
        ban("J6_sha_matches_expected", sha == expect_sha, {"got": sha, "want": expect_sha})
    else:
        res["bans"]["J6_sha_matches_expected"] = {"ok": None, "detail": "未给 --expect-sha（⚠ 未核）"}

    meta = json.loads((corpus / "META.json").read_text(encoding="utf-8"))
    tasks = read_jsonl(corpus / "tasks.jsonl")
    y = read_jsonl(corpus / "y_hard.jsonl")
    prompts = read_jsonl(corpus / "train_prompts.jsonl")

    # ---------- J2 id 集合相等 + n_total ----------
    id_sets = {
        "tasks": [t["id"] for t in tasks],
        "y_hard": [r.get("id") for r in y],
        "train_prompts": [r.get("id") for r in prompts],
    }
    sets = {k: set(v) for k, v in id_sets.items()}
    eq = sets["tasks"] == sets["y_hard"] == sets["train_prompts"]
    n_meta = meta.get("n_total")
    ban("J2_id_sets_equal", eq and len(tasks) == n_meta,
        {"lens": {k: len(v) for k, v in id_sets.items()}, "n_total_meta": n_meta})

    # ---------- J3 axes 之和 == replaced ----------
    axes = meta.get("axes") or {}
    rep = meta.get("replaced")
    ban("J3_axes_sum_eq_replaced", sum(axes.values()) == rep,
        {"axes": axes, "sum": sum(axes.values()), "replaced": rep})

    # ---------- J5 跨层禁令（⭐ 这条就是那次「漏 26 行」假警报的形状） ----------
    if "by_expected_name_K" not in loss:
        res["fatal"] = (
            "亏损表没有 `by_expected_name_K`（只有全部层的桶）⇒ **判不了**。"
            "⛔ 拿全部 1095 层的亏损去比 K 层剂量 = 2026-10-26 那次「漏 26 行」假警报的形状。"
            "重跑 `scripts/_a_axis_census_20261026.py --json ...` 拿到 K 层桶再喂。")
        return 2, res
    loss_K = loss["by_expected_name_K"]
    res["loss_scope"] = "K"
    res["A_K_from_loss_json"] = loss.get("A_K")
    res["A_K_sum_of_buckets"] = sum(sum(v.values()) for v in loss_K.values())
    ban("J5_loss_buckets_cover_A_K", res["A_K_from_loss_json"] == res["A_K_sum_of_buckets"],
        {"A_K": res["A_K_from_loss_json"], "sum_buckets": res["A_K_sum_of_buckets"]})

    # ---------- 剂量（两条口径：细分名 / 一级名） ----------
    # ⚠ 两条口径**不是同一个字段**（2026-10-26 夜实测，第一版这里是 0）：
    #   · 细分名剂量 = 这行**想教哪个细分名** ⇒ `slots.industry`（v5a 行才有）
    #   · 一级桶剂量 = 判分器**会接受**哪些值   ⇒ `criteria.args/args_any.industry`
    gold = meta.get("industry_gold") or {}
    # ⚠⚠ 一级名全集必须取**申万 31 名**，⛔ 不能取 `set(gold.values())`（只有 14 个**目标**名）。
    #   第一版就是那样 ⇒ **竞争桶**（食品饮料/医药生物/银行…）全被算成 0，
    #   而它们恰恰是这张表里最要紧的一列（记忆：竞争方才是驱动，剂量不是）。
    #   单一事实源 = 普查器里那个 `L1` frozenset（⛔ 不另抄一份 31 名）。
    import importlib.util as _ilu
    _spec = _ilu.spec_from_file_location("_census_L1", REPO / "scripts/_a_axis_census_20261026.py")
    _c = _ilu.module_from_spec(_spec); _spec.loader.exec_module(_c)
    L1_SET = set(_c.L1)
    # ⚠ gold 表缺失 ⇒ 「目标L1/桶剂量」两列**不可用**，⛔ 别把 null 读成「没有目标桶」
    res["gold_map_present"] = bool(gold)
    if not gold:
        res["gold_map_note"] = "META 无 industry_gold ⇒ 目标L1/目标桶剂量两列不可用（➖ 不是「无目标」）"
    dose_fine = collections.Counter()        # ⭐ A 轴行（v5a_）本轮分给每个细分名的剂量
    dose_fine_all = collections.Counter()    # 全语料里 slots.industry==X 的行数（参考，⛔ 不等于上面那个）
    dose_l1 = collections.Counter()
    for t in tasks:
        sl = t.get("slots") or {}
        if isinstance(sl.get("industry"), str):
            dose_fine_all[sl["industry"]] += 1
            if t["id"].startswith("v5a_"):
                dose_fine[sl["industry"]] += 1
        for v in accepted_inds(t.get("criteria")):
            if v in L1_SET:
                dose_l1[v] += 1
    res["dose_from_tasks_v5a"] = dict(dose_fine)
    res["dose_from_tasks_all"] = dict(dose_fine_all)
    res["dose_from_meta"] = meta.get("industry_dose") or {}
    # ---------- J4 ⭐ 有亏损却零剂量 ----------
    rows = []
    undosed = []
    dose_meta = meta.get("industry_dose") or {}
    n_v5a = sum(1 for t in tasks if t["id"].startswith("v5a_"))
    # 剂量基数：有 A 轴行就只数 A 轴行（这才是「本轮教了多少」）；没有就退回全语料并标注
    dose_basis = "v5a_rows" if n_v5a else "all_rows"
    dose_measured = dose_fine if n_v5a else dose_fine_all
    res["dose_basis"] = dose_basis
    res["n_v5a_rows"] = n_v5a
    # ⚠ META 自报的剂量 与 从 tasks.jsonl 现数的剂量 必须一致（同一个数 ⛔ 不许两处各算）
    if not (meta.get("industry_dose") or {}):
        res["bans"]["J7_meta_dose_eq_task_dose"] = {
            "ok": None, "detail": "META 没有 industry_dose 表 ⇒ 本判据**不适用**（⛔ 不是通过）"}
    else:
        drift = {k: {"meta": v, "measured": dose_measured.get(k, 0)}
                 for k, v in meta["industry_dose"].items() if dose_measured.get(k, 0) != v}
        ban("J7_meta_dose_eq_task_dose", not drift, drift or "全等")

    for key, by_got in sorted(loss_K.items(), key=lambda kv: -sum(kv[1].values())):
        # ⚠ 桶键是 `"/".join(criteria 接受的取值)`，可能一次列好几个 ⇒ 拆开
        parts = [x for x in key.split("/") if x]
        name = next((x for x in parts if x in dose_meta or x in gold), key)
        n_loss = sum(by_got.values())
        d = dose_measured.get(name, 0)          # ⭐ 现数的剂量（⛔ 不是生产者自报的）
        l1 = gold.get(name)
        top_wrong, top_n = (max(by_got.items(), key=lambda kv: kv[1]) if by_got else ("", 0))
        row = {
            "name": name, "bucket_key": key, "K_loss": n_loss,
            "dose_measured": d,                       # ⭐ 现数（J4 用它）
            "dose_declared_meta": dose_meta.get(name),  # 生产者自报（J7 用它对账）
            "dose_from_tasks_v5a": dose_fine.get(name, 0),
            "dose_from_tasks_all": dose_fine_all.get(name, 0),
            "target_l1": l1,
            "dose_target_l1": dose_l1.get(l1, 0) if l1 else None,
            "top_wrong": top_wrong,
            "dose_competitor_l1": dose_l1.get(top_wrong, 0),
            "ratio_fine_over_loss": (round(d / n_loss, 2) if n_loss else None),
            "exempt": (EXEMPT.get(key) or EXEMPT.get(name)
                       or next((EXEMPT[x] for x in parts if x in EXEMPT), None)),
        }
        rows.append(row)
        if (n_loss > 0 and d == 0 and name not in EXEMPT and key not in EXEMPT
                and not any(x in EXEMPT for x in parts)):
            undosed.append(row)
    res["dose_table"] = rows
    res["exempt_table"] = EXEMPT
    ban("J4_no_undosed_loss", not undosed, undosed or "0 条")

    res["green"] = not res["red"]
    return (0 if res["green"] else 1), res


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--corpus", default="")
    ap.add_argument("--loss-json", default="")
    ap.add_argument("--expect-sha", default="")
    ap.add_argument("--json", default="")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()

    if a.selftest:
        # ⚠ 已知坏样本：每条判据都要**真的红一次**（work-style-guard-must-fail-on-known-bad）。
        import shutil
        import tempfile

        base = REPO / "logs/tmp/_mc4/magnet_corpus_v5_axes_20261026"
        loss = json.loads((REPO / "logs/tmp/_mc4/_a_axis_census_20261026_baseline.json")
                          .read_text(encoding="utf-8"))
        n_pass = n_all = 0
        with tempfile.TemporaryDirectory() as td:
            td = pathlib.Path(td)

            def mk(name, mutate) -> pathlib.Path:
                d = td / name
                shutil.copytree(base, d)
                mutate(d)
                return d

            # ① 原样 ⇒ 必须绿，且 sha 必须复现链日志里的 6e8f09c440f930ba
            rc, r = judge(base, loss, "6e8f09c440f930ba")
            ok = (rc == 0 and r.get("corpus_sha256_16") == "6e8f09c440f930ba")
            n_all += 1; n_pass += ok
            print("%s ① 原样绿 + sha 复现链日志  rc=%d sha=%s"
                  % ("✅" if ok else "🔴", rc, r.get("corpus_sha256_16")))

            # ② 改一个字节 ⇒ J6 必须红（证明 sha 判据对变化敏感）
            def flip(d):
                p = d / "META.json"
                b = p.read_bytes()
                p.write_bytes(b.replace("v5 four-axis".encode(), "v5 four-axiX".encode(), 1))
            rc, r = judge(mk("b2", flip), loss, "6e8f09c440f930ba")
            ok = (rc == 1 and "J6_sha_matches_expected" in r["red"])
            n_all += 1; n_pass += ok
            print("%s ② 改 1 字节 ⇒ J6 红  rc=%d red=%s" % ("✅" if ok else "🔴", rc, r["red"]))

            # ③ 删掉 tasks 的最后一行 ⇒ J2 必须红
            def drop(d):
                p = d / "tasks.jsonl"
                ls = p.read_text(encoding="utf-8").splitlines(True)
                p.write_text("".join(ls[:-1]), encoding="utf-8")
            rc, r = judge(mk("b3", drop), loss, "")
            ok = (rc == 1 and "J2_id_sets_equal" in r["red"])
            n_all += 1; n_pass += ok
            print("%s ③ 删 1 行 tasks ⇒ J2 红  rc=%d red=%s" % ("✅" if ok else "🔴", rc, r["red"]))

            # ④ META 自报剂量与任务现数不符 ⇒ J7 必须红
            def lied(d):
                p = d / "META.json"
                m = json.loads(p.read_text(encoding="utf-8"))
                m["industry_dose"]["餐饮"] = 999
                p.write_text(json.dumps(m, ensure_ascii=False, indent=1), encoding="utf-8")
            rc, r = judge(mk("b4", lied), loss, "")
            ok = (rc == 1 and "J7_meta_dose_eq_task_dose" in r["red"])
            n_all += 1; n_pass += ok
            print("%s ④ META 剂量撒谎 ⇒ J7 红  rc=%d red=%s" % ("✅" if ok else "🔴", rc, r["red"]))

            # ⑤ 只给全部层的桶 ⇒ J5 必须 **rc=2 判不了**（⛔ 不是绿）
            loss_all = {k: v for k, v in loss.items() if k != "by_expected_name_K"}
            rc, r = judge(base, loss_all, "")
            ok = (rc == 2 and "判不了" in (r.get("fatal") or ""))
            n_all += 1; n_pass += ok
            print("%s ⑤ 只给全部层桶 ⇒ J5 判不了 rc=%d" % ("✅" if ok else "🔴", rc))

            # ⑥ 缺文件 ⇒ rc=2（入口不成立必须红，⛔ 不是「没跑=通过」）
            rc, r = judge(td / "nope", loss, "")
            ok = (rc == 2)
            n_all += 1; n_pass += ok
            print("%s ⑥ 目录不存在 ⇒ rc=2  rc=%d" % ("✅" if ok else "🔴", rc))

            # ⑦ 把亏损表的 K 桶加一个零剂量的真名 ⇒ J4 必须红
            loss_bad = json.loads(json.dumps(loss))
            loss_bad["by_expected_name_K"]["没人教的名字"] = {"食品饮料": 4}
            # ⚠ 同时改 A_K，让 J5 保持绿 ⇒ 这样才能证明**是 J4 红**，⛔ 不是被 J5 连坐
            loss_bad["A_K"] = sum(sum(v.values()) for v in loss_bad["by_expected_name_K"].values())
            rc, r = judge(base, loss_bad, "")
            ok = (rc == 1 and "J4_no_undosed_loss" in r["red"])
            n_all += 1; n_pass += ok
            print("%s ⑦ 有亏损却零剂量 ⇒ J4 红  rc=%d red=%s" % ("✅" if ok else "🔴", rc, r["red"]))

        print("自证：%d/%d 通过" % (n_pass, n_all))
        return 0 if n_pass == n_all else 1

    if not a.corpus or not a.loss_json:
        print("⛔ 缺 --corpus/--loss-json（且未给 --selftest）⇒ 判不了")
        return 2
    cp, lp = pathlib.Path(a.corpus), pathlib.Path(a.loss_json)
    for p in (cp, lp):
        if not p.exists():
            print("⛔ 输入不存在：%s ⇒ 判不了（⛔ 不是「全部通过」）" % p)
            return 2
    loss = json.loads(lp.read_text(encoding="utf-8"))
    rc, res = judge(cp, loss, a.expect_sha)

    print("语料面判据（LLM 生命周期第 4 面）· corpus=%s" % cp.name)
    if res.get("fatal"):
        print("⛔ %s" % res["fatal"])
        return rc
    print("  corpus_sha256_16 = %s" % res["corpus_sha256_16"])
    print("  亏损口径 = %s 层（A_K=%s）· 剂量基数 = %s（v5a 行 %d 条）"
          % (res["loss_scope"], res["A_K_from_loss_json"], res["dose_basis"], res["n_v5a_rows"]))
    print("\n逐名剂量（K 层亏损 vs 细分名剂量 / 目标一级桶 / 实测竞争桶）：")
    print("  %-12s %5s %6s %6s  %-10s %6s  %-10s %6s"
          % ("名", "亏损", "剂量*", "比例", "目标L1", "桶剂量", "竞争L1", "桶剂量"))
    for r in res["dose_table"]:
        print("  %-12s %5d %6d %6s  %-10s %6s  %-10s %6s%s"
              % (r["name"], r["K_loss"], r["dose_measured"], r["ratio_fine_over_loss"] or "-",
                 r["target_l1"] or "-", r["dose_target_l1"] if r["dose_target_l1"] is not None else "-",
                 r["top_wrong"] or "-", r["dose_competitor_l1"],
                 "  ⛔豁免" if r["exempt"] else ""))
    print("\n判据：")
    for k, v in res["bans"].items():
        mark = "✅" if v["ok"] else ("➖" if v["ok"] is None else "🔴")
        print("  %s %-30s %s" % (mark, k, "" if v["ok"] else json.dumps(v["detail"], ensure_ascii=False)[:200]))
    print("\n%s" % ("✅ 全绿" if res["green"] else "🔴 红：%s" % res["red"]))
    if a.json:
        pathlib.Path(a.json).write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n",
                                        encoding="utf-8")
        print("→ %s" % a.json)
    return rc


if __name__ == "__main__":
    sys.exit(main())
