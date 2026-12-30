# -*- coding: utf-8 -*-
"""`optimize_db` 的「一个库都没发现」**必须与「优化成功」可区分**（账本 `#119` / `A-5`）。

## 缺陷（⚠ 活的，不是理论的）

`scripts/optimize_db.py::get_db_paths()` 的返回值**依赖 cwd**（见它的 docstring，已实测）：

    cwd = 仓库根          ⇒ 7 个库 ✅
    cwd = 任何别处        ⇒ 0 个库 ⚠

⚠ 而 `main()` 在 0 个库时**裸 `return`** ⇒ 脚本**退出码 0** ⇒
⭐ 活计划任务 `\\FinAgent-DB-Optimize`（**每周日 02:00**，WorkingDirectory **空**
⇒ cwd = `C:\\Windows\\System32`）的**历史里是「成功」**
（实测 `LastRunTime = 09/20 02:00` · `LastTaskResult = 0`）。

⇒ ⭐ **一个每周报成功、实际什么都没做的任务**（本仓：静默失败与正常不可区分 = 最坏的一种）。

## ⚠⚠ 本文件**只**钉「可观测」这一半，⛔ 不碰 cwd 依赖

⭐ **修 cwd 依赖【会 arm 一次 ~25GB 的无互斥生产库写入】** —— 修好后那个任务会立刻看见
`minute_bars.db`（10192.96 MB / 17,829,911 行，两个索引都缺）与 `market_data.db`（14793.18 MB），
对它们做 `CREATE INDEX + ANALYZE + VACUUM`，⚠ 而 VACUUM 在这条路径上**无互斥**
（账本 `#131` **未修**）⇒ 属 **L2 ⇒ 要用户点名**（用户自己的 `A-5b` 就是这么写的）。

⇒ ⭐ 本轮做的事 = **第三态**：**降级不动 + 让失败出声 + 人工确认**（⛔ 不是二选一）。
⛔ 用户明写「**先修 cwd 依赖**，⛔ 不先加 `try/continue`」⇒ ⭐ 下面 ④ 就是钉住
「我没用 `try/continue` 去把症状抹掉」。

## 本文件钉四条

| # | 断言 |
|---|---|
| ① | ⭐ **0 个库 ⇒ 非零退出码**（⛔ 不是 0；这是本条的缺陷本体）|
| ② | ⭐ 诊断里要有**根因**（cwd + `get_data_dir()` 的实际值 + `database/` 在不在），⛔ 不只报现象 |
| ③ | ⚠ **反向**：真的发现了库 ⇒ **返回 0**（⛔ 别把闸做成「总是喊」）|
| ④ | ⛔ 边界锁：cwd 依赖**一个字没改**，且**没有**加 `try/continue` |
"""
from __future__ import annotations

import importlib.util
import pathlib
import sys

import pytest

_ROOT = pathlib.Path(__file__).resolve().parent.parent
_SRC = _ROOT / "scripts" / "optimize_db.py"


def _load():
    """⚠ 按**路径**加载，⛔ 不 import —— 它是脚本不是模块（⛔ 也不跑它的 main）。"""
    spec = importlib.util.spec_from_file_location("od_test", _SRC)
    m = importlib.util.module_from_spec(spec)
    sys.modules["od_test"] = m
    spec.loader.exec_module(m)
    return m


# ── ① ⭐ 0 个库 ⇒ 非零退出码 ─────────────────────────────────────────
def test_no_databases_is_a_failure_not_a_success(monkeypatch, capsys):
    m = _load()
    monkeypatch.setattr(m, "get_db_paths", lambda: [])
    # ⚠ 2026-09-26：main() 现在带 argparse ⇒ ⛔ 不补 sys.argv 的话它会去解析 **pytest 自己的参数**
    #   （实测：`error: unrecognized arguments: tests/… -q` ⇒ SystemExit）。⭐ 这是【测试过时】，
    #   ⛔ 不是生产错 —— argparse + dry-run 默认是用户裁决 `A-5e` 的 B/C。
    monkeypatch.setattr(m.sys, "argv", ["optimize_db.py"])
    rc = m.main()
    assert rc == m.EXIT_NO_DATABASES, (
        "⛔ 一个库都没发现，`main()` 却返回了 %r ⇒ ⭐ 计划任务会把它记成【成功】"
        "（实测缺陷：LastTaskResult=0 而任务什么都没做）" % (rc,))
    assert rc != 0, "⛔ 返回 0 = 与「优化成功」不可区分（这就是 #119 的缺陷本体）"


def test_the_bare_main_return_is_what_made_it_look_successful():
    """⭐ **判据自证**：证明「裸 return ⇒ 退出 0」这件事**真的**是本条的成因。

    ⚠ 本仓准则 10：拿**已知坏样本**喂一遍，证明判据会红。
    ⭐ 坏样本 = 旧写法（`main` 无返回值）。⚠ 若本断言成立，而 ① 也绿，
    那就说明**退出码确实能区分这两件事**（⛔ 不是判据恒真）。
    """
    def old_style_main():
        return None                      # ⭐ 旧写法：裸 return ⇒ None
    assert old_style_main() is None
    # ⭐ `sys.exit(None)` ⇒ 退出码 **0** ⇒ 与「成功」不可区分
    import subprocess
    p = subprocess.run([sys.executable, "-c",
                        "import sys; sys.exit((lambda: None)())"])
    assert p.returncode == 0, "⚠ `sys.exit(None)` 不是 0？⇒ 本条的成因说明要重写"


# ── ② ⭐ 诊断要有根因，⛔ 不只现象 ─────────────────────────────────
def test_the_diagnosis_names_the_root_cause(monkeypatch, capsys):
    """⚠ 只报「No databases found」= 报**现象**。⭐ 要报**根因**：
    cwd 是什么、`get_data_dir()` 解析到了哪、那个 `database/` 在不在。"""
    m = _load()
    monkeypatch.setattr(m, "get_db_paths", lambda: [])
    monkeypatch.setattr(m.sys, "argv", ["optimize_db.py"])   # ⚠ 同上：main() 现在有 argparse
    m.main()
    text = capsys.readouterr().out
    assert "cwd" in text and "get_data_dir()" in text, (
        "⛔ 诊断没说 cwd 与 get_data_dir() ⇒ 下一个人无法从日志里看出是【cwd 依赖】: %r" % text[-400:])
    assert str(m.get_data_dir()) in text, (
        "⛔ 诊断没打印 get_data_dir() 的**实际值** ⇒ 看不出它掉到了兜底目录")
    assert "database" in text, "⛔ 诊断没说那个 database/ 子目录在不在"
    assert "相对路径" in text or "cwd" in text, "⛔ 诊断没点明「依赖 cwd」这个根因"
    # ⚠ 并且要说明【为什么没顺手修】—— 否则下一个人会以为是漏了
    # ⚠ 2026-09-26 订正：原文断言 `"L2" in text or "点名" in text` ⇒ ⚠ 已过期，因为
    #   用户裁决 `A-5e` 的 B/C 之后，那段诊断的文字换成了**更强的新事实**：
    #   ⭐ 「它现在【默认 dry-run】+【不做 VACUUM】⇒ 真写要人工显式 --apply」。
    #   ⇒ ⭐ 意图（**说清为什么故意不修**）不变，措辞随事实改 —— 本仓规矩：
    #     「保意图 + 改措辞 + 加反向断言」，⛔ 不是把断言删掉。
    assert ("故意" in text) or ("有意" in text), (
        "⚠ 诊断没说「修 cwd 依赖为什么【故意】没做」⇒ 下一个人会以为是我漏了，⭐ 然后顺手修好")
    assert ("dry-run" in text) and ("--apply" in text), (
        "⚠ 诊断没说清**它现在是安全的**（默认 dry-run、真写要人工 --apply）—— ⭐ 那才是"
        "「故意不修 cwd 也安全」的新依据；⛔ 少了这句，下一个人仍会觉得「不修就是漏了」")


# ── ③ ⚠ 反向：真的发现了库 ⇒ 返回 0（⛔ 别把闸做成「总是喊」）────────────
def test_discovering_databases_returns_zero(tmp_path, monkeypatch, capsys):
    """⚠ 单向断言对「放松」方向失明 —— 本条证明这闸**不是恒喊**的。

    ⚠ `optimize_database` 被换成假函数 ⇒ ⛔ **不会真的 VACUUM 任何库**
    （⭐ 这是本条唯一的安全做法：真跑会对生产库做 25GB 写入）。
    """
    m = _load()
    fake_db = tmp_path / "Some.db"
    fake_db.write_bytes(b"")
    monkeypatch.setattr(m, "get_db_paths", lambda: [fake_db])
    # ⚠ 2026-10-01：`optimize_database` 多了 `analyze_only=` 形参（账本 `#119` 的降级档）
    #   ⇒ ⭐ 这个假函数必须跟着收 `**kw`，否则它会用 TypeError 把这条用例弄红
    #   （⚠ 实测就是它先红的 —— 假函数的签名没有跟着真函数走）。
    monkeypatch.setattr(m, "optimize_database",
                        lambda db, **kw: {"path": str(db), "size_before": 0,
                                          "size_after": 0, "indexes_created": 0})
    # ⚠ 2026-09-26：本条原本【不加参数】就跑 main()。而 main() 现在**默认 dry-run**，
    #   ⚠ 而 dry 走 `plan_database`、**根本不调** `optimize_database` ⇒ ⭐ 上面那个假函数就不会生效
    #   ⇒ ⚠ 它会去打开那个 0 字节的假库（⚠ 只读，安全）⇒ 但**测不到这条要测的东西**。
    #   ⇒ ⭐ 所以本条改走 `--apply`（⚠ 假函数挡住真写 ⇒ ⛔ 仍然碰不到任何真库）。
    monkeypatch.setattr(m.sys, "argv", ["optimize_db.py", "--apply"])
    rc = m.main()
    assert rc == m.EXIT_OK == 0, "⛔ 发现了库却报失败 ⇒ 这条闸会【总是喊】，失去意义"
    out = capsys.readouterr().out
    assert "Optimization complete" in out
    assert "一个数据库都没发现" not in out, "⛔ 正常路径上报了「没发现」—— 假阳性"

    # ⭐ 反向补一条：**dry 也必须 rc=0**（⚠ 否则「默认模式」会是失败，计划任务每周报红）。
    monkeypatch.setattr(m.sys, "argv", ["optimize_db.py"])          # 不带 --apply
    capsys.readouterr()                                             # 清掉上一轮输出
    rc2 = m.main()
    out2 = capsys.readouterr().out
    assert rc2 == m.EXIT_OK == 0, "⚠ dry-run 报了失败 ⇒ 计划任务每周报红（而它本来只是「没写」）"
    assert "DRY-RUN" in out2 and "未写任何库" in out2, (
        "⚠ dry 路径没显式说「未写任何库」⇒ 看报告的人会以为它做过了：%r" % out2[-300:])


# ── ④ ⛔ 边界锁：cwd 依赖与 try/continue 一个字没动 ───────────────────
def test_the_cwd_dependency_is_untouched_and_not_patched_over():
    """⭐ 本条是**这一轮改动的边界**（⚠ 用户：先修 cwd 依赖，⛔ 不先加 `try/continue`）。

    ⚠ 两条形状断言：
      ① `get_db_paths()` **仍走** `get_data_dir()`（⛔ 我没把发现逻辑改道）；
      ② 它的 `database/` 缺失分支里**没有** `try/except/continue`
         ⇒ ⛔ 我没用「吞掉异常继续」去把症状抹掉（那正是用户禁止的做法）。
    """
    src = _SRC.read_text(encoding="utf-8")
    i = src.find("def get_db_paths")
    j = src.find("\ndef ", i + 1)
    body = src[i:j]
    assert "get_data_dir()" in body, "⛔ 发现逻辑被改道了 ⇒ 那超出了本轮的授权面"
    for bad in ("except", "continue"):
        assert bad not in body.split('"""')[-1], (
            "⛔ `get_db_paths` 的实现里出现了 `%s` ⇒ ⚠ 用户明写「⛔ 不先加 try/continue」" % bad)
    # ⚠ 并且本轮【没有】动 config 的相对路径解析器（那才是 cwd 依赖的根因）
    cfg = (_ROOT / "src" / "utils" / "config_loader.py").read_text(encoding="utf-8")
    assert 'config_dir: str | Path = "config"' in cfg, (
        "⚠ `get_config` 的默认 config_dir 被动了 ⇒ ⭐ 那正是「修 cwd 依赖」那一步，"
        "它会 arm 一次 ~25GB 的无互斥生产库写入 —— ⛔ 那要用户点名（L2）")
