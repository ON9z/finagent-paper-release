# -*- coding: utf-8 -*-
"""`migrate_cache.py` 的**破坏性行为**回归锁（账本 `#118`）。

## 缺陷（读码定案，⛔ 我未运行原版）

原版 `for f in json_files: f.unlink()` ⇒ 删的是**全部扫到的**文件，
⭐ 而里面混着**两类【从未被导入】的**：
  · `skipped_expired`（`:42-43 continue` —— 过期跳过，**根本没 import**）
  · `errors`（`:49-50` —— **解析失败**）
⇒ **它们在【没被导入】的情况下被删掉 ⇒ 永久丢数据。**

原校验 `stats['entry_count'] >= imported` 也弱：`entry_count` 含**迁移前就存在的行**
⇒ 分母不是「本次导入了多少」⇒ **证明不了本次导入成功**。

## ⛔⛔ 本文件第一件事：证明【没有对真目录动手】

这是**破坏性**脚本（`unlink`）。⚠ 我 2026-09-26 已经因为「monkeypatch 对硬编码路径无效」
**误写过一次生产库** ⇒ 所以这里**不止 patch，还要断言 patch 真的生效**（见 `_guard_redirect`）——
⭐ **"我传了参数" ≠ "它真的改了指向"。**

另有一条**静态**断言 `test_cache_dir_stays_module_level`：
⚠ 若哪天有人把 `CACHE_DIR` 挪进函数体，下面所有测试会**静默地对真目录动手** ⇒ 必须拦下。
"""
from __future__ import annotations

import importlib.util
import json
import re
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
REAL_CACHE_DIR = "FinAgentData"          # ⛔ 真目录的特征串，测试里绝不允许出现在生效路径上


def _load_mod():
    spec = importlib.util.spec_from_file_location("_mc", ROOT / "migrate_cache.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


@pytest.fixture()
def mod(tmp_path, monkeypatch):
    m = _load_mod()
    cache = tmp_path / "cache"
    cache.mkdir()
    # 三个文件：合格 / 过期 / 坏
    (cache / "good.json").write_text(json.dumps(
        {"data": {"v": 1}, "_cached_at": time.time(), "_ttl": 86400}), encoding="utf-8")
    (cache / "expired.json").write_text(json.dumps(
        {"data": {"v": 2}, "_cached_at": time.time() - 10 * 86400, "_ttl": 86400}),
        encoding="utf-8")
    (cache / "broken.json").write_text("{ this is not json", encoding="utf-8")

    monkeypatch.setattr(m, "CACHE_DIR", cache)
    m._cache = cache
    return m


def _guard_redirect(m):
    """⛔⛔ 跑之前必须过的一道闸：证明这次真的指向临时目录。

    ⚠ 教训来源：我 2026-09-26 用 monkeypatch 改一个脚本的库路径，
    而那个脚本把路径**硬编码在函数体内** ⇒ patch **静默失效** ⇒ 脚本连上生产库并跑了 3 次。
    ⇒ ⭐ 所以这里**不能只 patch**，要**断言 patch 生效**。
    """
    eff = str(m.CACHE_DIR)
    assert REAL_CACHE_DIR not in eff, (
        "⛔ 生效的 CACHE_DIR 仍指向真目录（%s）⇒ 本测试是【破坏性】的，拒绝运行" % eff)
    assert "tmp" in eff.lower() or str(m._cache) == eff, (
        "⛔ 无法确认 CACHE_DIR 已重定向到临时目录：%r" % eff)


# ── ① ⭐ 静态：CACHE_DIR 必须【模块级】──────────────────────────────
def test_cache_dir_stays_module_level():
    """⚠ 本文件所有测试的安全性都建立在这一条上 —— 它一旦不成立，测试会删真文件。"""
    src = (ROOT / "migrate_cache.py").read_text(encoding="utf-8")
    assert re.search(r"^CACHE_DIR\s*=\s*Path\(", src, re.M), \
        "⛔ CACHE_DIR 不再是模块级常量 ⇒ 下面所有测试都可能对真目录动手"
    # ⛔ 函数体内不许出现别的字面量目录（否则会在 patch 之外另开一条路）
    body = src.split("def migrate", 1)[1] if "def migrate" in src else ""
    assert not re.search(r"""Path\(\s*r?["'][A-Za-z]:""", body), \
        "⛔ migrate() 体内出现了【字面量盘符路径】⇒ monkeypatch 可能被绕过"


# ── ② ⭐ 核心：只删【成功导入】的 ────────────────────────────────────
def test_only_imported_files_are_deleted(mod):
    _guard_redirect(mod)
    r = mod.migrate(apply=True)

    assert r["imported"] == 1, "应只导入 1 个（合格的那个）"
    assert r["missing"] == [], "回读不该缺失"
    assert not (mod._cache / "good.json").exists(), \
        "⛔ 合格文件没被删 —— 那迁移就没完成"
    assert (mod._cache / "expired.json").exists(), \
        "⛔⛔ **过期文件被删了** —— 它【从未被导入】⇒ 这是原版的数据丢失路径"
    assert (mod._cache / "broken.json").exists(), \
        "⛔⛔ **解析失败的文件被删了** —— 同上"

    # 旁证：目录里不该只剩 cache.db
    left = sorted(p.name for p in mod._cache.glob("*.json"))
    assert left == ["broken.json", "expired.json"], "剩余 JSON 不对：%r" % left


# ── ③ 默认 dry-run ⇒ ⛔ 一个都不删 ───────────────────────────────────
def test_dry_run_deletes_nothing(mod):
    _guard_redirect(mod)
    r = mod.migrate(apply=False)
    assert r["dry_run"] is True
    assert r["deleted"] == 0
    left = sorted(p.name for p in mod._cache.glob("*.json"))
    assert left == ["broken.json", "expired.json", "good.json"], \
        "⛔ dry-run 删了文件：%r" % left


# ── ④ ⭐ 非空满足自证：原判据确实会删掉那两类 ─────────────────────────
def test_old_logic_would_have_deleted_all(mod):
    """⛔ 若这条不成立，说明「原版会删错」这个前提是假的 ⇒ 上面那条测试就没在守东西。"""
    _guard_redirect(mod)
    json_files = list(mod.CACHE_DIR.glob("*.json"))
    assert len(json_files) == 3
    # ⭐ 原版就是 `for f in json_files` —— 逐字复刻它的【集合】
    old_would_delete = {f.name for f in json_files}
    assert old_would_delete == {"good.json", "expired.json", "broken.json"}, \
        "⚠ 原版删的集合不是全部扫到的 ⇒ 缺陷前提不成立"
    # ✅ 而新版删的集合只有 1 个 ⇒ 两者【不同】⇒ 上面那条测试分辨得出
    assert old_would_delete != {"good.json"}, "⚠ 新旧集合相同 ⇒ 测试分辨不出"


# ── ⑤ 回读缺失 ⇒ ⛔ 一个都不删（而不是「删掉大部分」）────────────────
def test_readback_missing_blocks_all_deletion(mod, monkeypatch):
    _guard_redirect(mod)
    # 让 get() 恒返回 None ⇒ 模拟「写进去了但读不出来」
    monkeypatch.setattr(mod.SQLiteCache, "get", lambda self, k: None, raising=True)
    r = mod.migrate(apply=True)
    assert r["deleted"] == 0, "⛔ 回读缺失时仍然删了文件"
    assert r["missing"], "应报告 missing 清单"
    left = sorted(p.name for p in mod._cache.glob("*.json"))
    assert left == ["broken.json", "expired.json", "good.json"], \
        "⛔ 回读缺失时文件被删了：%r" % left
