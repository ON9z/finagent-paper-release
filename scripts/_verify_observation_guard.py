# -*- coding: utf-8 -*-
"""守卫自证(自证规矩 `work-style-guard-must-fail-on-known-bad`):

`tests/test_observation_date_guard.py` 的两类断言, 必须能在**修复前**的
`src/analysis/short_term_sentiment.py` 上 **FAIL**。

做法(行为级, 不是「旧版没这个函数所以 AttributeError」):
  1. 取**修复前**的那一版 —— `git show <当前 HEAD 提交的父提交>:src/analysis/short_term_sentiment.py`。
     ⚠ 本脚本在**修复提交之前**跑时, 用 `HEAD:...`(即当前工作区所在 commit 的版本)。
        提交之后跑时, 用 `HEAD~1:...`。两者都试, 取第一个**不含** `_require_asof_day` 的版本,
        这样无论什么时候跑结论都成立, 且不写死 commit hash。
  2. 把该版本落到临时文件, 经环境变量 `FINAGENT_STS_MODULE` 注入给**同一批测试**。
  3. 跑 pytest, 断言**必须出现 FAILED**, 且失败点落在预期的用例上。

判据(三个都要满足, 少一个就不算证到):
  · 旧版确实被加载了(而不是悄悄退回新代码)  → 见运行时打印的 `加载到的版本` 行
  · 旧版有 FAILED, 新版全 passed
  · 旧版 FAIL 的用例名 ⊆ 本文件声明的「预期会红的用例」清单

用法: python -X utf8 scripts/_verify_observation_guard.py
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PY = sys.executable
TARGET = "src/analysis/short_term_sentiment.py"
TESTS = ("tests/test_observation_date_guard.py",
         "tests/test_observation_universe_guard.py")

# 三个**类别**, 修复前的代码一个都不满足:
#   ① as-of 日不是今天   ② 写失败没上抛   ③ 源数据「只落了一半」也算够(存在≠采全)
#
# ⚠ 证据强度分两档, **不许混为一谈**(同 `_verify_baostock_desync_guard.py` 的告诫:
#   「旧模块没有那个函数所以 AttributeError」只能证明**函数不存在**, 证明不了缺陷)。
#   · 行为级(强): 旧版**跑得出结果**, 但结果错了(DID NOT RAISE / 落了污染行)。
#   · 存在级(弱): 旧版没有该 helper ⇒ AttributeError。只是辅助证据。
# 按**守卫**分组: {标志符号(缺失即该守卫不存在): 该守卫缺失时**必须**变红的用例}
# 这样换任何基线都成立 —— 只要求「基线里缺的那几道守卫」对应的用例变红。
# (旧写法要求全部 10 条都红, 在「①② 已修、③ 未修」的基线上是错的: ①② 本来就该 PASS。)
GUARD_GROUPS: dict[str, tuple[str, ...]] = {
    "_require_asof_day": (
        "test_writer_raises_when_asof_day_has_no_source_data",
        "test_seal_quality_writer_does_not_overwrite_previous_day",
        "test_daban_writer_does_not_overwrite_previous_day",
        "test_sentiment_writer_does_not_write_fabricated_row",
        "test_write_failure_propagates",
        "test_no_false_ok_from_swallowed_exception",
    ),
    "_require_universe_complete": (
        "test_half_collected_day_is_rejected",
        "test_no_contaminated_row_is_written",
        "test_ratio_just_below_threshold_is_rejected",
        "test_insufficient_history_is_warned_not_silent",
    ),
}
# 存在级(弱): 旧版没有该 helper ⇒ AttributeError。只作辅助, 不计入行为级结论。
EXPECT_FAIL_EXISTENCE = (
    "test_ratio_helper_reports_the_numbers",
    "test_ratio_helper_returns_none_on_short_history",
)
ALL_GUARD_TESTS = tuple(t for g in GUARD_GROUPS.values() for t in g)
EXPECT_FAIL_PREFIX = ALL_GUARD_TESTS + EXPECT_FAIL_EXISTENCE

# ⚠ 这几条在修复前**会 PASS** ⇒ 故意不在清单里:
#    test_complete_day_passes / test_ratio_at_threshold_passes /
#    test_a_few_missing_rows_is_tolerated
#   —— 它们的作用是**约束新闸门别过度**(不许变成「什么都不让写」), 不是证缺陷存在。
#   若哪天它们开始红, 那是**闸门过紧**的信号, 不是「缺陷被证明」。


def _git_show(rev: str) -> str | None:
    r = subprocess.run(["git", "show", f"{rev}:{TARGET}"],
                       cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    return r.stdout if r.returncode == 0 else None


def _find_pre_fix_source() -> tuple[str, str]:
    """返回 (版本标签, 源码) —— **最新一个仍缺「宇宙完整性闸门」的版本**。

    以 `_require_universe_complete` 为标志(而非 `_require_asof_day`): 这样基线是
    「①② 都已修、但 ③ 还没有」的 HEAD。**这个选择是刻意的** —— 它证明 ③ 是**新增的
    一类**, 不是已被 ①② 顺带覆盖(The ③ 的断言在只含 ①② 的版本上仍然全红)。

    先试 `HEAD`, 再往前找; 都含该标志 ⇒ 拒绝打印成功(不假装证到)。
    """
    for rev in ("HEAD", "HEAD~1", "HEAD~2", "HEAD~3"):
        src = _git_show(rev)
        if src and "_require_universe_complete" not in src:
            return rev, src
    raise SystemExit("✗ 找不到仍缺 `_require_universe_complete` 的版本(HEAD~3 内都含它) "
                     "—— 自证无法进行, 拒绝打印成功")


def _run_pytest(env_extra: dict) -> tuple[int, str]:
    env = {**os.environ, **env_extra}
    r = subprocess.run([PY, "-X", "utf8", "-m", "pytest", *TESTS, "-q", "--no-header",
                        "-p", "no:cacheprovider"],
                       cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
                       env=env)
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def _failed_names(out: str) -> set[str]:
    # pytest -q 的失败行形如: `FAILED tests/...py::test_x[param] - AssertionError: ...`
    names = set()
    for line in out.splitlines():
        m = re.match(r"\s*FAILED\s+\S+::(\w+)", line)
        if m:
            names.add(m.group(1))
    return names


def main() -> int:
    verdicts: list[bool] = []

    # ── 1. 新版必须全绿 ──────────────────────────────────────────────────
    rc_new, out_new = _run_pytest({})
    ok_new = rc_new == 0
    verdicts.append(ok_new)
    print(f"[1] 修复后(工作区当前代码) pytest rc={rc_new} -> "
          f"{'PASS 全绿' if ok_new else 'FAIL(修复没做干净)'}")
    print("    " + (out_new.strip().splitlines() or ["(无输出)"])[-1])

    # ── 2. 旧版必须 FAIL, 且失败点落在预期清单 ───────────────────────────
    rev, src = _find_pre_fix_source()
    with tempfile.TemporaryDirectory() as td:
        bad = Path(td) / "short_term_sentiment_PREFIXED.py"
        bad.write_text(src, encoding="utf-8")
        print(f"\n[2] 已知坏版本来源: git show {rev}:{TARGET}")
        print(f"    落到临时文件: {bad}")
        print(f"    含 _require_universe_complete? {'_require_universe_complete' in src}"
              f"  (必须 False)")
        print(f"    含 _require_asof_day(上一轮已修)? {'_require_asof_day' in src}"
              f"  (应为 True —— 基线是「①② 已修、③ 未修」, 才能证明 ③ 是新的一类)")
        rc_bad, out_bad = _run_pytest({"FINAGENT_STS_MODULE": str(bad)})

    names = _failed_names(out_bad)
    ok_failed = rc_bad != 0 and bool(names)
    verdicts.append(ok_failed)

    # 失败点必须落在「预期会红」的清单里(防止「因为别的原因红了」冒充证到)
    unexpected = {n for n in names if not n.startswith(EXPECT_FAIL_PREFIX)}
    ok_scope = not unexpected
    verdicts.append(ok_scope)

    # 行为级: **只要求「基线里缺的那几道守卫」对应的用例变红**
    # (基线已含的守卫, 其用例本来就该 PASS —— 那正是「新守卫是新的一类」的证据)
    absent = [marker for marker in GUARD_GROUPS if marker not in src]
    required_behavior = {t for marker in absent for t in GUARD_GROUPS[marker]}
    missing_behavior = sorted(required_behavior - names)
    ok_behavior = bool(required_behavior) and not missing_behavior
    verdicts.append(ok_behavior)

    # 反向: 基线**已含**的守卫, 其用例不得变红(否则是回归, 不是「新缺陷被证到」)
    present_tests = {t for marker in GUARD_GROUPS if marker in src
                     for t in GUARD_GROUPS[marker]}
    regressed = sorted(present_tests & names)
    ok_no_regress = not regressed
    verdicts.append(ok_no_regress)

    print(f"    旧版 pytest rc={rc_bad} -> "
          f"{'FAIL ✓(会红才能证明守卫有效)' if ok_failed else 'PASSED ✗(守卫是假的)'}")
    print(f"    基线缺失的守卫: {absent if absent else '(无 —— 自证无意义)'}")
    print(f"    旧版 FAIL 的用例({len(names)}): "
          + (", ".join(sorted(names)) if names else "(无 FAILED)"))
    print(f"    落在预期清单内? {ok_scope}"
          + (f"  越界: {sorted(unexpected)}" if unexpected else ""))
    print(f"    行为级断言命中 {len(required_behavior) - len(missing_behavior)}"
          f"/{len(required_behavior)}"
          + (f"  缺: {missing_behavior}" if missing_behavior else "  ✓ 全部命中"))
    print(f"    基线已含的守卫无回归? {ok_no_regress}"
          + (f"  回归: {regressed}" if regressed else "  ✓"))
    print("      (行为级 = 旧版跑得出结果但结果错: DID NOT RAISE / 落了污染行;"
          " 存在级 AttributeError 只作辅助, 不计入)")
    print("    " + (out_bad.strip().splitlines() or ["(无输出)"])[-1])

    print("\n" + "=" * 68)
    print("RESULT: " + ("VERIFIED —— 三类断言在修复前的代码上都真的 FAIL"
                        if all(verdicts) else "NOT VERIFIED —— 见上面哪一条没过"))
    print("=" * 68)
    return 0 if all(verdicts) else 1


if __name__ == "__main__":
    sys.exit(main())
