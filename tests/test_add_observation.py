# -*- coding: utf-8 -*-
"""`add_observation`（观察层 append-only 追加）的守卫 —— 2026-09-20。

## 为什么本文件必须存在（自查得出的缺陷 C）
`add_observation` 写进 `docs/observation-tracker-config.json` 与 `factor_registry`。
我最初只做了**手动代理测试**，**没落成测试文件** ⇒ 将来任何改动都可能静默破坏它。

## 同时守住缺陷 B（零消费者）
09-20 我加的三个字段里, `trigger` / `entry_mode` 一开始**只写不读**（`_load_factors` 不抽取）
—— 那是我自己铁律里的「零消费者 = 死代码 + 说谎的注释」。
⇒ 本文件**同时**断言「写进去的字段能被 `_load_factors()` 读出来」(即真有读者)。

## 同时守住缺陷 A（JSON 往返会重排）
`json.dumps(indent=2)` 会把原文件里**单行内联**的嵌套结构展开 ⇒ 整份文件重排。
已于 09-20 一次性规范化, 此后应**往返幂等**。⇒ 本文件断言幂等, 防它再漂。

## ⚠ 全部测试跑在 **tmp 副本**上（代理 config + 代理 DB）—— 生产零写。
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from src.agent import factor_pnl_tracker as t
from src.agent import factor_registry as fr

_ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def proxy(monkeypatch, tmp_path):
    """把 CONFIG 与 registry DB 都指到 tmp —— 生产零写。

    ⚠⚠ **绝不拷生产库**。`fr.DB` 就是 `market_data.db`，实测 **10.85 GB**。
    我第一版写的是 `src.backup(dst)`（拷生产）⇒ **每跑一次测试写 10.85 GB**，
    几次下来把 **C 盘写到 0 字节可用**（`OSError: [Errno 28]`，
    事后实测回收 **82 GB**，其中 `pytest-of-<USER>` 66 GB）。
    —— 这与 `tests/test_backup_space_and_vacuum.py` 的第一版**同一形状**：
    那条 fixture 的 docstring 早就写着「测试绝不能碰真文件…第一版真的去拷了 11.6 GB」，
    **我没看它就重犯了。**
    ⇒ 正确做法：**在空库上调 `_init_db()` 建表**（registry schema 只有两张小表）。
    """
    cfg = tmp_path / "obs-config.json"
    shutil.copy2(_ROOT / t.CONFIG, cfg)      # config 只有 7 KB, 拷它无害
    db = tmp_path / "reg.db"
    monkeypatch.setattr(fr, "DB", str(db))
    fr._init_db().close()                     # 空库建表 —— **不拷生产**
    monkeypatch.setattr(t, "CONFIG", str(cfg))
    return cfg


def _factors(cfg: Path) -> list:
    return json.loads(cfg.read_text(encoding="utf-8"))["factors"]


def test_proxy_database_is_small_not_a_copy_of_production(proxy):
    """**防重犯守卫**（拿已知坏版本会 FAIL）：代理库必须是**小**库。

    我第一版是 `src.backup(dst)` 拷 `market_data.db` ⇒ **10.85 GB/次** ⇒
    几次就把 C 盘写到 0 字节（`[Errno 28]`）。**若有人改回拷真库, 本条必红**
    （10 GB 的副本绝不可能 < 50 MB）。这是一条**只测「有没有拷真库」**的守卫,
    与业务逻辑无关 —— 它守的是「测试不许碰真文件」这个**类别**, 不是某个写法。
    """
    db = Path(fr.DB)
    assert db.exists(), "代理库不存在 ⇒ fixture 没建库"
    mb = db.stat().st_size / 1024 / 1024
    assert mb < 50, (f"代理库 {mb:.1f} MB —— 太大了, 几乎肯定是拷了生产库"
                     f"(market_data.db 约 10.85 GB)。测试绝不能拷真文件。")


def test_appends_new_entry_with_auto_freeze_date(proxy):
    """正常路径: 追加成功, `freeze_signal_date` **自动打今天**（调用者不可伪造）。"""
    from datetime import date
    r = t.add_observation("probe_new", "high", "event", "probe", trigger="PASS", who="pytest")
    assert r["ok"] is True, r
    e = r["entry"]
    assert e["freeze_signal_date"] == date.today().isoformat()
    assert e["trigger"] == "PASS"
    assert e["added_by"] == "pytest"


def test_entry_mode_is_honest_not_inflated(proxy):
    """**如实命名**（缺陷②）：PASS 是跑完回测才知道的 ⇒ 缺省必须是 `post_hoc_forward`，
    不能冒称 `preregistered`。只有显式给了 `expected` 才推成 preregistered。"""
    r1 = t.add_observation("probe_a", "high", "event", "probe", who="pytest")
    assert r1["entry"]["entry_mode"] == "post_hoc_forward"
    r2 = t.add_observation("probe_b", "low", "value", "probe", expected={"sharpe": 0.5}, who="pytest")
    assert r2["entry"]["entry_mode"] == "preregistered"


def test_duplicate_key_is_rejected(proxy):
    """**已知坏版本**：同 (name,variant,horizon) 再追加 ⇒ 必须**拒绝**（预注册不可改）。"""
    assert t.add_observation("probe_dup", "high", "event", "first", who="pytest")["ok"] is True
    r = t.add_observation("probe_dup", "high", "event", "second", who="pytest")
    assert r["ok"] is False, f"重复追加竟然被接受: {r}"
    assert "拒绝" in r["reason"]


def test_duplicate_detection_also_covers_preexisting(proxy):
    """append-only 对**既有 12 条**同样生效（`size` 已在 config 里，裸因子 h=20）。"""
    r = t.add_observation("size", "low", "value", "probe", who="pytest")
    assert r["ok"] is False


def test_expected_cap_is_a_hard_reject(proxy, monkeypatch):
    """**已知坏版本**（缺陷④）：带 expected 的条目达上限 ⇒ **硬拒**（不是只警告）。
    把上限压到 1 制造该场景。"""
    monkeypatch.setattr(t, "_MAX_EXPECTED_ENTRIES", 1)
    r = t.add_observation("probe_cap", "high", "event", "probe", expected={"sharpe": 0.5}, who="pytest")
    assert r["ok"] is False, f"撞上限竟然被接受: {r}"
    assert r["cap"] == 1
    # 对照: **不带** expected 的仍可追加（上限只约束带 expected 的）
    r2 = t.add_observation("probe_nocap", "high", "event", "probe", who="pytest")
    assert r2["ok"] is True


def test_written_fields_actually_have_a_reader(proxy):
    """**缺陷 B 的守卫**：`trigger`/`entry_mode` 写进去后，**必须能被 `_load_factors()` 读出来**。
    若哪天有人把它们从 `_load_factors` 摘掉, 本条会红 —— 那就是零消费者复发。"""
    t.add_observation("probe_reader", "high", "event", "probe", trigger="NARROW", who="pytest")
    loaded = {f["name"]: f for f in t._load_factors()}
    assert "probe_reader" in loaded, "新条目没被 _load_factors 读到"
    assert loaded["probe_reader"]["trigger"] == "NARROW"
    assert loaded["probe_reader"]["entry_mode"] == "post_hoc_forward"
    # 既有 12 条无这两字段 ⇒ 报 legacy_frozen（而不是 None 冒充）
    assert loaded["size"]["entry_mode"] == "legacy_frozen"


def test_config_write_is_idempotent(proxy):
    """**缺陷 A 的守卫**：`json.dumps(indent=2)` 写回后**再往返一次必须完全一致**。
    防它退回「每次追加都重排整份文件」。"""
    raw = proxy.read_text(encoding="utf-8")
    again = json.dumps(json.loads(raw), ensure_ascii=False, indent=2) + "\n"
    assert raw == again, "config 已不是 json.dumps(indent=2) 的规范形态 ⇒ 追加会产生全局重排 diff"


def test_registry_state_synced_to_observing(proxy):
    """追加后**同时**把该因子在登记簿置 `observing` —— 一个写者维护两处（防两处漂移）。"""
    r = t.add_observation("probe_sync", "high", "event", "probe", who="pytest")
    assert r["registry_sync"]["ok"] is True, r["registry_sync"]
    assert r["registry_sync"]["state"] == fr.OBSERVING


def test_status_reports_trigger_breakdown(proxy):
    """**缺陷 B 的第二守卫**：`status()` 必须**分层报出** trigger/entry_mode —— 这才是真读者。"""
    t.add_observation("probe_st", "high", "event", "probe", trigger="PASS", who="pytest")
    s = t.status()
    assert "by_trigger" in s and "by_entry_mode" in s, f"status 未分层报出: {list(s)}"
    assert s["by_trigger"].get("PASS", 0) == 1
    assert "post_hoc_forward" in s["by_entry_mode"]
    assert "caveat" in s, "缺少「post_hoc_forward 的 OOS 失败率不是无偏估计」的警示"
