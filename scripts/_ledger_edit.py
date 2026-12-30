# -*- coding: utf-8 -*-
"""改账本格的**唯一**入口 —— 把 HANDOFF §1 那两条纪律 + 一条**新纪律**变成能跑的东西。

## 为什么有它（2026-09-26 实伤，我本人踩到）

我在 `W23` 的**出处格**（= 该行**最后一格**）里追加了一段订正文字，随手写了两个 `⛔`
当强调符。⚠ **未收口 203 → 204。**

根因不是「我不小心」：`scripts/backlog_status.py:parse()` 把**每一行**的**最后一格**当状态格，
⚠ 而 `W` 节那些表的最后一格是**出处/证据**，⛔ 不是状态。该脚本自己的 docstring 记着
「451 条根本不是状态列 …… **规则 3 恰好保护了它们**」—— ⭐ **即：非状态格只因为【碰巧没写标记词】才安全，是【运气】不是【设计】。**

**双向实测（同文件 A/B，⛔ 非推断）**：
· `HEAD` 的 `W23` 末格 220 字、`OPEN_MARKS` 命中 `[]`、`_is_done=True`
· 我加了 `⛔` 后 1241 字、命中 `[⛔]`、`_is_done=False`   ← 计数 204
· 把那个 `⛔` 换成 `🚫` 后 命中 `[]`、`_is_done=True`     ← 计数回 203

⇒ ⭐ **改出处格 = 会改判决数**，而它**一声不吭**。所以本工具把「状态中性」做成**强制断言**。

## 用法

    python -X utf8 scripts/_ledger_edit.py append --row "| **W23** |" --text-file <txt>
    python -X utf8 scripts/_ledger_edit.py append --row "| 113 |" --text-file <txt> --set-lead "✅"
    python -X utf8 scripts/_ledger_edit.py insert-row --after "| **A92** |" --text-file <txt> --expect open
    python -X utf8 scripts/_ledger_edit.py selftest      # ⭐ 拿已知坏样本证明它会红

⭐ `--set-lead` = **收口**时用（把首标记换成 `✅`）。它自带两道闸：
  ① 只收「收口类」标记 ⇒ ⛔ 想改成 `⏳`/`⛔`/`🚧` 会被拒（那不是收口）；
  ② ⚠ `_lead_mark` **只取 [:1]** ⇒ `已修`/`已收口`/`划掉` 这三个多字符项
     **永远当不了首标记**（它们只为子串匹配而存在）⇒ 传它们会被拒并说明原因。

⛔ 文本一律**从文件读**（避免 shell 吃反引号 / 转义八进制）。
"""
from __future__ import annotations

import argparse
import importlib.util
import io
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
LEDGER = ROOT / "docs" / "backlog-master-20260917.md"


def _load_bs():
    spec = importlib.util.spec_from_file_location("_bs", ROOT / "scripts" / "backlog_status.py")
    m = importlib.util.module_from_spec(spec)
    _argv = sys.argv
    sys.argv = ["_bs"]
    try:
        spec.loader.exec_module(m)
    finally:
        sys.argv = _argv
    return m


BS = _load_bs()


def _load_cr():
    """⭐ 复用同侪的 `_check_ledger_row.py` —— ⛔ **不另建第三套**（账本 `A99` 已裁）。

    ⚠ 为什么非接不可：那份工具的 docstring **逐字点名了自己的缺口** ——
      「⚠ 本工具是**手动**的（⛔ 不在 `pre-commit` 里）⇒ ⭐ **它没有任何机制强制这一点**」。
    ⭐ 而**制造这些行的**正是本文件 ⇒ 不接 = 那句话**不在任何通路上**（本仓明训：
      「一条存在但不在任何自动通路上的断言 = 不存在」）。
    """
    spec = importlib.util.spec_from_file_location(
        "_cr", ROOT / "scripts" / "_check_ledger_row.py")
    # ⚠⚠ 2026-09-30 实伤（被本文件的喂靶当场抓住）：⛔ **`spec_from_file_location` 对不存在的
    #   文件照样返回 spec**（它不查存在性）⇒ ⭐ 原来那句 `if spec is None` 是**死代码**
    #   （⚠ 我写的时候以为它在守入口条件）。⭐ 真触发的是 `exec_module` 的 `FileNotFoundError`
    #   —— ⛔ 那**不是**「拒绝执行」，是一个**未处理异常**（看起来像崩了，不像守卫在守）。
    #   ⇒ ⭐ 入口条件必须**显式查存在性**（准则10：入口条件不成立时它也要红）。
    if not (ROOT / "scripts" / "_check_ledger_row.py").exists() or spec is None:
        raise SystemExit(
            "⛔ 读不到 `scripts/_check_ledger_row.py` —— 表宽守卫不可用，**拒绝执行**\n"
            "   ⭐ 它是 `A99` 指定的【格数权威来源】；⚠ 缺了它我只能退回【锚点行代理】\n"
            "   ⇒ ⛔ 那正是本条要治掉的形状（锚点行自己坏掉时，代理会跟着一起错）")
    m = importlib.util.module_from_spec(spec)
    _argv = sys.argv
    sys.argv = ["_cr"]
    try:
        spec.loader.exec_module(m)
    finally:
        sys.argv = _argv
    return m


CR = _load_cr()


def _table_width_of(text: str, needle: str):
    """⭐ 该行所属表的**权威**宽度 = 上方最近分隔行的格数（⚠ `None` = **判不了**，⛔ 不是通过）。"""
    return CR.table_width_of(text, needle)


def _find_mentions(text: str, obj: str) -> list:
    """找账本里**已有条目行**提到 `obj` 的 ⇒ `[(行号, 首格, 片段)]`。

    ⚠ **只报行，⛔ 不判** —— 判「是同一对象该合并」还是「确实另立」的是人。
    ⚠ 筛法：行以 `|` 开头 **且** 首格「短且不含汉字」（= 像 id 的那些格子）。
    ⛔ 不追求完备 —— 它是**提醒闸**，⛔ 不是验证闸。
    """
    out = []
    for n, l in enumerate(text.split("\n"), 1):
        if not l.startswith("|") or obj not in l:
            continue
        first = l.split("|")[1].strip() if l.count("|") >= 2 else ""
        if not first or len(first) > 12:
            continue
        if any("一" <= ch <= "鿿" for ch in first):
            continue
        i = l.find(obj)
        out.append((n, first, l[max(0, i - 25):i + 35].strip()))
    return out


def _resolve(text: str, prefix: str) -> int:
    L = text.split("\n")
    idx = [n for n, l in enumerate(L) if l.startswith(prefix)]
    if len(idx) != 1:
        raise SystemExit("⛔ 锚点 %r 命中 %d 行（要求恰好 1）" % (prefix, len(idx)))
    return idx[0]


def _status_idx(text: str, line_idx: int) -> int:
    """⭐ 状态格在 `line.split("|")` 口径下的下标。**口径只有一份** —— 问 `backlog_status`。

    ⚠ 换算：`BS.status_index_for_line` 返回 `_cells()` 口径（已 strip 首尾空串），
      而这里用 `split("|")` 口径（首元素是空串）⇒ **+1**。
    """
    si, _src = BS.status_index_for_line(text, line_idx)
    return si + 1


def _guards(new_line: str, old_line: str, allow_flip: bool,
            status_idx: int | None = None) -> str:
    """返回 new_line 的判定；不满足就 SystemExit(2)。

    ⚠⚠ 2026-10-31（账本 `A136` 落地）：`status_idx` = **状态格在 `split("|")` 口径下的下标**。
      ⛔ 不传 ⇒ 末格（**旧行为逐字不变**：`selftest` 的合成行、`set-id` 等仍走这条）。
      ⭐ 为什么需要它：账本里有 **6 行**（三列表 `# | 状态 | 证据`）**状态格不是末格** ⇒
        拿末格比会**双向错**（实测，见 `A136`）：
        ① **多报** —— 往【证据格】写字（含 `⛔` 当强调符）被判成「翻转收口判定」；
        ② **漏报** —— 往那 6 行的**真状态格**写字，比的是没变的末格 ⇒ **静默放行**。
    """
    oc, nc = old_line.split("|"), new_line.split("|")
    if len(oc) != len(nc):
        raise SystemExit("⛔ 格数变了 %d → %d（append 必须插在末格【之内】）" % (len(oc), len(nc)))
    if status_idx is None:
        si = -2
        where = "末格"
    else:
        n_cells = len(oc) - 2
        if not (1 <= status_idx <= n_cells):
            raise SystemExit("⛔ status_idx %r 越界（本行共 %d 格）" % (status_idx, n_cells))
        si = status_idx
        where = "第 %d 格（表头点名的状态列）" % status_idx
    o_st, n_st = oc[si], nc[si]
    o_done, n_done = BS._is_done(o_st), BS._is_done(n_st)
    if o_done != n_done and not allow_flip:
        raise SystemExit(
            "⛔⛔ 这次编辑【翻转了这一行的收口判定】：%s → %s\n"
            "    ⚠ 比的是 %s\n"
            "    旧格命中 OPEN=%r\n    新格命中 OPEN=%r\n"
            "    ⇒ 要么去掉你那段文字里的标记词（⛔/🚧/开/未做/待裁…），\n"
            "       要么确认这是【有意】的，再加 --allow-status-flip。"
            % (o_done, n_done, where,
               [m for m in BS.OPEN_MARKS if m in o_st],
               [m for m in BS.OPEN_MARKS if m in n_st]))
    return "done=%s (旧 done=%s)" % (n_done, o_done)


_LEAD_STRIP = None  # 见 __main__ 之外；与 backlog_status._lead_mark 的前缀规则逐字一致


def _set_lead(cell: str, mark: str) -> str:
    """把【首标记】换成 mark。⚠ `_lead_mark` 只取 1 个字符 ⇒ mark 必须是单字符。"""
    import re
    if len(mark) != 1:
        raise SystemExit(
            "⛔ %r 是【多字符】，而 `_lead_mark` 只取 [:1] ⇒ 它【永远当不了首标记】。\n"
            "    ⚠ 注意 `DONE_MARKS` 里 `已修`/`已收口`/`划掉` 三个都是多字符 ——\n"
            "       它们【只为子串匹配而存在】，⛔ 不能用 --set-lead。\n"
            "    ✅ 能当首标记的收口类只有：`✅`（另 `完` 虽是单字符，但本仓已不再用它作首标记）。"
            % (mark,))
    m = re.match(r"^(?:\s|\*|~|<br\s*/?>)*", cell)
    pos = m.end()
    if pos >= len(cell):
        raise SystemExit("⛔ 状态格是空的，无处放首标记")
    # ⚠ 若格首本来就是别的标记，别把它留在原处变成第二个标记
    return cell[:pos] + mark + cell[pos + 1:]


def _refuse_ambiguous_mark(new_row: str, old_row: str, allow: bool,
                           status_idx: int | None = None) -> None:
    """⭐ 拒绝**造出**「完成类首标记 + 待办词」那个歧义形状（⚠ 只拒【新造】）。

    ⚠⚠ 2026-10-31（`A136` 的**第二处**，准则 17「这条逻辑作用在几个地方？」）：
      `status_idx` 与 `_guards()` 同义（`split("|")` 口径的状态格下标）。⛔ 不传 ⇒ 末格
      （**旧行为逐字不变**）。⭐ 不补这一处就等于**半个修复**：`--set-lead` 只能落在
      **状态格**上（`cmd_update_cell` 里已这么限），而本闸若仍读末格 ⇒
      在那 6 行上它看的是**证据格** ⇒ ⛔ **一次也拒不了**，且**看起来一切正常**。

    ## 为什么本工具要管这件事

    ⛔ 那个形状（`✅ 待办 …`）会让该行被 `_is_done` 算成**已收口** ⇒
       ⭐ **它在「未收口」里是隐形的，而格内文字说「还有事要做」**。
    ⭐ 而**制造这个形状的就是本工具**：`--set-lead ✅` 作用在一条格首写着
       「`待办（… 登记）`」的行上 ⇒ 结果必然是「`✅ 待办（…）`」。
    ⚠⚠ **实伤（2026-09-28，一晚两次）**：`A112` 与 `A76` —— 两次都是我翻完首标记、
       被 `tests/test_ledger_status_marks_are_ambiguous.py` 拦下、再人工回头修。
       ⇒ ⭐ **判据写在测试里只能【事后抓】，写在【制造它的工具】里才能【事前拒】** ✓

    ⚠ 判据来源是**共享**的（`backlog_status.creates_ambiguous_head`）——
       ⛔ 本文件不另写一份正则（本仓教训：两张表各缺不同的词 ⇒ 改一处 ≠ 治好一类）。

    ⚠ 边界：**只拒「新造」** —— 账本里**已经存在**的那些（普查基线 21 条）⛔ **不碰**
       （⚠ 逐条歧义：有的尾巴写着「✅ 已收口…」⇒ 首标记是对的；清零 = 逐条改判决 = 决定）。
       ⭐ 且只在本命令**真的会改到首标记**时才可能触发（`--set-lead` 那条路）。
    """
    if allow:
        return
    try:
        new_cell = new_row.split("|")[status_idx if status_idx is not None else -2]
        old_cell = old_row.split("|")[status_idx if status_idx is not None else -2]
    except IndexError:
        return
    # ⚠⚠ 2026-09-28 修（**实测出来的洞**）：必须用【与 `parse()` 同一个归一化】= `BS._clean`。
    #   实伤：`A100` 收口时，`--set-lead ✅` 作用在格首写着 `⏳ **待做（…）**` 的行上
    #   ⇒ 结果 `✅ **待做（…）` —— ⛔ **本闸放行了**，而 `tests/…ambiguous…` 当场变红。
    #   ⭐ 根因：**同一格被喂了【两个形式】** —— `parse()` 走 `_clean()`（剥掉 `**`）⇒ 测试端看得见；
    #     而这里喂的是**生格**（`split` 出来的原文）⇒ `creates_ambiguous_head` 的正则是
    #     `^\s*(?:✅|…)\s*(待…)` ⇒ ⚠ **`**` 不是空白 ⇒ 不命中** ⇒ ⛔ **工具盲、测试明**。
    #   ⚠ 而 `**`（粗体）正是本账本**最常见的写法** ⇒ 所以这不是边角，是【主干】。
    #   ⭐ 与 `parse()` 同源 ⇒ 归一化也**不另写一份**（本仓教训：两张表各缺不同的词 ⇒ 改一处 ≠ 治好一类）。
    if BS.creates_ambiguous_head(BS._clean(new_cell)) \
            and not BS.creates_ambiguous_head(BS._clean(old_cell)):
        raise SystemExit(
            "⛔ 这一步会**造出**「完成类首标记 + 待办词」的歧义形状：\n"
            "     新格首 = %r\n"
            "   ⇒ ⚠ 该行会被算成【已收口】（`_is_done` 只看首标记），\n"
            "     而格内文字说「还有事要做」⇒ **它在「未收口」里是隐形的**。\n"
            "   本仓的设计方向（提交 3acfa9c 逐字）：引入 🧊(已裁决)/📝(记录) "
            "就是为了让 ✅ 不再兼表「不是待办」。\n"
            "\n"
            "   ⭐ 处方（二选一，⛔ 别绕）：\n"
            "     ① **证明确实做完了** ⇒ 用 `update-cell --col <末格>` 把格首那个\n"
            "        「待办/待做」**一并改成**「已处置」之类（⚠ 其余逐字保留）——\n"
            "        ⛔ 手工编辑账本是被禁的，本工具是唯一出口；\n"
            "     ② **其实没做完** ⇒ ⛔ 别翻首标记（那正是本闸要防的盲闭）。\n"
            "   ⚠ 确实需要保留那个形状（极少见）⇒ 显式加 `--allow-ambiguous-mark`，"
            "并在随后的提交信息里说明理由。\n"
            % (new_cell.strip()[:40],))


def _snap() -> tuple:
    """⭐ 读账本**之前**记一个【版本指纹】—— 供写之前核对「我读的那份还在不在」。

    ⚠ 口径 = `(st_mtime_ns, st_size)`。
    ⭐ 用 **`st_mtime_ns`**（⛔ 不用 `st_mtime` 浮点）：⚠ 并发多发生在**同一秒内**，
    浮点分辨率不够 ⇒ ⭐ 会**假绿**。
    """
    st = LEDGER.stat()
    return (st.st_mtime_ns, st.st_size)


def _write_guarded(lines: list, snap: tuple, extra: str = "") -> None:
    """⚠⚠ **写之前核对：我读的那份账本，还没被别人换过。**（⭐ 本工具 **5 个**写回点全靠它）

    ## 为什么有它（2026-09-27 实测的一条【静默】丢失路径）

    ⭐ 本工具每个写回点都是 `[整文件 read] → 改 → [整文件 write]`，
    ⚠ **而读与写之间【没有任何】「文件有没有被换过」的核对** ⇒
    ⭐ 并发时**后写者赢**，⚠ **前者的改动【整文件级】丢失**，
    ⚠ **而文件仍然合法** ⇒ ⭐ **形状守卫（竖线数 / 格数 / `_is_done`）全绿** ⇒ ⛔ **静默**。

    ⚠⚠ **而它的理由【不是】「已经发生过 N 次」** —— ⭐ 这一点我第一版写错了，**订正如下**：

    ⛔ **我原来写「`✅ → ⏳` 静默发生过 6 次」，而那句【未证明】**
    （⚠ 邻会话 `<USER>-f5` 逐条复核后推翻）：⭐ 其中**至少两笔是【有意的】** ——
      · `7cc7412`（09-27 08:22）提交信息逐字「**撤回 `A84`/`A86` 两条误闭**」（依据 `k_rules`）
      · `1eef3bb`（09-27 08:20）逐字「**撤回我本会话的 4 条误闭**」
    ⇒ ⭐ **「静默」这个前提【不成立】**（⚠ 另 4 笔**未逐笔核** ⇒ 也⛔ 不能反过来说「都不是」）。

    ⭐ **所以本闸的正当理由改成一个【与历史无关】的**：
    > **`read_text` → 改 → `write_text`（整文件）而中间【无版本核对】—— 这个形状本身就缺一道闸。**
    ⚠ 它**不需要**「已经发作过」来论证；⭐ 而**用未证明的「N 次」去论证它**，正是把一条
      **没核过的量**当成前提 —— ⚠ 那是本仓反复吃的那一类（见 `work-style-authority-source-bypassed`）。

    ⚠ 而这条闸**代价为零**：⭐ 单人正常路径下 `mtime_ns/size` 不变 ⇒ **不触发**
    ⇒ ⭐ **不是取舍，是补一道本该有的闸**（⭐ 形状由邻会话 `<USER>-f5` 给出，我实现并双向喂靶）。
    """
    now = _snap()
    if now != snap:
        raise SystemExit(
            "⛔⛔ **竞态：我读的那份账本，在我改它之前已被别人换过** ⇒ 拒绝写。\n"
            "   ⭐ 读时 (mtime_ns, size) = %r\n"
            "   ⭐ 现在                  = %r\n"
            "   ⚠ 照写下去会【整文件级】覆盖掉那期间别人的改动\n"
            "      （⚠ 而形状守卫全绿 ⇒ 那种丢失【没有任何症状】）。\n"
            "   ⇒ 处置：⭐ **重跑本命令**（它会重新读当前版本）。%s" % (snap, now, extra))
    # ⚠⚠ 2026-10-06 —— ⛔ `newline` 必须显式给 `""`（默认 `None` ⇒ Windows 上把每个
    #   `\n` 翻译成 `\r\n`）。`read_text`（:291）已过通用换行归一（`\r\n`→`\n`），
    #   默认的 `write_text` 又把它整文件翻回 CRLF ⇒ ⭐ **每一次 append 都把整文件变成 CRLF**。
    #   ⚠ 而本仓 `core.autocrlf=true` **并不**替它兜底（实测，2026-10-06，同一份工作区文件）：
    #     · `git hash-object -- <path>` 走 clean filter ⇒ 给出 **LF** 版 sha；
    #     · `git add -- <path>` 落库的却是 **CRLF** blob（`ls-files --eol` = `i/crlf`）
    #       ⇒ `git diff --cached --numstat` = **4954/4954**（整文件）。
    #   ⭐ 后果不是「行尾难看」：整文件算新增 ⇒ `tests/test_new_ledger_rows_have_id_shape.py`
    #     会去扫**存量**行的首格（`#7-a` / `T10-b` 那类历史畸形）⇒ **提交被挡**。
    #     ⚠ 2026-10-06 真的发生过一次，代价 = 一整轮取证，最后只能走
    #       「工作区外构造 blob + `update-index --cacheinfo`」才提交得进去。
    #   ⭐ 修法 = 写死 LF，让【写下去的】与【HEAD 里那份】同一口径。
    #   ⚠ ⛔ 本轮**不新增**回归闸（`MECH_FROZEN`）：本条只修形状，⛔ 不加守卫、⛔ 不生成待办。
    LEDGER.write_text(chr(10).join(lines), encoding="utf-8", newline="")


def cmd_append(a) -> int:
    txt = io.open(a.text_file, encoding="utf-8").read().strip("\n")
    if "|" in txt:
        raise SystemExit("⛔ 追加文本含裸竖线 U+007C —— 会触发 tests/test_ledger_cell_counts")
    # ⚠⚠ 2026-09-26 加（**我自己刚踩过**）：文本文件里只要有**内部换行**，
    #   写下去就会把**一个账本行切成两行** —— 而下面那道「格数必须不变」的断言
    #   ⛔ **看不见它**：`_cells` 用 `s.strip("|")`（剥掉两端所有竖线）算格数，
    #   所以 `… | 开 |` 与 `… | 开 TEXT`（终止符没了）**都得到 3 格**。
    #   ⭐ 实测：那次只有**独立**的 `tests/test_ledger_cell_counts.py::test_no_truncated_rows`
    #   抓住了它 —— ⭐ **两道闸，一道瞎一道亮**，而瞎的那道正是本文件自己的。
    #   ⇒ 判据：**别让输入带着能破坏结构的东西进来**（同族：`work-style-guard-shape-default-deny`
    #     「白名单守卫对名单外的东西永远沉默」）。
    if "\n" in txt:
        raise SystemExit(
            "⛔ 追加文本含【内部换行】—— 那会把一个账本行切成两行（终止符 | 会丢），\n"
            "   而「格数不变」那道断言**看不见**这种破坏。\n"
            "   ⇒ 把文本压成**一行**再来；⚠ 换行请写成全角空格或分号，⛔ 别留真换行。\n"
            "   （⚠ 本仓教训：描述一个图案与避免该图案在纯文本里天然冲突 —— 本句本身\n"
            "     就差点又踩一次，所以这里**只描述、不示范**。）")
    src = LEDGER.read_text(encoding="utf-8")
    _s = _snap()
    L = src.split("\n")
    i = _resolve(src, a.row)
    if not L[i].rstrip().endswith("|"):
        raise SystemExit("⛔ 该行不以竖线结尾，不能用「插在末格之内」的写法")

    new = L[i]
    # ⚠ 2026-10-31（`A136`）：状态格位置由 `backlog_status` 定，⛔ 不假设是末格。
    st_idx = _status_idx(src, i)
    if a.set_lead:
        if a.set_lead not in (BS.DONE_MARKS + BS.NOT_TODO_MARKS):
            raise SystemExit(
                "⛔ --set-lead 只接受「收口类」标记 %r；\n"
                "    ⛔ 若你想改成在办/待做类（⏳/⛔/🚧），那不是本工具的事 —— 请人工确认。"
                % (BS.DONE_MARKS + BS.NOT_TODO_MARKS,))
        cells = new.split("|")
        cells[st_idx] = _set_lead(cells[st_idx], a.set_lead)
        new = "|".join(cells)
        assert BS._lead_mark(new.split("|")[st_idx]) == a.set_lead, "⚠ 换首标记没生效"

    new = new.rstrip()[:-1].rstrip() + " " + txt + " |"
    _refuse_ambiguous_mark(new, L[i], getattr(a, "allow_ambiguous_mark", False),
                           status_idx=st_idx)
    verdict = _guards(new, L[i], a.allow_status_flip or bool(a.set_lead), status_idx=st_idx)
    if a.set_lead and not BS._is_done(new.split("|")[st_idx]):
        raise SystemExit("⛔ 换了 %r 之后该行仍被判【未收口】—— ⛔ 收口失败，已中止" % a.set_lead)
    L[i] = new
    _write_guarded(L, _s)
    print("✅ append 成功 · 锚点=%r · 首标记=%s · %s"
          % (a.row, (a.set_lead or "未改"), verdict))
    return 0


def cmd_insert_row(a) -> int:
    row = io.open(a.text_file, encoding="utf-8").read().strip("\n")
    if "\n" in row:
        raise SystemExit("⛔ 新行里不许有换行")
    src = LEDGER.read_text(encoding="utf-8")
    _s = _snap()
    L = src.split("\n")
    i = _resolve(src, a.after)
    cells = row.split("|")
    # ⚠⚠ 口径：⚠ **必须两侧同尺**。本文件的 `row.split("|")` 把两端空段也数进去（`| A | B |` ⇒ 4），
    #   而同侪的 `_cells()` 用 `strip("|")` 剥掉两端（⇒ 2）—— ⭐ **实测差 2**（3 vs 5，2026-09-30）。
    #   ⛔ 混用会让**每一次** insert 都假红 ⇒ ⭐ 宽度一律用同侪那把尺，⛔ 不自己再数一遍。
    anchor_w = len(CR._cells(L[i]))
    if len(CR._cells(row)) != anchor_w:
        raise SystemExit("⛔ 新行格数 %d 与锚点行 %d 不一致" % (len(CR._cells(row)), anchor_w))
    # ★★ 2026-09-30（账本 `A99`）：**格数的权威来源是【该表的分隔行】，⛔ 不是锚点行**。
    #   ⚠ 锚点行是【代理】—— 它自己坏掉时，代理会跟着一起错（准则16：能直接量就别用代理）。
    #   ⭐ 直接量 = 同侪的 `table_width_of`（分隔行只由 `-`/`:`/`|`/空格组成 ⇒ 可无歧义识别）。
    w_tbl = _table_width_of(src, a.after)
    # ⚠⚠ 方向二（2026-09-30 重量时当场看见的）：⭐ 若锚点是【表头行】**它自己的分隔行在它下面**
    #   ⇒ `table_width_of` 往回找会取到**上一张表**的分隔行 ⇒ ⛔ **假红**。
    #   ⭐ 实测（同一轮）：账本 138 张表 / 925 数据行里，**数据行宽 ≠ 本表宽 = 0**
    #     ⇒ 这条闸对【数据行锚点】零假红；⚠ 而表头行是另一类 ⇒ 必须单独放行。
    _nx = L[i + 1].strip() if i + 1 < len(L) else ""
    _is_hdr = (set(_nx.replace("|", "").replace("-", "").replace(" ", "").replace(":", "")) == set()
               and _nx.startswith("|"))
    if _is_hdr:
        print("⚠ 锚点行是【表头行】（分隔行在它下方）⇒ ⭐ 权威宽度**不适用**（会取到上一张表）"
              "⇒ 本轮退回【锚点行 %d 格】作**代理**" % anchor_w)
    elif w_tbl is None:
        print("⚠ **判不了**该表宽度（上方没有可识别的分隔行）—— ⛔ 这不等于「没问题」；"
              "本轮退回【锚点行 %d 格】作**代理**，⚠ 请人工核一眼" % anchor_w)
    elif w_tbl != anchor_w:
        raise SystemExit(
            "⛔ **锚点行自己就是坏的**：它 %d 格，而该表【分隔行】声明 %d 格\n"
            "   ⭐ 判据来源 = `scripts/_check_ledger_row.py::table_width_of`（⛔ 不是锚点行）\n"
            "   ⇒ ⚠ 照它插新行会把这处坏**复制下去** ⇒ **先修锚点行，再立新条**" % (anchor_w, w_tbl))
    # ⚠ 2026-10-31（`A136` 的**第三处**）：原来写 `cells[-2]` ⇒ 在状态格 ≠ 末格的表上
    #   读到的是**别的那一格**。⭐ 判据仍问 `backlog_status`（锚点行的状态格列号 = 新行同一列；
    #   锚点若是表头行，`status_index_for_line` 也会把列号算出来）。
    _si_new = _status_idx(src, i)
    last = cells[_si_new]
    got = BS._state_of(last)
    if a.expect and got != a.expect:
        raise SystemExit("⚠ 新行被判成 %r，你声明的是 %r —— ⛔ 停手核一遍" % (got, a.expect))

    # ★★ 2026-09-26：**立新条之前先查【那个对象】在不在册** —— 默认拒绝。
    #   ⚠ 起因：我同一天立了 4 条【重复或更弱的】条目（`A90/A91` · `A102` · `A104` ·
    #     `A105`←总账里早有 `N12`）⇒ ⭐ **共同根因：立新条前没先 grep 那个对象的表名/符号名**。
    #   ⚠ 本仓早有教训「进域先列名字再 grep」（`work-style-list-domain-files-before-grep`）
    #     —— ⭐ 那条我记着，但**没做成能跑的**。本条就是把它做成能跑的。
    if a.object:
        hits = _find_mentions(src, a.object)
        if hits and not a.allow_duplicate:
            print("⛔ 账本里【已有条目】提到 %r —— **默认拒绝立新条**（命中 %d 处）："
                  % (a.object, len(hits)))
            for n, first, seg in hits[:8]:
                print("    :%-5d 首格=%-10s …%s…" % (n, first, seg[:70]))
            raise SystemExit(
                "\n  ⇒ ⭐ **先判断是「合并进那一条」还是「确实另立」**：\n"
                "     ① 若同一对象 ⇒ ⛔ **别立新条**，去那条上 append（`append --row`）；\n"
                "     ② 若确实不同对象 ⇒ 加 `--allow-duplicate`，并在新条里**写明与谁的区别**。\n"
                "  ⚠ 这条闸只【报行】，⛔ 不判——判的是你。")

    L.insert(i + 1, row)
    _write_guarded(L, _s)
    print("✅ insert-row 成功 · 插在 %r 之后 · 新行判定 = %s" % (a.after, got))
    return 0



def cmd_update_cell(a) -> int:
    """[2026-09-26] update-cell -- REPLACE a row's last cell (executor for audit action=update_cell).

    WHY THIS EXISTS -- the "perpetual motion" fix:
      The 2026-09-25 audits produced **75 rows with action=update_cell** (62 still counted as open).
      This tool only had `append` and `insert-row` => **those prescriptions were STRUCTURALLY
      UNEXECUTABLE** => hand-editing the ledger is forbidden => they just accumulated =>
      the next session re-investigated the same rows and produced ANOTHER audit.

    DIFFERENCE FROM `append` (do not mix them up):
      * `append`      = ADD text after the existing last cell (original text is kept)
      * `update-cell` = REPLACE the last cell (the original text is DISCARDED)
      => destructive, hence dry-run by default and an explicit `--apply`.
      ** Want "keep original + add a correction"? use `append`. **
         This one is for a whole cell that has gone stale and should be rewritten.

    The old cell is printed before writing, so it stays recoverable from the transcript.
    """
    import io

    txt = io.open(a.text_file, encoding="utf-8").read().strip()
    if "|" in txt:
        raise SystemExit("BAD: text contains a bare pipe U+007C -- would trigger tests/test_ledger_cell_counts")
    if chr(10) in txt:
        raise SystemExit("BAD: text contains an internal newline -- would split one ledger row into two"
                         " (same rationale as cmd_append; see its comment for the full story)")
    src = LEDGER.read_text(encoding="utf-8")
    _s = _snap()
    lines = src.split(chr(10))
    i = _resolve(src, a.row)
    old = lines[i]
    if not old.rstrip().endswith("|"):
        raise SystemExit("BAD: this row does not end with a pipe, cannot replace its last cell")
    cells = old.split("|")
    # ⚠ 2026-09-26（窗口 857d5316）：加 `--col N`（1-based）。**默认仍是末格 ⇒ 行为与从前逐字相同**
    #   （⛔ 零破坏）。加它的原因：实测 `89` 那类**旧断言在 `desc`（第 2 格）**，
    #   而本工具此前**无法指定格** ⇒ 那一整类订正**结构上无工具可用**（① 是「永动机」那个理由的同一形状）。
    # ⚠ 列号口径：`cells[0]` 是第一根 `|` 之前的空串 ⇒ **第 N 格 = cells[N]**（N 从 1 起）。
    if a.col is None:
        idx = -2                      # 末格（原行为）
    else:
        n_cells = len(cells) - 2      # 去掉首尾空串后的格数
        if not (1 <= a.col <= n_cells):
            raise SystemExit("BAD: --col %d 越界（本行共 %d 格）" % (a.col, n_cells))
        idx = a.col
    # ⚠ 2026-10-31（`A136`）：**状态格的位置由 `backlog_status` 定**，⛔ 不假设是末格。
    st_idx = _status_idx(src, i)
    eff = idx if idx > 0 else len(cells) - 2      # 把「末格」的正数化，便于与 st_idx 比
    print("--- OLD cell #%s (kept for recovery) ---" % ("last" if a.col is None else a.col))
    print(cells[idx].strip()[:400])
    print("--- NEW cell ---")
    print(txt[:400])
    if st_idx != len(cells) - 2:
        print("⚠ 本行【状态格不是末格】：状态格 = 第 %d 格（表头点名的那一列）" % st_idx)
    cells[idx] = " " + txt + " "
    if a.set_lead:
        # ⚠ 2026-10-31（`A136`）：原来写 `a.col != len(cells)-2 ⇒ 拒` —— 那在
        #   **状态格不是末格**的 6 行上**结构上无法设置首标记**（半个修复，比不改更误导）。
        #   ⇒ 改成「首标记必须落在**状态格**上」，不再要求是末格。
        if eff != st_idx:
            raise SystemExit(
                "BAD: --set-lead 只能落在【状态格】上（本行状态格 = 第 %d 格%s）⇒ 你这次替换的是第 %s 格。"
                % (st_idx,
                   "，⚠ 本行状态格**不是**末格" if st_idx != len(cells) - 2 else "",
                   "末格" if a.col is None else a.col))
        if a.set_lead not in (BS.DONE_MARKS + BS.NOT_TODO_MARKS):
            raise SystemExit("BAD: --set-lead only accepts closing marks: %r" % (BS.DONE_MARKS + BS.NOT_TODO_MARKS,))
        cells[idx] = _set_lead(cells[idx], a.set_lead)
    new = "|".join(cells)
    _refuse_ambiguous_mark(new, old, getattr(a, "allow_ambiguous_mark", False),
                           status_idx=st_idx)
    verdict = _guards(new, old, a.allow_status_flip or bool(a.set_lead), status_idx=st_idx)
    if not a.apply:
        print("[dry-run] nothing written. add --apply to write.")
        print("   verdict would be: " + str(verdict))
        return 0
    lines[i] = new
    _write_guarded(lines, _s)
    print("OK update-cell row=%r lead=%s %s" % (a.row, (a.set_lead or "unchanged"), verdict))
    return 0



# ───────────────────── set-id（2026-09-27，邻会话 <USER>-63 提，我实现） ─────────────────────

# ⚠⚠ **为什么有它**（⚠ 邻会话那次的**现场**比任何抽象描述都强）：
#   它在给账本 `:219` 补编号时，按「**铸号之前先 grep 对象名**」查出 ——
#   ⭐ `:219` 是**已闭条目 `A25` 的原始事实行**，⛔ 不是孤儿 ⇒ ⚠ **它差一步铸出一个重复条目**。
#   ⭐ 而本仓的「幽灵」族防的是**漏登记**，那次差点造出的是**多登记** ——
#   ⚠ **两者共用同一个根因**：**没有编号铸造器 ⇒「这个对象有没有号」只能靠人记**（⭐ `A44` 那条）。
#
# ⚠ **但它只【校验】，⛔ 不【铸号】** —— 这是有意的：
#   本仓有**空号**（`A113`）也有**洞**，⇒「下一个号」取 `max+1` 还是**填洞**是一个**决定**，
#   ⛔ 不该由一个工具替人定。⇒ **调用者显式给号，本命令只负责证明那个号【能用】**。

def _id_regex():
    """⭐ 复用 `backlog_status.parse()` 的 id 正则（⛔ 不另写一个 —— 见守卫③）。"""
    import re
    src = (pathlib.Path(__file__).resolve().parent / "backlog_status.py").read_text(encoding="utf-8")
    m = re.search(r're\.match\(r"([^"]*\\d\+\$)"', src)
    if not m:
        raise SystemExit("⛔ 读不到 backlog_status 的 id 正则 —— 本守卫③不可用，⛔ 拒绝执行"
                         "（⛔ 不用一个我自己编的正则去校验别人认不认）")
    return re.compile(m.group(1)), m.group(1)


def cmd_set_id(a) -> int:
    """[2026-09-27] set-id -- 给一行的【首格】换一个编号，并证明那个号能用。dry-run 默认。"""
    import re
    lines = LEDGER.read_text(encoding="utf-8").split(chr(10))
    _s = _snap()
    src = chr(10).join(lines)
    i = _resolve(src, a.row)
    old = lines[i]
    cells = old.split("|")
    n_cells = len(cells) - 2
    if n_cells < 1:
        raise SystemExit("BAD: 这行没有格")
    cur = cells[1].strip()

    # ⭐ 守卫③：**形状** —— 新号必须能被 `parse()` 认。
    #   ⚠ 这条最要命：`A89` 记的病就是「**带后缀的 id 被 parse() 静默丢弃**」
    #   ⇒ ⭐ **加了号而不入册 = 白加，且看不出来**。
    pat, pat_src = _id_regex()
    if not pat.match(a.new_id):
        raise SystemExit(
            "⛔ 守卫③：%r **不符合 `parse()` 的 id 正则** %s ⇒ ⭐ 加了它**也不入册**"
            "   （⚠ 这正是账本 `A89` 记的那一类：**带后缀的 id 被静默丢弃**）" % (a.new_id, pat_src))

    # ⭐ **守卫③b（邻会话 <USER>-63 提，我实现）：铸号之前先 grep 对象名**。
    #   ⚠ 它只能做成「**报行不判**」—— 因为**对象名 ⇄ 编号的映射不在机器的数据里**
    #   （⚠ 它只在人的脑子里和格子里）⇒ ⛔ 工具不该假装能判断「该不该立」。
    #   ⭐ 形状与 `insert-row --object` **逐字相同**（⚠ 挂已有通道，⛔ 不另立一套）：
    #   那条闸自己的话就是判据 —— 「**只报行，⛔ 不判 —— 判的是你**」。
    if a.object:
        m_hits = _find_mentions(src, a.object)
        if m_hits and not a.allow_duplicate:
            print("⛔ 账本里【已有条目】提到 %r —— **铸号前先看这个**（命中 %d 处）："
                  % (a.object, len(m_hits)))
            for n, first, seg in m_hits[:8]:
                print("    :%-5d 首格=%-10s …%s…" % (n, first, seg[:70]))
            raise SystemExit(
                "\n  ⇒ ⭐ **先判断「这个对象是不是已经有主了」**：\n"
                "     ① 若已有主 ⇒ ⛔ **别铸新号**，去那一条上 append/update-cell；\n"
                "     ② 若确实另立 ⇒ 加 `--allow-duplicate`，并在提交信息里写明与谁的区别。\n"
                "  ⚠ 这条闸只【报行】，⛔ 不判 —— 判的是你。\n"
                "  ⚠ 而它拦的**不是一个假设**：邻会话实测靠它查出 `:219` 是**已闭条目 `A25` 的原始事实行**\n"
                "     （⛔ 不是孤儿）⇒ ⚠ **差一步铸出一个【重复条目】**。")

    # ⭐ 守卫①②：**不撞 / 不复用** —— ⚠ 全账本**逐行**查，且**含 `closed:` 留底**
    #   （⚠ 留底里的号 = **曾经用过** ⇒ 复用它会造出「一条号指两件事」）。
    #   ⭐ **按原样拼写精确匹配，⛔ 不归一化**（本仓 `A61` vs `#61` 的教训：
    #   归一化会让不相干的编号互相命中）。
    hits = []
    for n, ln in enumerate(lines, 1):
        if not ln.startswith("|"):
            continue
        c = ln.split("|")
        if len(c) < 2:
            continue
        fid = c[1].strip()
        fid_cmp = fid.replace("*", "").replace("~", "").strip()
        if fid_cmp == a.new_id:
            hits.append((n, fid, ln[:70]))
    if hits and not a.allow_collision:
        print("⛔ 守卫①②：编号 %r 在账本里**已经出现**（⚠ 含留底）⇒ 拒绝：" % a.new_id)
        for n, fid, ln in hits:
            print("     行%-5d 首格=%r  %s" % (n, fid, ln))
        raise SystemExit("⛔ 若确实要用它（⚠ 那是【决定】不是清理）⇒ 显式加 --allow-collision，"
                         "并在提交信息里写清为什么")

    print("--- OLD 首格 #1 (kept for recovery) ---")
    print(cur[:200])
    print("--- NEW 首格 ---")
    print(a.new_id)
    if hits:
        print("⚠ --allow-collision：撞了 %d 行" % len(hits))
    cells[1] = " **%s** " % a.new_id
    new = "|".join(cells)
    verdict = _guards(new, old, True)   # ⚠ 改编号不改判决 ⇒ 但首格变了 ⇒ 用 allow_flip 放过形状闸
    if not a.apply:
        print("[dry-run] nothing written. add --apply to write.")
        print("   verdict would be: " + str(verdict))
        return 0
    lines[i] = new
    _write_guarded(lines, _s)
    print("OK set-id row=%r cur=%r -> new=%r %s" % (a.row, cur, a.new_id, verdict))
    return 0


def cmd_selftest(a) -> int:
    """⭐ 准则10：拿【已知会失败】的样本喂一遍，证明这些闸真的会红。"""
    import tempfile
    base = "| **X** | 说明 |  实测（AST 扫描 + 子进程复现）。⚠ 未核：某处 |"
    cases = [
        ("裸竖线", "有竖线 U+007C 的文本", base, "|", None, True),
        ("状态翻转", "含修辞性标记词的文字", base, "⚠ 订正：⛔ 不猜", None, True),
        ("格数变化", "append 到行尾之外", base, "ok", None, True),
    ]
    # ⭐⭐ 2026-09-28 加：**「造出歧义形状」那道闸的喂靶**（⚠ 与上面三条分开写，
    #   因为这条**不是** `_guards()` 的判定，而是一个**前置拒绝** `_refuse_ambiguous_mark`）。
    #   ⚠⚠ 为什么必须有这块喂靶：**本仓一晚被这个形状咬了两次**（`A112`/`A76`）——
    #     两次都是我翻首标记、被测试拦下、再人工回头修 ⇒ ⭐ 判据落到工具里之后，
    #     **必须证明它真的会拒**，否则只是把「事后抓」换成「一个恒不放行的假闸」。
    #   ⭐ 双向（准则 05）：① 「格首写着待办 + 翻成 ✅」⇒ **必须拒**
    #                    ② 「格首没写待办 + 翻成 ✅」⇒ **必须放行**（⛔ 否则闸恒真）
    _amb_bad = "| **X** | 说明 | ⏳ 待办（2026-09-24 登记） |"
    _amb_bad_new = "| **X** | 说明 | ✅ 待办（2026-09-24 登记） |"
    _amb_ok = "| **X** | 说明 | ⏳ 待办（2026-09-24 登记） |"
    _amb_ok_new = "| **X** | 说明 | ✅ 已处置（2026-09-24 登记） |"
    try:
        _refuse_ambiguous_mark(_amb_bad_new, _amb_bad, False)
        fails += 1
        print("  ✗ [歧义形状] 喂「✅ + 待办」⇒ **没拒**（⚠ 闸恒不放行/形同不存在）")
    except SystemExit:
        print("  ✓ [歧义形状] 喂「✅ + 待办」⇒ 如期变红 ✓")
    try:
        _refuse_ambiguous_mark(_amb_ok_new, _amb_ok, False)
        print("  ✓ [歧义形状·反向] 喂「✅ + 已处置」⇒ 如期放行 ✓")
    except SystemExit:
        fails += 1
        print("  ✗ [歧义形状·反向] 合法的收口也被拒 ⇒ ⚠ **闸恒真**，比不做更坏")
    # ⚠ 第三向：**已存在**的歧义行不该被这道前置拒（⛔ 它只拒【新造】）
    try:
        _refuse_ambiguous_mark(_amb_bad_new, _amb_bad_new, False)
        print("  ✓ [歧义形状·只拒新造] 原本就歧义的行 ⇒ 不因此被拒 ✓")
    except SystemExit:
        fails += 1
        print("  ✗ [歧义形状·只拒新造] ⚠ 连「本来就是那样」的行也拒 ⇒ 会挡住普查/订正类编辑")
    # ⭐⭐ 2026-09-28 第五向（**判据加宽当天补的**）：⚠ 原来只喂 `✅`，而**病不只在 `✅` 上** ——
    #   ⭐ 我当天就把 `A128` 写成了 `📝 待办`（`📝`=记录，在 `NOT_TODO_MARKS` 里、同样让行变 done）
    #   ⇒ ⚠ **旧判据看不见它** ⇒ 这一向就是那天缺的靶。
    #   ⭐ 判据（准则 23）：**喂靶的样本要覆盖【判据该拦的每一个形态】，⛔ 不是只喂你想起来的那一个**。
    for _mk in ("📝", "🧊"):
        _b = "| **X** | 说明 | ⏳ 待办（2026-09-24 登记） |"
        _a = "| **X** | 说明 | %s 待办（2026-09-24 登记） |" % _mk
        try:
            _refuse_ambiguous_mark(_a, _b, False)
            fails += 1
            print("  ✗ [歧义形状·%s] 喂「%s + 待办」⇒ **没拒**（⚠ 判据只覆盖了 ✅）" % (_mk, _mk))
        except SystemExit:
            print("  ✓ [歧义形状·%s] 喂「%s + 待办」⇒ 如期变红 ✓" % (_mk, _mk))
    # ⚠ 第四向：`--allow-ambiguous-mark` 必须真的能放行（否则那个开关是假的）
    try:
        _refuse_ambiguous_mark(_amb_bad_new, _amb_bad, True)
        print("  ✓ [歧义形状·开关] --allow-ambiguous-mark 如期放行 ✓")
    except SystemExit:
        fails += 1
        print("  ✗ [歧义形状·开关] ⚠ 覆盖开关无效 —— 它是个假开关")

    # ⭐ 重复登记闸（2026-09-26 加）：拿【真账本里确实有】的对象名喂它 ⇒ 必须报出来。
    # ⚠⚠ 2026-09-27 修（**既有缺陷，我加新用例时顺手抓到**）：
    #   原来 `fails = 0` **写在下面那段（原 `:454`）**，⚠ 而**本段 `:410` 就 `fails += 1` 了**
    #   ⇒ ⭐ **两个后果，都比「静默丢掉」重**：
    #     ① ⚠ **一旦这条闸命中 ⇒ `fails` 未定义 ⇒ `NameError` ⇒ 整个 selftest 崩**
    #     ② ⚠ 即便不崩（⚠ 若将来有人在上面补了初始化），那个 `+1` 也会**被下面的 `fails = 0` 抹掉**
    #   ⇒ ⭐ 即：**这条「重复登记」检查从来没能在 selftest 里报过红**（⚠ 准则 20 的形状：
    #     **隐患一直存在，只是被「它从没命中过」这个默认值挡着**）。
    #   ⭐ 修法：**把初始化前移到本段之前**（⚠ 下面那行 `fails = 0` 已删）。
    fails = 0
    # ⚠ ⭐ 2026-09-27: 这行原来就在这里 —— 已前移到「重复登记」段之前（见那里的注释）。
    _t = LEDGER.read_text(encoding="utf-8")
    _known = "etf_premium_daily"          # ⚠ 实账本里确有多条提到它（A104/A105/N8…）
    _gone = "__zzz_never_in_ledger__"
    _dup_hit = len(_find_mentions(_t, _known))
    _dup_miss = len(_find_mentions(_t, _gone))
    print("  ✓ [重复登记] 已知对象 %r ⇒ 命中 %d 处（须 >0）" % (_known, _dup_hit))
    print("  ✓ [重复登记] 臆造对象 %r ⇒ 命中 %d 处（须 =0）" % (_gone, _dup_miss))
    if _dup_hit == 0 or _dup_miss != 0:
        fails += 1
        print("  ✗ [重复登记] 闸没分辨出来 —— ⚠ 它要么恒真要么恒假")

    # ⭐⭐ 2026-09-27 加（邻会话 `<USER>-f5` 提，我实现）：`repair-row` 的【形状断言】。
    #   ⚠ 它守的是【改法本身】，⛔ 不只是【那次输入】——
    #     ⭐ `_guards()` 是**运行期**判定（⚠ 只在那次输入越界时红）；
    #     ⭐ 形状断言在【代码改法越界】时就红（⚠ 哪怕这一次输入恰好没踩到）。
    #   ⭐ 本命令的边界：**只该【搬竖线】，⛔ 不该碰末格（= 状态格）的内容** ——
    #     ⚠ 而它与 `test_trade_memory_failure_is_audible.py:15` 那条「静态断言：那段 except 里
    #       不许出现 raise/return」**逐字同形**（⭐ 邻会话指出的那一半）。
    _self_src = pathlib.Path(__file__).read_text(encoding="utf-8")
    _seg = _self_src[_self_src.index("def cmd_repair_row"):_self_src.index("def main()")]
    _forbidden = [w for w in ("_set_lead(", "cells[-2]") if w in _seg]
    print("  ✓ [形状断言] repair-row 段内不含 %r ⇒ %s"
          % (("_set_lead(", "cells[-2]"), "OK" if not _forbidden else "⛔ 越界 %r" % _forbidden))
    if _forbidden:
        fails += 1
        print("  ✗ [形状断言] ⚠ repair-row 动了它不该动的东西（末格/首标记）")
    #   ⭐ 而形状断言自己也必须**喂靶**（准则 10：它凭什么会红？）——
    #     ⚠ 拿一个【已知会违规】的合成段喂同一条判据 ⇒ 必须命中。
    _fake = "def cmd_repair_row(a):\n    _set_lead(x)\n"
    print("  ✓ [形状断言·喂靶] 喂一个含 `_set_lead(` 的合成段 ⇒ 命中 %s（须 True）"
          % any(w in _fake for w in ("_set_lead(", "cells[-2]")))
    if not any(w in _fake for w in ("_set_lead(", "cells[-2]")):
        fails += 1
        print("  ✗ [形状断言·喂靶] ⚠ 这条判据【恒假】—— 它对已知坏样本都失明")

    # ⭐ 2026-09-27 加：`repair-row` 的**修复逻辑**也要喂靶（⚠ 真实的畸形形状，⛔ 非合成）。
    #   ⭐ 形状取自**本工具真实修过的那一行**（`:302`，2026-09-27）：
    #     ⚠ 它 `pipes` 数目本来就对（4 格 = 5 根）⇒ **唯一的病是「尾巴在最后一根 `|` 之后」**。
    _mal = "| **A9** | d | t | 状态格 | 尾巴落在终止符之后"
    if _mal.rstrip().endswith("|"):
        fails += 1
        print("  ✗ [repair 喂靶] ⚠ 我造的畸形样本【本来就以 | 结尾】⇒ 它测不出东西（恒真）")
    else:
        _h, _, _t = _mal.rpartition("|")
        _fixed = _h.rstrip() + _t.rstrip() + "|"
        _ok = (_fixed.rstrip().endswith("|") and _fixed.count("|") == _mal.count("|"))
        print("  ✓ [repair 喂靶] 畸形 %r ⇒ 修后 endswith|=%s 且 pipes 不变=%s"
              % (_mal[-24:], _fixed.rstrip().endswith("|"),
                 _fixed.count("|") == _mal.count("|")))
        if not _ok:
            fails += 1
            print("  ✗ [repair 喂靶] ⚠ 修法对这个已知畸形形状无效")
    # ⚠ ⭐ 2026-09-27: 这行原来就在这里 —— 已前移到「重复登记」段之前（见那里的注释）。
    for name, desc, old, txt, _u, should_fail in cases:
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", suffix=".txt",
                                         delete=False) as f:
            f.write(txt)
            path = f.name
        try:
            if name == "格数变化":
                new = old + " " + txt + " |"       # ⚠ 故意 append 在终止符【之外】
            else:
                new = old.rstrip()[:-1].rstrip() + " " + txt + " |"
            if name == "裸竖线" and "|" in txt:
                raise SystemExit("裸竖线")
            _guards(new, old, False)
            print("  ✗ [%s] 没红 —— ⚠ 闸漏了" % name)
            fails += 1
        except SystemExit as e:
            print("  ✓ [%s] 如期变红：%s" % (name, str(e).split("\n")[0][:78]))
        finally:
            pathlib.Path(path).unlink(missing_ok=True)
    # ⚠⚠ 2026-09-28 修：原来这一行写死「%d/3」（⚠ `3` 是**当年**只有 3 个检查点时的分母）。
    #   而**检查点早就多于 3 个了** ⇒ ⭐ **分母在说谎**：新加的那几项若失败，
    #   它会印「**3/3 如期变红**」**而退出码是 1** ⇒ ⛔ **打印说全好、退出码说失败**（准则 06 的形状）。
    #   ⭐ 修法：**⛔ 不再打印分母**（写死的分母必然腐烂），只报**未如期的项数**；
    #   ⚠ 「跑了几个」由**上面那一串 ✓ 行**去数 —— 那才是实测的、⛔ 不是声称的。
    print("\nselftest: 未如期 %d 项（⚠ 分母不再写死；跑了几个看上面的 ✓ 行）" % fails)
    return 1 if fails else 0


def cmd_repair_row(a) -> int:
    """[2026-09-27] `repair-row` —— 修一行**「尾巴落在行终止符【之后】」**的畸形行。dry-run 默认。

    ## 为什么有它（⚠ 真实事故：我本人，2026-09-27）

    ⭐ 我用 `insert-row` 立了一条新行（**写完整、含尾竖线**），
    ⚠ **然后我用 `printf ... >> <text-file>` 【追加】了一段「与某条的区别」** ——
    ⚠ **追加落到了那一行【终止符之后】** ⇒ ⭐ 结果：`pipes=5`（✅ 数目对）⚠ **但 `rstrip()` 不以 `|` 结尾** ❌
    ⇒ ⭐ `tests/test_no_truncated_rows` **当场变红**，⚠ **而它挡住了另一个会话的所有提交**。

    ⚠⚠ **为什么现有子命令都修不了它（我逐条实测）**：
      · ⛔ `update-cell` **拒** —— 它 `:31` 有断言 `if not old.rstrip().endswith("|")`（⭐ 那条断言本身是对的）
      · ⚠ `set-id` **能跑，但它只换【首格】** ⇒ 尾巴还在 ⇒ ⭐ 修完仍不以 `|` 结尾
      · ⛔ `set-id` **在这一行上连跑都跑不了** —— ⚠ 撞号时两行**首格完全相同** ⇒ 它按首格定位 ⇒ **拒「命中 2 行」**
    ⇒ ⭐ **而这两件恰好都需要同一个能力：按【行号】定位** ✅ ⇒ 本子命令就是这个能力。

    ## ⭐ 修法是【机械】的（⛔ 不是语义判断）

    那一行 `pipes` 数目**本来就是对的**（4 格 = 5 根）⇒ ⭐ 唯一的问题 =
    **最后那根 `|` 之后还有文本**。⇒ 做法：`head, _, tail = raw.rpartition("|")` ⇒
    ⭐ 新行 = `head.rstrip() + tail.rstrip() + "|"` ⇒ ⚠ **即把尾巴挪到最后一根 `|` 的【前面】** ✅

    ## ⛔ 三条守卫

    ① `--expect-id` **必须**匹配那一行的首格（⚠ **防行号漂 ⇒ 改错行**）
    ② 修完后**必须以 `|` 结尾**（⭐ 那正是本命令的目的，⚠ 不满足就拒）
    ③ 修完后**格数必须与修前**一致（⚠ 那就是「尾巴并入末格」而不是「多切一格」）
    """
    lines = LEDGER.read_text(encoding="utf-8").split(chr(10))
    _s = _snap()
    n = a.line
    if not (1 <= n <= len(lines)):
        raise SystemExit("⛔ --line %d 超出范围（账本共 %d 行）" % (n, len(lines)))
    raw = lines[n - 1]
    if not raw.startswith("|"):
        raise SystemExit("⛔ :%d 不是表行（不以 `|` 开头）" % n)

    # ⭐ 守卫①：行号必须对得上首格（⚠ 否则账本一动就行号漂 ⇒ 改错行）
    first = raw.split("|")[1].strip() if raw.count("|") >= 2 else ""
    fid_cmp = first.replace("*", "").replace("~", "").strip()
    if fid_cmp != a.expect_id:
        raise SystemExit(
            "⛔ 守卫①：:%d 的首格是 %r，⚠ 而 `--expect-id` 给的是 %r"
            " ⇒ ⭐ **行号漂了**（⚠ 别改错行）" % (n, fid_cmp, a.expect_id))

    if raw.rstrip().endswith("|"):
        print("⭐ :%d 已经以 `|` 结尾 ⇒ **无需修**（⛔ 幂等：跑第二遍不会改任何东西）" % n)
        return 0

    head, _, tail = raw.rpartition("|")
    new = head.rstrip() + tail.rstrip() + "|"
    if not new.rstrip().endswith("|"):
        raise SystemExit("⛔ 守卫②：修完后仍不以 `|` 结尾 ⇒ 拒（⚠ 那是本命令的唯一目的）")

    # ⭐ 守卫③：**复用 `_guards()`，⛔ 不重写一遍**（邻会话 `<USER>-f5` 提醒，我采纳）。
    #   ⚠ 它的理由正是本次事故的教训：⭐ **同一个判据，要用在【所有该用的地方】** ——
    #     而我第一版在这里**手写了一遍「格数不变」**，⚠ 却**漏了它另一半：「状态中性」**。
    #   ⭐ 而「状态中性」在本命令上**特别容易破**：⚠ 我把尾巴并进末格 ⇒ **末格内容变了**
    #     ⇒ ⚠ 若那段尾巴里带一个 OPEN_MARK（`⛔`/`🚧`/`未做`/`待裁`…）⇒ ⭐ **判决会被静默翻转**。
    #   ⭐ `_guards` 恰好管这个（⚠ 它自己的报错文案就是这个形状）。
    # ⚠ 2026-10-31（`A136`）：补传 `status_idx`。⚠ 本行是**畸形行**（不以 `|` 结尾）⇒
    #   `split("|")` 比 `_cells()` 多 1 个首空串、**少 1 个尾空串**；两口径的 +1 对应关系不变。
    verdict = _guards(new, raw, a.allow_status_flip,
                      status_idx=_status_idx(chr(10).join(lines), n - 1))

    if a.new_id:
        pat, pat_src = _id_regex()
        if not pat.match(a.new_id):
            raise SystemExit("⛔ `--new-id` %r 不符合 `parse()` 的 id 正则 %s" % (a.new_id, pat_src))
        cells = new.split("|")
        cells[1] = " **%s** " % a.new_id
        new = "|".join(cells)

    print("--- OLD :%d (len %d, pipes %d, endswith| %s) ---"
          % (n, len(raw), raw.count("|"), raw.rstrip().endswith("|")))
    print("    " + repr(raw[-90:]))
    print("--- NEW (len %d, pipes %d, endswith| %s) ---"
          % (len(new), new.count("|"), new.rstrip().endswith("|")))
    print("    " + repr(new[-90:]))
    print("   " + verdict)
    if not a.apply:
        print("\n[dry-run] nothing written. add --apply to write.")
        return 0
    lines[n - 1] = new
    _write_guarded(lines, _s)
    print("\n✅ 已写 :%d" % n)
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p1 = sub.add_parser("append")
    p1.add_argument("--row", required=True)
    p1.add_argument("--text-file", required=True)
    p1.add_argument("--allow-status-flip", action="store_true")
    p1.add_argument("--set-lead", help="把首标记换成这个【收口类】单字符（✅/完/🧊/📝）")
    p1.add_argument("--allow-ambiguous-mark", action="store_true",
                    help="⚠ 覆盖「禁止造出『✅ + 待办词』歧义形状」那道闸 —— ⚠ 那是【决定】不是清理；"
                         "⚠ 用了请在提交信息里说明理由")
    p1.set_defaults(fn=cmd_append)
    p2 = sub.add_parser("insert-row")
    p2.add_argument("--after", required=True)
    p2.add_argument("--text-file", required=True)
    p2.add_argument("--expect", choices=["open", "done", "not_todo", "unknown"])
    p2.add_argument("--object",
                    help="本条讲的【对象名】（表名/符号名）⇒ 立条前先在账本里查它，"
                         "⛔ 已在册则**默认拒绝**（⭐ 防重复登记）")
    p2.add_argument("--allow-duplicate", action="store_true",
                    help="确认【不是同一对象】才加；⚠ 并请在新条里写明与谁的区别")
    p2.set_defaults(fn=cmd_insert_row)
    p4 = sub.add_parser("update-cell")
    p4.add_argument("--row", required=True)
    p4.add_argument("--text-file", required=True)
    p4.add_argument("--apply", action="store_true")
    p4.add_argument("--allow-status-flip", action="store_true")
    p4.add_argument("--set-lead")
    p4.add_argument("--allow-ambiguous-mark", action="store_true",
                    help="⚠ 覆盖「禁止造出『✅ + 待办词』歧义形状」那道闸 —— ⚠ 那是【决定】不是清理")
    # ⚠ 2026-09-26（窗口 857d5316）：--col N（1-based，默认 None = 末格 = 原行为，⛔ 零破坏）。
    #   加它的原因：实测有些**旧断言落在 `desc`（第 2 格）**，而本工具此前无法指定格
    #   ⇒ 那一整类订正结构上无工具可用（与「update_cell 处方不可执行 ⇒ 积压」是同一形状）。
    p4.add_argument("--col", type=int, default=None,
                    help="要替换第几格（1-based）；⛔ 默认不传 = 末格（与原行为逐字相同）")
    p4.set_defaults(fn=cmd_update_cell)
    p5 = sub.add_parser("set-id")
    p5.add_argument("--row", required=True, help="行锚点（必须是该行的前缀，且全账本恰好命中 1 行）")
    p5.add_argument("--new-id", required=True, help="⭐ 显式给的编号（⛔ 本工具不铸号、不猜下一个）")
    p5.add_argument("--apply", action="store_true")
    p5.add_argument("--allow-collision", action="store_true",
                    help="⚠ 覆盖「不撞已有号」守卫 —— 那是【决定】不是清理，须在提交信息里写理由")
    p5.add_argument("--object",
                    help="⭐ 铸号前先 grep 的【对象名】（⚠ 同 insert-row 的语义：只报行，⛔ 不判）")
    p5.add_argument("--allow-duplicate", action="store_true",
                    help="⚠ 覆盖「对象已有主」守卫 —— 须在新条里写明与谁的区别")
    p5.set_defaults(fn=cmd_set_id)
    # ⭐ 2026-09-27 加 `repair-row`（⚠ 真实事故驱动：见它的 docstring）。
    #   为什么需要它、以及为什么现有子命令都做不到，写在 `cmd_repair_row` 的 docstring 里。
    p6 = sub.add_parser("repair-row")
    p6.add_argument("--line", type=int, required=True,
                    help="⭐ **按行号**定位（⚠ 撞号时两行首格相同 ⇒ 文本锚点必然歧义）")
    p6.add_argument("--expect-id", required=True,
                    help="⭐ 守卫①：断言那一行的首格就是它（⚠ 防行号漂 ⇒ 改错行）")
    p6.add_argument("--new-id", default=None, help="⚠ 可选：顺便把首格换成这个号（⚠ 仍走 id 正则校验）")
    p6.add_argument("--apply", action="store_true", help="⛔ 不传 = dry-run")
    p6.add_argument("--allow-status-flip", action="store_true",
                    help="⚠ 覆盖「状态中性」守卫 —— ⚠ 那是【决定】不是清理")
    p6.set_defaults(fn=cmd_repair_row)
    p3 = sub.add_parser("selftest")
    p3.set_defaults(fn=cmd_selftest)
    a = ap.parse_args()
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())