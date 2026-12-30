"""backlog `#7` / `C1` 验收：状态文件的**原子写 / checksum / 跨进程锁 / 陈旧 tmp 回收**。

## 用户 #7 的五条要求 → 本文件的对应格子

| 要求（逐字） | 本文件 |
|---|---|
| 原子写 | `test_no_tmp_left_after_success` · `test_midwrite_failure_keeps_old_file` |
| checksum 兼容旧文件：**无 checksum 视为 v1，首读接受并升 v2** | `test_v1_without_checksum_accepted` · `test_upgrades_to_v2_on_next_write` |
| 清 `.tmp<pid>` **仅超时且 pid 不存在** | `test_stale_tmp_cleanup_matrix`（**四格双向**） |
| 文件锁 | `test_write_succeeds_even_when_lock_unavailable`（**失败方向**）· `test_lock_is_on_sidecar_not_state_file` |
| 损坏先备份 | `test_corrupt_is_quarantined_original_kept` |

## ⚠ 两条只在**这一份**实现里才有的、必须钉死的口径

① **checksum 抓的是 `json.load` 抓不到的那一类**（合法 JSON 但内容对不上）——
   ⛔ 如果只测"截断"，那测的是 `json.load` 的功劳，与本模块无关 ⇒ 会**恒真**（准则 06）。
② **锁必须锁旁路文件**：`os.replace(tmp, path)` 在 Windows 上要替换的目标若**有打开的句柄**
   会直接失败（共享冲突）⇒ ⛔ 锁状态文件本身 = 写永远失败。这条有独立格子。

⚠ 只碰 `tmp_path`，⛔ 绝不碰 `<EXCLUDED_DATA_ROOT>`。
"""
from __future__ import annotations

import json
import os

import pytest

from src.utils import atomic_state as A


@pytest.fixture()
def sp(tmp_path):
    """状态文件路径（tmp 下）。"""
    return str(tmp_path / "state.json")


# ══════════════════════════════════════════════════════════════════════════════
# ① 原子写
# ══════════════════════════════════════════════════════════════════════════════

def test_no_tmp_left_after_success(sp, tmp_path):
    assert A.write_state(sp, {"_last_run": {"pre_market": "2026-09-25"}}) is True
    leftovers = [p.name for p in tmp_path.iterdir() if ".tmp" in p.name]
    assert leftovers == [], leftovers
    data, status = A.read_state(sp)
    assert status == "ok" and data["_last_run"]["pre_market"] == "2026-09-25"


def test_midwrite_failure_keeps_old_file(sp, monkeypatch):
    """⚠ 写坏了 ⇒ **旧文件必须原样在**，临时文件必须被清掉（⛔ 不留半成品给人捡）。"""
    A.write_state(sp, {"_last_run": {"a": "1"}})
    good = open(sp, encoding="utf-8").read()

    monkeypatch.setattr(json, "dump", lambda *a, **k: (_ for _ in ()).throw(OSError("disk full")))
    with pytest.raises(OSError):
        A.write_state(sp, {"_last_run": {"a": "2"}})

    assert open(sp, encoding="utf-8").read() == good, "非原子写: 目标文件被改了"
    assert [p for p in os.listdir(os.path.dirname(sp)) if ".tmp" in p] == [], \
        "写失败后留下了半成品 tmp"


# ══════════════════════════════════════════════════════════════════════════════
# ② checksum / v1 兼容 / 升 v2
# ══════════════════════════════════════════════════════════════════════════════

def test_v1_without_checksum_accepted(sp):
    """⭐ 用户 #7 逐字：「无 checksum 视为 v1，**首读接受**」。"""
    with open(sp, "w", encoding="utf-8") as f:
        json.dump({"_last_run": {"pre_market": "2026-09-24"}, "_status": {}}, f)
    data, status = A.read_state(sp)
    assert status == "ok", status
    assert data["_last_run"] == {"pre_market": "2026-09-24"}
    assert A._CK_KEY not in data and A._V_KEY not in data, "信封键不该暴露给调用方"


def test_upgrades_to_v2_on_next_write(sp):
    """「并升 v2」：读**不改盘**（⛔ 只读不能有副作用），升级发生在**下一次写**。"""
    with open(sp, "w", encoding="utf-8") as f:
        json.dump({"_last_run": {}}, f)
    A.read_state(sp)
    assert "_checksum" not in open(sp, encoding="utf-8").read(), "读操作不该改盘"
    A.write_state(sp, {"_last_run": {}})
    on_disk = json.loads(open(sp, encoding="utf-8").read())
    assert on_disk[A._V_KEY] == 2 and A._CK_KEY in on_disk


def test_v2_is_still_readable_by_old_reader(sp):
    """⭐⭐ **回滚安全**：v2 文件必须仍能被**旧代码**正确读出来。

    ⚠ 这是"信封要平铺、⛔ 不能包壳"的判据。若哪天有人把信封改成 `{"data": {...}}`,
    这条会红 —— 而回滚会**静默误读**（旧代码把整个壳当成 `_last_run`）。
    """
    A.write_state(sp, {"_last_run": {"pre_market": "2026-09-25"}, "_status": {"x": 1}})
    raw = json.loads(open(sp, encoding="utf-8").read())       # ← 旧读法：顶层取键
    assert raw["_last_run"] == {"pre_market": "2026-09-25"}
    assert raw["_status"] == {"x": 1}


def test_valid_json_but_wrong_content_is_corrupt(sp):
    """⭐⭐ **本模块存在的理由**：`json.load` 完全能解析，但内容与 checksum 对不上。

    ⚠ 这一格若改成"截断文件"，测的就是 `json.load` 的功劳 ⇒ 与本模块无关 ⇒ **恒真**（准则 06）。
    """
    A.write_state(sp, {"_last_run": {"pre_market": "2026-09-25"}})
    tampered = json.loads(open(sp, encoding="utf-8").read())
    tampered["_last_run"]["pre_market"] = "1999-01-01"        # 合法 JSON，内容被改
    with open(sp, "w", encoding="utf-8") as f:
        json.dump(tampered, f)
    data, status = A.read_state(sp)
    assert status == "corrupt", f"check_sheet 没抓到内容篡改（status={status}）"
    assert data == {}, "corrupt 时⛔不许把可疑数据交给调用方去决策"


def test_roundtrip_stability_of_canonical_form(sp):
    """⚠ 规范化必须**逐字节稳定**，否则每次读回都会误报 corrupt。

    覆盖: 嵌套 / 浮点 / 中文 / 布尔 / None / 键序不同 —— 这些是最容易让 `dumps` 出偏差的。
    """
    payload = {"z": 1, "a": {"b": [1, 2, 3], "c": 0.1, "d": True, "e": None},
               "中文键": "中文值", "f": 1e100}
    A.write_state(sp, payload)
    for _ in range(3):                                        # 连读三次都必须是 ok
        data, status = A.read_state(sp)
        assert status == "ok", status
        assert data == payload, f"{data} != {payload}"


# ══════════════════════════════════════════════════════════════════════════════
# ③ 文件锁 —— **失败方向**是这里最重要的判据
# ══════════════════════════════════════════════════════════════════════════════

def test_write_succeeds_even_when_lock_unavailable(sp, monkeypatch):
    """⭐⭐ 拿不到锁 **也必须照常写**（与 web_server 的单实例锁**方向相反**）。

    ⚠ 理由：写不进去的后果是**状态丢失 ⇒ 下次重启重跑今天的事件（含下单链路）**，
    比"两个写者交替覆盖"更坏 ⇒ 本锁是**尽力而为的串行化**，⛔ 不是准入闸门。
    ⚠ 用打桩让锁永远抢不到（同进程内 `msvcrt.locking` 不是真互斥，测不出竞争）。
    """
    import msvcrt
    monkeypatch.setattr(msvcrt, "locking",
                        lambda *a, **k: (_ for _ in ()).throw(OSError("locked elsewhere")))
    assert A.write_state(sp, {"_last_run": {"a": "1"}}, timeout_s=0.05) is True
    assert A.read_state(sp)[1] == "ok"


def test_lock_is_on_sidecar_not_state_file(sp):
    """⭐⭐ 锁必须落在**旁路** `.lock` 上。

    ⚠ 若锁状态文件本身：Windows 上 `os.replace` 要替换的目标有打开句柄 ⇒ 共享冲突
    ⇒ **每一次写都会失败**。所以这条不只是"更干净"，是**能不能写**。
    """
    with A.state_lock(sp, timeout_s=0.5) as got:
        assert got is True
        assert os.path.exists(sp + A.LOCK_SUFFIX), "锁文件应是旁路 .lock"
        # ⚠ 持锁期间**照样能写**（这正是"锁的不是状态文件本身"的行为证据）
        assert A.write_state(sp, {"_last_run": {"a": "1"}}, timeout_s=0.5) is True
    assert A.read_state(sp)[1] == "ok"


# ══════════════════════════════════════════════════════════════════════════════
# ④ 陈旧 tmp 回收 —— 「仅超时 **且** pid 不存在」⇒ 四格双向
# ══════════════════════════════════════════════════════════════════════════════

def _mk_tmp(sp, pid, age_seconds):
    p = f"{sp}.tmp{pid}"
    with open(p, "w", encoding="utf-8") as f:
        f.write("{}")
    t = os.path.getmtime(p) - age_seconds
    os.utime(p, (t, t))
    return p


DEAD_PID = 999999          # 实测 psutil.pid_exists(999999) is False


def test_stale_tmp_cleanup_matrix(sp):
    """⭐ 用户 #7 逐字「仅超时**且** pid 不存在」⇒ **两个条件、四格**，每格都要有反向对照。

    | 格 | 超时 | pid | 期望 |
    |---|---|---|---|
    | ① | 是 | 死 | **删** |
    | ② | 是 | 活 | 留 |
    | ③ | 否 | 死 | 留（可能正在被写） |
    | ④ | 否 | 活 | 留 |
    """
    live = os.getpid()
    old_dead = _mk_tmp(sp, DEAD_PID, 7200)      # ① 删
    old_live = _mk_tmp(sp, live, 7200)          # ② 留
    new_dead = _mk_tmp(sp, DEAD_PID + 1, 10)    # ③ 留（未超时）
    new_live = _mk_tmp(sp, live + 0, 10)        # ④ 留

    removed = A.cleanup_stale_tmps(sp, min_age_seconds=3600)
    assert removed == [old_dead], removed
    assert not os.path.exists(old_dead)
    for keep in (old_live, new_dead, new_live):
        assert os.path.exists(keep), f"{keep} 被误删"


def test_tmp_kept_when_pid_liveness_unknown(sp, monkeypatch):
    """⚠ **默认拒绝**：`_pid_alive` 判不了（如 psutil 不可用）⇒ **必须留着**。

    ⚠ 反向那个错误更贵：删掉一个**正在写**的临时文件 ⇒ 把一次健康的保存变成状态丢失。
    """
    monkeypatch.setattr(A, "_pid_alive", lambda pid: None)
    p = _mk_tmp(sp, DEAD_PID, 7200)
    assert A.cleanup_stale_tmps(sp, min_age_seconds=3600) == []
    assert os.path.exists(p)


def test_tmp_without_pid_suffix_is_untouched(sp):
    """⚠ 后缀不是 pid 的（别的工具留下的）⇒ ⛔ 不碰 —— 不是我们的东西不许删。"""
    p = f"{sp}.tmpbackup"
    open(p, "w", encoding="utf-8").write("x")
    os.utime(p, (os.path.getmtime(p) - 7200,) * 2)
    assert A.cleanup_stale_tmps(sp, min_age_seconds=3600) == []
    assert os.path.exists(p)


# ══════════════════════════════════════════════════════════════════════════════
# ⑤ 损坏先备份
# ══════════════════════════════════════════════════════════════════════════════

def test_corrupt_is_quarantined_original_kept(sp):
    """⭐ 「损坏先备份」+ ⛔ **原件不动**（若是瞬时占用，rename 走 = 白白丢状态）。"""
    with open(sp, "w", encoding="utf-8") as f:
        f.write("{not json")
    assert A.read_state(sp)[1] == "corrupt"
    bad = A.quarantine(sp)
    assert bad and os.path.exists(bad)
    assert ".corrupt-" in os.path.basename(bad)
    assert os.path.exists(sp), "原件必须留着"
    assert A.quarantine("不存在的路径.xyz") is None      # 反向：备份失败返回 None 而非抛


def test_missing_file_is_missing_not_corrupt(sp):
    """⚠ 三种「读不出」必须分开：不存在 = 首次运行，⛔ 不是损坏。"""
    data, status = A.read_state(sp)
    assert (data, status) == ({}, "missing")
