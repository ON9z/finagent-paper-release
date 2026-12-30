"""检查是否有进程正在拉取日线数据。"""
import argparse, sqlite3, time
from datetime import datetime
from pathlib import Path

ap = argparse.ArgumentParser(description="检查是否有进程正在拉取日线数据。")
ap.add_argument("--date", default=None,
                help="要检查的交易日 (YYYY-MM-DD)，默认 = stock_daily 的最新日期。"
                     "⚠ 存在的理由：标记目录是【硬编码】的 ⇒ 不给这个参数，本判据就【喂不了靶】；"
                     "而在生产标记目录里造标记会触发写者自己的守卫 (src/cli/app.py:91) ⇒ "
                     "喂靶不得改生产。")
ap.add_argument("--dir", default=None,
                help="标记目录，默认 <EXCLUDED_DATA_ROOT>。"
                     "⚠ 存在的理由：反向分支（「退役前提不成立」）**只能在有 09-09 之后标记的目录里**"
                     "被喂到；不给这个参数，那条分支就永远测不到 = 又一次「新守卫从未在已知坏样本上红过」。")
args = ap.parse_args()

_DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
# ⭐⭐ 2026-09-27（账本 `122`）：**主连接改成【只读】** —— 本脚本的语义是**只读检查**，
#   所以它【不该】持有一个可写句柄（⚠ 残余风险：将来谁往里加一句写语句，它会**静默真写生产库**）。
#   ⚠ 形状来自 2026-09-27 的 DeepSeek 咨询（已抽象化落盘），⭐ 它给的顺序是
#     **「更窄等价物 > 静态闸 > 注释」**：⭐ 这里三件都做了 ——
#     ① **更窄**：本连接 `mode=ro` ⇒ **写不进去**（⛔ 不是靠自觉）；
#     ② 唯一需要可写的那一处（下面「数据库是否被锁」的探针，⚠ 只读连接**测不出写锁**）
#        ⇒ ⭐ **单独建、单独关，缩到 3 行**；
#     ③ **静态闸**：`tests/test_check_fetch_status_is_readonly.py` 断言本文件**不出现任何写语句**。
c = sqlite3.connect("file:%s?mode=ro" % _DB.replace("\\", "/"), uri=True)

# 1. stock_daily 最新数据状态
latest_date = c.execute("SELECT MAX(date), COUNT(*) FROM stock_daily WHERE close>0").fetchone()
print(f"日线最新日期: {latest_date[0]}，共 {latest_date[1]:,} 行")

# 各日期分布
dates = c.execute(
    "SELECT date, COUNT(*) FROM stock_daily WHERE close>0 "
    "GROUP BY date ORDER BY date DESC LIMIT 5"
).fetchall()
print("\n最近5个日期:")
for d, cnt in dates:
    print(f"  {d}: {cnt:,} 行")

# 2. 检查是否有 pipeline 标记文件
#
# ⚠ 2026-09-24 修（仪表指针卡在 0，已卡 40 天）：
#   写者 `src/cli/app.py:90` 写的是 `.pipeline_done_{dt}_{_session}`（`_session ∈ {pre, post}`），
#   而这里原来读的是 `.pipeline_done_{date}`（**无时段后缀**）。
#   实测：磁盘上 43 个标记里，**最后一个无后缀的是 2026-08-14**；08-17 起全部带 `_pre`/`_post`
#   ⇒ 自 08-15 起 `marker.exists()` **恒为 False** —— 包括流水线正常跑的日子。
# ⚠ 且**分两档报**：`pre` 与 `post` 是**两件不同的事**（盘前跑过 ≠ 盘后跑过），
#   合成一个布尔就把"盘前跑了、盘后没跑"这条信息丢掉了（同族：口径混用不标注）。
MARKER_DIR = Path(r"<EXCLUDED_DATA_ROOT>")

# ⚠ 本检查的**主语已于 2026-09-09 退役**：
#   写者 `src/cli/app.py:90` 是 `schedule run-daily` 的 dedup 标记；拉起它的三个计划任务
#   （`FinAgent_PreMarket` / `PostMarket` / `NightLearn`）于 **09-09 被用户拍板 `Disable-ScheduledTask`**
#   ⇒ 标记**不再产生**。依据：记忆 `finagent-dual-scheduler-stale-briefing`（原文含「`run-daily` CLI 就此退役」）。
#   ⚠ 措辞只说到「计划任务已禁 ⇒ 标记不再产生」—— ⛔ **不断言"职责已迁移完成"**
#   （那依赖 web_server evening 事件里那两段真在跑，**未核**）。措辞强度 = 证据强度。
#
# ⛔ 不要把「已退役」写成一个**常量断言** —— 那又是一条永不失效的否定式事实（准则24）。
#   ⇒ 本判据**派生**该结论，并且**必须带反向分支**：一旦又出现 09-09 之后的标记
#   ⇒ 报「⚠ 退役前提不成立」（准则05：单向断言对【放松】方向失明）。
RETIRED_SINCE = "2026-09-09"


def session_markers(day: str, base: Path = MARKER_DIR) -> tuple[list[str], list[str]]:
    """返回 `(存在的时段, 缺失的时段)`。判据只认**两个具名时段**，不做"任一"猜测。

    喂靶安全：只读，不创建/删除任何文件。
    """
    have, miss = [], []
    for s in ("pre", "post"):
        (have if (base / f".pipeline_done_{day}_{s}").exists() else miss).append(s)
    return have, miss


def markers_after(day_exclusive: str, base: Path = MARKER_DIR) -> list[str]:
    """返回**严格晚于** `day_exclusive` 的所有标记文件名（已排序）。只读。

    这是反向分支的判据：它替「已退役」这个常量断言**证伪**。
    """
    out = []
    for p in base.glob(".pipeline_done_*"):
        d = p.name[len(".pipeline_done_"):].split("_")[0]   # 去掉 _pre/_post
        if len(d) == 10 and d > day_exclusive:              # YYYY-MM-DD
            out.append(p.name)
    return sorted(out)


_day = args.date or latest_date[0]
_base = Path(args.dir) if args.dir else MARKER_DIR
_have, _miss = session_markers(_day, _base)
print(f"\nPipeline标记 [{_day}]  (dir={_base})")

if _have:
    print(f"  已跑完 {'/'.join(_have)}")
    print(f"  pre={'存在' if 'pre' in _have else '缺'}  post={'存在' if 'post' in _have else '缺'}")
else:
    _after = markers_after(RETIRED_SINCE, _base)
    if _after:
        print(f"  ⚠⚠ **{_day} 无标记，但 {RETIRED_SINCE} 之后仍有 {len(_after)} 个标记**"
              f"（最新 {_after[-1]}）")
        print(f"  ⇒ ⛔ **退役前提不成立**：写者又活了。去查谁在调 `src/cli/app.py` 的 `schedule run-daily`")
        print(f"     （⚠ 它会与 `web_server` 的进程内 scheduler **重复**跑整条流水线）")
    else:
        print(f"  **N/A —— 主语已退役**")
        print(f"  {RETIRED_SINCE} 起，写者 `src/cli/app.py:90` 的计划任务"
              f"（PreMarket/PostMarket/NightLearn）已被用户拍板禁用 ⇒ **标记不再产生**。")
        print(f"  依据：记忆 finagent-dual-scheduler-stale-briefing"
              f"（原文含「run-daily CLI 就此退役」）。")
        print(f"  本检查保留为**可复用形态**（`--date` 注入 + pre/post 双桶），但**已无生产主语**。")
        print(f"  ⚠ 反向分支：若 {RETIRED_SINCE} 之后又出现标记 ⇒ 本行会改报「退役前提不成立」。")

# 3. 检查数据库是否被锁定（有进程在写）
# ⚠⚠ 2026-09-27（账本 `122`）：**这是本脚本唯一需要【可写】的一处** ——
#   而它必须可写，因为 ⭐ **只读连接测不出写锁**（`BEGIN IMMEDIATE` 在 `mode=ro` 上会以
#   「readonly database」失败 ⇒ ⚠ 那与「被锁定」**无法区分** ⇒ 会把探针变成假阳性）。
#   ⇒ ⭐ 所以这里**单独建一个可写连接、用完立刻关**，把写能力**缩到最小**（3 行）——
#     ⛔ 不再让它跟着主连接活满全脚本。
try:
    _w = sqlite3.connect(_DB)
    try:
        _w.execute("BEGIN IMMEDIATE")
        _w.execute("ROLLBACK")
        print("数据库: 可写（无进程正在写入）")
    finally:
        _w.close()
except Exception as e:
    print(f"数据库: 被锁定（可能有进程在写）: {e}")

# 4. 检查 WAL 文件（活动写入标志）
from pathlib import Path
db_path = Path(r"<EXCLUDED_DATA_ROOT>\database\market_data.db")
wal = Path(str(db_path) + "-wal")
if wal.exists():
    print(f"WAL文件: {wal.stat().st_size/1024:.0f} KB (有未合并数据)")
else:
    print("WAL文件: 无")

c.close()

# 5. 检查最近写入时间（通过文件 mtime）
import os
mtime = datetime.fromtimestamp(os.path.getmtime(db_path))
print(f"\nmarket_data.db 最后修改: {mtime.strftime('%Y-%m-%d %H:%M:%S')}")

mb_path = r"<EXCLUDED_DATA_ROOT>\minute_bars.db"
if os.path.exists(mb_path):
    mb_mtime = datetime.fromtimestamp(os.path.getmtime(mb_path))
    print(f"minute_bars.db 最后修改: {mb_mtime.strftime('%Y-%m-%d %H:%M:%S')}")
