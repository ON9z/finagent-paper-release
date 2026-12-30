"""拒绝来源 → 统一枚举(#357)的回归测试（09-17 修 #7）。

背景: 写入侧 `set_status(id, "rejected")` 与迁移脚本都曾写/改**裸 `rejected`**，
而 #357 定的枚举是 `rejected@res:A1` / `@res:A4` / `@legacy` / `@gen:*`。
裸值抹掉来源, 且让 `--report rejected`(精确匹配)永远返回空。

本文件锁死三分映射, 并断言写入侧与迁移侧**同源**。
"""
from __future__ import annotations

import pytest

from src.agent.factor_researcher import _resolve_rejected_status


@pytest.mark.parametrize("row,expected", [
    # (reject_reason, metrics) → 期望状态
    (("【作弊/冗余拦截】与历史单因子 |r|>=0.95 冗余", None), "rejected@res:A4"),
    (("【schema非法】horizon<3", None),                     "rejected@legacy"),
    (("【回测崩溃】ValueError: x", None),                    "rejected@legacy"),
    (("train正test负, 无 OOS alpha", '{"verdict":{}}'),      "rejected@res:A1"),
    (("", '{"verdict":{}}'),                                "rejected@res:A1"),
    (("", None),                                            "rejected@legacy"),
])
def test_three_way_mapping(row, expected):
    assert _resolve_rejected_status(row) == expected


def test_missing_row_defaults_to_legacy():
    """查不到行 = 无法追溯来源 → legacy(不得默认成 A1, 那是无据可依的断言)。"""
    assert _resolve_rejected_status(None) == "rejected@legacy"


def test_a4_takes_priority_over_null_metrics():
    """作弊拦截同时满足「metrics 为空」, 必须先判 A4 —— 判据顺序不可换。"""
    assert _resolve_rejected_status(("【作弊/冗余拦截】重复提交", None)) == "rejected@res:A4"


def test_writer_and_migration_share_the_vocabulary():
    """**迁移侧**解析出的值必须都出现在迁移脚本的 UPDATE 目标里(同源, 防两处漂移)。

    ⚠ 09-19 注: 本测试只管**迁移侧**。**写入侧**新增的 `@res:schema` **有意不在**迁移脚本里 ——
    迁移是把历史裸值转成 `@legacy`, 而新写入要标真实来源, 两者语义不同(见 ST_REJECT_* 处注释)。
    """
    from pathlib import Path
    src = Path("scripts/migrate_357_bridge.py").read_text(encoding="utf-8")
    for st in ("rejected@res:A1", "rejected@res:A4", "rejected@legacy"):
        assert st in src, f"迁移脚本未覆盖 {st} —— 写入侧与迁移侧口径已漂移"


# ── 09-19 新增: 两条**绕过闸门**的写入路径 + 一个消费侧回归守卫 ──────────────
# 背景: `_resolve_rejected_status` 只装在 `set_status` 上; `_record_failed` 与
# `run()` 里的 `_screening` 拦截**各自直写 SQL**, 写裸 `'rejected'`。
# 实测 `grep _record_failed|_screening tests/` **输出为空** ⇒ 修了被测的那条路,
# 漏了没被测的两条。以下三个测试补上这个缺口。

# 与生产库实测一致的 DDL(显式写出, 不用 CTAS —— 见 backup_factor_pnl_table.py 的教训)
_DDL = """CREATE TABLE factor_hypotheses (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    factor TEXT NOT NULL,
    params TEXT NOT NULL,
    direction TEXT NOT NULL,
    selection REAL NOT NULL,
    horizon_days INTEGER NOT NULL,
    rationale TEXT,
    status TEXT NOT NULL DEFAULT 'pending',
    reject_reason TEXT,
    metrics TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now','localtime')),
    components TEXT, logic_score INTEGER, semantic TEXT)"""


def test_record_failed_writes_named_enum(tmp_path):
    """`_record_failed`(schema 非法/回测崩溃)必须写 `@res:schema`, 不是裸 `rejected`。"""
    import sqlite3
    from src.agent.factor_researcher import _record_failed, ST_REJECT_SCHEMA

    c = sqlite3.connect(tmp_path / "t.db")
    c.execute(_DDL)
    _record_failed(c, {"name": "h1", "factor": "size", "params": {}, "direction": "high",
                       "selection": 0.1, "horizon_days": 5, "rationale": "r"},
                  "【schema非法】horizon<3")
    st, rr, m = c.execute(
        "SELECT status, reject_reason, metrics FROM factor_hypotheses").fetchone()
    c.close()

    assert st == ST_REJECT_SCHEMA == "rejected@res:schema"
    assert st != "rejected", "裸 `rejected` 是非法终态 —— 它会抹掉来源"
    assert m is None, "结构失败行不应有 metrics"
    assert "schema" in rr


def _insert_calls(path: str = "src/agent/factor_researcher.py"):
    """AST 取出模块内**所有**写 `factor_hypotheses` 的 `execute(SQL, params)` 调用。

    ⚠ 09-19 实测: 相邻字符串字面量(Python 隐式拼接)会被 `ast` **折成单个 `Constant`**,
    所以跨行拼写的 SQL 也能被整体看到 —— 这正是正则守卫抓不住的那类形态。
    """
    import ast
    from pathlib import Path

    tree = ast.parse(Path(path).read_text(encoding="utf-8"))
    out = []
    for node in ast.walk(tree):
        if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                and node.func.attr == "execute" and len(node.args) == 2):
            continue
        sql, params = node.args
        if not (isinstance(sql, ast.Constant) and isinstance(sql.value, str)
                and "factor_hypotheses" in sql.value and "VALUES" in sql.value):
            continue
        out.append((node.lineno, sql.value, params))
    return out


def test_every_insert_binds_matching_arity():
    """**元数守卫**: 每条 INSERT 的 `?` 个数必须 == 绑定元组元素数。

    把字面量换成 `?` 占位符**会改变 arity** —— 这是本批改动最易犯的错。而**行为测试只覆盖
    `_record_failed` 一条**, `_screening` 那条藏在 `run()` 内部(需 LLM+回测器+写生产库),
    只读红线内跑不到。用静态守卫把三条路径一起兜住。
    (09-19 独立复核指出该缺口, 见 `docs/evidence-20260919-review.md` 发现 ⑤D。)
    """
    import ast

    calls = _insert_calls()
    assert calls, "守卫失明: 没找到任何 INSERT ... factor_hypotheses(选择器失效 ≠ 缺陷消失)"
    for lineno, sql, params in calls:
        assert isinstance(params, ast.Tuple), f"line {lineno}: 绑定不是字面量元组, 无法静态核对"
        assert sql.count("?") == len(params.elts), (
            f"line {lineno}: SQL 有 {sql.count('?')} 个 `?` 但绑定 {len(params.elts)} 个值")


def test_no_insert_uses_bare_rejected():
    """**类别守卫**: 任何 INSERT 都不得出现裸 `rejected`, **两种形态都要查**:

      ① 写成 SQL **字面量** —— HEAD 的原缺陷形态 `VALUES (?,?,'rejected',?,?)`
      ② 当成**绑定值** —— 有人「改成参数绑定」却绑了裸串

    ⚠ **只查 ② 会漏掉 ①**, 而 ① 恰恰就是本次修复的对象(见 review 发现 ⑤B)。
    ✅ 用 AST 取**折行后**的完整 SQL, 所以跨行拼写也抓得住 —— 原先的正则**形状**守卫抓不住。
    """
    import ast

    bad = []
    for lineno, sql, params in _insert_calls():
        if "'rejected'" in sql:
            bad.append(f"line {lineno}: SQL 里仍有裸字面量 'rejected'")
        for elt in getattr(params, "elts", []):
            if isinstance(elt, ast.Constant) and elt.value == "rejected":
                bad.append(f"line {lineno}: 绑定了裸值 'rejected'")
    assert bad == [], "INSERT 仍会产生裸 rejected: " + "; ".join(bad)


def test_screening_path_binds_a4_constant():
    """`_screening` 拦截必须绑 `ST_REJECT_A4`(与三分映射的「作弊→A4」一致)。"""
    from pathlib import Path

    src = Path("src/agent/factor_researcher.py").read_text(encoding="utf-8")
    i = src.index("【作弊/冗余拦截】")
    assert "ST_REJECT_A4" in src[i - 400:i], "作弊拦截路径未绑定 ST_REJECT_A4"


def test_screening_branch_insert_really_executes(tmp_path, monkeypatch):
    """**把 `run()` 里那条 `_screening` 拦截的 INSERT 真正跑一次**(09-19 补)。

    存在理由: 独立复核明确指出 `_screening` 那条路径「**从未真正执行过**」——
    此前只有 AST 静态核对(元数 + 常量名), 那**不保证 SQL 能跑通、能落库**。
    它藏在 `run()` 内部(需 LLM + 回测器 + 写生产库), 只读红线内跑不到 ⇒ 用桩驱动。

    桩掉**不该测的**部分(`propose` 出题 / `validate` 校验 / `_screening` 判拦截 / 回测器),
    让**测的部分**(`:601` 的 INSERT 与它的参数绑定)原样执行, 落到临时库再读回来。
    ⚠ 全程只碰 `tmp_path` 下的库 —— `DB` 在调用前已被替换, `_init_db`/`connect` 都在调用时读它。
    """
    import sqlite3

    import src.agent.factor_researcher as fr

    class _StubBT:
        def __init__(self, horizon=5, **kwargs):
            # R0b: run() 现在会传 columns=None/sample_every=5（筛查面板）；桩忽略之。
            pass

        def correlation_pairs(self, **kwargs):
            return []

        def default_factor_frame(self):
            import pandas as pd
            return pd.DataFrame()

        def factor_series(self, *a, **k):
            return None

        def release_panel(self):
            pass

    monkeypatch.setattr(fr, "DB", str(tmp_path / "t.db"))
    monkeypatch.setattr(fr, "FactorBacktester", _StubBT)
    monkeypatch.setattr(fr, "propose", lambda n, llm=None, corr_pairs=None: [{"name": "作弊样例"}])
    monkeypatch.setattr(fr, "validate", lambda h: (True, ""))
    monkeypatch.setattr(fr, "_screening", lambda *a, **k: (False, "重复提交"))

    fr.run(1)

    c = sqlite3.connect(tmp_path / "t.db")
    rows = c.execute("SELECT name, status, reject_reason, metrics FROM factor_hypotheses").fetchall()
    c.close()

    assert len(rows) == 1, f"拦截分支未落库, 实际 {len(rows)} 行"
    name, status, reason, metrics = rows[0]
    assert name == "作弊样例"                      # 参数没串位
    assert status == "rejected@res:A4"              # ← 本测试的核心断言
    assert "作弊/冗余拦截" in reason and "重复提交" in reason
    assert metrics is None                          # 拦截不回测 ⇒ 无 metrics


def test_past_results_text_keeps_reason_and_train_stats(tmp_path, monkeypatch):
    """消费侧回归守卫 —— 枚举化最容易在这里造成**静默回归**。

    原实现是 `if st == "rejected" and rr: ... elif m:`:
      ① 精确匹配 ⇒ 枚举化(`rejected@res:*` / `@gen:*`)后**永不命中**;
      ② `elif` 独占 ⇒ 一旦命中, train 统计就被挤掉。
    实测 17 行**全部**同时有 reject_reason 与 metrics ⇒ 改错任何一半都是净损失。
    """
    import json
    import sqlite3

    import src.agent.factor_researcher as fr

    c = sqlite3.connect(tmp_path / "t.db")
    c.execute(_DDL)
    c.execute(
        "INSERT INTO factor_hypotheses (name,factor,params,direction,selection,horizon_days,"
        "rationale,status,reject_reason,metrics) VALUES (?,?,?,?,?,?,?,?,?,?)",
        ("h1", "size", "{}", "high", 0.1, 5, "r", "rejected@res:A1", "train正test负",
         json.dumps({"train": {"excess_per_horizon": 0.012,
                               "ic_mean": 0.03, "excess_t": 2.4}})))
    c.commit()
    c.close()

    monkeypatch.setattr(fr, "DB", str(tmp_path / "t.db"))
    txt = fr._past_results_text()

    assert "被否决: train正test负" in txt, "被否决原因丢失(精确匹配未改成前缀匹配)"
    assert "train超额=" in txt, "train 统计被独占式 elif 挤掉(应改 `if m:` 使其并存)"
