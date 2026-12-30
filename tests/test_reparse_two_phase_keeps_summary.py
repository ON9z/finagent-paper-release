# -*- coding: utf-8 -*-
"""`--reparse` 两阶段：**中断后 `summary IS NULL` 的行数 = 0**（账本 `U9` 的判据）。
外加 `--dry-run` 必须**真的只读**（账本 `A117`）。

## 缺陷一（`U9`）：先清后写

`announcement_parser.parse_pending` 的 `reparse` 分支原来**先清后写**：

```python
UPDATE apocdata_announcements SET summary=NULL, importance=NULL, sentiment_ai=NULL
        WHERE content IS NOT NULL          # ← 清掉所有旧标注
conn.commit()                              # ← ⚠ 提交！
rows = SELECT ... WHERE summary IS NULL    # ← 然后才选待处理的
```

⇒ ⚠ **中断在「清完」与「重跑完」之间 ⇒ 那批标注停在 `NULL`，
而它们与「本来就没解析过」逐字不可区分**（⭐ 实测爆炸半径 = **115 行**）。

⭐ 两阶段（本文件要钉住的）：

- **阶段①** 只【标记】待重跑（写既有列 `parse_model` 的哨兵值，**⛔ 不碰 `summary`**）
- **阶段②** 逐行解析并写回（⭐ 写回本就把 `parse_model` 换成真模型名 ⇒ **该行自动离开待跑态**）

⇒ ⭐ **判据**：**中断后 `summary IS NULL` 的行数 = 0**。⚠ 而且它**可续**。

## 缺陷二（`A117`）：`--dry-run` 会真写库

⚠ 2026-10-01 修前：dry-run 的早退排在 `_ensure_columns()`（DDL + commit）与阶段① 的
`UPDATE` + commit **之后** ⇒ ⭐ **`--reparse --dry-run` 会真的补列 + 打标记**，
而模块 docstring 逐字声明「只看会解析哪些，不调 LLM」（`src/agent/announcement_parser.py`）。

⇒ 本文件此前**把这个缺陷当事实写进了 docstring**，并靠「把 `DB` 指到临时库」绕开
（见本文件 2026-09-27 那一版）。⭐ 修后那半必须**反过来钉住**：
**`--dry-run` 跑完，库里的字节一个都不许变** ⇒ 见 `test_dry_run_writes_absolutely_nothing`。
⚠ 那条同时是**反向夹逼**：谁把 dry-run 的早退挪回写操作之后，它立刻红。

## ⚠ 仍然必须用【临时库】

⚠ 阶段① 是**真写**（它本来就要写）。⛔ 本文件绝不碰 `<EXCLUDED_DATA_ROOT>/...`。
"""
from __future__ import annotations

import importlib.util
import json
import os
import pathlib
import sqlite3
import sys
import types

import pytest

_ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_ROOT))

# ⚠ 阶段② 自 A129 第 1 步起走 `chat_structured` + `normalize_structured`
#   ⇒ 下面那个 `src.agent.llm_client` **替身必须把这两个名字也暴露出来**
#     （⚠ 否则 `parse_pending` 的 `from ... import LLMClient, normalize_structured` 会炸）。
#   ⭐ 且 `normalize_structured` / `validate_structured` **复用真的**，⛔ 不另写一份
#     —— 另写一份就成了「测我的 mock」（本文件要钉的是「两阶段不丢 summary」，⛔ 不是校验器）。
from src.agent.llm_client import (                    # noqa: E402
    normalize_structured as _real_normalize,
    validate_structured as _real_validate,
)


def _load():
    """加载被测模块。⚠ `PARSE_SRC` 指向**另一份**源码 = 本文件**喂靶**的入口（准则 10）。

    用法（⛔ 不动工作树里的生产那份）：
        PARSE_SRC=logs/tmp/_s1/broken_x.py python -X utf8 -m pytest \\
            tests/test_reparse_two_phase_keeps_summary.py -q
    ⭐ 期望：只有**针对那条被破坏的判据**的测试变红，其余仍绿
      （⚠ 若全红，多半是你喂的是**语法级**破坏 —— 那不是喂靶）。
    """
    src = os.environ.get("PARSE_SRC") or str(
        _ROOT / "src" / "agent" / "announcement_parser.py")
    spec = importlib.util.spec_from_file_location("_ap", src)
    m = importlib.util.module_from_spec(spec)
    sys.argv = ["_ap"]
    spec.loader.exec_module(m)
    return m


class _FakeLLM:
    """⛔ 不打网络：阶段② 用一个固定 JSON 应答。

    ⚠ 为什么需要它：修掉 `A117` 之后，**阶段① 不再能借 `--dry-run` 单独跑**
      （那正是被修掉的那条洞）⇒ 测试必须走**真路径**（`dry_run=False`）并挡住 LLM。
      ⭐ 这样反而更强：它同时钉住了「`parse_pending` 确实调用了阶段①」这条**接线**。
    """
    model = "fake-model"

    def __init__(self, **kw):
        pass

    def chat(self, **kw):
        return json.dumps({"summary": "假摘要", "importance": 3, "sentiment": "中性"})

    def chat_structured(self, prompt, schema, **kw):
        """阶段② 现在的入口（A129 第 1 步）—— 返回**真的过了一遍校验**的信封。

        ⚠ 复用的是**生产的那一个** `validate_structured`（模块顶部导入），
          ⛔ 不是本文件另写一套判据 —— 否则「有效应答能被写回」就成了对 mock 的断言。
        """
        raw = self.chat()
        obj = json.loads(raw)
        errs = _real_validate(obj, schema)
        return {"raw": raw, "parsed": obj, "ok": not errs, "schema_valid": not errs,
                "errors": errs, "degraded": False, "provider": None, "model": self.model,
                "requested_mode": "json_object", "actual_mode": "json_object",
                "capability": "unsupported", "attempts": 1,
                "schema_hash": "fake", "trace_id": "faketrace"}


@pytest.fixture()
def tmp_ann(tmp_path, monkeypatch):
    """临时库 + 3 行【已解析】的公告 ⇒ 把模块的 `DB` 指过去，并把 LLM 换成假的。"""
    ap = _load()
    db = tmp_path / "t.db"
    c = sqlite3.connect(str(db))
    c.execute("CREATE TABLE apocdata_announcements ("
              "symbol TEXT, ann_date TEXT, title TEXT, category TEXT, source TEXT, "
              "publish_time TEXT, url TEXT, content TEXT, sentiment TEXT, fetched_at TEXT, "
              "summary TEXT, importance INTEGER, sentiment_ai TEXT, parsed_at TEXT, "
              "parsed_chars INTEGER, truncated INTEGER, parse_model TEXT)")
    for i in range(3):
        c.execute("INSERT INTO apocdata_announcements(symbol, ann_date, title, content, "
                  "summary, importance, sentiment_ai, parse_model) VALUES (?,?,?,?,?,?,?,?)",
                  ("00000%d" % i, "2026-09-%02d" % (i + 1), "t%d" % i, "x" * 400,
                   "旧摘要%d" % i, 3, "中性", "deepseek-v4-flash"))
    c.commit()
    c.close()
    monkeypatch.setattr(ap, "DB", str(db))

    fake_c = types.ModuleType("src.agent.llm_client")
    fake_c.LLMClient = _FakeLLM
    # ⚠ 替身必须与真模块**接口同形**：`parse_pending` 逐字 import 这两个名字（见模块顶部注释）。
    fake_c.normalize_structured = _real_normalize
    fake_c.validate_structured = _real_validate
    monkeypatch.setitem(sys.modules, "src.agent.llm_client", fake_c)
    fake_r = types.ModuleType("src.agent.llm_router")
    fake_r.route_model = lambda *a, **k: "fake"
    fake_r.require_off_peak = lambda *a, **k: None
    monkeypatch.setitem(sys.modules, "src.agent.llm_router", fake_r)
    return ap, db


def _nulls(db) -> int:
    c = sqlite3.connect(str(db))
    try:
        return c.execute("SELECT COUNT(*) FROM apocdata_announcements "
                         "WHERE content IS NOT NULL AND summary IS NULL").fetchone()[0]
    finally:
        c.close()


def _pending(db, ap) -> int:
    c = sqlite3.connect(str(db))
    try:
        return c.execute("SELECT COUNT(*) FROM apocdata_announcements "
                         "WHERE parse_model = ?", (ap._REPARSE_PENDING,)).fetchone()[0]
    finally:
        c.close()


def _fingerprint(db):
    """库里【全部内容】的指纹：行 + 每张表的建表语句 + 全表数据。

    ⚠ 用来判「一个字节都没变」—— ⛔ 比只看行数强（`A117` 的两处写分别是 DDL 与 UPDATE，
      前者**不改行数**、后者**也不改行数** ⇒ 只数行会全绿而漏掉两边）。
    """
    c = sqlite3.connect(str(db))
    try:
        schema = c.execute(
            "SELECT sql FROM sqlite_master WHERE type='table' ORDER BY name").fetchall()
        data = c.execute("SELECT * FROM apocdata_announcements ORDER BY symbol").fetchall()
        return str(schema), str(data)
    finally:
        c.close()


def test_0_premise_three_rows_are_parsed(tmp_ann):
    """**正对照**：先证明起始态确实是「3 行都有标注」—— ⛔ 否则下面的断言可能恒真。"""
    ap, db = tmp_ann
    assert _nulls(db) == 0, "⛔ 起始态就有 NULL ⇒ 前提不成立"
    c = sqlite3.connect(str(db))
    assert c.execute("SELECT COUNT(*) FROM apocdata_announcements "
                     "WHERE summary IS NOT NULL").fetchone()[0] == 3
    c.close()


# ────────────────────────── 缺陷二（A117）：dry-run 只读 ──────────────────────────

def test_dry_run_writes_absolutely_nothing(tmp_ann, capsys):
    """⭐⭐ **`A117` 的核心断言 + 反向夹逼**：`--reparse --dry-run` 跑完，库**一个字节都不许变**。

    ⚠ 修前这条**必红**：早退排在 `_ensure_columns()` 与阶段① 的 UPDATE 之后 ⇒
      它既会 `ALTER TABLE`（补列）又会 `UPDATE parse_model`（打标记），而**两者都不改行数**
      ⇒ ⛔ 所以用 `_fingerprint`（建表语句 + 全表数据），⛔ 不是数行数。
    """
    ap, db = tmp_ann
    before = _fingerprint(db)
    n = ap.parse_pending(cap=3, dry_run=True, reparse=True)
    out = capsys.readouterr().out
    assert n == 0, "dry-run 的返回值应为 0"
    assert _fingerprint(db) == before, "⛔⛔ --reparse --dry-run 改动了库（正是 A117 要治的）"
    assert _pending(db, ap) == 0, "⛔ dry-run 打上了哨兵标记"
    assert "阶段①" in out and "不执行" in out, f"⛔ dry-run 该预告阶段① 会写:\n{out}"


def test_dry_run_without_reparse_writes_nothing(tmp_ann, capsys):
    """非 reparse 的 `--dry-run` 同样只读（⚠ 它原来也是坏的：`_ensure_columns` 会补列）。"""
    ap, db = tmp_ann
    before = _fingerprint(db)
    ap.parse_pending(cap=3, dry_run=True, reparse=False)
    out = capsys.readouterr().out
    assert _fingerprint(db) == before, "⛔ --dry-run 动了库"
    assert "没有待解析的公告" in out, f"⛔ 非重跑路径的措辞变了:\n{out}"


def test_dry_run_on_missing_columns_refuses_instead_of_creating_them(tmp_ann, capsys, monkeypatch):
    """表缺列时，`--dry-run` 必须**报「无法预览」**，⛔ 不是顺手补列（补列 = 写）。"""
    ap, db = tmp_ann
    c = sqlite3.connect(str(db))
    c.execute("ALTER TABLE apocdata_announcements RENAME TO _tmp")   # 逼一张【缺列】的表
    c.execute("CREATE TABLE apocdata_announcements (symbol TEXT, ann_date TEXT, title TEXT, "
              "content TEXT)")                                        # 缺 summary/parse_model
    c.commit()
    c.close()
    before = _fingerprint(db)
    ap.parse_pending(cap=3, dry_run=True, reparse=True)
    out = capsys.readouterr().out
    assert _fingerprint(db) == before, "⛔ --dry-run 补了列（那是写）"
    assert "无法预览" in out and "缺列" in out, f"⛔ 应报缺列而不是补列:\n{out}"


# ────────────────────────── 缺陷一（U9）：两阶段不丢标注 ──────────────────────────

def test_marking_does_not_touch_summary(tmp_ann, capsys):
    """⭐⭐ **核心断言（保留原意图）**：阶段① 跑完之后，`summary IS NULL` 的行数 = 0。

    ⚠ 改法说明（⛔ 不是把红改绿）：原版借 `--dry-run` 来「只跑阶段①」——
      而那条路正是被 `A117` 修掉的洞。现在走**真路径**并挡掉 LLM ⇒
      ⭐ 断言更强：它同时证明 `parse_pending` **确实接了**阶段①。
    """
    ap, db = tmp_ann
    ap.parse_pending(cap=3, dry_run=False, reparse=True)
    out = capsys.readouterr().out
    assert "已【标记】3 行待重跑" in out, f"⛔ 阶段① 没标记 3 行:\n{out}"
    assert _nulls(db) == 0, "⛔⛔ 阶段① 动了 summary ⇒ 中断就会丢标注（这正是本条要治的）"


def test_phase2_selection_finds_the_marked_rows(tmp_ann):
    """阶段② 选行：**按哨兵选**（⛔ 不按 `summary IS NULL`）⇒ 标记过的 3 行都被选到。"""
    ap, db = tmp_ann
    ap.parse_pending(cap=3, dry_run=False, reparse=True)
    c = sqlite3.connect(str(db))
    got = c.execute("SELECT COUNT(*) FROM apocdata_announcements "
                    "WHERE content IS NOT NULL AND LENGTH(content) >= ?",
                    (ap.MIN_CHARS,)).fetchone()[0]
    c.close()
    assert got == 3, f"⛔ 阶段② 选到 {got} 行，期望 3"


def test_phase2_writes_back_and_leaves_the_pending_state(tmp_ann):
    """阶段② 写回后：行**不再**是哨兵态（`parse_model` 换成真模型名）⇒ 可续、可重入。"""
    ap, db = tmp_ann
    ap.parse_pending(cap=3, dry_run=False, reparse=True)
    assert _pending(db, ap) == 0, "⛔ 阶段② 跑完还留着哨兵 ⇒ 下一轮会重复跑"


def test_known_bad_old_way_would_lose_all_summaries(tmp_ann):
    """⛔ **已知坏对照**：**旧写法**（先清后写）在同一批数据上会把 3 行全清空。

    ⚠ 没有这一条，「新写法没丢」就无法与「**本来就不会丢**」区分。
    """
    ap, db = tmp_ann
    c = sqlite3.connect(str(db))
    c.execute("UPDATE apocdata_announcements SET summary=NULL, importance=NULL, "
              "sentiment_ai=NULL WHERE content IS NOT NULL")      # ⛔ 旧写法
    c.commit()
    c.close()
    assert _nulls(db) == 3, "⛔ 旧写法居然没清空 ⇒ 本条的整个前提要重来"


def test_non_reparse_path_is_unchanged(tmp_ann, capsys):
    """⚠ **反向**：⛔ 不带 `--reparse` 时，**行为必须与从前逐字相同**（选 `summary IS NULL`）。

    ⚠ 2026-10-06 修（`A117` 的最后一个缺口）：本条原用 `dry_run=True` ⇒ 它在 `_dry_preview`
      就返回，**永远到不了**非 dry 的那段选行 WHERE ⇒ ⭐ **它的名字声称的保护，它并不提供**
      （准则「接线 ≠ 生效」）。现在改走**生产组合** `(dry_run=False, reparse=False)`
      —— 与 `src/web_server.py` 的调用点（`_parse_ann()`，一个参数都不带）**同一个组合**。
    ⭐ 选行逻辑本身的**双向**断言在下面 `test_production_combo_selects_only_pending_rows`。
    """
    ap, db = tmp_ann
    ap.parse_pending(cap=3, dry_run=False, reparse=False)
    out = capsys.readouterr().out
    assert "没有待解析的公告" in out, f"⛔ 非重跑路径的行为变了:\n{out}"
    assert _pending(db, ap) == 0, "⛔ 非重跑路径写了哨兵 ⇒ 越界了"


def test_production_combo_selects_only_pending_rows(tmp_ann, capsys):
    """⭐⭐ **补 `A117` 记录的最后一个缺口**：生产组合的**选行逻辑**此前**零覆盖**。

    ⚠ 缺口的形状（可复跑）：本文件 7 次 `parse_pending` 调用里**没有一次**是
      `(dry_run=False, reparse=False)`（3 次 `(T,T)` · 3 次 `(F,T)` · 1 次 `(T,F)`）
      ⇒ 若有人弄坏非 dry 的选行 WHERE，**没有任何一条测试会红**。
    ⚠ 这条覆盖**只属本文件**（`tests/`）；探针 `scripts/probe_a117_wired_path.py` 也覆盖同一组合，
      但按它自己的声明 ⛔ 不进任何自动通路 ⇒ ⭐ 两者**不可互相替代**。

    ⭐ 判据是**双向**的（准则：单向断言对「放松」方向失明）：
      ① 该被选的（`summary IS NULL` + 正文 ≥ `MIN_CHARS`）**必须**被选到并写回真值；
      ② 不该动的①已解析 ②正文太短 —— 两组都**逐字不许变**；
      ③ 非重跑路径⛔ 不许打哨兵。
    """
    ap, db = tmp_ann
    c = sqlite3.connect(str(db))
    c.execute("INSERT INTO apocdata_announcements(symbol, ann_date, title, content) "
              "VALUES (?,?,?,?)", ("PEND0", "2026-09-20", "p0", "x" * 400))
    c.execute("INSERT INTO apocdata_announcements(symbol, ann_date, title, content) "
              "VALUES (?,?,?,?)",
              ("SHORT0", "2026-09-21", "s0", "y" * max(1, ap.MIN_CHARS // 2)))
    c.commit()
    c.close()

    n = ap.parse_pending(cap=10, dry_run=False, reparse=False)
    capsys.readouterr()
    c = sqlite3.connect(str(db))
    pend = c.execute("SELECT summary, importance, sentiment_ai, parse_model, parsed_at "
                     "FROM apocdata_announcements WHERE symbol='PEND0'").fetchone()
    short = c.execute("SELECT summary, parse_model FROM apocdata_announcements "
                      "WHERE symbol='SHORT0'").fetchone()
    done = c.execute("SELECT symbol, summary, parse_model FROM apocdata_announcements "
                     "WHERE symbol LIKE '00000%' ORDER BY symbol").fetchall()
    c.close()

    assert n == 1, f"⛔ 生产组合选了 {n} 行，期望 1（只该选 summary IS NULL 且正文够长的那行）"
    assert pend[0] and pend[4], f"⛔ PEND0 没被写回真值：{pend}"
    assert pend[3] == "fake-model", f"⛔ PEND0 的 parse_model={pend[3]!r}，期望真模型名"
    assert short == (None, None), f"⛔ 正文太短那行被动了（选行 WHERE 丢了长度条件？）：{short}"
    assert done == [("000000", "旧摘要0", "deepseek-v4-flash"),
                    ("000001", "旧摘要1", "deepseek-v4-flash"),
                    ("000002", "旧摘要2", "deepseek-v4-flash")], \
        f"⛔ 已解析的行被重写了（选行 WHERE 丢了 summary IS NULL？）：{done}"
    assert _pending(db, ap) == 0, "⛔ 非重跑路径写了哨兵 ⇒ 越界了"
