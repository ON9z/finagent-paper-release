# -*- coding: utf-8 -*-
"""⭐ 判据「**完成看证据**」的闸：已收口行里，**无证据锚点**的那些**只许降、⛔ 不许升**。

## 判据出处（DeepSeek 2026-09-28，逐字）

> 「**完成看证据，不看出处、不看出手人、不看正文情绪。**
>   固定字段 `完成证据：<commit/日志/产物/验收命令>` 且满足原验收条件，**才允许 `✅`；否则一律 `⬜`**」

## 它怎么判（⚠ 与 `test_no_wrongly_closed_items.py` 同族，但问的是**不同的病**）

· 那道闸问：**已闭且审计给了否决票** —— 「**有人反对**」
· ⭐ 本闸问：**已闭但格内没有任何证据锚点** —— 「**没人能证实**」
⇒ ⭐ 两者互补，**缺一不可**。

## ⭐ 为什么是「上界」而不是「⊆ 名单」

⚠ 我第一版写的是**登记表**（key = `uid`）。⭐ 而 `uid` 的形状是 **`<节标题>#<id>`**
⇒ ⚠ **节标题一改，整表失配** ⇒ 那道反向断言会**大面积假红**
（⚠ 本仓已记：**会常年假红的守卫，最后会被人关掉或绕开**）。
⭐ 换成**纯计数上界**后：**对改名免疫**，而「⛔ 不许累积」这条**由数本身保证**（46 ≤ 47 ✓，48 ⇒ 红）✓

⚠ 只读；⛔ 不写账本、⛔ 不碰生产库、⛔ **本闸不重开任何条目**（改判决是【决定】不是清理）。
"""
from __future__ import annotations

import pathlib
import re
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import backlog_status as BS  # noqa: E402

# ⭐ 证据锚点的形态。⚠ 每一条都要能举出账本里的真实例子（⛔ 拍脑袋加词 = 把信噪比打崩）。
#   ⚠ 本表与 `logs/tmp/_evidence_sweep.py` / `logs/tmp/_split_ab.py` 逐字同源
#     —— ⭐ 改一处要改三处（本仓准则 17：**一条逻辑作用在几个地方？我改了几个？**）。
ANCHORS = [
    (r"[0-9a-f]{7,40}", "commit sha"),
    (r"\bpassed\b|PASS\b|\bFAILED\b|通过", "验收结果"),
    (r"sha256|md5", "内容指纹"),
    (r"[\w./-]+\.py:\d+|[\w./-]+\.py\b", "源码/测试文件"),
    (r"tests?/[\w./-]+", "测试路径"),
    (r"实测|跑过|复跑|喂靶|自证", "实测声明"),
    (r"提交|commit", "提交号来源"),
    (r"\d+\s*/\s*\d+", "比率"),
    (r"入库|落库|\d+\s*行", "产物"),
    (r"喂靶|红线|会红", "闸自证"),
    (r"完成证据", "显式字段"),
    # ⭐⭐ 2026-09-28 v2 追加（⚠ **只加「可定位的引用」，⛔ 不加「声称做过」的词**）：
    #   ⚠ 为什么这么谨慎：本闸是 `len(无锚点) <= 上界` ⇒ ⚠ **放宽词表会把上界满足掉**
    #     ⇒ ⭐ **宽松是【不安全】方向**（新的无证据收口会溜进去）。
    #   ✅ 加：`§`（账本节号）· `日志`（引了日志原文）· `py-spy`（跑过工具）·
    #     `首验`/`独立验证`（做过验收动作）· `✅n/❌m`（**实测计数**）· `明示`
    #   ⛔ **刻意不加**（它们是**声称**不是**可定位的引用**）：
    #     `复核` · `已修` · `完成` · `N 个测试` —— ⚠ 实测：加了它们会把
    #     `✅ 已修 09-17（09-19 复核）` 与 `完(改 per-event + 19 回归测试)` 判成「有证据」，
    #     ⭐ 而这 9 条**校准负样本**必须保持为负（⚠ 那正是本闸的判据「**看可复核性**」）。
    (r"§", "账本节号引用"),
    (r"日志", "日志原文/指向"),
    (r"py-spy", "工具栈证据"),
    (r"首验|独立验证", "验收动作"),
    (r"[✅✔]\s*\d+\s*/\s*[❌✗]\s*\d+", "实测通过/失败计数"),
    (r"明示", "原文引述"),
]
PAT = [(re.compile(p), n) for p, n in ANCHORS]

# ⭐⭐ 2026-09-28 普查基线（⚠ 可复跑：`python -X utf8 logs/tmp/_split_ab.py`，含**校准**）
#   已收口 **205** 行 · 其中**无任何证据锚点** = **47**（占 **23%**）
#   ⭐ 同日晚 **v2 词表**（⚠ 加了 6 条**可定位**的模式，校准 **14/14** 过）⇒ **47 → 42**
#     被 v2 认为**有可定位证据**的 5 条逐字：`A4`（日志明示+引文）· `A6`（详情 §二十）·
#     `A14`（端到端首验 + §A14.1）· `A32`（post_deploy_verify ✅7/❌1 + 独立验证）· `A67`（py-spy 定案）✓
#   ⚠ 于是上界**下调** 47 → 42（⭐ 下调是**安全**方向：只会更严）✓
#   ⭐ 按 DeepSeek 的判据分两档（分界 = 去掉首标记后 ≤ 12 字）：
#     · **甲 25 条** = 无叙述无锚点（逐字例：`✅` · `✅修` · `✅ 读码` · `✅ 完`）
#       ⇒ DeepSeek 说该**机械重开** —— ⛔ **本闸不做**：`_ledger_edit.py --set-lead` 只收**收口类**，
#         逐字「若你想改成在办/待做类，那不是本工具的事 —— 请人工确认」⇒ ⭐ 归用户点名。
#     · **乙 22 条** = 有叙述、**证据在别处**（逐字例：`✅ 完成（日志明示…）`）
#       ⇒ DeepSeek 说**先补** `完成证据：<不可变引用>`，补不了再重开。
#   ⚠ **两档都⛔ 不自动处置** —— 本闸只**让这个数可见、且不许涨**。
MAX_NO_ANCHOR = 28
# ⚠⚠ 2026-10-08（`A93` 落地）**上界 27 → 28**，理由如下（⛔ 不是「它涨了所以我改它」）：
#   ① 旧口径下**本闸的净数是 26**（⚠ 不是 27 —— 上界留了 1 的余量，可复跑）。
#   ② `A93` 把状态格改对后，本闸的**总体**从 316 条已收口涨到 **320** 条 —— ⚠ 因为那 4 条的
#      `_lead_mark` 从散文首字符（`0`/`反`/`l`/`本`）变成 `✅` ⇒ **它们第一次进入「已收口」总体**。
#      ⭐ 也就是说：**这 4 条一直是无锚点收口，只是本闸此前既读错格、又把它们排在总体之外**。
#   ③ 其中 #2/#4 的证据在兄弟格（`665cc8f` / `§A3→U10`）⇒ 见 `status ∪ evidence` 后**不再计入**；
#      ✱ 剩 **2 条**（`#1` 状态格 = `✅ 部分`、`#5` 状态格 = 裸 `✅`）**在本行任何一格里都没有锚点**
#      ⇒ ⭐ 它们是**新口径才可见的真发现**，⛔ 不是这一轮新出现的坏收口（`done` 前后都是 True，
#      「未收口」数 103 → 103 一字未动）。逐字见
#      `docs/audit-20261007/a93-relocation-collateral-20261008.md`。
#   ④ ⇒ 上界按**新的、更强的口径**重定为 **28**（⚠ 27 会立刻红，而红的不是数据是口径）。
#   ⛔ 若这个数**再**涨 ⇒ 那才是真的新无证据收口，按下面那条断言里的处置走。
MIN_CLOSED = 150          # ⚠ 下界：已收口行不得少于这个（⛔ 防解析塌了还全绿）
REGISTER_HEAD = "## 已闭留底"
MIN_REGISTER_IDS = 30     # ⚠ 下界：留底册解析出的原编号不得少于这个


def _closed() -> dict[str, dict]:
    d = BS.parse()
    return {it["uid"]: it for s in d["sections"] for it in s["items"]
            if BS._lead_mark(it.get("status") or "") in BS.DONE_MARKS}


def _no_anchor(rows: dict[str, dict]) -> dict[str, dict]:
    """⭐ **2026-10-08 口径修正**：读 **状态格 ∪ 证据格**（`A93`）——⛔ 词表一个字未动。

    ## 为什么（⚠ 这是**修本闸自己的盲区**，⛔ 不是放宽它）
    本闸原先只读 `parse()` 的 `status`。而 `parse()` 在 2026-10-08 之前**无条件把每一行的末格
    当状态格** —— ⚠ 于是在「**状态列与证据列分开**」的表上（如「🔷 2026-09-22 晚 · 用户五条指令的落账」，
    表头逐字 `| # | 状态 | 证据 / 落点 |`），本闸读到的其实是**证据格** ⇒ ⭐
    **恰恰把「裸 `✅` 收口」这一类藏了起来**（它的证据被写在兄弟格里，而本闸看见了那个兄弟格）。
    ⇒ 那不叫「有证据」，那叫**本闸看错了格**。

    ⇒ ⭐ `A93` 把状态格改对之后，本闸必须**同时**看两格，否则会把「改的是哪一格」这件事
      **读成一个新缺陷**（⚠ 实测：只看 status ⇒ 30，越过上界；两格都看 ⇒ 28）。

    ⚠ **为什么这不是「放宽」**（本闸 `ANCHORS` 上方逐字警告的正是放宽）：
      · 词表**未动**（⛔ 一条没加、一条没删）—— 加词才是把上界满足掉的那个不安全方向；
      · 看的那一格，**正是本闸改动前实际上在看的那一格** ⇒ 覆盖面**只可能回到原状**，
        ⛔ 不可能放过一条「原先会被抓住」的行（可复核：**旧口径 = 26，新口径 = 28 ⇒ +2，
        而这 2 条是旧口径**看不见**的（它们的 status 是散文、首标记 ∉ `DONE_MARKS` ⇒ 根本不在总体里）**）。
    """
    return {u: it for u, it in rows.items()
            if not any(rx.search((it.get("status") or "") + " "
                                 + (it.get("evidence") or "")) for rx, _ in PAT)}


def _register_ids() -> set[str]:
    """⭐ 账本 `## 已闭留底` 那条表里的【原编号】。

    ⭐⭐ 这一半是本仓的**设计**，我第一版漏了 —— 该节标题逐字：
    > 「`## 已闭留底（只增不改）` —— 每条 close 留一行：**原编号 / 出处 / 依据**」
    ⇒ ⭐ **依据放在留底册，⛔ 不一定放在那一格** ⇒ ⚠ 「格内无锚点」**不等于**「无依据」。
    ⚠⚠ **踩过一次**：册子写 `closed:107`、账本那格写 `107` ⇒ 拿裸 id 比**命中 0**
      （⭐「**只归一化了一边**」，与本仓 `audit_actions_queue.py` 那处**同一类**）
      ⇒ ⭐ 修法：`split(":", 1)[-1]` 去掉前缀，得到**与账本同一套拼写** ✓
    ⚠ **已知局限（⛔ 不声称更准）**：册子按 **id** 索引，而 **id 会跨节撞车**
      ⇒ 「覆盖」只到 **id 粒度** ⇒ ⭐ 这是个**代理量**（本仓：「代理量当锚点会双向错」）。
      实务上它会把**同 id 的另一行**的留底算到本条头上 ⇒ ⚠ 所以本数**偏乐观**，⛔ 别当精确值。
    """
    lines = (ROOT / "docs" / "backlog-master-20260917.md").read_text(
        encoding="utf-8").split("\n")
    head = next((i for i, ln in enumerate(lines) if ln.startswith(REGISTER_HEAD)), None)
    if head is None:
        return set()
    end = next((j for j in range(head + 1, len(lines)) if lines[j].startswith("## ")), len(lines))
    ids = set()
    for ln in lines[head:end]:
        if not ln.startswith("|"):
            continue
        cells = [c.strip() for c in ln.strip().strip("|").split("|")]
        if not cells or set(cells[0]) <= set("-: "):
            continue
        ids.add(cells[0].strip("*` ").split(":", 1)[-1].strip())
    return ids


def test_census_is_not_vacuous():
    """⭐ 下界：解析出来的东西不得塌 —— ⛔ 「没跑」不等于「通过」。"""
    closed = _closed()
    assert len(closed) >= MIN_CLOSED, (
        "⛔ 只解析出 " + str(len(closed)) + " 条已收口（下界 " + str(MIN_CLOSED) + "）"
        "⇒ 账本/解析器坏了，本闸通过无意义")
    assert len(_no_anchor(closed)) > 0, (
        "⛔ 一条无锚点的都没有 ⇒ 只可能是解析坏了：⛔ 别据此宣布「全部有证据」")


def _unverifiable(rows: dict[str, dict]) -> dict[str, dict]:
    """⭐ 本闸真正在盯的那一集：**格内无锚点** ∩ **留底册里也没有**（⚠ 两者都缺）。"""
    reg = _register_ids()
    return {u: it for u, it in _no_anchor(rows).items()
            if str(it.get("id", "")) not in reg}


def test_no_new_unverifiable_closures():
    """⭐⭐ 核心：**既无格内锚点、又不在留底册里的已收口行数**是【上界】 —— 只许降，⛔ 不许升。"""
    reg = _register_ids()
    assert len(reg) >= MIN_REGISTER_IDS, (
        "⛔ 留底册只解析出 " + str(len(reg)) + " 个原编号（下界 " + str(MIN_REGISTER_IDS) + "）"
        "⇒ ⚠ 册子/解析器坏了 ⇒ ⭐ 本闸会把【有留底的】也判成无证据（⚠ 那方向会让数虚高）")
    bad = _unverifiable(_closed())
    assert len(bad) <= MAX_NO_ANCHOR, (
        "⛔ 「已收口但格内无证据锚点」从 " + str(MAX_NO_ANCHOR) + " **涨到** "
        + str(len(bad)) + " ⇒ ⭐ 出现了新的「无证据收口」。\n"
        "   ⭐ 处置（判据「完成看证据」）：补 `完成证据：<不可变引用>`，或把首标记改回在办类。\n"
        "   ⚠ 若是你**刚收口**的 ⇒ 先补证据再收口。\n"
        "   ⚠ 若这条**本来就在那 47 里** ⇒ 检查你是不是**改了节标题**（那会改 `uid`，"
        "但⛔ 不该改变这个数）。\n"
        "   ⚠ 若确认是本闸的人工基线过时（⚠ **不是**你写错了）⇒ 才改 `MAX_NO_ANCHOR`，"
        "并在提交信息里写**为什么这个数该涨**（⛔ 「它涨了所以我改它」不算理由）。\n"
        "   逐字（末 12 条）：\n  " + "\n  ".join(sorted(bad)[-12:]))


def test_status_cell_relocation_invariants():
    """⭐⭐ `A93`（2026-10-08）落地后的**不变量** —— ⛔ 不是「跑过一次」的快照。

    ⚠ 本测试同时是那道「状态格定位」机制的**存在性下界**：两侧任一侧塌成 0 ⇒ 立刻红
    （⛔ 「没跑」不等于「通过」—— 判据塌成常量时它每一秒都看起来在工作）。
    """
    d = BS.parse()
    items = [it for s in d["sections"] for it in s["items"]]
    assert items, "⛔ 一条都没解析出来"
    for it in items:
        assert it.get("status_from") in ("header", "fallback"), (
            "⛔ %s 的 `status_from` = %r（⚠ 第三种值 ⇒ 我的统计会漏标）"
            % (it.get("uid"), it.get("status_from")))
        assert "evidence" in it, "⛔ %s 没有 `evidence` 键" % it.get("uid")
        if it.get("evidence"):
            # ⭐ 兄弟证据格只可能在「表头点名的状态列 ≠ 末格」时出现
            assert it["status_from"] == "header", (
                "⛔ %s：回退支路却带兄弟证据格 ⇒ `_status_index` 的两条支路串了" % it.get("uid"))
    n_hdr = sum(1 for it in items if it["status_from"] == "header")
    n_fb = sum(1 for it in items if it["status_from"] == "fallback")
    assert n_hdr + n_fb == len(items), "⛔ %d + %d ≠ %d ⇒ 覆盖没闭合" % (n_hdr, n_fb, len(items))
    assert n_hdr > 0 and n_fb > 0, (
        "⛔ 一侧 = 0（header=%d / fallback=%d）⇒ 判据可能已恒真，⛔ 别当好消息" % (n_hdr, n_fb))
    assert d.get("no_status_cell") == n_fb, (
        "⛔ 自报 `no_status_cell`=%r ≠ 独立数出来的 %d ⇒ 两份尺子，⛔ 别信任一个"
        % (d.get("no_status_cell"), n_fb))
    # ⭐⭐ 2026-10-31 用户裁决（账本 `A93`）：**无状态格 = 第三态**，
    #    **不计入 done、也不计入 open**；三桶必须覆盖闭合。
    #   ⚠ 下面每个数都**独立重算**（⛔ 不调 `three_state_counts()`），
    #     否则就是自证同一段代码（本仓：「闸自满足」）。
    n_done_eff = sum(1 for it in items if it["status_from"] != "fallback" and it["done"])
    n_open_eff = sum(1 for it in items if it["status_from"] != "fallback" and not it["done"])
    assert d.get("unknown_no_status_cell") == n_fb, (
        "⛔ 自报 `unknown_no_status_cell`=%r ≠ 独立数出的 fallback %d"
        % (d.get("unknown_no_status_cell"), n_fb))
    assert d.get("done") == n_done_eff, (
        "⛔ 自报 done=%r ≠ 独立数出的 %d（⛔ 无状态格不许再被算进 done）"
        % (d.get("done"), n_done_eff))
    assert d.get("open") == n_open_eff, (
        "⛔ 自报 open=%r ≠ 独立数出的 %d（⛔ 无状态格不许再被算进 open）"
        % (d.get("open"), n_open_eff))
    # ⭐ 双向：漏计（两处都不算）⇒ 和偏小；重复计（同时进 done/open）⇒ 和偏大。两个方向都会红。
    assert n_done_eff + n_open_eff + n_fb == len(items) == d["total"], (
        "⛔ 覆盖没闭合：done %d + open %d + 无状态格 %d ≠ 总项 %d"
        % (n_done_eff, n_open_eff, n_fb, len(items)))
    assert n_done_eff > 0 and n_open_eff > 0 and n_fb > 0, (
        "⛔ 三桶有一侧是 0（done=%d / open=%d / 无状态格=%d）⇒ 闭合可能是恒真"
        % (n_done_eff, n_open_eff, n_fb))


def test_evidence_field_is_bidirectional(monkeypatch):
    """⭐ `evidence` 新字段的**双向**校准：⛔ 只证「兄弟格会被看见」是单向断言（对「放松」方向失明）。

    ⇒ ⭐ 必须同时证：**两格都无锚点**的一条**仍然**被判成无锚点（否则本闸变成恒真）。
    """
    rows = {
        "x#a": {"uid": "x#a", "id": "zz-a", "status": "✅ 完成", "evidence": "已落 665cc8f"},
        "x#b": {"uid": "x#b", "id": "zz-b", "status": "✅ 完成", "evidence": "本块即挂账（两格都无）"},
        "x#c": {"uid": "x#c", "id": "zz-c", "status": "✅ 完成（见 §A12）", "evidence": ""},
    }
    bad = _no_anchor(rows)
    assert "x#a" not in bad, "⛔ 证据在兄弟格里 ⇒ 必须算【有锚点】（否则 `A93` 的那 2 条会被假报）"
    assert "x#b" in bad, "⛔ 两格都无锚点 ⇒ 必须**仍然**算无锚点（⚠ 否则这个词表已经被架空了）"
    assert "x#c" not in bad, "⛔ 状态格自带锚点 ⇒ 必须算【有锚点】（回归：原行为不许变）"
    # ⚠ 反向：把上界压到 0 ⇒ 上面那条非空断言必须红（证它真的会拦，⛔ 不是摆设）
    monkeypatch.setattr(sys.modules[__name__], "MAX_NO_ANCHOR", -1)
    with pytest.raises(AssertionError):
        test_no_new_unverifiable_closures()
    monkeypatch.undo()


def test_guard_fails_on_known_bad(monkeypatch):
    """⭐⭐ 自证：拿【已知会失败】的样本喂 ⇒ 必须真的红（⛔ 不喂靶就不知道它会不会红）。"""
    me = sys.modules[__name__]
    real = _closed()
    fake = dict(real)
    fake["__ZZ__#feed"] = {"uid": "__ZZ__#feed", "id": "ZZ", "status": "✅",
                           "desc": "喂靶", "trigger": "", "done": True, "kind": "A"}
    monkeypatch.setattr(me, "_closed", lambda: fake)
    # ⭐⚠ 喂靶必须卡在【当前真实净数】上 —— ⚠ 我改成分两半之后，第一版喂靶**失效了**
    #   （它把上界设成 42 而净数是 27 ⇒ 加 1 条也越不过去）⇒ ⭐ **是喂靶自己报的 DID NOT RAISE** ✓
    monkeypatch.setattr(me, "MAX_NO_ANCHOR", len(_unverifiable(real)))
    with pytest.raises(AssertionError):
        test_no_new_unverifiable_closures()
    monkeypatch.undo()

    # ⭐ 第二方向：把下界抬到天上 ⇒ 非空断言必须红（⚠ 证它真的会拦「解析塌了」）
    monkeypatch.setattr(me, "MIN_CLOSED", 10 ** 6)
    with pytest.raises(AssertionError):
        test_census_is_not_vacuous()
    monkeypatch.undo()


def test_calibrated_samples():
    """⭐⭐ 已校准样本：⭐ 正样本必须有锚点、负样本必须没有（⚠ 负样本是**合成**的，⛔ 不动账本）。"""
    pos = {
        "✅ 已收口（2026-09-25，我独立复核）：已落成机制：defect_claim_gate.py 的 _absence_claim "
        "+ _shows_where_looked 接线；出处 LEFTRIAGE-OUT-1.json#A59": True,
        "✅ 本会话独立复核：现跑 tests/test_a16_zero_output_not_ok.py 41 passed": True,
        "✅（原标记：开；2026-09-28 批处理订正，依据变更表 APPLY-G4.json）": False,   # ⭐ 真·负样本
    }
    neg = {"✅": False, "✅修": False, "✅ 读码": False, "✅ 已收口": False, "✅ 开": False}
    for txt, want in list(pos.items()) + list(neg.items()):
        got = any(rx.search(txt) for rx, _ in PAT)
        assert got == want, (
            "⛔ 校准失败：%r 期望有锚点=%s 实测=%s ⇒ ⭐ 尺子坏了，⛔ 别信上面任何数"
            % (txt[:56], want, got))
