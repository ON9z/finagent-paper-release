# -*- coding: utf-8 -*-
"""数据源配额计数器 —— 「今日用了多少 / 还剩多少」的守卫。

## 为什么需要（2026-09-22）
`docs/data-source-map.md` §「限额源用量是否被跟踪」的答案是 **全部未跟踪**；
`scripts/data_source_registry.py` 只登记额度**字符串**，不计数
⇒ **「是否用尽」本项目答不了**。唯一先例是 `limitup_pool_mairui.py` 的**私有**账本。
`src/utils/source_quota.py` 把那套做法通用化，本文件是它的守卫。

## ⚠ 两条最容易写错的判据（本文件专门守它们）
1. **额度未知必须返回 `None`，不能返回 0 或大数** —— 否则「还剩 0」看起来像「已用尽」，
   那是**把「判不了」写成结论**（同族：`work-style-zero-four-kinds`）。
2. **账本是下界**：只记走本模块的请求；旁路脚本不计入 ⇒ 文档与输出都必须这么写。

## ⚠ 测试必须**隔离生产账本**（`work-style-self-proof-must-not-touch-prod`）
`_QUOTA_FILE` 指向 `logs/source_quota.json`（生产路径）⇒ 每个用例用 fixture 把它
指向 `tmp_path`，**绝不写生产账本**。
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_ROOT))

import src.utils.source_quota as sq  # noqa: E402


@pytest.fixture(autouse=True)
def _isolate(monkeypatch, tmp_path):
    """把账本指到 tmp —— 绝不碰生产 logs/source_quota.json。"""
    monkeypatch.setattr(sq, "_QUOTA_FILE", str(tmp_path / "quota.json"))


def test_bump_accumulates_per_day():
    assert sq.used("mairui") == 0
    sq.bump("mairui")
    sq.bump("mairui")
    sq.bump("mairui", n=2)
    assert sq.used("mairui") == 4


def test_used_is_per_source_and_per_day():
    sq.bump("mairui", n=3)
    sq.bump("tushare", n=5)
    assert sq.used("mairui") == 3
    assert sq.used("tushare") == 5
    assert sq.used("mairui", day="2000-01-01") == 0, "不该串到别的日期"


def test_unknown_limit_returns_none_not_zero():
    """★ 核心判据：额度未知 ⇒ `None`（**不是 0、不是大数**）。"""
    assert sq.LIMITS["tushare"] is None
    assert sq.remaining("tushare") is None
    # 且 snapshot 里**不报比率**（分母未知的比率 = 假精度）
    row = next(r for r in sq.snapshot() if r["source"] == "tushare")
    assert row["limit"] is None and row["remaining"] is None and row["pct"] is None


def test_known_limit_computes_remaining():
    sq.bump("mairui", n=10)
    assert sq.remaining("mairui") == sq.LIMITS["mairui"] - 10


def test_remaining_never_negative():
    """超额度时 **clamp 到 0**，不返回负数（负的「剩余」没有语义）。"""
    sq.bump("mairui", n=sq.LIMITS["mairui"] + 50)
    assert sq.remaining("mairui") == 0


def test_prune_keeps_only_recent_days():
    v = {"mairui": {"2026-01-%02d" % i: i for i in range(1, 21)}}
    pruned = sq._prune(v, keep_days=14)
    assert len(pruned["mairui"]) == 14


def test_corrupt_ledger_does_not_raise(tmp_path):
    """账本损坏 ⇒ 只影响可观测，**绝不影响采集**（返回默认值，不抛）。"""
    open(sq._QUOTA_FILE, "w", encoding="utf-8").write("{ 这不是 JSON")
    assert sq.used("mairui") == 0
    assert sq.remaining("mairui") == sq.LIMITS["mairui"]


def test_limit_keys_match_registry_names():
    """★ 键名必须与 `scripts/data_source_registry.py` 的 `name` 字段一致 ——
    实测踩过：`LIMITS` 原写 `tianqi`/`ths`，而注册表叫 `tianqi_zhishu`/`ths_finance`
    ⇒ 接上去必然对不上（这不是假想，是 2026-09-22 实际踩的）。

    ⚠ 首版我用 `import` 模块再取 `m.SOURCES` —— **那个常量不存在**，于是
    `pytest.skip` 把整条守卫变成**空守卫**（跑出「7 passed, 1 skipped」，
    看起来通过，实则什么都没查）。⇒ 改为**直接读源文件文本**抓 `"name": "..."`，
    不依赖任何内部结构，**没有 skip 分支**。
    """
    import re
    txt = (_ROOT / "scripts" / "data_source_registry.py").read_text(encoding="utf-8")
    reg_names = set(re.findall(r'"name"\s*:\s*"([^"]+)"', txt))
    # 守卫本身要能自证：若一个都没抓到，说明正则/文件变了 ⇒ 必须红，不许静默通过
    assert reg_names, "没从注册表里抓到任何 \"name\" ⇒ 本守卫已失效，先修正则"
    overlap = set(sq.LIMITS) & reg_names
    # 反向：注册表里的限额源，本模块**也该有**（除非它额度未知而我们没登记）
    for k in overlap:
        assert k in reg_names, "本模块的键 %r 不在注册表里" % k
    # 典型键必须逐字一致（这两条是实际踩过的）
    assert "tianqi_zhishu" in reg_names, "注册表里应叫 tianqi_zhishu（不是 tianqi）"
    assert "ths_finance" in reg_names, "注册表里应叫 ths_finance（不是 ths）"
    # 本模块可以有注册表没有的源（如实测的 baostock —— 注册表漏登记它）
    assert "baostock" in sq.LIMITS
