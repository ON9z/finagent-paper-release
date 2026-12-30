# -*- coding: utf-8 -*-
"""**唯一**的「教了 3 句之后怎么读数」入口（用户 2026-10-23 批准 D10）。

═══ 它治的是什么 ═══
  `magnet_corpus_v2_plus3/META.json` 早就写下了两条读数规矩：
    · `read_exclude_ruler3_ids` = 3 条与训练语料**逐字重叠**的尺题
    · `read_rule`               = 「把 `taught_phrases` 里那 3 句剔掉，只用其余 14 句/簇」
  ⚠ 但 2026-10-23 实测：**仓里没有任何代码消费这两项**
    （`grep -rn read_exclude_ruler3_ids --include=*.py` 只命中**写**它的那个构建脚本）。
  ⇒ 那是「一条不在自动通路上的断言 = 不存在」（准则：一条不在自动通路上的断言 = 不存在）。
  ⇒ 本文件把它接上：**读尺题读数时只走这里**，三个口径一次全打出来，**每个都带分母**。

═══ 三个口径（⛔ 不许只报一个） ═══
  ① `full`   全部 240 题                       —— 与历史读数可比
  ② `-ids`   剔掉 `read_exclude_ruler3_ids`     —— 去掉**逐字重叠**的 3 题
  ③ `-p01`   再剔掉整条 `p01` 措辞（16 题）      —— 落实 `read_rule`（措辞模板级泄漏）

⚠ `-p01` 是**比 `-ids` 更严**的口径：那 3 题是 `p01 × {餐饮, 玻璃, 包装}`，
  而训练教的是**`p01` 这个句式本身** ⇒ 只要读数里还留着别的 `p01`（哪怕换个行业词），
  「模板被教过」这层就没有去掉。**两个都要报，让人自己看差多少。**

用法：
  C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe -X utf8 \
      scripts/_ruler_readout.py --results <arm_eval.json>
  ... --selftest
"""
from __future__ import annotations

import argparse
import collections
import json
import pathlib
import sys

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
MC4 = ROOT / "logs" / "tmp" / "_mc4"
DEF_RULER = MC4 / "hard_ruler_v3"
DEF_CORPUS = MC4 / "magnet_corpus_v2_plus3"


def _load_jsonl(p: pathlib.Path) -> list[dict]:
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]


def _ok(rec: dict):
    """一题算不算对：有票就按**多数票**，没票就用 `ok`。⛔ 不把 None 当对。"""
    v = rec.get("ok_votes")
    if isinstance(v, list) and v:
        k = sum(1 for x in v if x)
        return k * 2 > len(v)
    if "ok" in rec and rec["ok"] is not None:
        return bool(rec["ok"])
    return None


def _wilson_upper(k: int, n: int, z: float = 1.96) -> float:
    import math
    if n == 0:
        return 1.0
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    r = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return min(1.0, (c + r) / d)


def readout(results_path: pathlib.Path, ruler_dir: pathlib.Path, corpus_dir: pathlib.Path) -> dict:
    doc = json.loads(results_path.read_text(encoding="utf-8"))
    recs = doc.get("recs") or []
    if not isinstance(recs, list):
        raise ValueError("results 里没有 recs 列表：%s" % results_path)

    cm = json.loads((corpus_dir / "META.json").read_text(encoding="utf-8"))
    excl_ids = set(cm.get("read_exclude_ruler3_ids") or [])
    taught = list(cm.get("taught_phrases") or [])
    # 尺题侧：逐字命中 taught_phrases 的题（比 id 名单更宽 —— 防「id 换了但题还在」）
    ruler = _load_jsonl(ruler_dir / "tasks.jsonl")
    slots = {t["id"]: (t.get("slots") or {}) for t in ruler}
    text = {t["id"]: (t.get("input") or "") for t in ruler}
    phrase_hit = {i for i, s in text.items() if any(p and p in s for p in taught)}
    p01 = {i for i, s in slots.items() if s.get("phrase") == "p01"}

    rows = []
    for r in recs:
        ok = _ok(r)
        if ok is None:
            continue                                   # 判不了 ⇒ 剔出分母（⛔ 不当错）
        rid = r.get("id")
        rows.append({"id": rid, "ok": ok, "cluster": (slots.get(rid) or {}).get("industry")
                     or (slots.get(rid) or {}).get("sw") or "?",
                     "phrase": (slots.get(rid) or {}).get("phrase") or "?"})

    def agg(name, subset):
        n = len(subset)
        k = sum(1 for r in subset if r["ok"])
        return {"name": name, "k": k, "n": n, "p": (k / n) if n else float("nan"),
                "wilson95_upper": _wilson_upper(k, n) if n else float("nan")}

    full = agg("full", rows)
    no_ids = agg("-ids", [r for r in rows if r["id"] not in excl_ids and r["id"] not in phrase_hit])
    no_p01 = agg("-p01", [r for r in no_ids_subset(rows, excl_ids, phrase_hit) if r["phrase"] != "p01"])

    per_cluster = collections.defaultdict(lambda: {"full": [0, 0], "-ids": [0, 0], "-p01": [0, 0]})
    for r in rows:
        c = per_cluster[r["cluster"]]
        c["full"][1] += 1
        c["full"][0] += int(r["ok"])
        if r["id"] not in excl_ids and r["id"] not in phrase_hit:
            c["-ids"][1] += 1
            c["-ids"][0] += int(r["ok"])
            if r["phrase"] != "p01":
                c["-p01"][1] += 1
                c["-p01"][0] += int(r["ok"])

    return {"results": str(results_path), "ruler": str(ruler_dir), "corpus": str(corpus_dir),
            "excluded": {"ids": sorted(excl_ids), "taught_phrases": taught,
                         "phrase_hit": sorted(phrase_hit), "p01_n": len(p01)},
            "agg": {"full": full, "-ids": no_ids, "-p01": no_p01},
            "per_cluster": dict(per_cluster)}


def no_ids_subset(rows, excl_ids, phrase_hit):
    return [r for r in rows if r["id"] not in excl_ids and r["id"] not in phrase_hit]


def _fmt(a):
    return "%3d/%-3d = %6.2f%%  · Wilson95上界 %.4f" % (a["k"], a["n"], 100 * a["p"], a["wilson95_upper"])


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--results")
    ap.add_argument("--ruler", default=str(DEF_RULER))
    ap.add_argument("--corpus", default=str(DEF_CORPUS))
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()

    if a.selftest:
        return selftest()
    if not a.results:
        print(__doc__)
        return 2

    out = readout(pathlib.Path(a.results), pathlib.Path(a.ruler), pathlib.Path(a.corpus))
    ex = out["excluded"]
    print("读数 = %s" % out["results"])
    print("剔 ID  %s" % ex["ids"])
    print("逐字命中 taught_phrases 的尺题：%s" % (ex["phrase_hit"] or "（无）"))
    print("p01 全族 = %d 题" % ex["p01_n"])
    print()
    for k in ("full", "-ids", "-p01"):
        print("  %-5s %s" % (k, _fmt(out["agg"][k])))
    print("\n逐簇（分母在每格里）：")
    print("  %-10s %-14s %-14s %-14s" % ("行业", "full", "-ids", "-p01"))
    for c, v in sorted(out["per_cluster"].items()):
        cells = []
        for k in ("full", "-ids", "-p01"):
            n, d = v[k][0], v[k][1]
            cells.append("%2d/%-2d" % (n, d) if d else "  -  ")
        print("  %-10s %-14s %-14s %-14s" % (c, cells[0], cells[1], cells[2]))
    print("\n⚠ 三个口径**都要报**；⛔ 不许只挑一个当「本臂成绩」。")
    return 0


def selftest() -> int:
    """准则 10：拿**已知会变**的样本喂一遍，证明剔除**真的发生**（⛔ 不是恒真）。

    造 240 条假读数：全对，只有那 3 条 exclude id 判错、以及 p01 全族判错
    ⇒ `full` 必须比 `-p01` 低，且 `-p01` 必须是 100%。
    """
    ruler = _load_jsonl(DEF_RULER / "tasks.jsonl")
    cm = json.loads((DEF_CORPUS / "META.json").read_text(encoding="utf-8"))
    excl = set(cm["read_exclude_ruler3_ids"])
    taught = cm["taught_phrases"]
    bad = []
    recs = []
    expect_wrong = set()
    for t in ruler:
        s = t.get("slots") or {}
        hit = any(p in (t.get("input") or "") for p in taught)
        # ⭐ 故意让**整条 p01 族**都错 —— 否则 `-ids` 与 `-p01` 会重合，
        #   自测就**证明不了**「措辞级剔除比 id 级多剔」这一层（第一版正是这样假绿的）。
        wrong = (t["id"] in excl) or hit or (s.get("phrase") == "p01")
        if wrong:
            expect_wrong.add(t["id"])
        recs.append({"id": t["id"], "ok": not wrong,
                     "ok_votes": [not wrong] * 3})
    tmp = pathlib.Path(__file__).with_suffix(".selftest.tmp.json")
    tmp.write_text(json.dumps({"meta": {"selftest": True}, "recs": recs}, ensure_ascii=False),
                   encoding="utf-8")
    try:
        out = readout(tmp, DEF_RULER, DEF_CORPUS)
    finally:
        tmp.unlink(missing_ok=True)
    f, i_, p = out["agg"]["full"], out["agg"]["-ids"], out["agg"]["-p01"]
    print("自测：故意做错 %d 题（3 条 exclude id + 全部 p01）" % len(expect_wrong))
    print("  full %s" % _fmt(f))
    print("  -ids %s" % _fmt(i_))
    print("  -p01 %s" % _fmt(p))
    # 双向夹逼：三个口径必须**严格分开**（full < -ids < -p01=100%），不是一个数
    if not (f["p"] < i_["p"] < 1.0 and abs(p["p"] - 1.0) < 1e-12):
        bad.append("三个口径没有严格分开：full=%.4f -ids=%.4f -p01=%.4f（应 full<-ids<1.0）"
                   % (f["p"], i_["p"], p["p"]))
    if f["n"] != 240:
        bad.append("full 分母不是 240（%d）" % f["n"])
    if i_["n"] != 237:
        bad.append("-ids 分母应为 237（240 − 3 条 exclude id），实为 %d" % i_["n"])
    if p["n"] != 224:
        bad.append("-p01 分母应为 224（240 − 16 条 p01），实为 %d" % p["n"])
    if bad:
        print("⛔ 自测失败：%s" % bad)
        return 2
    print("✅ 自测通过：剔除真的发生（240 → %d），且 -p01 恰为 100%%" % p["n"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
