"""`backlog_status.py` 解析器的**回归测试**。

存在理由（2026-09-17 深夜，用户评审抓出）:
  我建「防遗漏机制」时，**机制本身静默漏了 45 项**（147 → 192）。两个洞:
    ① `## ` 级标题下**直接放表**的章节整段丢失 —— 原代码在该处 `cur_sec = None`。
       总账里「标题下直接放表」的写法很多 ⇒ 丢掉的不止一节。
    ② `cells[0]` **未剥 markdown** —— 新表用 `| **#139** |`（加粗），
       而旧表恰好是裸 `| 1 |` 才没暴露这个洞。
  ⇒ **「跑通 ≠ 全覆盖」**：脚本能跑、能打印、不报错，不代表它扫到了全部条目。

本文件锁死这些格式都必须被收录。
"""
from __future__ import annotations

import importlib.util
import textwrap
from pathlib import Path

import pytest

_SPEC = importlib.util.spec_from_file_location(
    "backlog_status", Path(__file__).resolve().parent.parent / "scripts" / "backlog_status.py")
bs = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(bs)


def _parse(tmp_path, text: str) -> dict:
    """把给定 markdown 写进临时文件后解析（不碰真实总账）。"""
    p = tmp_path / "bl.md"
    p.write_text(textwrap.dedent(text), encoding="utf-8")
    orig = bs.BACKLOG
    bs.BACKLOG = p
    try:
        return bs.parse()
    finally:
        bs.BACKLOG = orig


def _ids(data: dict) -> set:
    return {i["id"] for s in data["sections"] for i in s["items"]}


# ── 洞 ② 之前: `## ` 级标题下的表格（无 `### ` 子节）──────────────
def test_h2_table_is_captured(tmp_path):
    """`## 标题` 下**直接**放表 ⇒ 必须被收录（此前整段丢失）。"""
    data = _parse(tmp_path, """
        ## 十四、新增编号
        | ID | 条目 | 状态 |
        |---|---|---|
        | #139 | 甲 | 开 |
        | #140 | 乙 | 开 |
    """)
    assert _ids(data) == {"#139", "#140"}, "`##` 级标题下的表格整段丢失"


# ── 洞 ① 之前: `cells[0]` 是 `**#139**`（加粗）────────────────────
def test_bold_id_cell_is_captured(tmp_path):
    """`| **#139** |` ⇒ 必须先剥 markdown 再匹配（此前静默丢失）。"""
    data = _parse(tmp_path, """
        ## 节
        | ID | 条目 | 状态 |
        |---|---|---|
        | **#139** | 甲 | 开 |
        | **A2** | 乙 | 待做 |
    """)
    assert _ids(data) == {"#139", "A2"}, "加粗的 ID 单元格未被识别"


def test_plain_id_cell_still_works(tmp_path):
    """回归: 裸 `| 1 |` 仍要能被收录（旧表格式）。"""
    data = _parse(tmp_path, """
        ## 节
        | ID | 项 | 状态 |
        |---|---|---|
        | 1 | 甲 | 开 |
    """)
    assert _ids(data) == {"1"}


# ── `### ` 子节 ────────────────────────────────────────────────────
def test_h3_subsection_is_captured(tmp_path):
    data = _parse(tmp_path, """
        ## 十、编号总表
        ### 真待办 · P0
        | ID | 项 | 状态 |
        |---|---|---|
        | 7 | 甲 | 开 |
    """)
    assert _ids(data) == {"7"}


# ── 状态判定: ✅/完/设计 视为已收口, ⏳/开 视为未收口 ─────────────
@pytest.mark.parametrize("status,done", [
    ("开", False), ("开（附注）", False), ("进行中", False),
    ("待做", False), ("未授权", False), ("⏳ 待做", False),
    ("✅ 完成", True), ("完", True), ("设计", True), ("已修未验证", True),
])
def test_status_classification(tmp_path, status, done):
    data = _parse(tmp_path, f"""
        ## 节
        | ID | 项 | 状态 |
        |---|---|---|
        | 1 | 甲 | {status} |
    """)
    item = data["sections"][0]["items"][0]
    assert item["done"] is done, f"状态 {status!r} 判定错误"


# ── 表格外的行不得被误收 ──────────────────────────────────────────
def test_non_table_lines_ignored(tmp_path):
    data = _parse(tmp_path, """
        ## 节

        这是一段普通文字, 不是表格。

        > 引用行 | 也 | 有竖线
        - 列表项 | 1

        | ID | 项 | 状态 |
        |---|---|---|
        | 1 | 甲 | 开 |
    """)
    assert _ids(data) == {"1"}, "非表格行被误判为条目"


# ── 分隔行/表头不得被当成条目 ─────────────────────────────────────
def test_separator_and_header_skipped(tmp_path):
    data = _parse(tmp_path, """
        ## 节
        | ID | 项 | 状态 |
        |:---|---:|---|
        | 1 | 甲 | 开 |
    """)
    assert _ids(data) == {"1"}


# ── 🚧 活动挂起项块：**未划掉**的行必须被收录（09-19 修）──────────────
# 坏样本（修前实测）：正则 `~~?\*?\*?([A-Z]\d+)` 里 `~~?` **必须有 1-2 个 `~`**
#   ⇒ 只匹配**已划掉**的行 ⇒ 块内 13 项只进了 4 项（A1/A4/A5/A6，全是已完成的），
#     9 个**真在盘面**的项（A2/A3/A7-A13）**一个没进** ⇒ 该块对 SessionStart 注入贡献 0。
#   注：本块的书写约定是「完成一项就划掉」⇒ 正则恰好与约定**反向**。
@pytest.mark.parametrize("cell,expected_id", [
    ("~~**A1**~~", "A1"),        # 已划掉（完成）
    ("**A2**", "A2"),            # ★ 未划掉 —— 修前**丢的就是它**
    ("**A13**", "A13"),          # ★ 未划掉 + 两位编号
    ("✅ **A7**", "A7"),          # 前缀 emoji 形态
    ("⏳ **A9**", "A9"),
    ("⛔ **A3**", "A3"),
])
def test_suspended_block_keeps_unstruck_rows(tmp_path, cell, expected_id):
    """🚧 块里**未划掉**的挂起项必须被解析出来（修前全部静默丢弃）。"""
    data = _parse(tmp_path, f"""
        ## 🚧 活动挂起项
        | # | 挂起项 | 触发条件 | 状态 |
        |---|---|---|---|
        | {cell} | 甲项内容 | 随时 | ⏳ 待做 |
    """)
    assert _ids(data) == {expected_id}, f"`{cell}` 未被收录"


def test_suspended_block_does_not_overmatch_other_ids(tmp_path):
    """放宽正则后：🚧 块仍只收 `[A-Z]<数字>` 形态；`#139` 这类正式编号**不得**混入。

    ⚠ 实测记录（不要凭读代码猜）：去掉 `~` 的强制后，块内的 `H1` **会**被收录。
    这是**符合本块契约**的 —— 本块在文档里的定义就是「活动挂起项都在这里」，
    行首是 `[A-Z]<数字>` 的表行就是挂起项（真实总账本块恰好全是 A 号，所以看不出差别）。
    真正要挡住的是 `#139` —— 它属于正文里「编号总表」的形态，
    在 🚧 分支里必须 `continue` 掉而**不能**落到 `elif` 分支去。
    """
    data = _parse(tmp_path, """
        ## 🚧 活动挂起项
        | # | 挂起项 | 触发条件 | 状态 |
        |---|---|---|---|
        | **A1** | 甲项内容 | 随时 | ⏳ 待做 |
        | **#139** | 乙项内容 | 随时 | 开 |
        | H1 | 丙项内容 | 随时 | 未修 |
    """)
    assert _ids(data) == {"A1", "H1"}, f"🚧 块应收 [A-Z]<数字> 形态 — got={_ids(data)}"
    assert "#139" not in _ids(data), "🚧 块不得混入 `#<数字>` 形态的正式编号"


# ── ⭐⭐ A93 第三态（用户 2026-10-31 裁决）：无状态格**既不 done 也不 open** ──
#   裁决逐字：「A93 —— 裁：无状态格单列第三态（不计已收口、也不计未收口）；
#              id1/id5 按『补完成证据』处置。」
#   ⚠ 判据 = `status_from == "fallback"`（表头没点名状态列 / 错行 / 点名列号越界）。
def test_no_status_cell_is_third_state_not_done_not_open(tmp_path):
    """⭐ 回退读末格的**已知坏样本**：末格写 `✅ 完成` ⇒ 必须**不进 done**、也**不进 open**。

    ⭐ 本测试就是「拿已知会失败的样本喂一遍」：若第三态没落地，
      第 1 行会被算成 `done=1`（旧口径），本测试立刻红。
    """
    data = _parse(tmp_path, """
        ## 节
        | ID | 项 |
        |---|---|
        | 1 | 甲 | ✅ 完成 |
        | 2 | 乙 | ⏳ 待做 |
    """)
    assert data["total"] == 2
    assert data["unknown_no_status_cell"] == 2, "⛔ 两行都没被认成【无状态格】"
    assert data["no_status_cell"] == 2, "⛔ 旧名 `no_status_cell` 与新名不一致"
    assert data["done"] == 0, "⛔ 无状态格的 `✅ 完成` 被算进了 done —— 裁决要求第三态"
    assert data["open"] == 0, "⛔ 无状态格的 `⏳ 待做` 被算进了 open —— 裁决要求第三态"
    assert (data["done"] + data["open"] + data["unknown_no_status_cell"]
            == data["total"]), "⛔ 覆盖没闭合"
    per = data["sections"][0]["items"]
    assert [i["status_from"] for i in per] == ["fallback", "fallback"]
    # ⭐ 关键：**每条的 `done` 一词未动**（仍是 `_is_done` 的原值）——
    #   裁决改的是**聚合口径**，⛔ 不是 `_is_done`（禁区）。
    assert [i["done"] for i in per] == [True, False], (
        "⛔ 单条的 `done` 被改了 —— 裁决只动聚合计数，⛔ 不许动 `_is_done` 的词义")


def test_named_status_column_rows_are_not_third_state(tmp_path):
    """⭐ 反向对照：表头**点名了状态列** ⇒ 同样的文本必须走 done/open，⛔ 不许被第三态吞掉。"""
    data = _parse(tmp_path, """
        ## 节
        | ID | 项 | 状态 |
        |---|---|---|
        | 1 | 甲 | ✅ 完成 |
        | 2 | 乙 | ⏳ 待做 |
    """)
    assert data["unknown_no_status_cell"] == 0, "⛔ 正常行被误判成无状态格"
    assert data["done"] == 1 and data["open"] == 1, (
        "⛔ 正常表的状态判定被改坏了：done=%r open=%r"
        % (data["done"], data["open"]))


def test_three_state_closure_rejects_known_bad_aggregates():
    """⭐⭐ **覆盖闭合断言本身**的喂靶：三种坏聚合都必须让它红（⛔ 不能只证它现在绿）。

    ⚠ 这是**双向**的：漏计会让和偏小，重复计会让和偏大 —— 两个方向都在下面被喂过。
    """
    items = [
        {"status_from": "header", "done": True},
        {"status_from": "header", "done": False},
        {"status_from": "fallback", "done": True},
        {"status_from": "fallback", "done": False},
    ]
    good = bs.three_state_counts(items)
    assert good == {"total": 4, "done": 1, "open": 1,
                    "unknown_no_status_cell": 2, "closure_ok": True}, good

    def _closure_holds(t: dict) -> bool:
        return t["done"] + t["open"] + t["unknown_no_status_cell"] == t["total"]

    assert _closure_holds(good) is True
    # ① 第三态【漏计】（既不算 done、也不算第三态）⇒ 和偏小
    assert _closure_holds(dict(good, unknown_no_status_cell=1)) is False
    # ② 第三态【重复计进 done】⇒ 和偏大
    assert _closure_holds(dict(good, done=3)) is False
    # ③ 第三态【重复计进 open】⇒ 和偏大
    assert _closure_holds(dict(good, open=3)) is False
    # ④ 反向入口条件：三桶里任一塌成 0 时，「闭合」就可能变成恒真 ⇒ 这里先把它们证明非空
    assert good["done"] > 0 and good["open"] > 0 and good["unknown_no_status_cell"] > 0


# ── 真实总账的规模下限（防止格式变动导致大规模静默丢失）──────────
def test_real_backlog_has_minimum_items():
    """真实总账必须解析出 **≥190** 项 —— 若格式变动导致大批丢失, 此测试会红。

    数字来源: 09-17 深夜修完两个洞后实测 192 项（修前 147, 静默丢失 45）。
    这里取下限 190 留少量余量, 但足够在「又丢一整节」时报警。
    """
    data = bs.parse()
    if "error" in data:
        pytest.skip(f"总账不可读: {data['error']}")
    assert data["total"] >= 190, (
        f"只解析出 {data['total']} 项 (<190) ⇒ 疑似格式变动导致**整节静默丢失**; "
        f"请检查 `## ` / `### ` / `| **ID** |` 三种格式是否都还被收录")
