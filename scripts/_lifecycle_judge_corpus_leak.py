# -*- coding: utf-8 -*-
"""**语料/评测重文判决器**（铁律 `T-e` 的判决器）—— 只读生产者 `_corpus_leak_scan.py` 的产物。

═══ 为什么要分成「生产者」+「判决器」两件 ═══
生产者负责**量**（它可能量错、也可能被换掉）；判决器负责**判**（⛔ 不重新量，只读盘上的产物）。
⇒ 判决器可以拿**已知坏产物**喂一遍，证明它真的会红（准则 10）；生产者做不到这件事。

═══ 判据（⛔ 全都要，缺一条就 UNJUDGED 而不是「通过」）═══
  G1  `controls.all_ok is True`         —— 三控制成立，否则这份 0 是「没量到」不是「没有」
  G2  `levels.L1.n_hits == 0`           —— 逐字节零命中
  G3  每个 `--require NAME`：S2/S3 等**承载判决的子集**在 **三层文字判据** 上都 == 0
       （L1 零不代表 L2 零：hv2 实测过共享脚手架把逐字比骗过去）
  G3b 同子集 `same_task == 0`           —— L4 按 gold 判出的**真重合**，这是唯一能计数的层
  G3c 同子集 `undecided == 0`           —— ⛔ 判不了 ≠ 干净；有未判候选 ⇒ UNJUDGED
  G4  分母不为 0：`inputs.eval.n > 0` 且每个 --require 子集 `n > 0`
  ⚠ **L3 不进门禁**：字符串包含比「同一任务」粗（2026-10-26 实测：4 条看似假阳性，
    核 gold 后全是同一任务）⇒ L3 只产候选（准则 29）。
  ⚠ G5 本判决**只覆盖** 逐字 / 格式归一 / 任务句 / 互含 四层。
       产物里 `synonym_layer == "open"` ⇒ 判决文本**必须**带这句限定，⛔ 不许说「语料干净」。

退出码：0 = 绿；1 = 红（有命中）；4 = 判不了（缺字段/分母为 0/控制没跑）

用法：
  python -X utf8 scripts/_lifecycle_judge_corpus_leak.py --artifact <leak_scan.json> --require S2 --require S3
  python -X utf8 scripts/_lifecycle_judge_corpus_leak.py --selftest
"""
from __future__ import annotations

import argparse
import copy
import json
import pathlib
import sys

LEVELS = ("L1", "L2", "L2b", "L3")
GREEN, RED, UNJUDGED = 0, 1, 4


def judge_artifact(art: dict, require: list[str],
                   review: dict[str, dict] | None = None) -> tuple[int, list[str]]:
    """纯函数：喂 dict，出 (rc, 逐条判据)。⛔ 不读文件、⛔ 不重新扫语料。

    `review` = {id: {"verdict": "same_task"|"different_task", "why": ...}}
    ⚠ 「是不是同一任务」**必须逐条裁定**，⛔ 不能由代码按字面比出来：
      2026-10-26 实测 15 条候选里，7 条与训练 gold **字面不等**（多 `days:1`、`size:10`、
      `000300.SH` 别名、`channel: ir`），而**评测自己的 scorer 把这 7 条全判对** ⇒
      字面比较会把「同一任务」错判成「不同任务」。
    """
    msgs: list[str] = []

    ctl = art.get("controls")
    if not isinstance(ctl, dict) or "all_ok" not in ctl:
        return UNJUDGED, ["G1 ⛔ 产物里没有 controls ⇒ 判不了（不是通过）"]
    if ctl["all_ok"] is not True:
        return UNJUDGED, ["G1 ⛔ 三控制不成立 ⇒ 这份读数作废（不是 0，是没量到）"]

    lv = art.get("levels")
    if not isinstance(lv, dict) or any(k not in lv for k in LEVELS):
        return UNJUDGED, ["G ⛔ levels 缺层：%s" % [k for k in LEVELS if not isinstance(lv, dict) or k not in lv]]

    ev_n = ((art.get("inputs") or {}).get("eval") or {}).get("n")
    if not isinstance(ev_n, int) or ev_n <= 0:
        return UNJUDGED, ["G4 ⛔ eval 分母取不到（%r）" % (ev_n,)]
    msgs.append("G4 分母 eval.n = %d" % ev_n)

    red = False
    l1 = lv["L1"].get("n_hits")
    if l1 != 0:
        red = True
        msgs.append("G2 ⛔ L1 逐字节命中 %r 条 ⇒ 红" % (l1,))
    else:
        msgs.append("G2 OK  L1 逐字节命中 0 / %d" % ev_n)

    sub = art.get("subsets") or {}
    for name in require:
        s = sub.get(name)
        if not isinstance(s, dict):
            return UNJUDGED, msgs + ["G3 ⛔ 产物里没有子集 %s ⇒ 判不了" % name]
        n = s.get("n")
        if not isinstance(n, int) or n <= 0:
            return UNJUDGED, msgs + ["G4 ⛔ 子集 %s 分母为 0（%r）⇒ 判不了" % (name, n)]
        h = s.get("hits") or {}
        missing = [k for k in LEVELS if k not in h]
        if missing:
            return UNJUDGED, msgs + ["G3 ⛔ 子集 %s 缺层 %s" % (name, missing)]
        bad = {k: h[k] for k in ("L1", "L2", "L2b") if h[k] != 0}
        if bad:
            red = True
            msgs.append("G3 ⛔ 子集 %-4s n=%d 文字层有命中 %s ⇒ 红" % (name, n, bad))
        else:
            msgs.append("G3 OK  子集 %-4s n=%-5d 文字三层全 0（L1/L2/L2b）；L3 候选 %d"
                        % (name, n, h.get("L3", 0)))
        cand = s.get("candidate_ids")
        if not isinstance(cand, list):
            return UNJUDGED, msgs + ["G3b ⛔ 子集 %s 没有 candidate_ids ⇒ 判不了" % name]
        if cand:
            if not isinstance(review, dict):
                return UNJUDGED, msgs + ["G3b ⛔ 子集 %s 有 %d 条候选但没有评审文件 ⇒ 判不了"
                                         % (name, len(cand))]
            uncovered = [c for c in cand if c not in review]
            if uncovered:
                return UNJUDGED, msgs + ["G3c ⛔ 子集 %s 有 %d 条候选未裁定（%s…）⇒ 判不了（⛔ 不是干净）"
                                         % (name, len(uncovered), ",".join(uncovered[:4]))]
            same = [c for c in cand if review[c].get("verdict") == "same_task"]
            diff = [c for c in cand if review[c].get("verdict") == "different_task"]
            unknown = [c for c in cand if review[c].get("verdict") not in ("same_task", "different_task")]
            if unknown:
                return UNJUDGED, msgs + ["G3c ⛔ 子集 %s 有 %d 条裁定值非法（%s）⇒ 判不了"
                                         % (name, len(unknown), ",".join(unknown[:4]))]
            if same:
                red = True
                msgs.append("G3b ⛔ 子集 %-4s n=%d 有 %d 条**裁定为同一任务**（%s）⇒ 红"
                            % (name, n, len(same), ",".join(same[:5])))
            else:
                msgs.append("G3b OK  子集 %-4s n=%-5d 候选 %d 条全部裁定为不同任务"
                            % (name, n, len(cand)))
        else:
            msgs.append("G3b OK  子集 %-4s n=%-5d 无候选" % (name, n))

    if red:
        return RED, msgs + ["=> 红：承载判决的子集上存在重文"]
    scope = ("⚠ 本判决只覆盖 逐字/格式归一/任务句/互含 四层；"
             "同义改写层 %s ⇒ ⛔ 不许据此说「语料干净」" % (art.get("synonym_layer") or "未知"))
    return GREEN, msgs + [scope, "=> 绿（四层范围内）"]


# ─────────────────────────── 自证：拿已知坏样本喂一遍 ───────────────────────────
def _base_art() -> dict:
    return {
        "controls": {"all_ok": True},
        "synonym_layer": "open",
        "inputs": {"eval": {"n": 1095}},
        "levels": {k: {"n_hits": 0, "ids": []} for k in LEVELS},
        "subsets": {
            "S2": {"n": 532, "hits": {k: 0 for k in LEVELS}, "candidate_ids": []},
            "S3": {"n": 157, "hits": {k: 0 for k in LEVELS}, "candidate_ids": []},
        },
    }


def selftest() -> int:
    bad = 0
    n_ran = 0

    def case(name: str, art: dict, req: list[str], want: int,
             review: dict | None = None) -> None:
        nonlocal bad, n_ran
        n_ran += 1
        got, msgs = judge_artifact(art, req, review)
        ok = got == want
        bad += 0 if ok else 1
        print("%s %-42s 期望 rc=%d 实得 rc=%d  %s"
              % ("OK  " if ok else "⛔  ", name, want, got, msgs[-1] if msgs else ""))

    case("干净产物（四层全 0）", _base_art(), ["S2", "S3"], GREEN)

    a = _base_art(); a["levels"]["L1"]["n_hits"] = 1
    case("L1 命中 1 条（已知坏）", a, ["S2", "S3"], RED)

    a = _base_art(); a["subsets"]["S3"]["hits"]["L2b"] = 3
    case("S3 的 L2b 命中 3 条（已知坏·非 L1）", a, ["S2", "S3"], RED)

    a = _base_art(); a["subsets"]["S3"]["candidate_ids"] = ["x1"]
    case("有候选但没评审文件", a, ["S2", "S3"], UNJUDGED)

    case("有候选且裁定为不同任务", a, ["S2", "S3"], GREEN,
         {"x1": {"verdict": "different_task"}})

    case("有候选且裁定为同一任务（已知坏）", a, ["S2", "S3"], RED,
         {"x1": {"verdict": "same_task"}})

    case("评审值非法", a, ["S2", "S3"], UNJUDGED, {"x1": {"verdict": "嗯"}})

    a2 = _base_art(); a2["subsets"]["S2"]["candidate_ids"] = ["x1", "x2"]
    case("两条候选只裁定了一条", a2, ["S2", "S3"], UNJUDGED, {"x1": {"verdict": "different_task"}})

    a = _base_art(); a["controls"]["all_ok"] = False
    case("控制不成立（没量到）", a, ["S2", "S3"], UNJUDGED)

    a = _base_art(); del a["controls"]
    case("产物缺 controls", a, ["S2", "S3"], UNJUDGED)

    a = _base_art(); a["subsets"]["S2"]["n"] = 0
    case("子集分母为 0（空域）", a, ["S2", "S3"], UNJUDGED)

    a = _base_art(); a["inputs"]["eval"]["n"] = 0
    case("eval 分母为 0", a, ["S2", "S3"], UNJUDGED)

    case("要求的子集产物里没有", _base_art(), ["S2", "S9"], UNJUDGED)

    a = _base_art(); del a["levels"]["L3"]
    case("levels 缺一层", a, ["S2", "S3"], UNJUDGED)

    # 双向夹逼的另一面：只对 --require 里的子集负责 ⇒ 未点名的子集有命中不翻红
    a = _base_art(); a["subsets"]["S3"]["hits"]["L1"] = 5
    case("未点名子集有命中（只要求 S2）", a, ["S2"], GREEN)

    # 但 L1 是**全局**判据 ⇒ 上面那条不许把全局 L1 洗掉
    a = _base_art(); a["levels"]["L1"]["n_hits"] = 5
    case("全局 L1 命中 5（只要求 S2 也红）", a, ["S2"], RED)

    print("⇒ 自证 %s（跑 %d 个用例，与期望不符 %d 个）" % ("通过" if bad == 0 else "失败", n_ran, bad))
    return 0 if bad == 0 else 2


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--artifact")
    ap.add_argument("--review", default=None, help="逐条裁定文件（id → verdict/why）；有候选时必给")
    ap.add_argument("--require", action="append", default=[])
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()

    if a.selftest:
        return selftest()
    if not a.artifact:
        print("⛔ 要么 --artifact，要么 --selftest")
        return 2

    p = pathlib.Path(a.artifact)
    if not p.exists():
        print("⛔ 产物不存在：%s ⇒ 判不了" % p)
        return UNJUDGED
    try:
        art = json.loads(p.read_text(encoding="utf-8"))
    except Exception as e:  # noqa: BLE001
        print("⛔ 产物不是合法 JSON（%s: %s）⇒ 判不了" % (type(e).__name__, e))
        return UNJUDGED

    review = None
    if a.review:
        rp = pathlib.Path(a.review)
        if not rp.exists():
            print("⛔ 评审文件不存在：%s ⇒ 判不了" % rp)
            return UNJUDGED
        review = json.loads(rp.read_text(encoding="utf-8"))
        if isinstance(review, dict) and "reviews" in review:
            review = review["reviews"]

    rc, msgs = judge_artifact(art, a.require or ["S2", "S3"], review)
    print("产物 %s · asof %s" % (p, art.get("asof", "—")))
    for m in msgs:
        print("  " + m)
    return rc


if __name__ == "__main__":
    sys.exit(main())
