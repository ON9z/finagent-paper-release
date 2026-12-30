# -*- coding: utf-8 -*-
"""mairui 池采集器（`dtgc` 跌停池 / `zbgc` 炸板池）—— 纯逻辑守卫（2026-10-01）。

## 本文件守什么（每条对着一个**已发生过的**失效方向）

| 失效方向 | 用例 |
|---|---|
| ⛔ **`--dry-run` 真写了库**（本仓有过的事故） | `test_dry_run_writes_nothing_and_never_requests` —— ⭐ **双向**：同一套桩下 dry-run 零写入，**且去掉 `--dry-run` 必须真写**（⛔ 否则「零写入」可能是空满足：桩根本没被调用） |
| ⛔ **凭据被打印出来** | `test_url_carries_licence_but_output_never_does` —— URL 必须带 lic（要请求），而**打印用的** `redact_url`/`redact` 不许含它；探针输出用 capsys 逐字复查 |
| ⛔ **`dm` 格式混用 ⇒ 静默 join 不上** | `test_normalize_dm_*`（一手实测：兄弟表 2020-2024 全是 `sh600053` 形状、2026 全 6 位） |
| ⛔ **半采静默落库 / 重复落库** | `test_write_is_idempotent_and_latest_wins`（主键幂等 + REPLACE 语义） |
| ⛔ **配额被烧穿 / 读不到账本当 0** | `test_*quota*`（额度取自 `source_quota.LIMITS`、事前按剩余额度截批、账本损坏 ⇒ 第三态） |
| ⛔ **空池日永远进不了 done ⇒ 每天白烧配额** | `test_404_and_empty_pool_are_recorded_as_known_empty` + 近 7 天不记的反向断言 |
| ⛔ **拼错的 `--dry-run` 静默变成真回补** | `test_cli_rejects_unknown_flag_instead_of_running_for_real` |

## ⚠ 三条纪律

1. **绝不触网**：所有用例都把 `_fetch_date` 换成桩（有一条用例断言「桩一次没被调用」）。
2. **绝不碰生产**：`DB` / `source_quota._QUOTA_FILE` / 兄弟私有账本 / 锁目录 / 空日表
   **全部** monkeypatch 到 `tmp_path`（生产库是 10+ GB 的大库，本仓为写盘出过事故）。
3. **判据要能红**：凡「不许发生 X」的断言，都配一条「若发生 X 就必须被抓到」的对照
   （见 dry-run 与配额截批两条）。
"""
from __future__ import annotations

import sqlite3
import sys
import urllib.error
from datetime import datetime, timedelta
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_ROOT))

import src.utils.source_quota as sq                        # noqa: E402
from src.data.market import limitup_pool_dtgc as DT        # noqa: E402
from src.data.market import limitup_pool_zbgc as ZB        # noqa: E402
from src.data.market import mairui_pool_common as C        # noqa: E402

# ⚠ 交易日历刻意用**很久以前**的日期：`mark_empty` 有「≥7 天才记」的 TTL 判据，
#   用近期日期会让用例随**跑测那天**的日历漂移（本仓规矩：结论不许依赖当天）。
_OLD_DAYS = ("2020-01-02", "2020-01-03", "2020-01-06", "2020-01-07", "2020-01-08")
_WINDOW = dict(start="2020-01-01", end="2020-12-31")
_FAKE_LIC = "FAKEKEY12345"          # ⛔ 绝不是真凭据；只用来断言「它没被打印」


@pytest.fixture(autouse=True)
def _isolate(tmp_path, monkeypatch):
    """把所有落点指到 tmp（生产：库 / 两个账本 / 锁目录 / 空日表 一律不碰）。"""
    db = tmp_path / "market.db"
    con = sqlite3.connect(str(db))
    con.execute("CREATE TABLE index_daily (date TEXT)")
    con.executemany("INSERT INTO index_daily VALUES (?)", [(d,) for d in _OLD_DAYS])
    con.commit()
    con.close()
    monkeypatch.setattr(C, "DB", str(db))
    monkeypatch.setattr(C, "QUOTA_FILE", str(tmp_path / "sibling_private_quota.json"))
    monkeypatch.setattr(C, "_EMPTY_FILE_TMPL", str(tmp_path / ".mairui_{pool}_empty.json"))
    monkeypatch.setattr(C, "LOCK_DIR", str(tmp_path / "locks"))
    monkeypatch.setattr(sq, "_QUOTA_FILE", str(tmp_path / "source_quota.json"))
    return tmp_path


def _rows_in(table: str) -> int:
    con = sqlite3.connect(C.DB)
    try:
        if con.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
                       (table,)).fetchone() is None:
            return -1                      # ⚠ 表不存在 ⇒ -1（⛔ 不用 0 冒充「存在但空」）
        return con.execute("SELECT COUNT(*) FROM %s" % table).fetchone()[0]
    finally:
        con.close()


def _http_404() -> urllib.error.HTTPError:
    return urllib.error.HTTPError("https://x/", 404, "Not Found", {}, None)


def _http_429() -> urllib.error.HTTPError:
    return urllib.error.HTTPError("https://x/", 429, "Too Many Requests", {}, None)


# ── ① URL / 凭据不外泄 ───────────────────────────────────────────────────────

def test_url_carries_licence_but_output_helpers_never_do():
    url = C.build_url("dtgc", "2026-09-30", _FAKE_LIC)
    assert url == "https://api.mairuiapi.com/hslt/dtgc/2026-09-30/" + _FAKE_LIC
    assert C.build_url("zbgc", "2026-09-30", _FAKE_LIC) != url, "两个池的 URL 必须不同"

    red = C.redact_url("dtgc", "2026-09-30")
    assert _FAKE_LIC not in red and "dtgc" in red and "2026-09-30" in red, \
        "可打印的 URL 必须保留池名+日期（否则日志没用）但**不许**含凭据"

    assert C.redact("boom %s tail" % _FAKE_LIC, _FAKE_LIC) == "boom <已隐藏> tail"
    # ⚠ 反向：过短的「凭据」不做全局替换（否则会把正常文本打碎）
    assert C.redact("abc", "abc") == "abc"


# ── ② dm 归一（一手实测的跨年格式变化）──────────────────────────────────────

@pytest.mark.parametrize("raw,exp", [
    ("sh600053", "600053"),     # ⭐ 2020-2024 的真实形状（库里兄弟表实测）
    ("SZ000001", "000001"),
    ("bj430047", "430047"),
    ("600053", "600053"),       # ⭐ 2026 的真实形状
    ("600053.SH", "600053"),    # 防御性兼容（其它源的习惯）
    ("  300750  ", "300750"),
    ("", None),
    (None, None),
    ("WEIRD", "WEIRD"),         # ⚠ 认不出 ⇒ 原样（⛔ 不丢数据、⛔ 不猜）
])
def test_normalize_dm(raw, exp):
    assert C.normalize_dm(raw) == exp


# ── ③ 时间归一（源端跨年格式变化）────────────────────────────────────────────

@pytest.mark.parametrize("raw,exp", [
    ("10:22:15", "102215"),     # ⚠ 09-19 记录里的老形状
    ("09:25:00", "092500"),
    ("094945", "094945"),       # ⚠ 09-19 记录里的新形状
    ("92500", "092500"),        # 少一位 ⇒ 左补零
    ("", None),
    (None, None),
    ("已停牌", "已停牌"),        # 认不出 ⇒ 原样
])
def test_normalize_hhmmss(raw, exp):
    assert C.normalize_hhmmss(raw) == exp


# ── ④ payload 解析（跳坏行 / 内去重 / 缺列出声）─────────────────────────────

def test_parse_payload_normalizes_skips_and_reports():
    payload = [
        {"dm": "sh600053", "mc": "甲", "zj": "1.0", "lbt": "10:22:15", "lbc": "3", "zbc": 1},
        {"dm": "600053", "mc": "甲重复", "zj": 2.0},           # 同内重复 dm ⇒ 保留首次
        {"mc": "没有代码"},                                     # 坏行
        "不是 dict",                                            # 坏行
        {"dm": "000001", "mc": "乙", "zj": None, "NEWKEY": 7},  # 有未登记的键
    ]
    rows, diag = C.parse_payload(DT.SPEC, payload)
    assert [r["dm"] for r in rows] == ["600053", "000001"], "dm 必须归一且同内去重(保留首次)"
    assert rows[0]["mc"] == "甲", "重复 dm 保留了后一条 ⇒ 去重判据反了"
    assert rows[0]["lbt"] == "102215" and rows[0]["lbc"] == 3
    assert rows[0]["zj"] == 1.0 and rows[1]["zj"] is None
    assert diag["n_raw"] == 5 and diag["n_rows"] == 2
    assert diag["n_bad"] == 2, "非 dict / 无 dm 的行必须被计数"
    assert diag["n_dup"] == 1
    assert diag["dm_normalized"] == 1 and diag["time_normalized"] == 1
    assert diag["extra_keys"] == ["NEWKEY"]
    assert "pe" in diag["missing_cols"], "整列缺失必须被报出来(字段表是抄来的, 会腐烂)"


def test_parse_payload_non_list_is_none():
    assert C.parse_payload(DT.SPEC, {"code": 1}) == (None, None)
    assert C.parse_payload(DT.SPEC, [])[0] == []


# ── ⑤ 建表语句 × 字段表不许漂 ────────────────────────────────────────────────

@pytest.mark.parametrize("spec", [DT.SPEC, ZB.SPEC])
def test_ddl_and_insert_match_the_field_table(spec):
    sql = C.insert_sql(spec)
    for col in ("trade_date",) + spec.columns + ("collected_at",):
        assert col in spec.ddl, "DDL 里漏了列 %s（手写 DDL 与字段表已漂）" % col
        assert col in sql
    assert sql.count("?") == len(spec.columns) + 2
    assert spec.table in spec.ddl and spec.table in sql


# ── ⑥ 落库幂等（主键 + REPLACE）──────────────────────────────────────────────

def test_write_is_idempotent_and_latest_wins():
    r1 = [{"dm": "600053", "mc": "A", "zj": 1.0}, {"dm": "000001", "mc": "B", "zj": 2.0}]
    assert C._write(DT.SPEC, "2020-01-02", r1) == 2
    assert C._write(DT.SPEC, "2020-01-02", r1) == 2      # 重采同一日 ⇒ 不增行
    assert _rows_in(DT.SPEC.table) == 2, "重复落库长出了重复行 ⇒ 主键/REPLACE 坏了"

    C._write(DT.SPEC, "2020-01-02", [{"dm": "600053", "mc": "A2", "zj": 9.0}])
    assert _rows_in(DT.SPEC.table) == 2, "同键再写不该新增行"
    con = sqlite3.connect(C.DB)
    try:
        assert con.execute("SELECT mc, zj FROM limitup_pool_dtgc WHERE dm='600053'"
                           ).fetchone() == ("A2", 9.0), "后一次没覆盖前一次(REPLACE 语义)"
    finally:
        con.close()
    # ⚠ 空行不写（兄弟采集器同款: 空结果不伪造）
    assert C._write(DT.SPEC, "2020-01-03", []) == 0
    assert _rows_in(DT.SPEC.table) == 2


def test_two_pools_write_to_two_tables():
    C._write(DT.SPEC, "2020-01-02", [{"dm": "600053", "zj": 1.0}])
    C._write(ZB.SPEC, "2020-01-02", [{"dm": "600053", "zbc": 5}])
    assert _rows_in(DT.SPEC.table) == 1 and _rows_in(ZB.SPEC.table) == 1


# ── ⑦ 配额：额度取自 LIMITS、事前截批、账本损坏 ⇒ 第三态 ────────────────────

def test_limit_comes_from_source_quota_not_a_local_constant(monkeypatch):
    monkeypatch.setitem(sq.LIMITS, "mairui", 7)      # ⭐ 改额度只改那一个地方
    assert C.quota_state()["limit"] == 7
    sq.bump("mairui", n=6)
    calls = []
    monkeypatch.setattr(C, "_fetch_date", lambda *a: (calls.append(a[1]), [{"dm": "600053"}])[1])
    res = DT.update(**_WINDOW)
    assert len(calls) == 1, "只剩 1 次额度却采了 %d 个日期 ⇒ 事前截批没生效" % len(calls)
    assert res["fetched"] == 1


def test_batch_is_truncated_to_the_remaining_budget(monkeypatch):
    remaining = sq.LIMITS["mairui"] - 2
    sq.bump("mairui", n=remaining)
    calls = []
    monkeypatch.setattr(C, "_fetch_date", lambda *a: (calls.append(a[1]), [{"dm": "600053"}])[1])
    res = DT.update(**_WINDOW)
    assert len(calls) == 2 and res["fetched"] == 2, "没有把批次截到当日剩余额度"


def test_quota_exhausted_refuses_without_any_request(monkeypatch):
    sq.bump("mairui", n=sq.LIMITS["mairui"])
    calls = []
    monkeypatch.setattr(C, "_fetch_date", lambda *a: calls.append(a) or [{"dm": "600053"}])
    res = DT.update(**_WINDOW)
    assert res == {"skipped": "quota_exhausted", "used": sq.LIMITS["mairui"]}
    assert calls == [], "额度已满却还是发了请求"


def test_private_sibling_ledger_is_added_to_the_estimate(tmp_path):
    """⚠ 兄弟采集器不走 source_quota ⇒ 只读它那个私有账本并**相加**（相加才是下界）。"""
    Path(C.QUOTA_FILE).write_text(
        '{"%s": 400}' % datetime.now().strftime("%Y-%m-%d"), encoding="utf-8")
    qs = C.quota_state()
    assert (qs["canonical"], qs["private"], qs["used"]) == (0, 400, 400)


def test_every_request_is_counted_even_when_it_fails(monkeypatch):
    monkeypatch.setattr(C, "_fetch_date", lambda *a: (_ for _ in ()).throw(_http_429()))
    DT.update(**_WINDOW)
    assert sq.used("mairui") == 1, "429 那一次也占了额度 ⇒ 必须照样 +1（且只 +1: 出错即停）"


def test_corrupt_canonical_ledger_is_third_state_not_fail_open(monkeypatch, capsys):
    """⭐ 本仓 `C-1` 裁决：账本**读不到** ⇒ 不采集 + 告警 + `needs_human`。

    ⚠ 判据取**类别**：「读不到」与「今天真的是 0」**不能同值** —— 后者（文件不存在 = 首次运行）
    必须照采，见 `test_dry_run_...` 的**正向对照**（那里账本文件不存在，采集正常发生）。
    """
    Path(sq._QUOTA_FILE).write_text("{ 这不是 JSON", encoding="utf-8")
    calls = []
    monkeypatch.setattr(C, "_fetch_date", lambda *a: calls.append(a) or [{"dm": "600053"}])
    rc = DT.main(["--start", "2020-01-01", "--end", "2020-12-31"])
    out = capsys.readouterr().out
    assert rc == 0
    assert calls == [], "账本读不出却照常采集了(= fail-open ⇒ 烧穿配额)"
    assert "needs_human" in out and "第三态" in out
    assert _rows_in(DT.SPEC.table) == -1, "第三态下连表都不该建"


# ── ⑧ 404 / 空池 ⇒ 已知空日（省配额）；近 7 天不记 ───────────────────────────

def test_404_and_empty_pool_are_recorded_as_known_empty(monkeypatch, capsys):
    monkeypatch.setattr(C, "_fetch_date", lambda *a: (_ for _ in ()).throw(_http_404()))
    DT.update(**_WINDOW)
    assert C.known_empty("dtgc") == set(_OLD_DAYS), "老日期的 404 必须被记下(否则每天白烧配额)"
    assert "[404]" in capsys.readouterr().out

    # 第二次跑：这些日期**一次请求都不该发**
    calls = []
    monkeypatch.setattr(C, "_fetch_date", lambda *a: calls.append(a[1]) or [])
    res = DT.update(**_WINDOW)
    assert calls == [] and res["fetched"] == 0
    assert "已知源端无数据" in capsys.readouterr().out

    # ⚠ 另一个池的空日表必须**分开**（dtgc 的 404 不能替 zbgc 免配额）
    assert C.known_empty("zbgc") == set()

    # 反向：显式重试开关必须能绕过跳过表
    monkeypatch.setattr(C, "_fetch_date", lambda *a: calls.append(a[1]) or [])
    DT.update(retry_known_empty=True, **_WINDOW)
    assert len(calls) == len(_OLD_DAYS)


def test_recent_empty_pool_is_not_recorded_but_old_one_is(monkeypatch, capsys):
    """⚠ TTL 判据：近 7 天的空**可能是源还没发布** ⇒ 不记（下次照常重试）。"""
    fresh = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")
    con = sqlite3.connect(C.DB)
    con.execute("INSERT INTO index_daily VALUES (?)", (fresh,))
    con.commit()
    con.close()
    monkeypatch.setattr(C, "_fetch_date", lambda *a: [])          # 200 + 空数组
    res = DT.update(start="2020-01-01", end=datetime.now().strftime("%Y-%m-%d"))
    assert res["empty"] == len(_OLD_DAYS) + 1
    assert fresh not in C.known_empty("dtgc"), "近期空日被记成『已知空』⇒ 源发布晚了就永久丢数据"
    assert C.known_empty("dtgc") == set(_OLD_DAYS), "老日期的空池必须被记下"
    assert "[空池]" in capsys.readouterr().out


# ── ⑨ ⭐ dry-run 的惰性（本仓有过「dry-run 真写了库」的事故）───────────────

def test_dry_run_writes_nothing_and_never_requests(monkeypatch, capsys):
    """⭐ 判据双向：dry-run 零副作用，**且**同一套桩在非 dry-run 下必须真写。

    ⛔ 若只测前半句，桩没被调用/日期集为空都会让断言**空满足**（本仓专门记过这个形状）。
    """
    db = Path(C.DB)
    before = db.read_bytes()
    calls = []
    monkeypatch.setattr(C, "_fetch_date", lambda *a: calls.append(a) or [{"dm": "600053"}])

    rc = DT.main(["--dry-run", "--start", "2020-01-01", "--end", "2020-12-31"])
    out = capsys.readouterr().out
    assert rc == 0
    assert calls == [], "dry-run 竟然发了 HTTP 请求"
    assert db.read_bytes() == before, "dry-run 动了库文件"
    assert _rows_in(DT.SPEC.table) == -1, "dry-run 建了表（DDL 也是写）"
    assert not Path(C.lock_path()).exists(), "dry-run 建了锁文件（拿锁 = 写）"
    assert not Path(sq._QUOTA_FILE).exists(), "dry-run 记了配额"
    assert not Path(C.empty_file("dtgc")).exists(), "dry-run 写了空日表"
    assert "'dry_run': True" in out and "'wrote': 0" in out and "'requests': 0" in out
    assert "干跑" in out

    # ⭐ 正向对照：同一套桩、去掉 --dry-run ⇒ 必须真写 5 行
    rc2 = DT.main(["--start", "2020-01-01", "--end", "2020-12-31"])
    assert rc2 == 0
    assert len(calls) == len(_OLD_DAYS), "正向对照一个请求都没发 ⇒ 上面那条『零写入』是空满足"
    assert _rows_in(DT.SPEC.table) == len(_OLD_DAYS)
    assert db.read_bytes() != before
    assert sq.used("mairui") == len(_OLD_DAYS)


def test_dry_run_does_not_create_a_missing_database_table(monkeypatch):
    """⚠ 直接打引擎：`dry_run=True` 时 `_fetched_dates` **不许**为了查询而先 `CREATE TABLE`。"""
    monkeypatch.setattr(C, "_fetch_date", lambda *a: pytest.fail("dry-run 发了请求"))
    res = C.update(DT.SPEC, dry_run=True, **_WINDOW)
    assert res["planned"] == len(_OLD_DAYS) and res["wrote"] == 0 and res["requests"] == 0
    assert _rows_in(DT.SPEC.table) == -1


# ── ⑩ 探针：1 次请求、不写库、不泄露凭据 ───────────────────────────────────

def test_probe_is_read_only_and_never_prints_the_licence(monkeypatch, capsys):
    monkeypatch.setattr(C, "_load_lic", lambda: _FAKE_LIC)
    payload = [{"dm": "sh600053", "mc": "甲", "zj": "1.0", "lbt": "10:22:15", "pe": None}]
    monkeypatch.setattr(C, "_fetch_date", lambda spec, d, lic: payload)
    res = DT.probe("2020-01-02")
    out = capsys.readouterr().out

    assert res["probe"] == "ok" and res["n"] == 1 and res["verified"] is True
    assert _FAKE_LIC not in out, "⛔ 凭据出现在输出里了"
    assert "<已隐藏>" in out
    assert "sh600053" in out, "探针必须如实报出 dm 的原始形状（归一前后都给人看）"
    assert "pe" in res["missing_cols"], "整列未出现必须报出来"
    assert sq.used("mairui") == 1, "探针也是 1 次请求 ⇒ 必须照实记账"
    assert _rows_in(DT.SPEC.table) == -1, "探针⛔ 绝不写库"


def test_probe_reports_http_failure_without_writing(monkeypatch, capsys):
    monkeypatch.setattr(C, "_load_lic", lambda: _FAKE_LIC)
    monkeypatch.setattr(C, "_fetch_date", lambda *a: (_ for _ in ()).throw(_http_404()))
    res = DT.probe("2020-01-02")
    assert res == {"probe": "http_404", "date": "2020-01-02", "verified": False}
    assert "404" in capsys.readouterr().out
    assert _rows_in(DT.SPEC.table) == -1


# ── ⑪ CLI：拼错的开关不许静默变成真回补 ────────────────────────────────────

@pytest.mark.parametrize("argv", [
    ["--dryrun"],                       # ⛔ 兄弟采集器会**静默忽略**它 ⇒ 变成一次真回补
    ["--dry-run", "--limit", "0"],      # ⛔ 「0=全量」不是本参数的语义
    ["--days", "0"],
    ["--probe", "--dry-run"],           # 两个相反的意图
    ["--start"],                        # 缺值
])
def test_cli_rejects_bad_usage_without_touching_anything(argv, monkeypatch, capsys):
    monkeypatch.setattr(C, "_fetch_date", lambda *a: pytest.fail("用法错误却发了请求"))
    assert DT.main(argv) == 2
    assert _rows_in(DT.SPEC.table) == -1
    assert "[用法]" in capsys.readouterr().out


def test_cli_default_run_is_incremental_and_resumable(monkeypatch, capsys):
    """第二遍跑同一个窗口 ⇒ 0 新行（幂等），且把池名/表名打进日志。"""
    monkeypatch.setattr(C, "_fetch_date", lambda *a: [{"dm": "600053", "zj": 1.0}])
    assert DT.main(["--start", "2020-01-01", "--end", "2020-12-31"]) == 0
    capsys.readouterr()
    assert DT.main(["--start", "2020-01-01", "--end", "2020-12-31"]) == 0
    out = capsys.readouterr().out
    assert "'fetched': 0" in out and "无待采日期" in out
    assert _rows_in(DT.SPEC.table) == len(_OLD_DAYS)


def test_both_pool_modules_are_wired_to_the_same_engine():
    """⭐ 两个端点模块只提供**端点差异**（池名/表/DDL/字段），引擎只有一份。"""
    assert DT.SPEC.pool == "dtgc" and ZB.SPEC.pool == "zbgc"
    assert DT.SPEC.table == "limitup_pool_dtgc" and ZB.SPEC.table == "limitup_pool_zbgc"
    assert DT.SPEC.ddl != ZB.SPEC.ddl
    assert "zj" in DT.SPEC.columns and "zj" not in ZB.SPEC.columns, \
        "zbgc 不给封单资金(09-19 取证) —— 若哪天有了, 这条会红, 提醒去复核端点"
    assert DT.update.__module__ == "src.data.market.limitup_pool_dtgc"
    assert ZB.update.__module__ == "src.data.market.limitup_pool_zbgc"


def test_missing_licence_is_a_clean_exit_not_a_traceback(monkeypatch, capsys):
    """⛔ 缺凭据 ⇒ rc=3 + 一句人话（⛔ 不甩 traceback），且**未发出任何请求**。"""
    def _boom():
        raise C.MissingLicence("缺少 MAIRUI_LICENCE(见 .env 的**键名**)")
    monkeypatch.setattr(C, "_load_lic", _boom)
    monkeypatch.setattr(C, "_fetch_date", lambda *a: pytest.fail("缺凭据却发了请求"))
    rc = DT.main(["--start", "2020-01-01", "--end", "2020-12-31"])
    out = capsys.readouterr().out
    assert rc == 3 and "no_licence" in out and "needs_human" in out
    assert _rows_in(DT.SPEC.table) == -1
    assert sq.used("mairui") == 0, "缺凭据时⛔ 不该动配额账本"
    # 探针那条路同样干净
    assert DT.main(["--probe", "2020-01-02"]) == 3


def test_modules_are_runnable_as_scripts_not_only_via_dash_m(tmp_path):
    """⭐ 两种拉起方式都要能用：`python -m src.data.market.x` **和** `python src/data/market/x.py`。

    ⚠ 判据用 `--bogus`：它在 `parse_args` 就退出（rc=2），**不读库、不发请求**
    ⇒ 本用例因此完全不碰生产库（本仓规矩：测试不许碰 10.85GB 生产库）。
    若模块顶部的 sys.path 修补被删掉，这里会变成 rc=1 + `No module named 'src'`。
    """
    import subprocess
    for mod in ("limitup_pool_dtgc", "limitup_pool_zbgc"):
        p = _ROOT / "src" / "data" / "market" / ("%s.py" % mod)
        r = subprocess.run([sys.executable, "-X", "utf8", str(p), "--bogus"],
                           capture_output=True, text=True, encoding="utf-8", cwd=str(tmp_path), timeout=120)
        assert r.returncode == 2, "直接当脚本跑失败(rc=%s)：%s" % (r.returncode, r.stderr[-300:])
        assert "[用法]" in r.stdout


def test_dtgc_field_table_matches_the_live_probe_baseline():
    """⭐ 钉住 **2026-10-01 一手 `--probe` 实测**的 dtgc 键集（`dtgc/2026-09-30`, HTTP 200, n=9）。

    ⚠ 这条红了的正确反应**不是**改测试，而是**再探一次端点**、看形状是不是真的变了
    （09-19 的字段表就漏了 `hy` —— 那次是靠 `[核对] 未登记的键=['hy']` 抓出来的）。
    """
    probed = {"dm", "mc", "p", "zf", "cje", "lt", "zsz", "pe", "hs", "lbc", "lbt",
              "zj", "fba", "zbc", "hy"}
    assert set(DT.SPEC.columns) == probed, (
        "dtgc 字段表与实测基线不一致：差集=%s。请重跑 "
        "`python -X utf8 -m src.data.market.limitup_pool_dtgc --probe` 后按实测更新。"
        % (set(DT.SPEC.columns) ^ probed))


def test_zbgc_field_table_matches_the_live_probe_baseline():
    """⭐ 钉住 **2026-10-01 一手 `--probe` 实测**的 zbgc 键集（`zbgc/2026-09-30`, n=12）。

    ⚠ 那次探针是**第一次**复核这张表（09-19 那份清单是抄来的）⇒ 它当场抓出**两个漏登记的键**：
    `hy`(行业) 与 `zdf`(涨跌幅) ⇒ ⭐ 处置 = **补 `hy`**（不可从已落数据重建、且兄弟表 `dtgc` 早就在存它），
    ⛔ **不补 `zdf`**（同一 payload 里 `zf` 就是当日涨跌幅，实测二者都 ≈5.58% ⇒ 可无损推导 ⇒ 按准则丢弃）。

    ⚠ 这条红了的正确反应：**再探一次端点**，⛔ 不是改这个集合去迎合代码。
    """
    probed_now_stored = {"dm", "mc", "p", "ztp", "zf", "cje", "lt", "zsz",
                         "hs", "zs", "tj", "fbt", "zbc", "hy"}
    assert set(ZB.SPEC.columns) == probed_now_stored, (
        "zbgc 字段表与实测基线不一致：差集=%s。重跑 "
        "`python -X utf8 -m src.data.market.limitup_pool_zbgc --probe` 后按实测更新。"
        % (set(ZB.SPEC.columns) ^ probed_now_stored))
    # ⭐ 反向：那个**有意丢弃**的键不许被顺手补进来（补了就等于存了一份可推导的冗余）
    assert "zdf" not in ZB.SPEC.columns, \
        "zdf 已按「可无损推导」丢弃（zf 即当日涨跌幅）⇒ ⛔ 别加回来，除非 zf 的口径被证伪"


# ── ⑧ `--refetch`（2026-10-01 新增）：关掉幂等跳过 = 危险动作 ⇒ 必须有界 ──────

def test_refetch_without_explicit_range_is_a_usage_error(capsys):
    """⭐⭐ **裸跑 `--refetch` 必须被拒**（rc=2），而**给了区间必须放行**。

    ⚠ 为什么这条要紧：「跳过已采日期」是这套采集器的**核心安全装置**（稳态 1 请求/交易日）；
    `--refetch` 关掉的正是它 ⇒ ⭐ 一旦能裸跑，它等于「把整个历史重烧一遍」
    （单池 ≈ 1,636 个交易日 ≈ 3.3 天配额，且 429 后当日不可续）。
    ⭐ 形状 = **两个方向都断言**（⛔ 只断言「拒」的话，一个把正常用法也拦死的闸也会绿）。
    """
    for argv in (["--refetch"], ["--refetch", "--start", "2020-01-01"],
                 ["--refetch", "--end", "2020-12-31"]):
        rc = ZB.main(argv)
        out = capsys.readouterr().out
        assert rc == 2, "裸跑/半区间的 --refetch 竟然放行了：argv=%s" % argv
        assert "必须" in out and "--start" in out, "拒绝时要给出可执行的用法处方"
    # ⭐ 反向：完整区间 + --dry-run ⇒ 必须 rc=0（⛔ 不许被这道用法闸拦死）
    rc_ok = ZB.main(["--refetch", "--start", "2020-01-01", "--end", "2020-12-31", "--dry-run"])
    assert rc_ok == 0, "给了 --start/--end 的正常 --refetch 被误拦（rc=%s）" % rc_ok


def test_refetch_makes_already_fetched_dates_candidates_again(monkeypatch):
    """⭐ `refetch=True` 的唯一语义 = **已采日期重新进候选**（⛔ 不是别的）。

    ⚠ 双向：同一区间下 `refetch=False` 得 0 候选、`refetch=True` 得全部
    ⇒ ⭐ 两条一起断言，才证明这个开关**只改了那一件事**（本仓：单向断言看不见「放松」）。
    """
    monkeypatch.setattr(C, "_trading_days", lambda s, e, db=None: list(_OLD_DAYS))
    monkeypatch.setattr(C, "_fetched_dates", lambda spec, db=None: set(_OLD_DAYS))   # 全部已采
    monkeypatch.setattr(C, "known_empty", lambda pool: set())
    a = C.plan(ZB.SPEC, **_WINDOW)
    b = C.plan(ZB.SPEC, **_WINDOW, refetch=True)
    assert a["candidates"] == [] and a["planned"] == [], "默认必须跳过已采日期（幂等）"
    assert b["candidates"] == list(_OLD_DAYS), "refetch=True 必须把已采日期放回候选"
    assert b["refetch"] is True and a["refetch"] is False


# ── ⑨ 加列迁移（2026-10-01）：`CREATE TABLE IF NOT EXISTS` **不会**给旧表加列 ──

def test_add_missing_columns_is_additive_idempotent_and_reported():
    """⭐⭐ 守「扩列之后历史表**真的**拿到了那一列」—— 这正是 `hy` 差点静默漏掉的地方。

    ⚠ 失效方向（⚠ 我写这段时差点造出来）：`spec` 里加了列，而落库那句
    `CREATE TABLE IF NOT EXISTS` 对**已存在**的表什么都不做 ⇒ ⛔ 新列**永远不会出现在旧表上**，
    而 `insert_sql` 又会把新列名写进 INSERT ⇒ 直接 `no such column`，
    或者更坏：我**以为**补好了（⭐ 本仓最贵的那类：报告成功但没做事）。

    ⭐ 三条判据：① 只**新增**（⛔ 不删/不改既有列）② **说出了**加了什么 ③ 幂等（列已齐 ⇒ 不再报）。
    """
    con = sqlite3.connect(":memory:")
    con.execute("CREATE TABLE t (trade_date TEXT, dm TEXT, old_col REAL)")
    spec = C.PoolSpec(pool="zbgc", table="t", label="X",
                      ddl="CREATE TABLE IF NOT EXISTS t (trade_date TEXT, dm TEXT, old_col REAL)",
                      serves="test",
                      fields=(("dm", "text"), ("old_col", "float"), ("hy", "text")))
    added = C._add_missing_columns(con, spec)
    cols = [r[1] for r in con.execute("PRAGMA table_info(t)")]
    # ⚠ 期望两条：`hy` 是新声明的列，而 `collected_at` 本表没有但 insert 一定要写它
    #   （⚠ 真表由 spec.ddl 建，本就有它 ⇒ 这一条只在「手工老表」上才出现）
    assert added == ["hy", "collected_at"], "应新增 hy 与 collected_at，实测 %s" % added
    assert "old_col" in cols, "⛔ 既有列不许被删"
    assert cols.count("old_col") == 1, "⛔ 既有列不许被改/复制"
    assert C._add_missing_columns(con, spec) == [], \
        "幂等性被破坏：列已齐时不该再报「新增」（否则每次落库都喊一次，人会开始无视它）"
    con.close()

