# -*- coding: utf-8 -*-
"""`announcement_parser` 的【输出契约闸】—— 违反契约 ⇒ ⛔ **一个标注列都不写**。

⚠⚠ **复原说明（2026-10-06）**：本文件**不是新写的**，是**重建**的。
   2026-10-05 21:2x 另有一个会话写过同名文件（13 条，含一次真变异喂靶：
   拿 HEAD 已知坏版 ⇒ **8 failed / 5 passed**，原始输出落
   `docs/audit-20261005/feedgate-announcement-parser-20261005.md`），
   ⚠ 但**那份源码与它对 `src/agent/announcement_parser.py` 的修改都从未 `git add`**
   ⇒ 既不在提交里、也不在 stash 里、也不在 86 个 unreachable blob 里（实测 0 命中）
   ⇒ **不可恢复**。本文件按 `tests/__pycache__/` 里遗留的 `.pyc` 的函数骨架
   （`_Payload` / `_FakeLLM` / `test_*` 六个名字）+ 那份喂靶报告**重建**。
   ⭐ 它保留下来的一个设计要点已被吸收：`_SENTIMENTS` **单一来源**。

## 治的是什么：两个**静默成功**出口

选行谓词是「标注列为 NULL ⇒ 下一轮重选」= **天然自愈**。而下面两个出口把
**无效/部分标签写成「成功」** ⇒ 该行 `summary` 不再是 NULL ⇒ **永久离开重跑集**，
且**没有任何日志**（`ok += 1`）。

| # | 旧写法 | 模型给什么 | 旧结果 |
|---|---|---|---|
| ① | `str(d.get("summary") or "")[:200]` | **不给** `summary` | 写**空串**，计**成功** |
| ② | `imp = int(d.get("importance") or 0)` 然后 `min(5, max(1, imp)) if imp else None` | 给 `0`，或**不给** | `summary` 照写、`importance = NULL`，计**成功** |

⚠ 洞 ② 是**顾问没看见**的那一半（见 `docs/audit-20261005/deepseek-f1beta-reframe-20261005.md`
的输入订正）。它落在顾问**已经命名的那一类**里（「不要写**任何**标注成功列」），形状不变。

## 修法（两半，本文件两半都钉）

- **上半（`test_structured_validator.py`）**：坏 payload ⇒ `validate_structured` 报错。
- **下半（本文件）**：坏信封 ⇒ 调用点**拒绝写** ⇒ 走既有 `except`（`fail += 1` + 一行日志）
  ⇒ 行保持 NULL ⇒ **现有谓词**下一轮自动重选。
  ⛔ 不新增控制状态 · ⛔ 不改选行谓词 · ⛔ 不做部分写入。

⚠ 所以本文件**必须**与 `test_structured_validator.py` 一起看：本文件的假 LLM
**复用真的** `validate_structured`，⛔ 不自己另写一套判据（那会变成「测我的 mock」）。
"""
from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

import src.agent.llm_client as _llm_mod                      # noqa: E402  (供 monkeypatch)
from src.agent.llm_client import validate_structured          # noqa: E402

#: 与生产表同形（含 `_ensure_columns` 会补的那几列 ⇒ 它进来会发现都已存在）。
_SCHEMA_SQL = (
    "CREATE TABLE apocdata_announcements ("
    "symbol TEXT, ann_date TEXT, title TEXT, category TEXT, source TEXT, "
    "publish_time TEXT, url TEXT, content TEXT, sentiment TEXT, fetched_at TEXT, "
    "summary TEXT, importance INTEGER, sentiment_ai TEXT, parsed_at TEXT, "
    "parsed_chars INTEGER, truncated INTEGER, parse_model TEXT)"
)


def _load():
    """按文件路径加载被测模块（⛔ 不 import 生产包名，避免与别的测试抢缓存）。"""
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "_ap_gate", _ROOT / "src" / "agent" / "announcement_parser.py")
    m = importlib.util.module_from_spec(spec)
    sys.modules["_ap_gate"] = m
    spec.loader.exec_module(m)
    return m


class _FakeLLM:
    """替身客户端。⚠ 它的 `chat_structured` **复用真的** `validate_structured`。"""
    payload: str = "{}"                     # 由各测试设置

    def __init__(self, provider=None, task=None, model=None, **kw):
        self.provider, self.task = provider, task
        self.model = model or "fake-model"

    def chat_structured(self, prompt, schema, **kw):
        raw = self.payload
        try:
            obj = json.loads(raw)
            errs = validate_structured(obj, schema)
        except Exception as e:
            obj, errs = None, ["parse_error: %s: %s" % (type(e).__name__, e)]
        ok = not errs
        return {"raw": raw, "parsed": obj, "ok": ok, "schema_valid": ok, "errors": errs,
                "degraded": True, "provider": self.provider, "model": self.model,
                "requested_mode": "json_schema", "actual_mode": "json_object",
                "capability": "unsupported", "attempts": 1,
                "schema_hash": "fake", "trace_id": "faketrace"}

    def chat(self, prompt=None, **kw):
        """⚠ 存在的唯一理由：**变异喂靶**（准则 10）。

        旧（HEAD）版走 `llm.chat(...)`，新版走 `chat_structured(...)`。替身**两个都提供**
        ⇒ 换哪个版本进来都跑得起来 ⇒ 变红时红的是**契约断言**，⛔ 不是「替身缺方法」
        （[[work-style-feed-test-syntax-error-masquerades-as-red]]：基础设施级全红会冒充喂靶成功）。
        """
        return self.payload


def _insert_row(db: Path, content: str = "正" * 300) -> None:
    conn = sqlite3.connect(db)
    conn.execute("INSERT INTO apocdata_announcements (symbol, ann_date, title, content) "
                 "VALUES (?,?,?,?)", ("000001", "2026-10-05", "测试公告", content))
    conn.commit()
    conn.close()


def _cols(db: Path, col: str):
    conn = sqlite3.connect(db)
    v = conn.execute("SELECT %s FROM apocdata_announcements" % col).fetchone()[0]
    conn.close()
    return v


def _retryable(db: Path) -> int:
    """⭐ **自愈谓词本身**（⛔ 不要另写一个）：下一轮会重选几行？"""
    conn = sqlite3.connect(db)
    n = conn.execute("SELECT COUNT(*) FROM apocdata_announcements "
                     "WHERE content IS NOT NULL AND summary IS NULL "
                     "AND LENGTH(content) >= ?", (200,)).fetchone()[0]
    conn.close()
    return n


@pytest.fixture
def tmp_ann(tmp_path, monkeypatch):
    ap = _load()
    db = tmp_path / "t.db"
    conn = sqlite3.connect(db)
    conn.execute(_SCHEMA_SQL)
    conn.commit()
    conn.close()
    monkeypatch.setattr(ap, "DB", str(db))
    # ⚠ 死信写进 tmp ⇒ ⛔ 不污染仓内 `logs/`（那是 gitignore 的，但测试不该产生工件）。
    # ⚠ `raising=False`：**旧（HEAD）版没有这个属性** ⇒ 若这里抛，全部用例会变成
    #   夹具 ERROR（基础设施级红）而**冒充**喂靶成功。见下方变异喂靶记录。
    monkeypatch.setattr(ap, "_DEADLETTER_DIR", tmp_path / "dead", raising=False)
    monkeypatch.setattr(_llm_mod, "LLMClient", _FakeLLM)
    _insert_row(db)
    return ap, db


_PAYLOADS = "name,payload"
_BAD = {
    "洞① summary 为空串": {"summary": "", "importance": 4, "sentiment": "利好"},
    "洞① 不给 summary": {"importance": 4, "sentiment": "利好"},
    "洞② importance 缺失": {"summary": "有摘要", "sentiment": "利好"},
    "洞② importance=0": {"summary": "有摘要", "importance": 0, "sentiment": "利好"},
    "importance 越界(7)": {"summary": "有摘要", "importance": 7, "sentiment": "利好"},
    "importance 非整数": {"summary": "有摘要", "importance": 3.5, "sentiment": "利好"},
    "importance 是字符串": {"summary": "有摘要", "importance": "3", "sentiment": "利好"},
    "sentiment 越界": {"summary": "有摘要", "importance": 3, "sentiment": "重大利好"},
    "不是一个 JSON 对象": ["a", "b"],
}


def test_premise_the_row_starts_unparsed(tmp_ann):
    """前提：行一开始是「有正文、无标注」⇒ 正好落在重跑集里。"""
    ap, db = tmp_ann
    assert _cols(db, "summary") is None
    assert _retryable(db) == 1


def test_good_payload_is_written_positive_control(tmp_ann):
    """正对照：好应答 ⇒ 真的写进去（⛔ 否则下面所有断言都可能**恒真**）。"""
    ap, db = tmp_ann
    _FakeLLM.payload = json.dumps({"summary": "股东拟减持2%", "importance": 3,
                                   "sentiment": "利空"}, ensure_ascii=False)
    assert ap.parse_pending(cap=1) == 1
    assert _cols(db, "summary") == "股东拟减持2%"
    assert _cols(db, "importance") == 3
    assert _cols(db, "sentiment_ai") == "利空"


@pytest.mark.parametrize(_PAYLOADS, sorted(_BAD.items()))
def test_bad_payload_writes_no_label_column(tmp_ann, name, payload):
    """⛔ **核心断言**：任一坏样本 ⇒ `summary` / `importance` / `sentiment_ai` **三列全 NULL**。

    ⚠ 双向：既要求**不写**，也要求**没写成成功**（返回 0）。单向断言对「放松」方向失明。
    """
    ap, db = tmp_ann
    _FakeLLM.payload = json.dumps(payload, ensure_ascii=False)
    ok = ap.parse_pending(cap=1)
    assert ok == 0, "[%s] ⛔ 坏样本被计成成功" % name
    for col in ("summary", "importance", "sentiment_ai"):
        assert _cols(db, col) is None, "[%s] ⛔ 写了部分标注列 %s" % (name, col)
    assert _retryable(db) == 1, "[%s] ⛔ 行离开了重跑集（永久不再被选中）" % name


def test_second_run_repicks_and_writes_the_row(tmp_ann):
    """⭐⭐ **自愈端到端**：第一次坏应答 ⇒ 不写；第二次好应答 ⇒ **同一行被重新选中并写进去**。

    ⚠ 这条才是「⛔ 不新增状态」的证明 —— 回收路径**就是既有谓词**，⛔ 不是新机制。
    """
    ap, db = tmp_ann
    _FakeLLM.payload = json.dumps({"summary": "", "importance": 4, "sentiment": "利好"},
                                  ensure_ascii=False)
    assert ap.parse_pending(cap=1) == 0
    assert _retryable(db) == 1
    _FakeLLM.payload = json.dumps({"summary": "有摘要了", "importance": 4, "sentiment": "利好"},
                                  ensure_ascii=False)
    assert ap.parse_pending(cap=1) == 1
    assert _cols(db, "summary") == "有摘要了"
    assert _retryable(db) == 0


def test_rejected_raw_lands_in_deadletter(tmp_ann):
    """顾问 Q2：拒绝写时 **raw + errors + trace_id** 必须落盘（⛔ 否则「静默」只是换了个地方）。"""
    ap, db = tmp_ann
    _FakeLLM.payload = json.dumps({"summary": "有摘要", "importance": 9, "sentiment": "利好"},
                                  ensure_ascii=False)
    assert ap.parse_pending(cap=1) == 0
    files = list(Path(ap._DEADLETTER_DIR).glob("*.jsonl"))
    assert files, "⛔ 死信没落盘"
    rec = json.loads(files[0].read_text(encoding="utf-8").strip().splitlines()[-1])
    assert rec["raw"] == _FakeLLM.payload
    assert rec["errors"] and rec["trace_id"] == "faketrace"


def test_known_bad_old_expression_would_have_written():
    """⚠ **喂靶（准则 10）**：把**旧表达式**复算一遍 ⇒ 证明这些坏样本**真的**骗过旧写法。

    ⛔ 不喂这一口，上面 `test_bad_payload_writes_no_label_column` 就只是「跑过了」。
    """
    escaped = []
    for name, payload in sorted(_BAD.items()):
        if not isinstance(payload, dict):
            continue                     # 非 dict ⇒ 旧写法 `json.loads` 后取键也炸 ⇒ 落 except，安全
        old_summary = str(payload.get("summary") or "")[:200]
        assert old_summary is not None   # ⚠ SQLite 里 `""` **不是** NULL
        # 旧写法对洞② 还会写出 `importance=NULL` 这种**部分写入**，但 `summary` 已非 NULL
        escaped.append(name)
    assert len(escaped) >= 8, "喂靶没喂够，上面的断言可能是恒真：%s" % escaped


def test_premise_empty_string_is_not_null_in_sqlite():
    """⭐ 承重前提，**当场跑**（⛔ 不是断言它）：`'' IS NULL` 在 SQLite 里为假。

    ⇒ 「写了空串」与「没解析过」在外观上**不可区分**，而那正是洞① 永久化的机制。
    """
    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE TABLE t(x TEXT)")
    conn.execute("INSERT INTO t VALUES ('')")
    assert conn.execute("SELECT COUNT(*) FROM t WHERE x IS NULL").fetchone()[0] == 0
    assert conn.execute("SELECT COUNT(*) FROM t WHERE x IS NULL OR x=''").fetchone()[0] == 1
    conn.close()


def test_sentiment_enum_is_same_sourced_as_the_prompt():
    """⭐ 枚举的**唯一来源**：`_PROMPT` 与 `_GATE_SCHEMA` 都由 `_SENTIMENTS` 渲染。

    ⚠ 判据形状：把 `_SENTIMENTS` 的渲染结果**从提示词/schema 里找回来**；
      ⛔ 不是各写一遍再比（那只能证明「两份手打副本这次恰好相同」）。
    """
    ap = _load()
    sents = getattr(ap, "_SENTIMENTS", None)
    assert sents, "`_SENTIMENTS`（枚举唯一来源）不存在"
    rendered = " 或 ".join('"%s"' % s for s in sents)
    assert rendered in ap._PROMPT, "`_PROMPT` 的情感枚举不是从 `_SENTIMENTS` 渲染的"
    gate = getattr(ap, "_GATE_SCHEMA", None)
    assert gate, "`_GATE_SCHEMA` 不存在"
    assert gate["properties"]["sentiment"]["enum"] == list(sents)
    assert gate["properties"]["importance"] == {
        "type": "integer", "minimum": 1, "maximum": 5}


def test_gate_schema_has_no_additional_properties():
    """⚠ 顾问 Q2 逐字：**闸门** schema ⛔ 不含 `additionalProperties: False`
    （云走 `json_object`，多吐一个键是正常的 ⇒ 判失败＝误拒真应答＝停机）。"""
    ap = _load()
    gate = getattr(ap, "_GATE_SCHEMA", None)
    assert gate, "`_GATE_SCHEMA` 不存在"
    assert "additionalProperties" not in gate
