# -*- coding: utf-8 -*-
"""**A/A 出数前预检** —— 在把 A/A 读数喂给 `_arm_verdict_20261027.py` 之前，
先断言「臂件与基线件是同一把尺」。

⭐ 为什么要有它：
  · `_chain_v3_20261026.py` 的 die(17) 只断言 `corpus_n==1095` 与 `max_new_tokens==4096`；
    **⛔ 不比对 `sub_ids_sha256`** ⇒ 题集换了也能过闸（`work-style-half-closed-gate-has-no-symptom`）。
  · `_arm_verdict_20261027.py` 只断言 **id 集合相等**；⛔ 不查解码预算
    ⇒ 不同 `max_new` 的同题集会被当成同尺（`finagent-decode-cap-is-falseneg-machine-20261022`）。
  ⇒ 本脚本补的正是这两条**各自都没覆盖**的交叉项。

判据（全部硬断言，任一不成立 ⇒ rc=2，⛔ 不打印「可以判了」）：
  P1 `corpus_n`      臂 == 基线 == 1095
  P2 `max_new_tokens` 臂 == 基线 == 4096
  P3 `sub_ids_sha256` 臂 == 基线（**逐字**，非仅长度）
  P4 `truncation_den` 臂 == 1095 且 `truncation_n` <= 基线（超出 ⇒ 臂被截断污染）
  P5 `detailed` 里的 id 集合（臂 vs 基线）**双向**相减都为空，**且两边各 == 1095**
  P6 `sub_ids_sha256` == **冻结 `ids.txt` 现算的** sha（⛔ 防「两份件同错」）

⚠⚠ **2026-10-27 02:5x 改（sha 缺席时的替代口径）—— 见 PREREG §36.3**
  根因：生产者 `_eval_magnet_arm.py:192-197` **只在传了 `--ids` 时**才写 `sub_ids_sha256`，
  而链上的 eval 调用**没传** ⇒ A/A 件（以及 v3 件）该字段**恒为 None**。
  ⇒ 若照旧判，这道闸对**每一份链上产物**都恒红 = 「永远判不了」 = 与没有闸等价
     （`work-style-cant-tell-is-a-silent-failure`）。
  ⇒ 现在：**sha 缺席的那一边**改用**直接集合比对**（对基线 / 对冻结 `ids.txt`），
     并在输出里打 `⚠ 替代` 备注。⛔ 这不是放宽 —— 集合不等时**照样红**：
       · P3 缺席支 ⇒ 仍由 P5 的**双向**集合相减兜底（并新增下界 == 1095）
       · P6 缺席支 ⇒ 直接把 id 集与冻结清单**双向**相减
  ⚠ 替代口径的已知盲区：**集合比对不管顺序**；sha 缺席时「顺序」这一维**无从核对**
    （评分按 id 取值，顺序不影响读数 —— 但这句话⛔ 不许推广到「顺序永远不要紧」）。

⚠ 本脚本只读，不写任何产物。`--selftest` 只在系统临时目录里造夹具。
退出码：0 = 六条全过；2 = 判不了（打印哪一条红）。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
# ⚠ 2026-10-27 01:5x 改：默认基线从「底模（K_ok 456）」换成「744 基线臂」。
#   理由：判决件 `_arm_verdict` 的对照就是 744 这一份；P1–P5 比的是尺子，但配对对象必须是**真被配的那个**。
#   （两份件名字都带 "base"，读错会算错四格 —— 见 docs/mc4-negative-result-audit-20261027.md §A7）
BASE_DEFAULT = REPO / "logs/holdout/tc1095_run_20261026/s20261019_tc1095_distill_v2_magnet_v2_arm_7b.json"
ARM_DEFAULT = REPO / "logs/tmp/_mc4/evals_v3_20261026/s20261019_tc1095_arms_aa_20261026.json"
FROZEN_IDS = REPO / "logs/holdout/tc1095_run_20261026/ids.txt"

EXPECT_CORPUS_N = 1095
EXPECT_MAX_NEW = 4096


def _load(p: Path) -> dict:
    if not p.exists():
        print("⛔ 缺文件：%s" % p, file=sys.stderr)
        raise SystemExit(2)
    return json.loads(p.read_text(encoding="utf-8"))


def _ids(d: dict) -> set:
    det = d.get("detailed") or {}
    out = set()
    for v in det.values():
        for r in v or []:
            if isinstance(r, dict) and "id" in r:
                out.add(r["id"])
    return out


def _frozen_sha(fids: list[str]) -> str:
    """冻结清单的 sha。⚠ 必须是**唯一**一处算它（准则 32：量到的那份 == 写下的那份）。"""
    return hashlib.sha256("\n".join(fids).encode()).hexdigest()


def check(arm: dict, base: dict, fids: list[str]) -> tuple[list[str], list[str]]:
    """六条判据。返回 (fails, notes)。抽成纯函数是为了能喂已知坏样本（准则 10）。"""
    fails: list[str] = []
    notes: list[str] = []
    fset = set(fids)
    want = _frozen_sha(fids)

    # P1
    for name, d in (("臂", arm), ("基线", base)):
        if d.get("corpus_n") != EXPECT_CORPUS_N:
            fails.append("P1 %s corpus_n=%r ≠ %d" % (name, d.get("corpus_n"), EXPECT_CORPUS_N))
    # P2
    for name, d in (("臂", arm), ("基线", base)):
        if d.get("max_new_tokens") != EXPECT_MAX_NEW:
            fails.append("P2 %s max_new_tokens=%r ≠ %d" % (name, d.get("max_new_tokens"), EXPECT_MAX_NEW))
    # P3 —— 两边都有 sha ⇒ 必须逐字相等；有一边缺 ⇒ 交由 P5 的直接集合比对兜底
    sa, sb = arm.get("sub_ids_sha256"), base.get("sub_ids_sha256")
    if sa and sb:
        if sa != sb:
            fails.append("P3 sub_ids_sha256 臂=%r 基线=%r（必须逐字相等）" % (sa, sb))
    else:
        notes.append("P3 sub_ids_sha256 缺（臂=%r 基线=%r）⇒ ⚠ 替代：改用 id 集直接比对（P5）"
                     % (sa, sb))
    # P4
    tn, td = arm.get("truncation_n"), arm.get("truncation_den")
    if td != EXPECT_CORPUS_N:
        fails.append("P4 臂 truncation_den=%r ≠ %d" % (td, EXPECT_CORPUS_N))
    btn = base.get("truncation_n")
    if isinstance(tn, int) and isinstance(btn, int) and tn > btn:
        fails.append("P4 臂 truncation_n=%d > 基线 %d ⇒ 臂被截断污染" % (tn, btn))
    # P5 ⚠ 下界：没有这两条，「两份件 detailed 都是空」会让双向相减**双双为空 ⇒ 恒真**
    ia, ib = _ids(arm), _ids(base)
    if len(ia) != EXPECT_CORPUS_N:
        fails.append("P5 臂 detailed 的 id 数=%d ≠ %d（缺字段/结构变了 ⇒ 下面的相减会恒真）"
                     % (len(ia), EXPECT_CORPUS_N))
    if len(ib) != EXPECT_CORPUS_N:
        fails.append("P5 基线 detailed 的 id 数=%d ≠ %d" % (len(ib), EXPECT_CORPUS_N))
    only_a, only_b = ia - ib, ib - ia
    if only_a or only_b:
        fails.append("P5 id 集不等：臂独有 %d · 基线独有 %d" % (len(only_a), len(only_b)))
    # P6 ⭐ `sub_ids_sha256` 必须等于**冻结 ids.txt 现算的** sha（⛔ 防「两份件同错」）
    for name, got, idset in (("臂", sa, ia), ("基线", sb, ib)):
        if got is None:
            o1, o2 = idset - fset, fset - idset
            if o1 or o2:
                fails.append("P6 %s sha 缺席 且 id 集 ≠ 冻结清单（件独有 %d / 清单独有 %d）"
                             % (name, len(o1), len(o2)))
        elif got != want:
            fails.append("P6 %s sub_ids_sha256=%r ≠ 冻结 ids.txt 现算 %s…" % (name, got, want[:12]))
    if (sa is None or sb is None) and not fails:
        notes.append("P6 sha 缺席的一边 ⇒ ⚠ 替代：id 集与冻结 ids.txt 双向相减均为空")

    return fails, notes


def selftest() -> int:
    """⭐ 每条判据至少喂一个**已知会红**的样本，并喂一个**已知会绿**的（准则 10）。"""
    fids = ["id%04d" % i for i in range(EXPECT_CORPUS_N)]
    sha = _frozen_sha(fids)

    def doc(**kw):
        d = {"corpus_n": EXPECT_CORPUS_N, "max_new_tokens": EXPECT_MAX_NEW,
             "truncation_n": 0, "truncation_den": EXPECT_CORPUS_N,
             "sub_ids_sha256": sha,
             "detailed": {"R_nf4": [{"id": x} for x in fids]}}
        d.update(kw)
        return d

    cases = []
    cases.append(("全好（sha 齐、id 齐）", doc(), doc(), False))
    # ⭐ 本条就是 2026-10-27 实况：臂的 sha 缺席，但 id 集与冻结清单相同 ⇒ 必须放行
    cases.append(("臂 sha 缺席 + id 集齐（实况形状）", doc(sub_ids_sha256=None), doc(), False))
    # ⛔ 放松方向：sha 缺席 **且** 少一道题 ⇒ 必须红
    cases.append(("臂 sha 缺席 + 少 1 题", doc(sub_ids_sha256=None,
                                         detailed={"R_nf4": [{"id": x} for x in fids[:-1]]}),
                  doc(), True))
    # ⛔ 两边 sha 都在但不等 ⇒ 必须红
    cases.append(("两边 sha 不等", doc(sub_ids_sha256="0" * 64), doc(), True))
    # ⛔ 空 detailed（旧的 P5 会恒真）⇒ 必须红
    cases.append(("两边 detailed 都是空", doc(detailed={}), doc(detailed={}), True))
    # ⛔ 解码预算不同 ⇒ 必须红
    cases.append(("臂 max_new=48", doc(max_new_tokens=48), doc(), True))
    # ⛔ 截断污染 ⇒ 必须红
    cases.append(("臂 truncation_n=3 > 基线 0", doc(truncation_n=3), doc(), True))

    ok = True
    for name, a, b, want_fail in cases:
        fails, notes = check(a, b, fids)
        got = bool(fails)
        good = got == want_fail
        ok = ok and good
        print("%s %-28s 期望%s ⇒ %s（%d 条红%s）"
              % ("✓" if good else "🔴", name, "红" if want_fail else "绿",
                 "红" if got else "绿", len(fails),
                 "；" + fails[0] if fails else ""))
    print("\nSELFTEST", "PASS %d/%d" % (len(cases), len(cases)) if ok else "FAIL")
    return 0 if ok else 2


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--arm", default=str(ARM_DEFAULT))
    ap.add_argument("--base", default=str(BASE_DEFAULT))
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()

    if a.selftest:
        return selftest()

    if not FROZEN_IDS.exists():
        print("⛔ 缺冻结清单 %s ⇒ 判不了" % FROZEN_IDS)
        return 2
    fids = [x.strip() for x in FROZEN_IDS.read_text(encoding="utf-8").splitlines() if x.strip()]

    arm = _load(Path(a.arm))
    base = _load(Path(a.base))
    fails, notes = check(arm, base, fids)

    print("臂件 = %s" % a.arm)
    print("基线 = %s" % a.base)
    print("corpus_n=%r max_new=%r sub_ids_sha=%s truncation=%r/%r | ids 臂=%d 基线=%d"
          % (arm.get("corpus_n"), arm.get("max_new_tokens"),
             (arm.get("sub_ids_sha256") or "无")[:12],
             arm.get("truncation_n"), arm.get("truncation_den"),
             len(_ids(arm)), len(_ids(base))))
    for n in notes:
        print("  ⚠ " + n)

    if fails:
        print("\n⛔ 判不了（%d 条红）：" % len(fails))
        for f in fails:
            print("  · " + f)
        return 2

    print("\n✅ P1–P6 全过 ⇒ 同一把尺。下一步：")
    # ⚠ 2026-10-27 03:0x：原先这里**写死** `--role control`（那是 A/A 自检的形状）。
    #   v3 读数也走本件 ⇒ 写死会把「处理臂」建议成「对照臂」，而 --role 会改判据
    #   （control 要求语料**相同**，treatment 要求**不同**）。⇒ 只报两个选项，⛔ 不替人挑。
    print("   python -X utf8 scripts/_arm_verdict_20261027.py --role {control|treatment} \\")
    print("     --arm %s --base %s" % (a.arm, a.base))
    print("   ⚠ 零处理对照选 control；处理臂选 treatment（两者判据相反，选错会**静默**给出错误判决）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
