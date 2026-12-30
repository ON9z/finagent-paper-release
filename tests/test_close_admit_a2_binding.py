# -*- coding: utf-8 -*-
"""回归锁：`close_admit.py` 的 **A2 绑定口径**（⭐ 2026-10-07 加宽 + 由子串改 token 邻接）。

## 它防的是什么（两条，方向相反）
A2 的旧实现 = 「probe 的 stdout+stderr 里必须出现**本条目 id**」，且是**裸子串**。
⇒ 两个方向的病（本仓 `docs/audit-20261007/guard-fp-and-unlock-asks-20261007.md` §5 逐字）：

  ⛔ **太窄（假红）** —— 裁决类条目（无可跑产物、只有一次判定）**结构性不可满足**
     （实据：`--id A97` ⇒ `REJECT:EVIDENCE_UNBOUND`），而本项目自己落盘的顾问协议
     `docs/audit-20261005/deepseek-open116-close-protocol-20261006.md` Q2 逐字写的是
     **`KEY_NOUN`（条目正文第一个反引号串）或本条目 id** ⇒ 实现比协议窄。

  ⛔ **太松（假绿）** —— **子串**匹配 ⇒ id `45` 被探针输出 `18549→72456` 里的「45」**巧合满足**
     （= 跑了个**无关**的绿命令冒充证据）。

⇒ 新口径：① 认 **条目 id _或_ KEY_NOUN**；② 两支都改成 **token 邻接**
   `(?<![0-9A-Za-z_]) … (?![0-9A-Za-z_])`（⚠ ⛔ 不是「词边界」—— 理由见
   `test_hash_prefixed_id_needs_adjacency_not_word_boundary`，那里有当场实测的双向对照）。

⚠ 只读；⛔ 不写账本、⛔ 不碰生产库、⛔ 本闸不重开/关闭任何条目。
"""
from __future__ import annotations

import importlib.util
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent

# ⚠ 下界（准则：数出来的闸必须断言下界，⛔ 否则把表清空也全绿）
MIN_CASES = 8

# ⚠ 对照口径：Python 的「词边界」写法（⭐ 逐字写成 raw 串，⛔ 不是「我以为它会怎么匹配」）
_WB_362 = re.compile(r"\b#362\b")


def _close_admit():
    """⚠ 直接 import **生产实现**（⛔ 不复制词表/正则 —— 准则 32：量到的那一份必须就是写下的那一份）。"""
    sys.path.insert(0, str(ROOT / "scripts"))
    spec = importlib.util.spec_from_file_location("_ca_a2", ROOT / "scripts" / "close_admit.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


CA = _close_admit()


def test_feed_table_has_a_floor_and_covers_both_directions():
    """⛔ 防「表被清空 ⇒ 恒绿」：断言条数下界 + 两个方向都存在。"""
    cases = CA._A2_CASES
    assert len(cases) >= MIN_CASES, "⛔ 喂靶表只剩 %d 条（下界 %d）⇒ 判据可能被清空成恒真" % (
        len(cases), MIN_CASES)
    wants = {bool(c[2]) for c in cases}
    assert wants == {True, False}, "⛔ 喂靶表只有单向样本 ⇒ 对另一个方向失明（准则05）"


def test_module_selftest_passes():
    """⭐ 模块自带的双向喂靶（= `python -X utf8 scripts/close_admit.py --selftest-a2`）。"""
    assert CA._selftest_a2() == 0, "⛔ A2 双向喂靶没绿"


# ── 逐条独立断言（⚠ 独立于上表：表被清空时这几条仍会咬）─────────────────────────
def test_known_bad_substring_coincidence_is_not_bound():
    """⭐⭐ 真实伤：`45` 落在 `18549→72456` 里 —— 旧(裸子串)会假绿，新口径必须不绑定。"""
    out = "... 18549→72456 ..."
    assert "45" in out, "⛔ 样本本身就不含该子串 ⇒ 证明不了子串会假绿"
    assert not CA.a2_bind(out, ["45"]), "⛔ 子串巧合仍被判为绑定 ⇒ 无关绿命令可冒充证据"


def test_known_good_probe_stdout_binds():
    """⭐ A97 的**真探针 stdout**（`scripts/money_flow_caliber_audit.py`）必须绑定 KEY_NOUN。"""
    assert CA.a2_bind("money_flow_daily 口径边界（只读 mode=ro）",
                      ["money_flow_daily"]), "⛔ 真证据没被绑定"
    assert CA.a2_bind("... A97 ...", ["A97"]), "⛔ 裸 id 没绑定"


def test_token_adjacency_not_substring():
    """⭐ 邻接边界的三个方向（id 后接数字 / `_` 属词字符 / 大小写）。"""
    assert not CA.a2_bind("... A970 后缀 ...", ["A97"]), "⛔ id 后紧邻数字 ⇒ 不是同一 token"
    assert not CA.a2_bind("... xmoney_flow_dailyx ...",
                          ["money_flow_daily"]), "⛔ `_` 属词字符 ⇒ 紧邻字母不算命中"
    assert not CA.a2_bind("a97", ["A97"]), "⛔ 大小写敏感（⛔ 不许小写命中大写 id）"


def test_hash_prefixed_id_needs_adjacency_not_word_boundary():
    """⭐ `#362`：词边界口径在**两个方向**都不对 ⇒ 必须用「非 `[0-9A-Za-z_]` 邻接」。

    ⚠ 成因（⭐ 当场实测，⛔ 不是推断）：`#` 不是词字符 ⇒ 「词边界落在 `#` 左侧」要求**前一个字符是词字符**
    —— 而正文里最常见的写法（串首 / 紧跟省略号 / 紧跟标点）**恰恰不是** ⇒ ① 假阴性；
    ② 反向：`PR#362` 这种夹在词尾的被收 ⇒ 假阳性。⭐ 末尾两条 = 鉴别力对照。
    """
    # ① 必须绑定（⚠ 词边界口径在这三条上会【漏】）
    assert CA.a2_bind("... #362 未落地 ...", ["#362"]), "⛔ `#`-前缀 id 没绑定"
    assert CA.a2_bind("...#362...", ["#362"]), "⛔ 紧跟省略号（正文最常见写法）被漏"
    assert CA.a2_bind("#362 未落地", ["#362"]), "⛔ 串首 `#362` 被漏"
    # ② 必须不绑定（⚠ 词边界口径在这两条上会【收】）
    assert not CA.a2_bind("x#362y", ["#362"]), "⛔ 夹在字母里却算命中"
    assert not CA.a2_bind("PR#362 未落地", ["#362"]), "⛔ 夹在词尾却算命中"
    # ⭐⭐ 鉴别力对照：词边界口径在上面两组代表样本上与实现【相反】（⛔ 否则本测试是恒真的仪式）
    assert _WB_362.search("...#362...") is None, "⛔ 对照①不成立 ⇒ 断言无鉴别力"
    assert _WB_362.search("PR#362 未落地") is not None, "⛔ 对照②不成立 ⇒ 断言无鉴别力"


def test_key_noun_is_first_backticked_string_of_body():
    """⭐ `_key_noun` = 正文里**第一个反引号串**（协议 Q2 逐字）。"""
    assert CA._key_noun("见 `money_flow_daily` 与 `D10′`") == "money_flow_daily", \
        "⛔ KEY_NOUN 没取到（协议 Q2 要求：正文第一个反引号串）"
    assert CA._key_noun("无反引号的一段话") == "", "⛔ 无反引号时应为空串（⇒ main 走 id 那一支）"


def test_body_of_excludes_id_cell_so_collision_rows_do_not_self_bind():
    """⭐ 撞号行（`A3` 有 2 行）⛔ 不许拿**自己的 id** 当 KEY_NOUN ⇒ 正文从 id 格【之后】开始。"""
    body = CA._body_of("| **A3** | 建 PIT 表 `finance_pit` | 用户点头 | ⛔ 未授权 |", 1)
    assert "A3" not in body, "⛔ id 格混进了正文 ⇒ 撞号行会自我绑定"
    assert ("finance_pit" in body) or ("建 PIT 表" in body), "⛔ 正文内容没取到"


def test_old_caliber_would_have_failed_these_assertions():
    """⭐ 拿**已知坏（旧）实现**喂同一批样本：证明本测试能区分新旧（⛔ 不是恒真的仪式）。

    ⚠ 旧口径是**内嵌字面量**（裸子串）—— ⛔ 不用 `git show HEAD:`（一提交它就变成好样本）。
    """
    def old(token, out):
        return token in out                      # = 旧口径：裸子串
    bad = [("... 18549→72456 ...", "45"),
           ("... A970 后缀 ...", "A97"),
           ("... xmoney_flow_dailyx ...", "money_flow_daily")]
    for out, tok in bad:
        assert old(tok, out), "⛔ 喂的坏样本连旧口径都不收 ⇒ 证明不了旧口径会假绿 (%r)" % tok
        assert not CA.a2_bind(out, [tok]), "⛔ 新口径在这条上没比旧口径好 (%r)" % tok


def test_a2_is_reachable_from_the_cli():
    """⭐ 判据必须在**自动通路**上（⛔ 一条不在任何通路上的断言 = 不存在）。"""
    src = (ROOT / "scripts" / "close_admit.py").read_text(encoding="utf-8")
    assert re.search(r"hit = a2_bind\(out, toks\)", src), "⛔ main 里没接线到 a2_bind"
    assert "--selftest-a2" in src, "⛔ 自证入口没接上 CLI"
    assert re.search(r"if a\.selftest_a2:", src), "⛔ `--selftest-a2` 没有 dispatch"
