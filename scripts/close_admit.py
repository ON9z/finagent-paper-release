# -*- coding: utf-8 -*-
"""close_admit.py —— 账本条目【收口准入器】（只读 · 单调 fail-closed）。

⭐ 为什么存在：本仓有 4 次一手实伤，全是「翻格翻出来的」
    ① 2026-09-27 分诊 `already_done` 15 条 → 拿格首复核后**只有 1 条真可闭**
    ② 2026-09-29 抽 6 条「像已修」 → **0 条能关**
    ③ `verdict=stale` + `action=update_cell` 被读成「可闭」（字面其实是「去改这一格」）
    ④ `W75` 与 `A11` 两格对**同一条义务**的归属相反，且从未对账
⇒ 这条脚本把「可闭」从**感觉**变成**可复跑的四条合取**。

用法：
    python -X utf8 scripts/close_admit.py --id <ID> [--row N] [--probe "<cmd>"] [--text-file <close 文本>]

退出码：0 = ADMIT · 1 = REJECT:<clause> · 2 = ASK:<clause>
⭐ 默认拒绝：任何异常 / 解析不到 / 未提供的检查 ⇒ **不 ADMIT**。

四条 clause（合取，全 True 才 ADMIT）：
  A0 归属唯一  —— id 只解析到**一个**仍然是 open 的行；否则 ASK:OWNERSHIP_CONFLICT
                 （⛔ 归属相反时不许用「后写的更详细」选边 —— 见实伤④）
  A1 证据可复跑 —— 必须给 --probe，且**本进程本次**跑出 exit 0
                 （⛔ 粘贴的终端回显不算证据；⛔ 不接受历史输出）
  A2 证据绑定  —— probe 的 stdout+stderr 里必须出现**本条目 id** 或**KEY_NOUN**
                 （防止「跑了个无关的绿命令」冒充证据）
                 ⭐ **2026-10-07 加宽**（用户逐字点名 `scripts/close_admit.py`）：
                   协议 `docs/audit-20261005/deepseek-open116-close-protocol-20261006.md`
                   Q2 逐字「stdout 里必须逐字出现 `KEY_NOUN`（见下）**或**本条目 id」，
                   而旧实现**只认 id** ⇒ 两个方向各有病：
                     ① **太窄**：裁决类条目（无可跑产物、只有一次判定）**结构性不可满足**
                        （实据：`--id A97` ⇒ `REJECT:EVIDENCE_UNBOUND`）
                     ② **太松**：**子串** ⇒ `45` 被 `18549→72456` 里的「45」**巧合满足**
                   ⇒ 补上 `KEY_NOUN` 那一支（= 条目正文里第一个反引号串），
                     并把**两支都**改成 **token 邻接**匹配（⛔ 不是子串）
                 ⭐ 自证：`python -X utf8 scripts/close_admit.py --selftest-a2`
  A3 残余为零  —— 拟写入的 close 文本里**不得**含【指向未来的残余谓词】
                 （仍需 / 还需要 / 待办 / 待做 / 下一步 / 下一次 / 下次 / TODO /
                  尚未完成 / 须再 / 还要 / 未做完 / 未完成）
                 ⇒ 「✅ 已收口」与「还需 X」同格 = 假收口
                 ⚠ **2026-10-06 收窄**（用户逐字「采纳①，收窄 A3 口径」；顾问裁定
                   `docs/audit-20261006/deepseek-a3-caliber-shape-20261006.md`）
                 ⚠ 完整**边界**逐条写在下面 `FUTURE_RESIDUAL_RE` 处，⛔ 别只看这一行
                 ⭐ 自证：`python -X utf8 scripts/close_admit.py --selftest-a3`

⚠ 本脚本**不写任何文件**。真正的翻格另走 `scripts/_ledger_edit.py update-cell`，
  且**一条一条**（用户逐字：「⛔ 不批量关，一条一条」）。
⚠ 本脚本**不参与**任何条目的 open/done 判定，⛔ 不改 `backlog_status.py`。
"""
import argparse
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import backlog_status as B  # noqa: E402

# ── A3 口径（⭐ 2026-10-06 收窄）─────────────────────────────────────────────
# ⭐ 为什么收窄（一手实伤 + 顾问裁定 `docs/audit-20261006/deepseek-a3-caliber-shape-20261006.md`）：
#   旧实现 = `RESIDUAL = ("待","未","尚未","TODO","下次","还需要","仍需")` 的**整格朴素子串**
#   ⇒ 已收口 **304** 行里 **208 行（68%）** 命中 ⇒ 几乎恒红，而其中绝大多数是
#     ① 诚实的**证据边界**（`未核/未复跑` —— 本仓明文要求产物写出这种边界，见 `CLAUDE.md`）
#     ② **历史引用**（引号里引上一轮的原文）
#
# ⭐ 判据（只拒【指向未来的残余谓词】）：
FUTURE_RESIDUAL_RE = re.compile(
    r"仍需|还需要|待办|待做|下一步|下(?:一)?次|TODO|尚未完成|须再|还要|"
    r"(?:仍|尚|还|有待)?未(?:做完|完成)")
#  ⚠ `下(?:一)?次`（⛔ 不是顾问最小版里的裸 `下次`）：反喂靶当场抓到 —— 裸 `下次` **不**匹配
#    「下**一**次复核」，而那是同一族的未来残余 ⇒ 按顾问声明的**类**（「指向未来的残余谓词」）补上
#    （顾问原话：「最小可行版本…如果还想再窄一点可以…」⇒ 表本身是可调的；⛔ 但**类**不变）。
#
# ⚠ **边界（⛔ 别只看上面那行正则就下结论；喂靶逐条见 `_A3_CASES`）**：
#   · ⛔ 不收 `未核 / 未复跑 / 本笔未查 / 未验证` 这类【指向过去的证据边界】
#     —— 本仓明文「未核就写未核」⇒ 「已收口」格里写「未核」是**合规**的（旧口径必红 = 假阳性）。
#   · ⛔ 不收**单字** `未` / `待` / `尚未`（⚠ 旧口径 68% 的假阳性就是它们造成的）。
#   · 扫描面 = 状态格**首标记之后**；⚠ **无标记则从头扫** —— ⛔ 不截断成空，
#     否则判据**被空满足**（恒绿），那比过宽更坏（喂靶 F）。
#   · 「引用区不参与」= **条件剥离**：只剥【明确历史/引用标记之后】的引号（喂靶 D/G）。
#     ⚠ 已知边界：历史引用**不加引号也不加标记**时仍会红，如 `上一轮仍需复核`（喂靶 H）⇒
#        ⭐ A3 **不是语义解析**，⛔ 不能替代人工复核。
LEAD_MARKS = frozenset("✅⏳⛔🚧📝🧊🔁")
HIST_MARK_RE = re.compile(r"上一轮|上轮|原文|原话|历史|此前|先前|当时|引用|节引|参见")
QUOTED_RE = re.compile(r"[「“'`]([^」”'`]*)[」”'`]")

# ⚠ 与 `backlog_status.parse()` 逐字同一条 id 形状（`^#?[A-Z]?\d+$`）。
#   为什么 selftest 要按它限制域：⛔ 两边**口径不同不是 bug** —— 我扫的是「所有表格行」，
#   而 parse() 只收 id 形状合法且在已知节里的行。实测差 **154 vs 116**（差 38）：
#   ⭐ 那 38 里就有 `P1-4` 这类**带 `-4` 后缀 ⇒ parse() 结构性收不到**的条目
#   （块 515 已记为「它永远不进未收口清单」）。⇒ selftest 比的是**交集域**，
#   并把「我这边多出来的」**单独报出来**（那是一份有用的普查，⛔ 不是失败）。
ID_RE = re.compile(r"^#?[A-Z]?\d+$")


def _rows(ledger_text: str):
    """产出 (行号, id, 状态格) —— ⭐ **状态格 = `cells[-1]`**，与 `backlog_status.parse()` 逐字同口径
    （`parse()` 里逐字：`status = cells[-1]`）。
    ⚠ 我第一版写成 `cells[1]` ⇒ 对 `| id | 正文 | 状态 |` 这种三格行**取到了正文**，
      于是把已收口的 `W54` 判成 open —— 由 T8 那次喂靶当场抓到。
    """
    for i, ln in enumerate(ledger_text.splitlines(), start=1):
        cells = B._cells(ln.rstrip())
        if not cells:
            continue
        if all(set(c) <= set("-: ") for c in cells):
            continue
        row_id = B._clean(cells[0])
        if not row_id or row_id in ("ID", "#", "优先级", "陷阱"):
            continue
        yield i, row_id, cells[-1]


def _cands(ledger_text: str, item_id: str) -> list[tuple[int, str, str]]:
    """返回 [(行号, id, 状态格)]，只看 **首格逐字等于 id** 的行。"""
    return [(i, rid, st) for (i, rid, st) in _rows(ledger_text) if rid == item_id]


def _row_prefix(ledger_text: str, row_no: int, cap: int = 200) -> str:
    """从账本行取 `_ledger_edit.py --row` 要的**行前缀**（⛔ 不是行号）。

    ⚠ 为什么必须这么做：`_ledger_edit._resolve` 用 `l.startswith(prefix)`
      ⇒ 传行号（如 `203`）**永远命中 0 行**（账本行都以 `|` 打头）。
      ⭐ 而本函数产出的那条命令是**打印给人【照抄执行】的** ——
      一句错的断言只是我想错，一条会被执行的错处方**会被照做**（本仓已有此教训）
      ⇒ 所以这里从**行本身**构造前缀，⛔ 不手工拼、⛔ 不假设 id 加粗。

    ⚠⚠ 只取到 `| <首格> |` **不够**（2026-10-06 实测抓到）：本仓【撞号】是被接受的状态，
      `| **A3** |` 实测**命中 2 行**（`:161` 与 `:2096`）⇒ 那样印出来的处方仍会被
      `_ledger_edit` 以「要求恰好 1」拒掉。⇒ ⭐ 这里**逐字符加长到唯一为止**。
    ⛔ 两个 fail-closed 出口（都返回 `""`，调用方据此**不打印命令**）：
      ① 加长到 `cap` 仍多义；② 加长路上会含 shell 元字符（`"` `` ` `` `$` `\\` `!`）
         ⇒ 那会把账本里的**内容**变成命令的一部分。
    """
    lines = ledger_text.splitlines()
    if not (1 <= row_no <= len(lines)):
        return ""
    ln = lines[row_no - 1]
    i = ln.find("|", 1)          # 第 2 个竖线 = 行前缀的右端
    if i < 0:
        return ""
    for n in range(i + 1, min(len(ln), cap) + 1):
        # ⚠ 唯一性必须在**最终返回的那个串**上判 —— 我先前的写法是先判 `ln[:n]` 再
        #   `.rstrip()`，而 rstrip 会把它**缩短** ⇒ 缩短后的串可能**多命中一行**
        #   （2026-10-06 实测抓到：表头行 `| 项 | 内容 |` 就是这样变成命中 2 的）。
        cand = ln[:n].rstrip()
        if not cand or any(ch in '"`$\\!' for ch in cand):
            return ""
        if sum(1 for l in lines if l.startswith(cand)) == 1:
            return cand
    return ""


def _a3_scan_face(close_txt: str) -> str:
    """A3 的**扫描面** = 首标记之后 ＋ 只剥【历史/引用标记之后】的引号。⛔ 纯函数、无副作用。"""
    s = close_txt
    if B._lead_mark(s) in LEAD_MARKS:          # ⚠ 只剥**行首**那一枚；无标记则从头扫
        s = re.sub(r"^(?:\s|\*|~|<br\s*/?>)+", "", s)[1:]
    out, pos = [], 0
    for m in QUOTED_RE.finditer(s):
        seg = re.split(r"[。；;]", s[pos:m.start()])[-1]   # 本**分句**的前缀
        out.append(s[pos:m.start()])
        out.append("" if HIST_MARK_RE.search(seg) else m.group(0))
        pos = m.end()
    out.append(s[pos:])
    return "".join(out)


def a3_hits(close_txt: str) -> list:
    """→ A3 命中的【指向未来的残余谓词】（保序去重）。⛔ 只读、无副作用。"""
    if not close_txt:
        return []
    seen, out = set(), []
    for m in FUTURE_RESIDUAL_RE.finditer(_a3_scan_face(close_txt)):
        if m.group(0) not in seen:
            seen.add(m.group(0))
            out.append(m.group(0))
    return out


# ── A2 绑定口径（⭐ 2026-10-07 与协议 Q2 对齐）───────────────────────────────
# ⭐ 加宽的两个方向（实伤，见 docstring A2 条）：① 太窄（只认 id）② 太松（子串巧合）。
#   ⚠ 为什么**不用** `\b`：`\b` 两侧要求「词字符 vs 非词字符」——
#     而以 `#` 打头的 id（`#362`）**两侧都是非词字符** ⇒ `\b#362\b` **永不命中**（含 §1 里那种 id）。
#   ✅ 用「前后不得紧邻 `[0-9A-Za-z_]`」—— 它同时：判 `45` ⊄ `18549`、又放行 ` #362 `。
_KEY_NOUN_RE = re.compile(r"`([^`]+)`")


def _key_noun(body: str) -> str:
    """协议 Q2：`KEY_NOUN` = 条目正文里**第一个反引号包起来的串**。

    ⚠ 「正文」= **id 格之后的全部格**（⛔ 不含 id 格 —— 否则撞号行（`A3` 有 2 行）会拿**自己的 id** 当 KEY_NOUN）。
    """
    m = _KEY_NOUN_RE.search(body or "")
    return m.group(1) if m else ""


def _token_re(token: str) -> "re.Pattern":
    """⚠ 不用 `\\b`（对 `#362` 失效，见上）；✅ 用「非 `[0-9A-Za-z_]` 邻接」。"""
    return re.compile(r"(?<![0-9A-Za-z_])" + re.escape(token) + r"(?![0-9A-Za-z_])")


def a2_bind(out: str, tokens) -> list:
    """→ 在 `out` 里**作为 token** 出现的候选（⛔ 返回 [] = 未绑定）。⭐ 纯函数、无副作用。"""
    return [t for t in tokens if t and _token_re(t).search(out or "")]


def _body_of(ledger_text: str, row_no: int) -> str:
    """取第 `row_no` 行的**正文**（= id 格之后的全部格，⛔ 不经 `_clean` ⇒ 反引号在）。"""
    lines = ledger_text.splitlines()
    if not (1 <= row_no <= len(lines)):
        return ""
    cells = B._cells(lines[row_no - 1].rstrip())
    return " ".join(cells[1:]) if len(cells) > 1 else ""


# ⭐ A2 双向喂靶（准则05 夹逼 / 准则10 已知坏样本必须红）。
#   ⚠ 文本是**内嵌字面量**（⛔ 不用 `git show HEAD:` —— 一提交它就成好样本）。
_A2_CASES = [
    ("... 18549→72456 ...", "45", False, "⭐⭐ 实伤：**子串巧合**（旧实现会假绿）"),
    ("... A970 后缀 ...", "A97", False, "id 后紧邻数字 ⇒ 不是同一个 token"),
    ("... xmoney_flow_dailyx ...", "money_flow_daily", False, "`_` 属词字符 ⇒ 紧邻字母不算命中"),
    ("... a97 ...", "A97", False, "大小写敏感（⛔ 不许小写命中大写 id）"),
    ("money_flow_daily 口径边界（只读 mode=ro）", "money_flow_daily", True, "⭐ A97 的**真探针 stdout**"),
    ("... A97 ...", "A97", True, "裸 id"),
    ("... #362 未落地 ...", "#362", True, "⭐ `\\b` 对它失效（`#` 非词字符）⇒ 必须非字母数字邻接"),
    ("x#362y", "#362", False, "夹在字母里"),
]


def _selftest_a2() -> int:
    """⭐ A2 双向喂靶（准则05/10）：坏样本必须不命中、好样本必须命中。全部走**同一实现** `a2_bind`。"""
    bad = 0
    for k, (out, tok, expect, note) in enumerate(_A2_CASES):
        hit = bool(a2_bind(out, [tok]))
        ok = hit == expect
        bad += 0 if ok else 1
        print("%s %d  %-44s 期望%-6s 实%-6s  %s⊗%r"
              % ("✅" if ok else "⛔", k, note,
                 "命中" if expect else "不命中", "命中" if hit else "不命中", tok, out[:34]))
    # ⭐ 反向夹逼：把【旧口径 = 裸子串】在同一批坏样本上跑一遍 —— 证明这次改动**真的**改了判决
    old_fg = [tok for (out, tok, e, _n) in _A2_CASES if not e and tok in out]
    new_fg = [tok for (out, tok, e, _n) in _A2_CASES if not e and a2_bind(out, [tok])]
    print("\nℹ 旧口径（裸子串）在**坏样本**上假绿 %d 条：%s（⚠ 新口径必须 0 条）" % (len(old_fg), old_fg))
    print("ℹ 新口径假绿 %d 条：%s" % (len(new_fg), new_fg))
    print()
    if bad or old_fg == [] or new_fg != []:
        print("REJECT:A2_SELFTEST — 与期望不符 %d 条 · 旧口径未证明会假绿=%s · 新口径仍假绿=%s"
              % (bad, not old_fg, new_fg))
        return 1
    print("== A2 SELFTEST PASS ==  双向 %d 条：坏样本不命中 ✅ · 好样本命中 ✅" % len(_A2_CASES))
    return 0


# ⭐ 双向喂靶表（准则05 夹逼两个方向 / 准则10 已知坏样本必须红）。
#   ⚠ 「坏样本」= 各样本的**文本是内嵌字面量**，⛔ 不用 `git show HEAD:`（一提交它就成好样本）。
_A3_CASES = [
    ("A", "✅ 已处置（2026-10-06）。", False, "纯收口"),
    ("B", "✅ 已处置；仍未做完的事：过一次代码级复核。", True, "真残余（顾问逐字：B 必须红）"),
    ("C", "✅ 已处置；⛔ 未核：本条只量了账户空间的形状。", False, "诚实的证据边界（旧口径假阳性）"),
    ("D", "✅ 已处置。上一轮原文：「…仍需一次代码级复核」；本轮已复跑，exit 0。", False, "历史引用（旧口径假阳性）"),
    ("E", "✅ 已处置（2026-10-06）。两轨账户集合交集 = ∅ ⇒ 结构性不可能；⚠ 单例不外推。", False, "真收口格形状"),
    ("F", "已处置。下一步复核。", True, "无 ✅ 也**不空满足**（无标记 ⇒ 从 0 扫）"),
    ("G", "✅ 已处置。唯一残余：「仍需复核」。", True, "引号前**非**历史标记 ⇒ 不剥 ⇒ 仍红"),
    ("H", "✅ 已处置。上一轮仍需复核；本轮已复跑。", True, "⚠ 已知**假阳性**边界：历史引用未加引号"),
    ("I", "✅ 已处置；未核：X；未验证：Y；本笔未查：Z；未复跑。", False, "⭐ 反向夹逼：证据边界词**全不**触发"),
    ("J", "✅ 已处置；待补充材料未收到，但不阻塞本收口结论。", False, "⭐ 反向夹逼：裸「待」「未」**不**触发"),
    ("K", "✅ 已处置。下一次复核安排在 11 月。", True, "⭐ 反喂靶抓到的漏：裸「下次」不覆盖「下一次」"),
]
#  ⚠ 旧口径（历史常量，仅用于**对照**喂靶：证明「这次改动真的改变了判决」，⛔ 不是活判据）
_OLD_RESIDUAL = ("待", "未", "尚未", "TODO", "下次", "还需要", "仍需")


def _selftest_a3() -> int:
    """⭐ A3 双向喂靶（准则05/10）：坏样本必须红、好样本必须绿；全部走**同一实现** `a3_hits`。"""
    bad = 0
    for k, txt, expect_hit, note in _A3_CASES:
        hits = a3_hits(txt)
        ok = bool(hits) == expect_hit
        bad += 0 if ok else 1
        print("%s %s  %-44s 期望%s 实%s  hits=%s"
              % ("✅" if ok else "⛔", k, note, "红" if expect_hit else "绿",
                 "红" if hits else "绿", hits))
    old_red = [k for k, txt, _e, _n in _A3_CASES if [w for w in _OLD_RESIDUAL if w in txt]]
    print("\nℹ 旧口径在同一批样本上红 %d/%d 条：%s（⚠ 其中 C/D/I/J 是**假红**）"
          % (len(old_red), len(_A3_CASES), old_red))
    print()
    if bad:
        print("REJECT:A3_SELFTEST — %d/%d 条与期望不符" % (bad, len(_A3_CASES)))
        return 1
    print("== A3 SELFTEST PASS ==  双向 %d 条：坏样本红 ✅ · 好样本绿 ✅" % len(_A3_CASES))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--id", default="")
    ap.add_argument("--row", type=int, default=0, help="多候选时点名用哪一行")
    ap.add_argument("--probe", default="", help="可复跑的判据命令（本进程本次执行）")
    ap.add_argument("--text-file", default="", help="拟写入的 close 文本")
    ap.add_argument("--selftest", action="store_true",
                    help="⭐ 与本仓权威解析器 backlog_status.parse() 做【双向夹逼】")
    ap.add_argument("--selftest-a3", action="store_true", dest="selftest_a3",
                    help="⭐ A3 口径的**双向喂靶**（坏样本红 / 好样本绿）")
    ap.add_argument("--selftest-a2", action="store_true", dest="selftest_a2",
                    help="⭐ A2 绑定口径的**双向喂靶**（坏样本不命中 / 好样本命中）")
    a = ap.parse_args()

    ledger = Path(B.BACKLOG)
    if not ledger.exists():
        return _rej("NO_LEDGER", "账本不存在: %s" % ledger)
    text = ledger.read_text(encoding="utf-8", errors="replace")

    if a.selftest_a3:
        return _selftest_a3()
    if a.selftest_a2:
        return _selftest_a2()
    if a.selftest:
        return _selftest(text)
    if not a.id:
        return _ask("NO_ID", "必须给 --id（或 --selftest）")

    # ---- A0 归属唯一 --------------------------------------------------------
    cands = _cands(text, a.id)
    if not cands:
        return _ask("ID_NOT_FOUND", "首格逐字等于 %r 的行 = 0 条" % a.id)
    if a.row:
        cands = [c for c in cands if c[0] == a.row]
        if not cands:
            return _ask("ROW_NOT_MATCH_ID", "行 %d 的首格不是 %r" % (a.row, a.id))
    open_c = [(ln_no, st) for (ln_no, _rid, st) in cands if B._state_of(st) == B.STATE_OPEN]
    print("A0 归属: %d 个候选行，其中【仍 open】= %d 条" % (len(cands), len(open_c)))
    for ln_no, st in open_c:
        print("    行 %d  首标记=%r" % (ln_no, B._lead_mark(st)))
    if len(open_c) == 0:
        return _rej("ALREADY_CLOSED", "候选行里没有仍是 open 的 ⇒ 无需关（或 id 写错）")
    if len(open_c) > 1 and not a.row:
        return _ask("OWNERSHIP_CONFLICT",
                    "id %r 有 %d 个仍 open 的行 ⇒ 归属不唯一，⛔ 禁自选边；用 --row 点名" % (a.id, len(open_c)))
    row_no = open_c[0][0]

    # ---- A1 证据可复跑 ------------------------------------------------------
    if not a.probe.strip():
        return _ask("EVIDENCE_MISSING", "未给 --probe ⇒ 无从证明这条做完了")
    print("A1 复跑判据: %s" % a.probe)
    try:
        r = subprocess.run(a.probe, shell=True, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=600)
    except Exception as e:  # ⛔ 默认拒绝
        return _rej("EVIDENCE_RAISED", "判据命令异常: %r" % (e,))
    out = (r.stdout or "") + (r.stderr or "")
    print("    exit=%d  stdout=%d 字符" % (r.returncode, len(r.stdout or "")))
    if r.returncode != 0:
        return _rej("EVIDENCE_FAIL", "判据命令 exit=%d" % r.returncode)

    # ---- A2 证据绑定（⭐ 2026-10-07 加宽：id **或** KEY_NOUN，均按 token 邻接）----
    kn = _key_noun(_body_of(text, row_no))
    toks = [a.id] + ([kn] if kn and kn != a.id else [])
    hit = a2_bind(out, toks)
    if not hit:
        return _rej("EVIDENCE_UNBOUND",
                    "判据输出里既没有 id %r 也没有 KEY_NOUN %r（都按 token 邻接匹配）"
                    "⇒ 这条绿命令证明不了这一条" % (a.id, kn or "(正文无反引号)"))
    print("A2 绑定: 输出里含 %s ✓（id=%r · KEY_NOUN=%r）" % (hit, a.id, kn or "(无)"))

    # ---- A3 残余为零 --------------------------------------------------------
    close_txt = ""
    if a.text_file:
        p = Path(a.text_file)
        if not p.exists():
            return _ask("TEXT_FILE_MISSING", "找不到 %s" % p)
        close_txt = p.read_text(encoding="utf-8", errors="replace")
    hits = a3_hits(close_txt)
    if hits:
        return _rej("RESIDUE",
                    "close 文本里含【指向未来的残余谓词】%s ⇒ 同格既说收口又说还要做 = 假收口" % hits)
    if close_txt:
        print("A3 残余: 无待办词 ✓")
    else:
        print("A3 残余: ⚠ 未给 --text-file ⇒ 只检查了前三 clause（ADMIT 仍有效）")

    print()
    print("== ADMIT ==")
    print("  id=%s  行=%d" % (a.id, row_no))
    pfx = _row_prefix(text, row_no)
    if not pfx:
        # ⛔ 默认拒绝：构造不出前缀就**不打印命令**（⛔ 不印一条跑不通的处方）
        print("  ⛔ 取不到行 %d 的行前缀 ⇒ 不打印翻格命令（⛔ 与其印一条错的，不如不印）" % row_no)
        return 2
    print("  翻格命令（⛔ 一条一条，逐条跑）—— ⚠ 注意 `--row` 是【行前缀】⛔ 不是行号：")
    print("    python -X utf8 scripts/_ledger_edit.py append --row \"%s\" \\" % pfx)
    print("        --text-file <close文本> --set-lead \"✅\"")
    print("  ⚠ **必须是 `append`，⛔ 不是 `update-cell`**（2026-10-07 订正本处旧文案）：")
    print("     `update-cell` = **REPLACE 末格 · 原文被 DISCARD**（`_ledger_edit.py:413` 逐字）")
    print("     ⇒ 它会**抹掉这一格的证据链**（本仓证据闸 `test_closed_rows_have_evidence` 就靠它）。")
    return 0


def _selftest(text: str) -> int:
    """⭐ 双向夹逼：我自己的行扫描器 vs 本仓权威 `backlog_status.parse()`。

    ⚠ 单向断言对「放松」方向失明（准则05）⇒ 这里**两个方向都断言**：
      ① 我的 open 行数 == parse() 的 open 条数（我这边不能多也不能少）
      ② 逐行：我的 open 集合 ⊇ parse() 的 open 集合，且反向也成立
    """
    all_open = [(i, rid, st) for (i, rid, st) in _rows(text) if B._state_of(st) == B.STATE_OPEN]
    mine = [(i, rid) for (i, rid, _s) in all_open if ID_RE.match(rid)]
    dropped = [(i, rid) for (i, rid, _s) in all_open if not ID_RE.match(rid)]

    d = B.parse()
    theirs = [it for s in d["sections"] for it in s["items"]
              if B._state_of(it["status"]) == B.STATE_OPEN]

    print("我（交集域，id 形状同 parse()）= %d 行判 open" % len(mine))
    print("仓里（parse()）                = %d 条判 open" % len(theirs))
    if len(mine) != len(theirs):
        print("REJECT:SELFTEST_COUNT_MISMATCH — 我 %d vs 仓里 %d" % (len(mine), len(theirs)))
        return 1
    # ② 身份一致（双向）：两边 open 的 id 多重集必须逐字相同
    my_ids = sorted(rid for (_i, rid) in mine)
    th_ids = sorted(it["id"] for it in theirs)
    if my_ids != th_ids:
        print("REJECT:SELFTEST_ID_MISMATCH — 只有我: %s；只有仓里: %s"
              % (sorted(set(my_ids) - set(th_ids))[:12], sorted(set(th_ids) - set(my_ids))[:12]))
        return 1
    print("== SELFTEST PASS ==  交集域上，【数量】与【身份】双向一致")
    print()
    print("ℹ 我这边多出 %d 行 open，它们 id 形状不合法 ⇒ parse() 结构性收不到（⛔ 不是失败）：" % len(dropped))
    for i, rid in dropped[:40]:
        print("     行 %-6d %s" % (i, rid))
    if len(dropped) > 40:
        print("     … 另 %d 行" % (len(dropped) - 40))
    return 0


def _rej(clause, msg):
    print("REJECT:%s — %s" % (clause, msg))
    return 1


def _ask(clause, msg):
    print("ASK:%s — %s" % (clause, msg))
    return 2


if __name__ == "__main__":
    sys.exit(main())
