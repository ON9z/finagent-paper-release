"""账本**行被切碎**的回归锁（用户 2026-09-25 第 5 条「教训是否更新到机制」）。

## 为什么需要它（今晚的实伤，两次）

`backlog_status._cells` 是**裸 `str.strip("|").split("|")`** ⇒ ⛔ **它不认转义**
⇒ 只要我在**行内**写下任何一个 `|`（哪怕写成 `\\|`），那一格就被**切成两格**。
⚠ 今晚我因此**切碎过三行**：`A64`（5 格）· `A86`（7 格）· 账本 `:688`（5 格）。

## ⚠⚠ 而「列数自洽」这个检查**抓不到它** —— 这是本条存在的全部理由

我今晚每次都跑「`|` 的个数 == 格数 + 1」⇒ ⭐ **切碎的行恰好是内部自洽的**
（多一个 `|` 就多一格，两边同时变）⇒ 它**报 OK**，而那一行**已经烂了**。
⭐ 判据盲区：**内部自洽 ≠ 期望格数**（记忆 `work-style-cell-split-redefines-status-column`）。

## 判据（本文件做的）

按**连续的 `|` 行**切出每一张表 ⇒ 该表的**格数众数**就是它的「应该是几格」
⇒ ⭐ **任何一格与众数不同的行都要被报出来**（⛔ 只问自洽是不够的，必须问**众数**）。

⚠ **它不是恒真的**：`test_lock_is_not_vacuous` 会把一行人为切成 5 格 ⇒ 必须变红。

## ⚠ 白名单（3 行，**已存在、待用户裁**，⛔ 不是我造的）

| 指纹 | 现状 | 为什么留着 |
|---|---|---|
`B3` · 4 格（表众数 3） | 「pre-commit 钩子死锁 + 两个 fail-open 洞」 | 原表可能是 3 列，该行多一格 ⇒ ⚠ 未逐字核 |
`**#163**` · **2 格**（表众数 3） | §十七 那张表里的 `#163` | ⭐ **它和下面那条是【同一件事登记了两次】** |
`**#163**` · **3 格**（表众数 4） | 另一张表里的 `#163` | ⭐ **两条的「实测…」「修复…」尾巴都掉在【表格外】**（且两段尾巴**逐字相同**）⇒ ⚠ **合并/删除要用户定**，⛔ 我不擅自删 |

⚠ 白名单是**显式的**：⭐ **第 4 个会红** ⇒ 逼后来者要么修、要么写明理由再登记。
"""
from __future__ import annotations

import pathlib
from collections import Counter

LEDGER = pathlib.Path(__file__).resolve().parent.parent / "docs" / "backlog-master-20260917.md"

# ⚠ 指纹 = (格数, 首格文字) —— ⛔ 不用行号（会漂）
ALLOWED: set[tuple[int, str]] = set()
# ⚠ 2026-09-25：**白名单已清空**（原 3 条全部修好 ⇒ 本测试的反向判据逼着删掉）。
#   · 两条 `**#163**` —— 用户裁定后**逐字合并**（状态格其实跟着被切断的尾巴落在下一行）
#   · `(4, "B3")` —— 切碎：原文是正则 `` `.\(py|json)$` ``，那个 `|` 是**正则的「或」**，
#     被 `_cells` 的**裸 split** 切开。修法 = 换成本账本既有的 `U+007C`（⚠ 写 `\|` 也没用）。

# ⚠ 另外两类畸形（2026-09-25 加，**各自的判据与白名单独立**）：
#   ①【截断丢尾】某行**不以 `|` 结尾** —— 与下面的众数判据**互不覆盖**（实测：众数看不见它）。
#   ②【内容外溢】紧跟表行之后、**自己不是表行**、且该行**含裸 `|`** —— 这是「行被硬换行切开、
#     尾巴（含状态格）落到下一行」的指纹（`#163`×2 与 `A11` 都是这个形状）。
#   ⚠ 为什么这里用【硬闸 + 显式白名单】而不是「只报不拒」：本项目 GFM 表格**一律写行尾 `|`**
#     （实测这一类命中 5 行、**全部是真畸形**）⇒ 在这份语料上 precision 高。
#     若将来出现**合法的**省略行尾 `|`，按下方 `test_*_allowlist_is_not_stale` 的处方
#     **连理由一起登记进白名单** —— 那才是 observe-first 的落地形状（⛔ 不是放行）。
# ⚠ 2026-09-25 实测订正：这条判据**不是**高精度 —— 首轮命中 3 行里 **2 行是合法的**：
#   · `**A19**` —— 后紧跟 ``` 围栏 + git 输出块；**它的格是完整的**（状态格 `**用户**（gh auth）`）
#   · `**C1**`  —— 后紧跟**另一条表行**；状态格 `✅ 关闭…` 也是完整的
#   ⇒ GFM **允许省略行尾 `|`**（对面会话早就提醒过，我第一版仍做成了硬闸 —— 它是对的）。
#   ⚠ 所以这条判据的**正确形状 = 软闸 + 枚举白名单**（observe-first 的落地形状）：
#     · 已确认合法的 ⇒ 登记在此，**并写理由**（⛔ 不是默默放行）
#     · 白名单外的 ⇒ 会红 ⇒ 逼后来者**要么修、要么连理由一起登记**
TRUNC_ALLOWED: set[str] = {
    "**A19**",   # 后紧跟代码围栏；格完整 ⇒ 合法省略（见上）
    "**C1**",    # 后紧跟另一条表行；状态格完整 ⇒ 合法省略（见上）
}
SPILL_ALLOWED: set[str] = set()


def _tables(lines: list[str]) -> list[list[str]]:
    """按【连续的 | 行】切表。"""
    out, cur = [], []
    for l in lines:
        if l.strip().startswith("|"):
            cur.append(l)
        else:
            if cur:
                out.append(cur); cur = []
    if cur:
        out.append(cur)
    return out


def _minorities(lines: list[str]) -> list[tuple[int, int, str, str]]:
    """返回 `(格数, 该表众数, 首格, 整行前 60 字)` —— 格数 != 众数的那些行。"""
    bad = []
    for t in _tables(lines):
        counts = [len(r.strip().strip("|").split("|")) for r in t]
        mode = Counter(counts).most_common(1)[0][0]
        for r, c in zip(t, counts):
            if c != mode:
                first = r.strip().strip("|").split("|")[0].strip()
                bad.append((c, mode, first, r.strip()[:60]))
    return bad


SRC = LEDGER.read_text(encoding="utf-8").split("\n")


def test_ledger_has_no_new_split_rows():
    """⭐ 主判据：**除了白名单那 3 行，不许再出现「格数 != 该表众数」的行**。

    ⚠ 这条红 = **有人（很可能是我）把一行切碎了** ⇒ 先看那行的**首格**是谁，
    再去 `git diff` 找那句里是不是写了 `|`。
    """
    bad = _minorities(SRC)
    unexpected = [b for b in bad if (b[0], b[2]) not in ALLOWED]
    assert not unexpected, (
        "账本出现【新的】格数与众数不符的行（⚠ 裸 split 不认转义 ⇒ 行内的 `|` 会切碎状态格）:\n  "
        + "\n  ".join(f"格{c} vs 众数{m} | {f} | {r}" for c, m, f, r in unexpected))


def test_allowlist_is_not_stale():
    """⚠ 反向：白名单里的行**若已被修好**，必须把它从白名单删掉（⛔ 别让白名单腐烂成"永远允许"）。"""
    bad = {(b[0], b[2]) for b in _minorities(SRC)}
    gone = ALLOWED - bad
    assert not gone, f"白名单里有已不存在的项 ⇒ 请删掉: {sorted(gone)}"


def test_lock_is_not_vacuous():
    """⚠⚠ **自证**：人为造一行 5 格（表众数 4）⇒ 主判据必须能看见它。"""
    fake = ["| a | b | c | d |", "|---|---|---|---|", "| 1 | x | y | z |",
            "| 2 | 被切开 | 的 | 一行 | 多了一格 |"]
    bad = _minorities(fake)
    assert any(b[0] == 5 and b[2] == "2" for b in bad), (
        f"造出来的切碎行没被看见 ⇒ 判据是恒真的: {bad}")
    # ⚠ 反向对照：正常行不得被误报
    ok = _minorities(["| a | b |", "|---|---|", "| 1 | x |", "| 2 | y |"])
    assert ok == [], f"正常表被误报: {ok}"


def _truncated(lines: list[str]) -> list[tuple[str, str]]:
    """判据 ②【截断丢尾】：表行**不以 `|` 结尾**。返回 `(首格, 整行前 60 字)`。"""
    out = []
    for ln in lines:
        s = ln.strip()
        if s.startswith("|") and not s.endswith("|"):
            out.append((s.strip("|").split("|")[0].strip(), s[:60]))
    return out


def _spilled(lines: list[str]) -> list[tuple[int, str]]:
    """判据 ③【内容外溢】：紧跟**表行**之后、**自己不是表行**、且该行**含裸 `|`**。"""
    out = []
    for i in range(1, len(lines)):
        cur, prev = lines[i], lines[i - 1]
        if not prev.strip().startswith("|"):
            continue
        if cur.strip().startswith("|") or not cur.strip():
            continue
        if "|" in cur:
            out.append((i + 1, cur.strip()[:60]))
    return out


def test_no_truncated_rows():
    """⛔ 表行必须以 `|` 结尾（缺了 ⇒ 行被硬换行切断，`_cells` 会拿到被截断的半句当状态格）。"""
    bad = _truncated(SRC)
    unexpected = [b for b in bad if b[0] not in TRUNC_ALLOWED]
    assert not unexpected, (
        "账本出现【不以 | 结尾的表行】（行被切断 ⇒ 状态格可能已被污染）:\n  "
        + "\n  ".join(f"{f} | {r}" for f, r in unexpected))


def test_no_spilled_rows():
    """⛔ 表行之后不许有「非表行但含裸 `|`」的行（那是行尾外溢的指纹）。"""
    bad = _spilled(SRC)
    unexpected = [b for b in bad if b[1] not in SPILL_ALLOWED]
    assert not unexpected, (
        "账本出现【紧跟表行的外溢行】（尾格可能含状态格）:\n  "
        + "\n  ".join(f"L{n} | {r}" for n, r in unexpected))


def test_trunc_allowlist_is_not_stale():
    """⚠ 反向：截断白名单里的行**若已不再缺 `|`**（被修好或整行改了）⇒ 必须删掉，⛔ 别让它腐烂成「永远允许」。"""
    cur = {f for f, _ in _truncated(SRC)}
    gone = TRUNC_ALLOWED - cur
    assert not gone, f"截断白名单里有已不存在的项 ⇒ 请删掉: {sorted(gone)}"


def test_spill_allowlist_is_not_stale():
    """⚠ 反向：外溢白名单同上。"""
    cur = {r for _, r in _spilled(SRC)}
    gone = SPILL_ALLOWED - cur
    assert not gone, f"外溢白名单里有已不存在的项 ⇒ 请删掉: {sorted(gone)}"


def test_not_todo_marks_are_lead_only():
    """⛔⛔ **「不是待办」的两枚标记只许【首标记】生效** —— 这是防「99 行被一次翻掉」的那道闸。

    ⚠ 为什么必须单独守：本仓实测过同族事故 —— `DONE_MARKS` 里有个**单字「完」**，
    而首标记不在 `_LEAD_OPEN` 的行会拿**整格**去子串判定 ⇒ 我往格里追加一句解释就把 6 条翻成了已收口。
    实测（2026-09-25）：本账本有 **99 行**的正文含 `🧊` 或 `📝`（多在引用/说明里）
    ⇒ 若把这两枚做成子串，**99 行会被一次性翻掉**。故本测试把「只认首标记」钉死。
    """
    import sys as _s
    # ⚠ 我第一版写成 `LEDGER.parent / "scripts"` —— 那是 `docs/scripts`（不存在）
    #   ⇒ `ModuleNotFoundError`。`LEDGER` 是 `<root>/docs/backlog-…md` ⇒ 上两级才是仓根。
    _s.path.insert(0, str(LEDGER.parent.parent / "scripts"))
    import backlog_status as bs

    assert bs.NOT_TODO_MARKS == ("🧊", "📝"), "标记表被改过 —— 请同步本测试与读法"
    # ① 首标记生效
    assert bs._is_done("🧊 已裁决") is True and bs._state_of("🧊 已裁决") == bs.STATE_NOT_TODO
    assert bs._is_done("📝 记录") is True and bs._state_of("📝 记录") == bs.STATE_NOT_TODO
    # ② ⛔ 格内提及 **不许** 翻状态（这是本测试的要点）
    for mid in ("开 —— 正文提到 🧊 这个记号", "⏳ 待办（📝 见某处）", "未修 —— 引用了 🧊"):
        assert bs._is_done(mid) is False, "格内提及把状态翻了: %r" % mid
        assert bs._state_of(mid) == bs.STATE_OPEN, mid
    # ③ 对照：`✅` 仍走 DONE（不许把「不是待办」混进「做完」的语义）
    assert bs._state_of("✅ 已修") == bs.STATE_DONE
