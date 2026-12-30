# -*- coding: utf-8 -*-
r"""`_add_calendar_aligned_forward(..., inplace=)` 的**非原地修改契约**回归锁（准则 05/10）。

## 守什么
`src/agent/factor_backtester.py` 的 `_add_calendar_aligned_forward` 内部有
    `df["pos"] = df["date"].map(pos)`
⇒ 若**不先复制**，这一句会**写进调用方传进来的那个帧**（Python 传引用）。

2026-10-10 用户批准「删掉那句 `df.copy()`」的前提是它**冗余**；实测**不成立**
（探针 `logs/tmp/_caf_copy_proof.py`：①输出逐格相同=True · ①b正对照红=True · ②调用方被写=True，
反例 = `scripts/k3_pbo_only.py` 调用后仍复用原帧）。
⇒ 落法改成 **显式开关**：`inplace: bool = False`（默认 ⇒ 全部既有调用点逐字节不变），
   只有 `_backtest_series` 那个「刚 mask+copy 出一份就重绑定」的点显式 `inplace=True`。

## 本文件判什么（四条，①③ 互为反面 —— 准则 05 双向夹逼）
  ① 默认 `inplace=False` ⇒ 输出与 `inplace=True` **逐格相同**，且**调用方的帧不被写**。
  ② `inplace=True` ⇒ **调用方的帧多出 `pos` 列**（证明它不是死参数、确实省掉了那次复制）。
  ③ 正对照：本文件用来判「调用方被写了吗」的手法，喂给**已知会写**与**已知不写**两个样本，
     必须各自报对 —— ⛔ 否则 ① 是恒真的空断言。
  ④ 集成锁：`_backtest_series` 跑完**不得**把 `f`/`pos` 写进传入的帧，**且值与列都要逐格不变**。
     ⚠ 2026-10-17 前提变了（OOM 修复）：它内部不再有那句 `df = df.copy()`，
       改由「先 `df = df[keep]` 取出一份独立帧、再在它上面写 `f`」保住同一条契约
       （pandas 3.0 CoW：布尔掩码取值 = take，非视图）。
       ⇒ 本锁从「靠一句 copy 买平安」变成**只认结果**：列不变 + `DataFrame.equals` 逐格不变。
       ⛔ 别把断言降级成只看列 —— 值被改掉同样是污染，而且更贵（缓存面板是全局的）。

⚠ 另加**位置锁**（inspect 取源码）：`_backtest_series` 的那行调用必须带 `inplace=True`。
   ⚠ 它是**文本锁**，只保证「没被改回去」，⛔ 不是等价性或内存的证明。
"""
from __future__ import annotations

import inspect
import pathlib
import re
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from src.agent import factor_backtester as fb  # noqa: E402

H, LAG = 3, 1


def _frame(n_codes: int = 6, n_dates: int = 12) -> pd.DataFrame:
    """小合成帧：no 停牌空洞，触发 fwd 的 NaN 边界。"""
    rng = np.random.default_rng(3)
    dates = [d.strftime("%Y-%m-%d") for d in pd.bdate_range("2024-01-01", periods=n_dates)]
    codes = ["%06d" % (200000 + i) for i in range(n_codes)]
    rows = []
    for cd in codes:
        prev = 10.0
        for dt in dates:
            close = prev * (1.0 + float(rng.normal(0, 0.02)))
            rows.append({"code": cd, "date": dt, "open": close, "close": close,
                         "pre_close": prev, "change_pct": (close / prev - 1.0) * 100.0,
                         "amount": 1e7, "total_mv": 5e9, "is_st": False,
                         "delist": "9999-12-31", "industry": "未知"})
            prev = close
    return pd.DataFrame(rows)


def _mutates_caller(fn) -> bool:
    """判「fn 有没有把 pos 写进它拿到的那个帧」——本文件所有断言都走这一条手法。"""
    d = _frame()
    fn(d)
    return "pos" in d.columns


def test_default_does_not_mutate_caller_and_matches_inplace_output():
    """① 默认路径：输出与 inplace=True 相同，且**调用方不被写**。"""
    d_off, d_on = _frame(), _frame()
    out_off = fb._add_calendar_aligned_forward(d_off, H, LAG)                    # 默认 False
    out_on = fb._add_calendar_aligned_forward(d_on, H, LAG, inplace=True)
    pd.testing.assert_frame_equal(out_off, out_on)          # 值+dtype+index+列序
    assert "pos" not in d_off.columns, "⛔ 默认路径把 pos 写进了调用方的帧（非原地契约被破坏）"


def test_inplace_true_actually_mutates_caller():
    """② inplace=True 必须真的省掉复制 ⇒ 调用方多出 pos 列。⛔ 否则参数是死的。"""
    d = _frame()
    fb._add_calendar_aligned_forward(d, H, LAG, inplace=True)
    assert "pos" in d.columns, "⛔ inplace=True 没有写进调用方 ⇒ 参数无效（省不掉那次复制）"


def test_mutation_probe_can_detect_both_directions():
    """③ 正对照：判「调用方被写了吗」的手法，对**已知会写/已知不写**两个样本都必须报对。"""
    def _writes(d, *_a, **_k):
        d["pos"] = 0

    def _clean(d, *_a, **_k):
        return d

    assert _mutates_caller(_writes) is True, "⛔ 连已知会写的样本都测不出 ⇒ ② 恒真、无意义"
    assert _mutates_caller(_clean) is False, "⛔ 连已知不写的样本都判成写了 ⇒ ① 恒假、无意义"


def test_backtest_series_does_not_pollute_input_frame():
    """④ 集成锁：`_backtest_series` 不得把 `f`/`pos` 写进传入的帧（缓存面板全靠这条不被污染）。"""
    rng = np.random.default_rng(5)
    panel = _frame(n_codes=40, n_dates=30)
    fv = pd.Series(rng.normal(size=len(panel)))
    fv = fv.mask(rng.random(len(panel)) < 0.05)
    before = list(panel.columns)
    snapshot = panel.copy(deep=True)
    r, _raw, _aud, _con = fb.FactorBacktester()._backtest_series(
        panel, fv, "2024-01-01", "high", 0.10, 5)
    assert len(r) > 0, "⛔ 合成面板没产出任何交易日 ⇒ 本锁的前提不成立，须加大面板"
    assert list(panel.columns) == before, (
        "⛔ `_backtest_series` 写进了调用方的帧（多了 %s）⇒ 生产上会污染缓存面板"
        % (set(panel.columns) - set(before)))
    # ⚠ 只看列是不对称的：**已有列被改值**同样污染缓存面板，而列集合一个字都不会变。
    assert panel.equals(snapshot), "⛔ `_backtest_series` 改了调用方帧里**已有列的值**（列集合没变）"


def test_backtest_series_call_site_is_inplace():
    """位置锁：`_backtest_series` 里那行调用必须带 `inplace=True`（文本锁，非证明）。

    ⚠ 必须先**去掉行尾注释**再判 —— 否则「丢了 inplace 的调用」只要旁边有一句
      `# 这里应该有 inplace=True` 就能骗过本锁（2026-10-10 喂靶当场踩到）。
    """
    src = inspect.getsource(fb.FactorBacktester._backtest_series)
    hits = [ln.split("#")[0].strip() for ln in src.splitlines()
            if re.search(r"_add_calendar_aligned_forward\s*\(", ln.split("#")[0])]
    assert hits, "⛔ 找不到那行调用 —— 判据对象已改名/移动，本锁失效须重做"
    assert any("inplace=True" in ln for ln in hits), (
        "⛔ `_backtest_series` 的对齐调用丢了 `inplace=True`（省掉的那次整帧复制又回来了）。原文=%r"
        % hits)


def test_align_function_still_copies_by_default():
    """位置锁：`_add_calendar_aligned_forward` 里那句 `df = df.copy()` 必须在 `not inplace` 分支下。

    ⛔ 若有人把它**无条件删掉**（= 2026-10-10 被证伪的那个改法），本条会红
    —— 那正是 `scripts/k3_pbo_only.py` 那种「调用后复用原帧」的点被静默污染的时刻。
    """
    src = inspect.getsource(fb._add_calendar_aligned_forward)
    assert re.search(r"if\s+not\s+inplace\s*:\s*\n\s*df\s*=\s*df\.copy\(\)", src), (
        "⛔ 那句 `df = df.copy()` 不再挂在 `if not inplace:` 之下 ⇒ 非原地契约被破坏。源码片段:\n%s"
        % src[:600])


def test_backtest_series_has_no_unconditional_full_frame_copy():
    """内存回归锁（2026-10-17 OOM 修复）：`_backtest_series` 里**不得**再出现
    `df = df.copy()` 这种无条件整帧复制。

    ⚠ 它是**文本锁**：只保证「没被改回去」，⛔ 不是峰值内存的证明（峰值靠
      `scripts/_probe_backtester_oomfix_rss.py` 新旧对照实测，那是人工跑的）。
    ⚠ 为什么要立它：那份 panel 实测 5,386MB，多一句 copy = 多一次 ~5GB 分配；
      而删掉它**不会让任何测试变红**（输出逐格相同）—— 这正是「看不见的回归」。
    ⚠ 检查范围 = **函数体开头到 `date >= since` 那一行为止**（序言区）。函数后段允许出现
      `df = df[mask].copy()` 这类点，它们作用在已缩小过的帧上；本锁针对的是「在 5.4GB 全帧上复制」。
    ⚠⚠ 2026-10-17 订正：原先写死「前 40 行」，结果我**在同一段上方加了几行注释**就把它挤出窗口，
      锁当场报「找不到 since 过滤」—— 是**位置窗口**坏了，不是代码坏了。
      ⇒ 改成用锚点定位（⛔ 不再用行号）。这同时是准则 25 的一个实例：窗口 ≠ 对象。
    """
    src = inspect.getsource(fb.FactorBacktester._backtest_series)
    lines = [ln.split("#")[0].strip() for ln in src.splitlines()]
    anchors = [i for i, ln in enumerate(lines) if ">= since" in ln]
    assert anchors, "⛔ 找不到 `date >= since` 锚点 ⇒ 判据对象已改名/移动，本锁失效须重做"
    body = lines[1:anchors[0] + 1]
    bad = [ln for ln in body if ln in ("df = df.copy()", "df=df.copy()")]
    assert not bad, (
        "⛔ `_backtest_series` 序言区又出现了无条件整帧复制 %r ⇒ 5.4GB panel 上多一次 ~5GB 分配"
        "（2026-10-17 已用 `df = df[keep]` + CoW 取代它；契约由 test_backtest_series_does_not_pollute_input_frame 守）"
        % bad)
    # 双向：序言区必须**非空**（否则上面那条会因为「这段没东西了」而空转）
    assert len(body) >= 10, (
        "⛔ 序言区只剩 %d 行 ⇒ 检查范围已塌缩，本锁在空转" % len(body))


def test_align_frame_equivalence_on_nan_edges():
    """① 的边界情形：停牌空洞（某 code 某日缺行）下两路径仍逐格相同。"""
    d_off = _frame()
    d_off = d_off[~((d_off["code"] == "200000") & (d_off["date"] == "2024-01-05"))].reset_index(drop=True)
    d_on = d_off.copy()
    out_off = fb._add_calendar_aligned_forward(d_off, H, LAG)
    out_on = fb._add_calendar_aligned_forward(d_on, H, LAG, inplace=True)
    pd.testing.assert_frame_equal(out_off, out_on)
    assert out_off["fwd_close"].isna().any(), "⛔ 该样本没触发 NaN 路径 ⇒ 这条没在测边界"
