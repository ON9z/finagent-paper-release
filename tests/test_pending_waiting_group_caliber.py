# -*- coding: utf-8 -*-
"""守卫 —— 注入摘要里「**等你**」那一组的**人口口径**（`I(a)`，2026-10-05 修）。

## 它防的是什么（2026-10-05 实测）
`scripts/check_pending.py` 每会话经 SessionStart 钩子注入一行：
```
     等你      80 条   ← ⚠ **这一组只有你能动**
```
用户据此「**一次点头裁一片**」。⚠ 而实测：这 80 条里 **46 条的状态格首标记是 `✅`**（已收口）
⇒ **计数虚高 ≈ 2.35 倍**。

⭐ 机制：**状态格是 append 累积的** —— 一条**已关**的条目，只要它的关闭说明里
**提到过**「待裁 / 用户点头」（⚠ 已见实例：某条 status **逐字引用它自己被替换掉的原文**
「⏳ 待用户（…）」），就**永久**算「等你」。而旧代码的域 = **全部条目**，判据 = **整条历史全文做子串**。

## 判据（⭐ 域 = 仓里自己的**四值**权威）
`backlog_status._state_of(status) ∉ {done, not_todo}` —— ⛔ 不是「首标记 ≠ ✅」（那会收进
`A54`/`A128` 这类**明写「不是待办」**的），⛔ 也不是「紧随词」（那会**丢掉** `A3`/`A52`/`A8`
这类关键词在状态格中段的**真·等你**项）。

## ⚠ 边界（⛔ 别越界读本守卫的结论）
- 它**不**主张口径是「正确」的 —— ⭐ 它只主张：**域收窄了、且收窄这件事被【披露】出来了**，
  以及**没有**退回到「域=全部 + 全文子串」。
- ⛔ 它**不**动「未收口」那个量（`_is_done`）—— 那是另一个量，仓里明文记着它的口径改动
  **已被实测否决**（改成只看开头 ⇒ 36 项真项从未收口翻成已收口）。
"""
from __future__ import annotations

import importlib.util
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
PY = sys.executable

# ⚠ 下界（准则：数出来的闸必须断言下界，⛔ 否则塌到 0 也全绿）
#
# ⚠⚠ 2026-11-03 重标定（⛔ 不是为了让提交过而调低 —— 先量，再改）：
#   原值 10 是 2026-10-05 `af631d1a`（口径收窄 80→30）当天定的，**锚在当时那个域**上。
#   今天实测：**HEAD 版账本 ⇒ 等你 6**（`git show HEAD:… > 快照` 后同一份 `check_pending` 重跑），
#   工作区 ⇒ 等你 8、域内 14 ⇒ 域本身已从「200+ 未收口」缩到 58 未收口 / 14 挂起。
#   ⇒ 绝对下界 10 已**高于真值** ⇒ 这道闸让**全仓自 10-28 起每一笔提交都被挡**
#     （最后一笔提交 = 10-28 08:46，而 HEAD 上它就已经是 6 < 10）。
#   ⚠ 旧值**恒假**的闸不保护任何东西（准则 6：判据会不会恒真/恒假）。
#
# ⭐ 新形状 = **自校准**：绝对地板只防「塌到 0」，主判据与域同缩（`n_dom // 3`）。
#   ⚠ 它仍然**能变红**（这是它存在的理由）：解析塌陷 ⇒ n_wait→0/1 ⇒ 红；
#     把真项误滤进「等条件/说不清」⇒ n_wait 跌破域的 1/3 ⇒ 红；
#     反向（多算/重复计入）⇒ 下面新加的那条 `n_wait <= n_dom` 红。
MIN_WAITING = 4


# ── 单一事实源：⛔ 不自编四值判断，直接借仓里的 `_state_of` ──────────────────────
def _backlog_status():
    spec = importlib.util.spec_from_file_location("_bs_cal", ROOT / "scripts" / "backlog_status.py")
    m = importlib.util.module_from_spec(spec)
    _a = sys.argv
    sys.argv = ["_bs_cal"]
    try:
        spec.loader.exec_module(m)
    finally:
        sys.argv = _a
    return m


def _injected_summary() -> str:
    """跑一次注入脚本，拿它的 stdout（= 真正被消费的那份输出）。"""
    r = subprocess.run([PY, "-X", "utf8", str(ROOT / "scripts" / "check_pending.py")],
                       cwd=str(ROOT), capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=600)
    assert r.returncode == 0, "⛔ 注入脚本 rc=%s\n%s" % (r.returncode, (r.stderr or "")[-2000:])
    return r.stdout


def test_summary_narrows_the_domain_and_discloses_the_exclusion():
    """⭐ 本体：域**不再是全部**，且【被排除的量】被打印出来（⛔ 不静默消失）。"""
    out = _injected_summary()

    m_n = re.search(r"等你\s+(\d+)\s+条", out)
    assert m_n, "⛔ 注入摘要里找不到「等你 N 条」那一行 ⇒ 解析塌了（⚠ 不是「通过」）"
    n_wait = int(m_n.group(1))
    assert n_wait >= MIN_WAITING, (
        "⛔ 「等你」只剩 %d 条（地板 %d）⇒ ⚠ 口径可能把真项也滤掉了 / 或解析塌了" % (n_wait, MIN_WAITING))

    m_dom = re.search(r"按【它等什么】分组 —— 共 \*\*(\d+) 条\*\*", out)
    assert m_dom, "⛔ 找不到「共 N 条」那一行"
    n_dom = int(m_dom.group(1))

    # ⭐ 自校准下界（2026-11-03）：绝对值只当地板，主判据与域同缩。
    assert n_wait >= max(MIN_WAITING, n_dom // 3), (
        "⛔ 「等你」= %d 相对域内 %d 太小（要求 >= max(%d, 域/3)）⇒ ⚠ 真项被滤或解析塌了"
        % (n_wait, n_dom, MIN_WAITING))
    # ⭐ 反向不变式：组 ⊆ 域，⛔ 「等你」不可能比域内总数还多（那条只有重复计入才会成立）。
    assert n_wait <= n_dom, (
        "⛔ 「等你」= %d > 域内 %d ⇒ 同一项被重复计入 / 分组口径与域不是同一个集合"
        % (n_wait, n_dom))

    m_ex = re.search(r"已排除 \*\*(\d+) 条\*\*", out)
    assert m_ex, ("⛔ 找不到「已排除 N 条」的**域披露**行 ⇒ "
                  "⚠ 要么域退回成了「全部」（= 旧 bug 复发），要么披露被删了")
    n_excl = int(m_ex.group(1))
    assert n_excl > 0, "⛔ 域排除 0 条 ⇒ 域 == 全部 ⇒ ⭐ 这正是那个被修的 bug"
    assert n_dom + n_excl >= MIN_WAITING, "⚠ 域内 + 排除 太小 ⇒ 解析塌了"
    print("  域内 %d / 已排除 %d / 等你 %d" % (n_dom, n_excl, n_wait))

    assert "覆盖闭合 = OK" in out, "⛔ 分组覆盖闭合断言没绿 —— 有条目没落进任何组（⛔ 不静默降级）"
    assert "片覆盖 = OK" in out, "⛔ 片覆盖断言没绿"


def test_no_contradiction_row_is_silently_dropped():
    """⚠ 首标记说「非待办」、正文却喊「等你」的条目 ⇒ 必须**列出来**，⛔ 不许静默丢。"""
    out = _injected_summary()
    m = re.search(r"状态矛盾.*?\*\*(\d+) 条\*\*", out)
    if m and int(m.group(1)) > 0:
        assert "不并入「等你」" in out and "不静默丢" in out, (
            "⛔ 报了矛盾条数却没写去向/处置 ⇒ ⚠ 读者会以为它们消失了")


def test_old_caliber_would_have_inflated___known_bad_row():
    """⚠ 喂靶（准则 10）：拿**已知会被旧口径误收**的那一行喂进去，旧口径必须**真的收**。

    ⚠ 内嵌字面量，⛔ **不许 `git show HEAD:`** —— 本仓明文：
    `tests/test_handoff_tables_are_rectangular.py:100` 逐字「用**内嵌字面量**，⛔ 不是 `HEAD:` ——
    **本仓明确规定：一提交它就变成好样本**」。
    ⭐ 形状取自**真实**的一行（append 累积的状态格 + 正文里引用自己历史状态）。
    """
    ASK = re.compile(r"请你裁|等你裁|待用户裁|归用户|等用户|用户点名|用户点头|须先点名|待裁|请你定|需用户")
    bs = _backlog_status()

    # ⭐ 已知坏样本：**已收口**（首标记 ✅），而它的关闭说明引用过「待用户」+ 正文含「请你裁」
    bad_status = "✅ 已收口（2026-10-05 关闭；原 ⏳ 待用户点头 —— ⚠ 用户已裁）"
    bad_text = "……本条历史正文逐字引用它自己的旧状态：「⏳ 待裁 —— 请你裁」……"

    # ① 旧口径（域=全部 · 判据=全文子串）⇒ ⚠ **会把它算进「等你」**（这就是那个 bug）
    old_caliber_hits = bool(ASK.search(bad_text + bad_status))
    assert old_caliber_hits, (
        "⛔ 喂的样本连旧口径都不收 ⇒ ⚠ 它**证明不了**旧口径会虚高（喂靶无效，⛔ 不等于通过）")
    # ② 新口径（`_state_of` 四值）⇒ ⭐ **排除**
    assert bs._state_of(bad_status) == "done", (
        "⛔ 新口径没把这个 ✅ 行判成 done ⇒ 口径没收窄")

    # ⚠ 反向（防「无条件排除」）：一个**真·等你**的行，新口径必须**保留**
    good_status = "⏳ 待裁 —— 请你裁是否采用方案 B"
    assert bs._state_of(good_status) != "done", "⛔ 把真·等你项也排除了 ⇒ 判据太宽"
    # ⭐ 且 `not_todo`（📝/🧊 = 明写「不是待办」）也排除，但它≠「做完了」
    assert bs._state_of("📝 记录：本条本身不是待办") == "not_todo"
