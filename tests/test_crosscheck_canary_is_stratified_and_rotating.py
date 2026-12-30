# -*- coding: utf-8 -*-
"""跨源对照哨兵的覆盖：**锚点 + 分层轮换**（账本 `105`）。

## 缺陷

`DailyPipeline._check_zzshare_crosscheck` 原来用**写死的 5 只** `_CANARY_CODES`，且只看 `target_date` 一天。
⚠ 审计 `AUDIT-S4.json#105` 逐字：「哨兵自身**只覆盖 5 只 canary × 单日**」⇒ **实测未动**。

⭐ 形状来自 2026-09-27 的 DeepSeek 咨询（⚠ 提问已抽象化，落盘 `docs/audit-staleness-20260925/`）：
> **「昂贵检查用【分层抽样 + 轮转】」**（⚠ 这里是昂贵检查 —— 每只一次**外部请求** ⇒ ⛔ 不宜全量）。

## ⚠ 两条设计约束（⚠ 本文件把它们钉住）

1. ⭐ **锚点固定、⛔ 不轮换**：轮换**板块覆盖**就等于丢掉这层的本意 ⇒ ⚠ 轮换的是**【宽度】**。
2. ⭐ **轮换池运行时从库里取**（⛔ 不写死 —— 写死会腐烂、且与「谁是新的大票」脱节）；
   ⚠ 取不到 ⇒ **退化成只有锚点**（⛔ 不抛：哨兵⛔ 绝不能把流水线带崩）。

## ⭐ 喂靶清单（2026-09-27 补，⚠ 按咨询那条「每类修复【逐一删】」）

⭐ 判据：**删掉【证据源】，对应用例必须变红。**

| 删掉什么（证据源） | 必须变红的用例 | 实测 |
|---|---|---|
| 删掉 `off = target_date.toordinal() % len(codes)`（轮换偏移） | `test_rotation_changes_by_date_but_is_reproducible` | ✅ **1 failed** |
| 删掉 `out = list(self._CANARY_ANCHORS)`（锚点） | `test_anchors_are_always_present` · `test_empty_pool_degrades_to_anchors_and_does_not_raise` | ✅ 2 failed |
"""
import re
import sys
from datetime import date
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src" / "data" / "pipeline.py"


def _cls():
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    import importlib
    M = importlib.import_module("src.data.pipeline")
    name = re.search(r"^class (\w+)", SRC.read_text(encoding="utf-8"), re.M).group(1)
    return getattr(M, name)


_POOLS = {
    "60": ["600001", "600002", "600003", "600004", "600005",
           "600006", "600007", "600008", "600009", "600010"],
    "688": ["688001", "688002", "688003", "688004", "688005"],
    "00": ["000002", "000003", "000004", "000005", "000006",
           "000007", "000008", "000009", "000010"],
    "30": ["300001", "300002", "300003"],
}


class _R:
    def __init__(self, c):
        self._c = c

    def fetchall(self):
        return [(x,) for x in self._c]


class _S:
    def execute(self, stmt, params):
        for k, v in _POOLS.items():
            if params["p"].startswith(k):
                return _R(v)
        return _R([])


class _S_empty(_S):
    def execute(self, stmt, params):
        return _R([])


def _stub(sess=None):
    K = _cls()

    class _Rep:
        session = sess or _S()

    class Stub(K):
        def __init__(self):
            self.stock_repo = _Rep()
    return K, Stub()


D1, D2 = date(2026, 9, 24), date(2026, 9, 25)


def test_anchors_are_always_present():
    """⚠ **反向**：轮换⛔ 不许把板块覆盖轮掉 —— 锚点必须【永远】在。"""
    K, s = _stub()
    for d in (D1, D2):
        got = s._canaries_for(d)
        for a in K._CANARY_ANCHORS:
            assert a in got, "⛔ 锚点 %s 被轮换掉了 ⇒ 板块覆盖丢了" % a


def test_coverage_is_wider_than_the_anchors():
    """⭐ 这就是本修本身：覆盖必须**显著宽于**原来的写死 5 只。"""
    K, s = _stub()
    got = s._canaries_for(D1)
    assert len(got) > len(K._CANARY_ANCHORS), "⛔ 覆盖没有变宽 —— 修了个寂寞"
    assert len(set(got)) == len(got), "⛔ 有重复（⚠ 锚点可能也在轮换池里，必须去重）"


def test_rotation_changes_by_date_but_is_reproducible():
    K, s = _stub()
    a, b = s._canaries_for(D1), s._canaries_for(D2)
    assert set(a) != set(b), "⛔ 不轮转 ⇒ 天天看同一批，等于没扩"
    assert s._canaries_for(D1) == a, "⛔ 同一个 target_date 不可复现 ⇒ 出问题查不回来"


def test_empty_pool_degrades_to_anchors_and_does_not_raise():
    """⚠ 取不到轮换池 ⇒ **退化成只有锚点**，⛔ 绝不抛（哨兵不能把流水线带崩）。"""
    K, s = _stub(_S_empty())
    assert s._canaries_for(D1) == K._CANARY_ANCHORS


def test_pool_is_not_hardcoded():
    """⚠ 防止有人把轮换池又写死回去（⭐ 写死的名单会腐烂）。"""
    src = SRC.read_text(encoding="utf-8")
    i = src.index("def _canaries_for")
    body = src[i:i + 1600]
    assert "SELECT code FROM stock_daily" in body, \
        "⛔ 轮换池必须运行时从库取，⛔ 不许写死一串代码"
