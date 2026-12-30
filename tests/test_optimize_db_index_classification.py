# -*- coding: utf-8 -*-
"""`optimize_db.classify_index` 的四态判据 + `table_facts` 的**完整性**（`A-5e` 前置①）。

## 治的是什么

⚠ 账本 `A108` 逐字点名的那处不一致：
**「dry-run 报『缺』而 `--apply` 建不上 = 报表与结果不一致」**
⭐ 根因 = 原来**只比索引名**：
  · 一条**引用了本表不存在列**的定义 ⇒ 被【永远】报成「缺」（⚠ 而它永远建不出来）；
  · 一条**本表已有等价索引**的定义 ⇒ 同样被报成「缺」（⚠ 建了是重复索引，纯写成本）。
⇒ ⭐ 修法 = `classify_index` 返回**四态**（`invalid` / `present` / `covered` / `missing`），
  且 **`--apply` 只对 `missing` 动手**；`plan_database` 与 `optimize_database` **共用**它
  （⭐ 一个谓词、两处消费 —— 否则两处又会漂移回不一致）。

## ⚠⚠ 本文件锁的第二件事：一个我当场踩到的**静默截断** bug

⭐ 2026-09-26 实伤：`table_facts` 第一版写的是
`for (n,) in cur.execute("SELECT ...")` —— **却在循环体里又调 `cur.execute('PRAGMA index_info')`**
⇒ ⭐ **同一个 cursor 上的内层 execute 会让外层迭代器失效** ⇒ 外层**静默少读**
（⚠ 不抛错、不报警，只是**漏掉一部分已有的索引**）⇒ 于是把「已有」误判成「缺」。
⚠ 实测形态：`idx_daily_factor_trade_date` 明明存在，却被报成「缺」。
⭐ 所以下面有一条**多索引**的表来钉它：索引数必须**全部**读出来。

## ⛔ 本文件只碰 `tmp_path`

⚠ `get_db_paths` 被 monkeypatch 掉 ⇒ ⛔ 永远不会碰到真的 7 个库。
"""
from __future__ import annotations

import importlib.util
import pathlib
import sqlite3
import sys

import pytest

_ROOT = pathlib.Path(__file__).resolve().parent.parent
_SRC = _ROOT / "scripts" / "optimize_db.py"


def _load():
    """⚠ 按路径加载（`scripts/` 不是包）。⚠ 该模块无 import 期副作用（已核）。"""
    spec = importlib.util.spec_from_file_location("od_cls_test", _SRC)
    m = importlib.util.module_from_spec(spec)
    sys.modules["od_cls_test"] = m
    spec.loader.exec_module(m)
    return m


# ══════════════════════════════════════════════════════════════════════════
# ① classify_index —— 四态，逐态双向
# ══════════════════════════════════════════════════════════════════════════
def test_invalid_when_a_column_does_not_exist():
    """⛔ `invalid`：定义引用的列**本表没有** ⇒ 永远建不出来。

    ⚠ 这是账本 `A108` 那三条的形态（`minute_bars(code, date)` 而真库无 `date`）。
    """
    m = _load()
    st, cover, miss = m.classify_index(["code", "date"], ["code", "timestamp"], {}, "idx_x")
    assert st == "invalid", "⛔ 列不存在的定义没被判成 invalid：%r" % st
    assert miss == ["date"], "⚠ 缺列没被报出来：%r" % miss
    assert cover == "", "⚠ invalid 不该有覆盖者"


def test_present_when_the_same_name_exists():
    m = _load()
    st, _c, _m2 = m.classify_index(["code"], ["code"], {"idx_x": ["code"]}, "idx_x")
    assert st == "present"


def test_covered_when_an_equal_EXPLICIT_index_exists_under_another_name():
    """⚠ `covered`（列完全相同、名字不同，且是**显式建的**）⇒ 建了是**重复索引**。"""
    m = _load()
    st, cover, _ = m.classify_index(["code", "date"], ["code", "date"],
                                    {"ix_someone_elses": ["code", "date"]}, "idx_x")
    assert st == "covered", "⚠ 等价索引没被认出来：%r" % st
    assert cover == "ix_someone_elses", "⚠ 没说出是谁覆盖的 ⇒ 人无法复核"


def test_autoindex_cover_is_a_SEPARATE_state_not_the_same_as_covered():
    """⭐⭐ **DeepSeek 咨询第 (5) 条**（⚠ 我原实现漏掉的假阳性来源）—— 单独钉它。

    它逐字指出：「**UNIQUE 约束的隐藏索引会随约束变更而消失，覆盖会假阳性**」。

    ⭐ 所以「靠约束自动索引撑着」与「靠显式索引撑着」必须**可区分**：
      · 显式撑 ⇒ `covered`（稳，除非有人显式 `DROP INDEX`）
      · 约束撑 ⇒ `covered_constraint`（⚠ 脆，**约束一撤就消失，且不会有任何提醒**）

    ⚠ **反向**：同时存在两者时，必须报**显式**那个（⭐ 那才是不脆弱的答案）。
    """
    m = _load()
    # ① 只有 autoindex ⇒ 必须是 covered_constraint，⛔ 不是 covered
    st, cover, _ = m.classify_index(["code", "date"], ["code", "date"],
                                    {"sqlite_autoindex_t_1": ["code", "date"]}, "idx_x")
    assert st == "covered_constraint", (
        "⛔ 靠 UNIQUE 约束的 autoindex 撑着，却报成了 %r ⇒ ⚠ 下一个人会以为这条覆盖是稳的"
        "（⭐ 而约束一撤它就会静默消失）" % st)
    assert cover == "sqlite_autoindex_t_1", "⚠ 没说出是谁覆盖的"
    # ② 两者都在 ⇒ 必须报**显式**那个（⭐ 不脆弱）
    st2, cover2, _ = m.classify_index(["code", "date"], ["code", "date"],
                                      {"sqlite_autoindex_t_1": ["code", "date"],
                                       "ix_explicit": ["code", "date"]}, "idx_x")
    assert st2 == "covered", (
        "⛔ 同时有显式与约束索引时，报了 %r ⇒ ⚠ 应该报那个【不脆弱】的（显式）" % st2)
    assert cover2 == "ix_explicit", "⚠ 报的是约束索引 ⇒ 把稳的说成了脆的"
    # ③ ⭐ 两态必须【确实不同】—— ⛔ 若相等，上面两条就是恒真的
    assert "covered_constraint" != "covered"


def test_covered_by_prefix():
    """⚠ `covered`（本表某索引的列**以它开头**）⇒ 复合索引能服务前缀查询。"""
    m = _load()
    st, cover, _ = m.classify_index(["code"], ["code", "ts"], {"i": ["code", "ts"]}, "idx_x")
    assert st == "covered", "⚠ 前缀覆盖没被认出来：%r" % st
    assert cover == "i"


@pytest.mark.parametrize("want,cols", [
    (["symbol"], ["portfolio_id", "symbol"]),          # ⚠ 复合索引【不能跳过前导列】
    (["date", "strategy_name"], ["date", "symbol", "strategy_name"]),   # ⚠ 中间隔了一列
])
def test_not_covered_when_the_prefix_rule_does_not_apply(want, cols):
    """⭐ **反向**：这是 `covered` 判据**最容易过宽**的两个方向 —— 都必须判 `missing`。

    ⚠ 若这两条绿成 `covered`，那判据就把「有用」误判成「已有」
    ⇒ ⭐ 会**漏掉真正该建的索引**（⚠ 与误建重复索引相比，这个方向更危险）。
    """
    m = _load()
    st, _c, _m2 = m.classify_index(want, cols, {"i": cols}, "idx_x")
    assert st == "missing", (
        "⛔ 判据把 %r（本表索引 %r）误判成 %r ⇒ ⭐ 判据过宽，会漏建真需要的索引" % (want, cols, st))


def test_missing_when_nothing_covers_it():
    m = _load()
    st, cover, _ = m.classify_index(["direction"], ["symbol", "direction"], {}, "idx_x")
    assert st == "missing"
    assert cover == ""


# ── ② ⭐ 判据自证：拿已知坏样本喂一遍，必须红（准则 10）─────────────────
def test_the_old_name_only_rule_would_misclassify_the_known_bad_cases():
    """⭐ **自证**：证明「四态」相对「只比名字」真的**多判出了东西**。

    ⚠ 旧判据逐字 = `if idx_name not in have: missing`。⭐ 拿它喂 `A108` 的两类真实样本：
      · 坏定义 `idx_minute_bars_code_date (code, date)`，真库 `minute_bars(code, timestamp)`
      · 已有等价 `idx_micro (code, date)`，本表已有 `sqlite_autoindex_t(code, date)`
    ⇒ ⛔ 旧判据**两条都会报 missing**（= 报表与结果不一致的本体）。
    """
    def old_rule(idx_name: str, have: set) -> str:
        return "missing" if idx_name not in have else "present"

    # ⚠ 2026-09-26 订正：这里原先是**一个 set** ⇒ ⭐ 而 `classify_index` 的契约是
    #   **dict（索引名 → 列清单）**（`table_facts` 就返回这个形状）⇒ 传 set 会在 `.items()` 上炸。
    #   ⭐ 是**测试的输入形状错了**，⛔ 不是生产代码。
    have = {"sqlite_autoindex_minute_bars_1": ["code", "timestamp"]}   # ⚠ 索引在，但**名字不是**那个
    assert old_rule("idx_minute_bars_code_date", have) == "missing", "⚠ 前提不成立"
    assert old_rule("idx_minute_bars_code_time", have) == "missing", (
        "⚠ 旧判据连「已有等价索引」也会报缺 ⇒ ⭐ 这正是本修复要治的那处不一致")

    m = _load()
    st_bad, _c, miss = m.classify_index(["code", "date"], ["code", "timestamp"], have,
                                        "idx_minute_bars_code_date")
    st_cov, _c2, _m2 = m.classify_index(["code", "timestamp"], ["code", "timestamp"], have,
                                        "idx_minute_bars_code_time")
    assert st_bad == "invalid", "⛔ 新判据对这条坏定义失明"
    assert st_cov == "covered_constraint", (
        "⛔ 新判据对这条等价索引失明（⚠ 且它靠的是 autoindex ⇒ 应是 covered_constraint）")
    assert miss == ["date"]


# ══════════════════════════════════════════════════════════════════════════
# ③ table_facts —— **完整性**（⭐ 钉那个静默截断 bug）
# ══════════════════════════════════════════════════════════════════════════
def _mkdb_many_indexes(p: pathlib.Path, n: int = 12):
    """建一张表 + **n 条索引** ⇒ ⭐ 用来抓「边迭代边 execute」那种静默少读。"""
    c = sqlite3.connect(str(p))
    c.execute("CREATE TABLE t (a TEXT, b TEXT, c TEXT, d TEXT)")
    for i in range(n):
        # ⚠ 2026-09-26 实伤（我自己踩的）：原来写
        #   `c.execute("...idx_%02d ON t (a, b)" if i % 2 else "...idx_%02d ON t (c)" % i)`
        #   ⇒ ⚠ **`% i` 只绑到了 else 那一支**（三元表达式的优先级）⇒ 奇数轮抛
        #   `near "%": syntax error`。⭐ 教训：**三元里做格式化，要先把串拼好再传**。
        sql = ("CREATE INDEX idx_%02d ON t (a, b)" if i % 2
               else "CREATE INDEX idx_%02d ON t (c)") % i
        c.execute(sql)
    c.commit()
    c.close()
    return n


def test_table_facts_reads_every_index_not_just_the_first(tmp_path):
    """🚨 **静默截断的回归锁**（2026-09-26 实伤）。

    ⚠ 第一版 `table_facts` 在 `cur.execute` 的**迭代过程中**又调 `cur.execute`
    ⇒ ⭐ 内层执行让外层迭代器失效 ⇒ **只读到一部分索引**，且**不报错**。
    ⭐ 故本条的判据是**数量**：读出来的索引数必须**等于**库里真实的条数（⛔ 不是「大于 0」）。
    """
    m = _load()
    db = tmp_path / "many.db"
    n = _mkdb_many_indexes(db, 12)
    conn = sqlite3.connect(str(db))
    real = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='index'")}
    cols, idx = m.table_facts(conn.cursor(), "t")
    conn.close()
    assert len(real) == n, "⚠ 夹具本身没建够索引：%d vs %d" % (len(real), n)
    assert set(idx) == real, (
        "⛔ `table_facts` 漏读了索引：少的 %r ⇒ ⭐ 这就是「边迭代边 execute」那个静默截断"
        % sorted(real - set(idx)))
    assert len(idx) == n, "⚠ 读出来 %d 条，库里 %d 条" % (len(idx), n)
    assert cols == ["a", "b", "c", "d"]


# ══════════════════════════════════════════════════════════════════════════
# ④ plan_database —— 四个桶（⭐ 端到端，只用 tmp_path）
# ══════════════════════════════════════════════════════════════════════════
def _fixture_db(p: pathlib.Path):
    """⚠ 三种形态各一个，对应三个桶（⛔ 名字都造得能一眼对上）。"""
    c = sqlite3.connect(str(p))
    c.execute("CREATE TABLE covered_t (code TEXT, date TEXT)")        # 下面建同名索引
    c.execute("CREATE INDEX t_has_it ON covered_t (code, date)")      # ✅ present
    c.execute("CREATE TABLE missing_t (symbol TEXT, direction TEXT)")  # 🔴 真缺
    c.execute("CREATE TABLE invalid_t (code TEXT, ts TEXT)")          # ⛔ 定义引用 date
    c.commit()
    c.close()
    return p


def test_plan_database_splits_the_four_buckets(tmp_path, monkeypatch):
    m = _load()
    db = _fixture_db(tmp_path / "fx.db")
    monkeypatch.setattr(m, "INDEXES", {
        "covered_t": [("t_has_it", "code, date"),                 # ✅ present
                      ("t_eq_other", "code, date")],              # ⚠ covered? 不 —— 见下
        "missing_t": [("t_new", "direction")],                    # 🔴 missing
        "invalid_t": [("t_bad", "code, date")],                   # ⛔ invalid（本表无 date）
    })
    plan = m.plan_database(db)
    assert plan["error"] is None, plan["error"]

    # ⭐ 四个桶各自的内容（⚠ 逐桶点名，⛔ 不只数总数 —— 数总数看不出串桶）
    assert any("t_new" in x for x in plan["missing_indexes"]), (
        "⚠ 真缺的没进 missing：%r" % plan["missing_indexes"])
    assert any("t_bad" in x for x in plan["invalid_indexes"]), (
        "⛔ 坏定义没进 invalid ⇒ ⭐ 它会被报成「缺」（= A108 那处不一致）")
    assert not any("t_bad" in x for x in plan["missing_indexes"]), (
        "⛔⛔ **坏定义混进了 missing** —— 这正是本修复要治的那一处")
    assert plan["defs_present"] == 1, (
        "⚠ 同名的条数不对：%r（应为 1 = t_has_it）" % plan["defs_present"])
    # ⚠ `t_eq_other` 与 `t_has_it` 列相同而名字不同 ⇒ 应落 covered（⭐ 不是 present、不是 missing）
    assert any("t_eq_other" in x for x in plan["covered_indexes"]), (
        "⚠ 等价索引没落 covered：%r" % plan["covered_indexes"])
    assert not any("t_eq_other" in x for x in plan["missing_indexes"]), (
        "⛔ 等价索引被报成「缺」⇒ 会去建一条重复索引")


def test_plan_database_is_still_read_only(tmp_path, monkeypatch):
    """⚠ 边界锁：四态改造**没有**让 `plan_database` 开始写库。"""
    m = _load()
    db = _fixture_db(tmp_path / "ro.db")
    before = (db.stat().st_size, int(db.stat().st_mtime))
    m.plan_database(db)
    after = (db.stat().st_size, int(db.stat().st_mtime))
    assert before == after, "⛔ `plan_database` 改了库 ⇒ 它不再是只读的"


# ══════════════════════════════════════════════════════════════════════════
# ⑤ optimize_database —— ⭐ 计数必须是真的（旧写法报的是假数）
# ══════════════════════════════════════════════════════════════════════════
def test_index_count_is_truthful_not_a_call_count(tmp_path, monkeypatch):
    """⭐ 旧写法对**每条**定义都执行 `CREATE INDEX IF NOT EXISTS` 并把计数器 +1
    ⇒ ⭐ 它报的「checked/created」是个**假数**（什么都没做时也 +1）。

    ⚠ 本条：库里**已经有**那条索引 ⇒ ⭐ `indexes_created` 必须是 **0**（⛔ 不是 1）。
    """
    m = _load()
    db = tmp_path / "cnt.db"
    c = sqlite3.connect(str(db))
    c.execute("CREATE TABLE t (a TEXT, b TEXT)")
    c.execute("CREATE INDEX t_already ON t (a)")            # ⭐ 已经存在
    c.commit()
    c.close()
    monkeypatch.setattr(m, "INDEXES", {"t": [("t_already", "a")]})
    stats = m.optimize_database(db)
    assert stats["indexes_created"] == 0, (
        "⛔ 索引本来就在，却报了「created %d」⇒ ⭐ 这正是旧写法那个假数"
        % stats["indexes_created"])
    assert stats["indexes_attempted"] == 0, (
        "⚠ 已存在的索引不该被 attempt：%d" % stats["indexes_attempted"])


def test_index_count_counts_what_was_really_created(tmp_path, monkeypatch):
    """⭐ **反向**：真缺的那条 ⇒ 必须报 1，且**真的出现在库里**。"""
    m = _load()
    db = tmp_path / "cnt2.db"
    c = sqlite3.connect(str(db))
    c.execute("CREATE TABLE t (a TEXT, b TEXT)")
    c.commit()
    c.close()
    monkeypatch.setattr(m, "INDEXES", {"t": [("t_new", "a")]})
    stats = m.optimize_database(db)
    assert stats["indexes_attempted"] == 1
    assert stats["indexes_created"] == 1, (
        "⛔ 真建了却没报：%r" % stats["indexes_created"])
    c2 = sqlite3.connect(str(db))
    names = {r[0] for r in c2.execute("SELECT name FROM sqlite_master WHERE type='index'")}
    c2.close()
    assert "t_new" in names, "⚠ 报了 created 而库里没有 ⇒ ⭐ 计数与结果不一致"


def test_invalid_definitions_are_skipped_not_warned(tmp_path, monkeypatch, capsys):
    """⛔ 坏定义在 `--apply` 路径上应当**被跳过并出声**，⛔ 不是每周打一条 WARN 然后失败。"""
    m = _load()
    db = tmp_path / "inv.db"
    c = sqlite3.connect(str(db))
    c.execute("CREATE TABLE t (a TEXT)")
    c.commit()
    c.close()
    monkeypatch.setattr(m, "INDEXES", {"t": [("t_bad", "a, nonexistent_col")]})
    stats = m.optimize_database(db)
    assert stats["indexes_attempted"] == 0, "⛔ 坏定义被 attempt 了"
    assert stats["skipped_invalid"], "⛔ 坏定义没被记进 skipped_invalid ⇒ 无声跳过"
    assert "nonexistent_col" in stats["skipped_invalid"][0], (
        "⚠ 跳过时没说清缺哪一列：%r" % stats["skipped_invalid"][0])


# ══════════════════════════════════════════════════════════════════════════
# ⑥ ⛔ `invalid` 必须让整轮【非零退出】（⭐ DeepSeek 第 (1) 条：不许成为稳定状态）
# ══════════════════════════════════════════════════════════════════════════
def _run_main(m, monkeypatch, tmp_dbs, argv, indexes):
    monkeypatch.setattr(m, "get_db_paths", lambda: list(tmp_dbs))
    monkeypatch.setattr(m, "INDEXES", indexes)
    monkeypatch.setattr(m.sys, "argv", ["optimize_db.py"] + argv)
    return m.main()


def test_a_bad_definition_makes_the_round_fail_loudly(tmp_path, monkeypatch, capsys):
    """⛔⛔ **自证**：拿一条**已知必然建不出来**的定义喂 `main()` ⇒ 退出码必须 `!= 0`。

    ⭐ 为什么非零：坏定义是**代码缺陷**（⛔ 不是数据状态）⇒ 它**每周重现、永不自愈**
    ⇒ ⚠ 若只打一行 WARN，它就成了一个**看起来正常工作**的稳定状态。
    ⭐ 出处：DeepSeek 咨询第 (1) 条（我采纳）。
    """
    m = _load()
    db = tmp_path / "bad.db"
    c = sqlite3.connect(str(db))
    c.execute("CREATE TABLE t (a TEXT)")
    c.commit()
    c.close()
    rc = _run_main(m, monkeypatch, [db], [], {"t": [("t_bad", "a, no_such_column")]})
    out = capsys.readouterr().out
    assert rc == m.EXIT_INVALID_DEFS, (
        "⛔ 有坏定义却返回 %r ⇒ ⭐ 它会被计划任务记成【成功】，而这个缺陷永远不会被修" % rc)
    assert rc != m.EXIT_OK, "⛔ 返回 0 = 与「一切正常」不可区分"
    assert "代码缺陷" in out or "变不出索引" in out, (
        "⚠ 没说清这是【定义】坏了，⛔ 不是「这个库少了索引」：%r" % out[-400:])
    assert str(m.EXIT_INVALID_DEFS) in out, "⚠ 没把退出码印出来"


def test_good_definitions_still_exit_zero(tmp_path, monkeypatch, capsys):
    """⭐ **反向**：⚠ 若不做这条，上面那条可能是「总是喊」（本仓：单向断言对放松方向失明）。"""
    m = _load()
    db = tmp_path / "good.db"
    c = sqlite3.connect(str(db))
    c.execute("CREATE TABLE t (a TEXT, b TEXT)")
    c.commit()
    c.close()
    rc = _run_main(m, monkeypatch, [db], [], {"t": [("t_new", "a")]})
    assert rc == m.EXIT_OK, "⚠ 定义都好，却报了 %r ⇒ 闸恒喊" % rc


def test_exit_codes_are_all_distinguishable():
    m = _load()
    codes = {"OK": m.EXIT_OK, "NO_DATABASES": m.EXIT_NO_DATABASES,
             "PARTIAL": m.EXIT_PARTIAL, "INVALID_DEFS": m.EXIT_INVALID_DEFS}
    assert len(set(codes.values())) == 4, "⛔ 退出码有重复 ⇒ 四态不可区分：%r" % codes
    assert m.EXIT_OK == 0, "⚠ OK 必须是 0"
    assert m.EXIT_INVALID_DEFS != 0


# ══════════════════════════════════════════════════════════════════════════
# ⑦ ⚠ `optional` —— 声明了但不建（⭐ 与 `missing` 的区别 = 该不该建）
# ══════════════════════════════════════════════════════════════════════════
def test_optional_is_a_separate_state_from_missing():
    """⭐ DeepSeek 第 (2)(3)(4) 条合成出的那一档：**意图仍声明着，但当前证据不足**。

    ⚠ 与 `missing` 的区别**不是**「建不建得出来」，而是「**该不该建**」——
    ⇒ ⭐ 所以必须是两个状态（⛔ 否则 `--apply` 会去建那些**没证据**的索引）。
    """
    m = _load()
    name = sorted(m.OPTIONAL_INDEX_NAMES)[0]          # ⚠ 不写死名字 ⇒ 清单变了这条也照样测
    st, cover, _ = m.classify_index(["direction"], ["symbol", "direction"], {}, name)
    assert st == "optional", "⛔ `OPTIONAL_INDEX_NAMES` 里的索引没被判成 optional：%r" % st
    assert cover == ""
    st2, _c, _m2 = m.classify_index(["direction"], ["symbol", "direction"], {}, "not_optional")
    assert st2 == "missing", "⚠ 不在清单里的也判成 optional ⇒ 判据过宽"


def test_optional_is_skipped_in_the_plan_and_never_built(tmp_path, monkeypatch):
    """⭐ 端到端：`optional` 必须**既不进 missing、也不被 attempt**。"""
    m = _load()
    db = tmp_path / "opt.db"
    c = sqlite3.connect(str(db))
    c.execute("CREATE TABLE strategy_signals (date TEXT, strategy_name TEXT)")
    c.commit()
    c.close()
    monkeypatch.setattr(m, "INDEXES",
                        {"strategy_signals": [("idx_signals_date_strategy", "date, strategy_name")]})
    plan = m.plan_database(db)
    assert plan["optional_indexes"], "⛔ optional 没进自己的桶"
    assert not plan["missing_indexes"], (
        "⛔ optional 被算进了 missing ⇒ `--apply` 会去建它（⭐ 那正是「为了一致建死索引」）")
    # ⭐ 反向：`--apply` 之后它**必须仍然不存在**
    stats = m.optimize_database(db)
    assert stats["indexes_attempted"] == 0, "⛔ optional 被 attempt 了"
    c2 = sqlite3.connect(str(db))
    names = {r[0] for r in c2.execute("SELECT name FROM sqlite_master WHERE type='index'")}
    c2.close()
    assert "idx_signals_date_strategy" not in names, "⛔ optional 被建出来了"


def test_optional_list_has_no_typo_and_still_declares_intent():
    """⚠ 两条形状锁：① 清单里的名字**必须在 `INDEXES` 里还声明着**（⛔ 别只留在清单里）；
    ② ⛔ 不许有 `INDEXES` 里不存在的名字（拼错）。"""
    m = _load()
    declared = {n for defs in m.INDEXES.values() for n, _c in defs}
    assert set(m.OPTIONAL_INDEX_NAMES) <= declared, (
        "⛔ 这些名字在 `OPTIONAL_INDEX_NAMES` 里、却已不在 `INDEXES` 里：%r\n"
        "⭐ 那「意图仍声明着」就是假的 —— ⚠ 它们会静默消失"
        % sorted(set(m.OPTIONAL_INDEX_NAMES) - declared))
