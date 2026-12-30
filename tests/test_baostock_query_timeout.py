# -*- coding: utf-8 -*-
"""baostock **查询阶段**的 wall-clock 护栏 —— 「只兜一半 = 换姿势复发」这一族的守卫。

## 缺陷（2026-09-22，实测定位）
`baostock_client.py` 给「读数据」装了 wall-clock 兜底 `_read_guarded`（守护线程 + join），
但**全文件只有 1 个调用点**（`rs.next()` 读循环）。而查询阶段
`bs.query_history_k_data_plus(...)` 走的是**同一条裸 socket**（`socketutil.send_msg`），
**没有任何兜底**。

**实测现场**（2026-09-22 00:49，我跑 `data fetch --date 2026-09-21 --all` 时）：
py-spy 抓到的栈正是
```
send_msg (baostock/util/socketutil.py:68)
  ← __query_history_k_data_plus_page ← query_history_k_data_plus
  ← _query (baostock_client.py:250) ← get_stock_daily
```
且那 60 秒内 `stock_daily` 零增量（6604 → 6604）。

**根因在文件自己的注释里**（`:84-91`）：「`send_msg` 内部 `except Exception` **吞掉
`socket.timeout`** 返回 None ⇒ 无异常、无 error_code，30s defaulttimeout 拦不住、
熔断器也够不着 ⇒ **批量回补连打上千次、空转数小时**」。
⇒ 那段注释描述的洞**没被堵上，只是换了个阶段**：兜底只装在读数据，查询仍旧裸露。

## 这个测试怎么证明它有效（`work-style-guard-must-fail-on-known-bad`）
喂一个**查询会永久阻塞**的假会话，断言 `_query` 在 ~`_QUERY_TIMEOUT` 内抛
`BaostockReadTimeout` 而不是挂住。
**在加护栏之前的代码上，本测试会 HANG（不是变红而是不返回）** —— 那同样是 FAIL。
想复现：`git stash` 掉本次改动后跑本文件，会看到它卡住不结束。

⚠ 第二个用例是**反向**的：快查询**不许**被护栏误伤（否则「修好」等于「全判超时」）。
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

import pandas as pd
import pytest

_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_ROOT))

import src.data.sources.baostock_client as bc  # noqa: E402


class _HangingBS:
    """查询永久阻塞 —— 模拟 baostock 宕机时 `send_msg` 吞掉 timeout 的那种形态。"""

    def query_history_k_data_plus(self, *a, **k):
        time.sleep(600)
        raise AssertionError("不应到达：护栏没拦住")


class _FastRS:
    """「查询立刻返回、结果为空」的假 rs。

    ⚠ 首版我用裸 `object()` 当哨兵 —— 结果一路走到 `while rs.next():` 才 AttributeError。
    查 `_guard_response`(baostock_client.py:217-231) 才知道：它靠 `getattr(rs, "error_code",
    "0")` 与 `getattr(rs, "code", None)` 取值，**裸 object() 恰好全走 default ⇒ 判为可用**。
    ⇒ 契约是「rs 必须有 `next()`/`get_row_data()`」，**是我的假对象不合约，不是生产缺陷**。
    """

    error_code = "0"
    code = None

    def next(self):
        return False          # 空结果集：读循环立刻结束

    def get_row_data(self):
        return []


class _FastBS:
    """查询立刻返回（本用例只验「没被误判成超时」）。"""

    def query_history_k_data_plus(self, *a, **k):
        return _FastRS()


@pytest.fixture(autouse=True)
def _no_socket_hygiene(monkeypatch):
    """把「请求前清缓冲」置空：它与本测试要验的护栏无关，且会去碰真 socket。"""
    monkeypatch.setattr(bc, "_ensure_clean_socket", lambda: None)


def test_hanging_query_raises_within_timeout(monkeypatch):
    """① 挂起的查询必须在 wall-clock 内变成异常，**不能把整个批量回补拖住**。"""
    monkeypatch.setattr(bc, "_QUERY_TIMEOUT", 1.0)
    t0 = time.time()
    with pytest.raises(bc.BaostockReadTimeout):
        bc._query(_HangingBS(), "sh.600000", "2024-01-01", "2024-01-10")
    dt = time.time() - t0
    assert dt < 10, "应在 ~1s 内抛错，实测 %.1fs ⇒ 护栏没生效" % dt


def test_fast_query_is_not_misjudged(monkeypatch):
    """② 反方向：快查询不许被护栏误伤（否则「修好」会退化成「全判超时」）。"""
    monkeypatch.setattr(bc, "_QUERY_TIMEOUT", 5.0)
    out = bc._query(_FastBS(), "sh.600000", "2024-01-01", "2024-01-10")
    # 哨兵过不了 _guard_response ⇒ 走「查询失败」分支返回空表。**关键是没有抛超时**。
    assert isinstance(out, pd.DataFrame)
