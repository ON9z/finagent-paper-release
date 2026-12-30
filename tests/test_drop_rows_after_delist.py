"""`_drop_rows_after_delist` —— 2026-10-17 OOM 修复的第二处（`_data()` 里那次整帧 take）。

★ 为什么要有这个文件：这次改动的收益**正是「什么都不做」**（掩码全 True 时不 take）。
  ⇒ 一个只会「结果相等」的探针**判不了它**（take 与不 take 结果必然相等）。
  ⭐ 所以这里的主判据是**对象身份**：全 True ⇒ `is` 同一对象（= 一次分配都没发生）；
  有行可删 ⇒ `is not` 且真的少行。两条**方向相反**都必须为真，缺一条就是空转
  （只测「相等」⇒ 恒真；只测「不等」⇒ 删行分支永远不执行的写法也能过）。
"""
from __future__ import annotations

import pandas as pd
import pytest

from src.agent.factor_backtester import _drop_rows_after_delist


def _panel(delist_map: dict[str, str]) -> pd.DataFrame:
    rows = []
    for code in ("600000", "000001"):
        for d in ("2024-01-02", "2024-01-03", "2024-01-04"):
            rows.append({"code": code, "date": d,
                         "close": float(len(rows) + 1),
                         "delist": delist_map.get(code, "9999-12-31")})
    return pd.DataFrame(rows)


def test_all_true_returns_same_object():
    """掩码全 True ⇒ **不 take**（同一对象）。这条是「省下 4.9GB」的唯一证据。"""
    df = _panel({})
    mask = (df["date"] < df["delist"]).to_numpy()
    assert mask.all(), "样本本身就不该有要删的行 —— 否则本用例测的不是全 True 分支"
    out = _drop_rows_after_delist(df)
    assert out is df, "全 True 分支又去 take 了一份 ⇒ 4.9GB 的分配回来了（本修复失效）"
    assert out.equals(df)


def test_some_rows_dropped_still_works():
    """有行要删 ⇒ 真的删（非空转），且值/索引与朴素写法逐格相等。"""
    # 000001 在 2024-01-03 退市 ⇒ 应删掉 01-03 与 01-04 两行
    df = _panel({"000001": "2024-01-03"})
    naive = df[df["date"] < df["delist"]]
    out = _drop_rows_after_delist(df)
    assert out is not df, "有行可删却返回了原对象 ⇒ 删行分支没执行"
    pd.testing.assert_frame_equal(out, naive, check_exact=True)
    assert len(out) == len(df) - 2, "应有 2 行被删（实际 %d -> %d）" % (len(df), len(out))


def test_no_rows_object_keeps_index_and_dtypes():
    """全 True 分支返回原对象 ⇒ 索引与 dtype 必须原样保留（take 会重建索引）。"""
    df = _panel({})
    df = df.set_index(pd.Index([10, 11, 12, 13, 14, 15], name="rid"))
    out = _drop_rows_after_delist(df)
    assert out.index.equals(df.index)
    assert list(out.dtypes) == list(df.dtypes)


def test_dropped_branch_preserves_index_labels():
    """删行分支保留原索引标签（不是 reset），与旧写法一致。"""
    df = _panel({"600000": "2024-01-04"})
    df = df.set_index(pd.Index([10, 11, 12, 13, 14, 15], name="rid"))
    out = _drop_rows_after_delist(df)
    naive = df[df["date"] < df["delist"]]
    assert out.index.equals(naive.index)
    # 只有 600000 的 2024-01-04 一行落在 delist 之后 ⇒ 6 − 1 = 5 行，且索引标签 12 被摘掉
    assert len(out) == 5, "应为 5 行（实际 %d）" % len(out)
    assert list(out.index) == [10, 11, 13, 14, 15]


def test_caller_is_not_mutated():
    """两个分支都不得改动入参（in-place 写只发生在下游，不在这个函数里）。"""
    df = _panel({"000001": "2024-01-03"})
    snap = df.copy(deep=True)
    _drop_rows_after_delist(df)
    pd.testing.assert_frame_equal(df, snap, check_exact=True)


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
