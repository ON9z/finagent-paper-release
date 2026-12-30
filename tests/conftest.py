"""Pytest fixtures for FinAgent tests."""

import os
import tempfile
from datetime import date, datetime
from pathlib import Path

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker


@pytest.fixture(scope="session")
def test_db_path():
    """Create a temporary database for testing."""
    tmp = tempfile.mktemp(suffix=".db")
    yield tmp
    # Cleanup
    if os.path.exists(tmp):
        os.unlink(tmp)


@pytest.fixture(scope="session")
def engine(test_db_path):
    """Create test database engine."""
    engine = create_engine(f"sqlite:///{test_db_path}", echo=False)

    @event.listens_for(engine, "connect")
    def set_pragma(dbapi_conn, record):
        cursor = dbapi_conn.cursor()
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    from src.data.storage.models import Base
    Base.metadata.create_all(bind=engine)

    yield engine

    Base.metadata.drop_all(bind=engine)
    engine.dispose()


@pytest.fixture
def session(engine):
    """Create test database session."""
    SessionLocal = sessionmaker(bind=engine)
    session = SessionLocal()
    yield session
    session.rollback()
    session.close()


@pytest.fixture
def sample_dates():
    """Provide common test dates."""
    return {
        "today": date.today(),
        "yesterday": date(2026, 7, 24),  # A Friday
        "monday": date(2026, 7, 20),
    }


@pytest.fixture
def sample_stocks():
    """Provide sample stock data."""
    return [
        {"code": "000001", "name": "平安银行", "market": "SZ", "industry_sw_l1": "银行"},
        {"code": "600519", "name": "贵州茅台", "market": "SH", "industry_sw_l1": "食品饮料"},
        {"code": "000858", "name": "五粮液", "market": "SZ", "industry_sw_l1": "食品饮料"},
        {"code": "300750", "name": "宁德时代", "market": "SZ", "industry_sw_l1": "电力设备"},
    ]


# ── 全局守卫：测试不得在 tmp 留下大体积残留（2026-09-20） ─────────────────────
# **为什么放在 conftest（全局）而不只放在出事的那个测试里**：
#   一条教训若只写在单个文件的 docstring 里，**只有读那个文件的人看得到** ——
#   与 `work-style-alarm-inside-writer`（告警写在写者内部 = 写者没起来时也静默）是**同族病**。
#
# **实伤（2026-09-20）**：`tests/test_add_observation.py` 第一版在 fixture 里拷了**生产库**
#   （`fr.DB` 就是 `market_data.db`，**10.85 GB**）⇒ 每跑一次测试写 10.85 GB ⇒
#   几次把 **C 盘写到 0 字节**（`OSError: [Errno 28]`，事后实测回收 **82 GB**，
#   其中 `pytest-of-<USER>` **66 GB**），并让 pytest 自身崩在 `sessionfinish`。
#
# ⚠ **而 `tests/test_backup_space_and_vacuum.py` 的 fixture docstring 早就写着同一个坑**
#   （「测试绝不能碰真文件…第一版真的去拷了 11.6 GB」）—— **我没看就重犯了。**
#   ⇒ 这正是「教训写在局部 = 没写」的证据，故本条放在**每次 pytest 都会跑**的地方。
_TMP_FOOTPRINT_LIMIT_MB = 300


def _dir_mb(p: Path) -> float:
    if not p.exists():
        return 0.0
    return sum(f.stat().st_size for f in p.rglob("*") if f.is_file()) / 1024 / 1024


@pytest.fixture(scope="session", autouse=True)
def _guard_tmp_footprint(tmp_path_factory):
    """session 级：测完检查**本次 session** 的 pytest tmp 体积，超限 ⇒ **响亮失败**。

    上限 300 MB —— 正常测试的临时产物应在几 MB 级；拷一次 `market_data.db`(10.85 GB) 立刻炸。
    **守「类别」（测试不许写大文件）而非某个写法。**
    """
    base = tmp_path_factory.getbasetemp()          # .../pytest-of-<user>/pytest-<N>
    before = _dir_mb(base)
    yield
    after = _dir_mb(base)
    if after > _TMP_FOOTPRINT_LIMIT_MB:
        raise AssertionError(
            f"pytest tmp 体积 {after:.0f} MB 超上限 {_TMP_FOOTPRINT_LIMIT_MB} MB"
            f"（测前 {before:.0f} MB）⇒ **有测试在往 tmp 写大文件**。\n"
            f"⚠ 测试**绝不能碰生产数据**：用空库 `_init_db()` 建表，"
            f"**不要** `sqlite3.backup()` / `shutil.copy2()` 真库。\n"
            f"（实伤：2026-09-20 拷 `market_data.db` 10.85 GB/次 ⇒ C 盘被写满。）")



@pytest.fixture(autouse=True)
def _isolate_briefing_forward_risk_stamp(tmp_path, monkeypatch):
    """⛔ 全套范围内把简报的「前向风险戳」重定向到临时路径。

    ⚠ **起因（2026-09-26 我自己的实伤）**：`#159` 给 `generate_morning_briefing` 加了
      「内容变了才发」的判据 ⇒ ⭐ 它会**落一个戳文件**；⚠ 而当时**已经有别的测试**
      （`test_morning_briefing_rejects_truncated_body.py`）会调这个函数
      ⇒ ⭐ **全套一跑就往【真数据目录】写了一个 `briefing-forward-risk.json`**。
    ⭐ 那个戳是**副作用**、与业务无关 ⇒ **测试里必须隔离**；
    而把这条放在 `conftest` 的 autouse 里，是**唯一能覆盖全套**的位置
    （⛔ 不能只在我自己那个测试里 patch —— 别人的测试一样会写）。

    ⚠ 为什么不用环境变量：`FORWARD_RISK_STAMP` 是**导入期**从 env 算出来的
    ⇒ ⚠ 之后再设 env **改不动它** ⇒ 只能 monkeypatch 那个**模块级常量**
    （⭐ 它之所以能被 patch，正是因为当初没把它写进函数体 —— 见 `#159` 的注释）。
    """
    from src.agent import briefing
    monkeypatch.setattr(briefing, "FORWARD_RISK_STAMP",
                        str(tmp_path / "briefing-forward-risk.json"))
    # ⚠⭐ 2026-09-26 **同一形状的第二例**：`freshness_sentinel.FAILSET_STATE`
    #   也是「模块常量指向真实目录」⇒ 测试一跑就会写真 `logs/`。
    #   ⭐ 这两例说明的是**一类**，不是两件偶发：⛔ 「模块级常量 + 真路径 + 测试不隔离」
    #   ⇒ ⭐ 放 conftest autouse 是唯一能覆盖全套的位置。
    # ⚠⚠ **我第一版这里做错了，值得记**：我用 importlib **自己又加载了一份**哨兵模块
    #   去 patch —— ⭐ 而 `tests/test_freshness_sentinel.py` 是把它注册进
    #   `sys.modules["freshness_sentinel"]` 的（见该文件 `:20-25`）
    #   ⇒ ⛔ **我 patch 的对象 ≠ 被测的对象** ⇒ 隔离形同虚设，
    #   全套照样往真 `logs/` 写（我实测：删掉后重跑，它**又出现了**）。
    #   ⭐ 正确做法 = patch **那个被测的实例**（`sys.modules` 里的那个）。
    import sys as _sys
    _fsm = _sys.modules.get("freshness_sentinel")
    if _fsm is not None and hasattr(_fsm, "FAILSET_STATE"):
        monkeypatch.setattr(_fsm, "FAILSET_STATE",
                            str(tmp_path / "freshness_last_fails.json"))
    yield


# ═══════════════════════════════════════════════════════════════════════════
# ⭐⭐⭐ 2026-09-28：**「运行期写了生产库」的闸**（⚠ 上面那一类的【第三例】）
#
# ⭐ 为什么加它（⚠ 出处是一份事故文档，⛔ 不是我猜的）：
#   `docs/incident-20260926-prod-write-by-selftest.md` 逐字记着一次事故 ——
#   我拿 `git show HEAD:` 的**原版**脚本当「已知坏样本」跑，而**原版把库路径硬编码在
#   函数体内** ⇒ monkeypatch 无效 ⇒ ⭐ **它连的是生产库并跑了 3 次**（凭空加钱）✓
#   ⭐ 事故文档 §4 逐字：「**差别不在我当次多小心，而在【那个脚本怎么持有路径】**」·
#     ⭐「**验证只需一条命令**：`grep -n "sqlite3.connect" <那个脚本>` —— **我没跑**」✓
#   ⚠ 而 §4 还点了**放大因素**：「harness … **没有断言『脚本实际连到哪』**
#     ⇒ 两个库的数并存，界面看起来「正常」，把真实写入完全遮住」✓
#
# ⭐ 本闸守的**恰好就是那一句**：**断言「测试运行期没有任何一次【写】到生产库路径」** ✓
#
# ⚠⚠ 为什么是「**写**」而⛔ 不是「**连接**」（⚠ 这条是**实测逼出来的**，不是设计偏好）：
#   ⭐ 我先量了「测试里提到生产库路径」⇒ **51 个文件**，⚠ 而且**多数是合法地读它**
#   （🌰 只读核真实数据分布）⇒ ⛔ **把「连接」当判据 = 判据太宽** ⇒ 会**误红** ✓
#   ⇒ ⭐ 而 `64` 那次事故的危险恰恰是「**那个脚本【写】了**」⇒ ✅ **判据取【写入】** ✓
#
# ⚠ 与姊妹闸的分工（⛔ 不重复）：
#   · `tests/test_no_import_time_db_writes.py` = 守【**导入期**】的写入（静态）
#   · ⭐ **本闸 = 守【运行期】的写入**（动态）—— ⚠ 那正是它的缺口 ✓
#
# ⚠ 位置：`conftest` 的 **session autouse** ⇒ ⭐ 照本项目自己的话「**唯一能覆盖全套的位置**」✓
# ⚠ 形状：**透明包装**（⛔ 不改行为，只记录）⇒ 出问题时**只报不改**（⛔ 不自动回滚）✓
# ═══════════════════════════════════════════════════════════════════════════

# ⭐⭐ 生产库的判据 = **「在数据目录下」∧「文件名是那几个真库」** —— ⚠ **两个条件都要** ✓
#
# ⚠⚠ 为什么**不是**只写 `("FinAgentData",)`（⭐ 我第一版就是这么写的，它当场误报了）：
#   本会话第一次跑全套时，本闸报 `<EXCLUDED_DATA_ROOT>\cache\cache.db ⇒ total_changes=6` ——
#   ⭐ 而那是 `src/utils/sqlite_cache.py` 的**缓存库**（其目录见 `src/utils/cache.py:144`），
#   ⚠ **写它本身就是它的测试在做的事**（`tests/test_sqlite_cache_evict_keeps_the_right_amount.py`）
#   ⇒ ⭐ **那是「设计如此」，⛔ 不是事故** ✓
#   ⇒ ✅ 所以按本仓那条「**收紧要减掉已知坏值**」收窄：**数据目录下的缓存不算生产库** ✓
PROD_DB_DIR_MARKERS = ("FinAgentData",)
# ⭐ 真正的生产库（⚠ 来自 `CLAUDE.md` 与 `src/agent/memory.py:200`，⛔ 不是猜的）
PROD_DB_NAMES = ("market_data.db", "minute_bars.db", "agent_memory.db")


def _is_prod_db(path_repr: str) -> bool:
    """⭐ **两个条件都要**：在数据目录下 **且** 文件名是那三个真库之一 ✓"""
    low = path_repr.replace("/", "\\").lower()
    in_dir = any(m.lower() in low for m in PROD_DB_DIR_MARKERS)
    named = any(("\\" + n) in low or low.endswith(n) for n in PROD_DB_NAMES)
    return in_dir and named


def _prod_db_writes(seen) -> list:
    """⭐ **纯函数**：从 `[(path, conn)]` 里挑出「**写**了生产库」的那些（⚠ 只读它，⛔ 不改）。

    ⚠ 抽成模块级函数**是为了可喂靶** —— ⚠ 会话级 fixture 的断言在**会话结束**才跑，
    ⛔ 那样自证测试就没法在进程内验证它会不会红 ✓
    ⭐ 判据 = **`_is_prod_db(路径)`** ∧ **`total_changes > 0`**（⚠ 只读⇒不算）✓
    """
    out = []
    for path_repr, conn in seen:
        if not _is_prod_db(path_repr):
            continue
        try:
            n = conn.total_changes
        except Exception:                                   # noqa: BLE001
            continue            # ⚠ 连接已关 ⇒ 读不到 ⇒ ⛔ 不据此下结论 ✓
        if n:
            out.append((path_repr, n))
    return out


@pytest.fixture(scope="session", autouse=True)
def _no_runtime_writes_to_prod_db():
    """⭐ 运行期**写**生产库 ⇒ 全套结束时**报出来**（⚠ 报而不改：⛔ 不自动回滚）✓

    ⚠ 只读的部分**不算**（⭐ 本仓大量测试合法地读生产库）⇒ 判据取 `total_changes > 0` ✓
    """
    import sqlite3

    real_connect = sqlite3.connect
    seen: list = []

    def spy(database, *args, **kwargs):
        conn = real_connect(database, *args, **kwargs)
        # ⚠ 只记 (路径字符串, 连接对象)；⛔ 不读任何数据
        try:
            seen.append((str(database), conn))
        except Exception:                                   # noqa: BLE001
            pass
        return conn

    sqlite3.connect = spy
    try:
        yield
    finally:
        sqlite3.connect = real_connect

    bad = _prod_db_writes(seen)
    assert not bad, (
        "⛔⛔ **测试运行期写了生产库**（⚠ 这是一次事故的形状，见 "
        "`docs/incident-20260926-prod-write-by-selftest.md`）：\n  "
        + "\n  ".join("%s ⇒ total_changes=%d" % (p, n) for p, n in bad)
        + "\n⇒ ⭐ 处置：⑴ 先**停手**，别继续跑；⑵ 把那个写入路径隔离到 `tmp_path`"
          "（⚠ 若被测脚本把库路径**硬编码在函数体内** ⇒ patch 无效 ⇒ ⭐ 参见 "
          "`work-style-patch-the-tested-object`）；⑶ ⛔ **不要**靠本闸去回滚 —— "
          "回滚生产库须用户点名 ✓\n"
        "⚠ 本闸**只报不改**：它不会替你撤销任何写入 ✓")
