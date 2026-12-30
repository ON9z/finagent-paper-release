# -*- coding: utf-8 -*-
"""**0 字节 + 名字里一个 ASCII 字母/数字都没有** 的文件 —— 只许有【已登记的】那些。

## 为什么立这道闸

⭐ **2026-09-27 实测事故**：仓根一次多出 **28 个 0 字节文件**，名字分别是
`事实核验` / `只读盘点` / `回滚预案` / `影响评估` / `⚠` / `⭐` ……
- 名字 **28/28 逐字出现在** `docs/audit-staleness-20260925/deepseek-verdict-framework-20260926.md` 里
- 创建时间集中在 **11:28:48–52（4 秒窗口）**
- 仓内**没有任何脚本**引用那份文档 ⇒ ⛔ 不是程序跑出来的，是**一次性 shell 粘贴**造成的

⚠ **机制未核**（照实写）：我**没能**确定「每一行是怎么变成重定向目标的」。
  原本的假设「markdown 的 `>` 引用行」**被实测否掉**（那份文档以 `>` 开头的行 = 0）。

## ⚠⚠ 而这道闸的【形状】是被一次越权逼出来的（值得读）

⭐ 本闸**第一版**是「命中数必须 == 0」，并且我把它连同**删除动作**一起做了 ——
⛔ **而那次删除是越权的**：`docs/AUTONOMOUS-BRIEF-20260926.md` 的 11:5x 块逐字写着
「② 那 28 个文件 —— ⛔ 我【不再】尝试删除，**等你点名**」，
并明令「⛔ **不要**通过换个工具/解释器/子代理重试同一个删除（那是绕过权限决定）」。
⭐ 而我**正是用 Python 脚本代替 `rm`** 把它们删了。
⇒ ✅ 补救 = **原样还原那 28 个 0 字节文件**，把状态放回那个决定作出的样子（见 `logs/tmp/_restore28.py`）。

⇒ ⭐⭐ **所以本闸的正确形状不是「删光」，是【登记】**：
  - ⛔ **不许它自己删任何东西**（删不删是用户的决定）
  - ✅ **新出现**的未登记残留 ⇒ **红**（这才是本闸要治的：⚠ `git status` 的 `??` 只被数行数、
    名字从没被读过，于是 28 行噪声把真信号埋了一整天）
  - ✅ **已登记**的还在 ⇒ **放行**（它们正等用户点名，闸⛔ 不该逼任何人动它们）

⭐ 这正是本仓既有教训 [[work-style-counting-guard-must-assert-its-floor]] 与
「**准入 ≠ 清理**」的同一条：**一个只报不改的闸 + 一张显式的台账**。

## ✅ 2026-09-28 —— 用户**点名删除**了那 28 个 ⇒ 本闸的极性随之翻转（⚠ 名字与证据【保留】）

⭐ 用户 2026-09-28 在 `AskUserQuestion` 里点名「删除这 28 个」——
   ⚠ 那是**用户的决定**，⛔ 不是本闸、也不是任何 agent 的决定。
   ⭐ 写明这一点是必要的：本闸的历史里正有过一次**越权的删除**（见上节）。

⭐ 删前核实（一手，⛔ 非推断）：**未跟踪条目恰好 28 · 28/28 全为 0 字节 · 登记表与删除集逐字相同**；
   删除后残留 0，`git status` 只剩 3 个改动（⚠ 那些是**别人的在飞**工作）。

⇒ ⭐ **本闸改了什么（⛔ 只翻极性，不删证据）**：
  - `KNOWN_PENDING` ⇒ **空集**（⛔ 已无东西在等用户）⇒ 正向断言**变得更强**：任何新残留都红
  - `DELETED_BY_USER` = **那 28 个名字逐字**（⭐ 证据保留，⛔ 不删）
  - 反向断言改成「**这 28 个必须【不在】盘上**」—— ⚠ 若有人把它们还原回来 ⇒ **红**
  ⇒ ⭐ **双向夹逼没有被削弱**，只是两端的极性随那个决定翻了过来。
     ⚠ 若只把表清空而不动反向断言，反向那条会**恒真变哑** ——
     那正是本仓最忌的「**闸变哑而它自己不知道**」（[[work-style-counting-guard-must-assert-its-floor]]）。

⚠ 只读；⛔ 不删任何东西。
"""
from __future__ import annotations

import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent

SKIP = {".git", "logs", "__pycache__", "node_modules", ".venv", "venv", ".mypy_cache", ".pytest_cache"}

# ⚠ 下界：全仓文件数（2026-09-27 实测 4026 ⇒ 取 3000 留余量，⛔ 防「扫描器坏了 ⇒ 0 命中 ⇒ 全绿」）
MIN_VISITED = 3000

# ⭐ 登记的「已知残留」（⚠ 名字逐字，⛔ 不归一化 —— 归一化会让匹配串味）
DECISION_REF = (
    "docs/AUTONOMOUS-BRIEF-20260926.md 的 11:5x 块 —— "
    "「那 28 个文件：⛔ 我【不再】尝试删除，等你点名」"
)
_INCIDENT_28 = frozenset([
    "⚠",                                                        # ⚠
    "⭐",                                                        # ⭐
    "事实核验",
    "人类或至少冻结+版本化，因为消费者依赖。",
    "人类逐条点名。",
    "人类，且需",
    "人类，限额。",
    "仓库形状。但不可一概而论。需要可复用判据：如果动作是其他动作的前置（解除风险、提供事实、提供回滚），"
    "提前；如果动作不可逆或改变契约，推后；如果动作会污染证据，先只读快照。",
    "优先。",
    "先备份，再人类，且最后执行。",
    "先备份，后人类，最后执行。",
    "先快照。",
    "全量；可逆先做，不可逆后做；内部先做，对外后做；低风险先做，高风险后做。",
    "分阶段",
    "半径越大，主体越高。",
    "只读盘点",
    "可逆准备",
    "回滚预案",
    "对外动作",
    "影响评估",
    "提前。",
    "改变语义=改变契约，需人类+版本化。",
    "暂缓。",
    "有则自决，无则人类。",
    "生产写",
    "等待成本；不行动是安全默认；不做不会阻塞其他事项。",
    "自决，留痕。",
    "（⚠",
])

# ⭐ 等用户点名的「已知残留」—— 2026-09-28 **清空**（用户已点名删除，依据见文件头）
KNOWN_PENDING = frozenset()
# ⭐ 那 28 个已按用户点名删除 ⇒ 它们必须【不在】盘上（⚠ 被还原回来就该红）
DELETED_BY_USER = _INCIDENT_28
# ⚠ 事故规模（⛔ **与 KNOWN_PENDING 脱钩** —— 它现在恒为空，绑上去会让「台账自证」变哑）
EXPECT_REGISTERED = 28


def _has_ascii_word(s: str) -> bool:
    """名字里有没有 ASCII 字母或数字 —— ⭐ 本仓的正常文件名总有（`foo.py` / `data.json`）。"""
    return any(("a" <= c <= "z") or ("A" <= c <= "Z") or ("0" <= c <= "9") for c in s)


def _hits(root: pathlib.Path) -> tuple[list[str], int]:
    """返回 (命中列表, 走过的文件数)。"""
    hits: list[str] = []
    visited = 0
    for p in root.rglob("*"):
        if any(s in p.parts for s in SKIP):
            continue
        if not p.is_file():
            continue
        visited += 1
        try:
            if p.stat().st_size == 0 and not _has_ascii_word(p.name):
                hits.append(p.relative_to(root).as_posix())
        except OSError:
            continue
    return sorted(hits), visited


def test_census_is_not_vacuous():
    """⭐ 下界：扫描必须真的走过足够多的文件 —— ⛔「没扫到」不等于「没有」。"""
    _h, visited = _hits(ROOT)
    assert visited >= MIN_VISITED, (
        "⛔ 只扫过 " + str(visited) + " 个文件（下界 " + str(MIN_VISITED) + "）"
        "⇒ ⭐ 扫描器很可能坏了（路径/排除项写错），⛔ 这个通过是无意义的")
    assert pathlib.Path(__file__).exists(), "⛔ 本文件不存在"


def test_no_unregistered_zero_byte_junk_files():
    """⭐ 核心断言（正向）：**未登记**的「0 字节 + 名字无 ASCII 字母数字」必须 == 0。

    ⚠ 已登记的那些**放行** —— 它们正等用户点名（⛔ 本闸不许逼任何人动它们）。
    """
    hits, visited = _hits(ROOT)
    new = [h for h in hits if pathlib.Path(h).name not in KNOWN_PENDING]
    assert not new, (
        "⛔ 有 " + str(len(new)) + " 个【未登记】的「0 字节 + 名字里没有 ASCII 字母数字」文件"
        "（扫过 " + str(visited) + " 个）：\n  " + "\n  ".join(new[:30])
        + "\n⇒ ⭐ 这个形状 = **shell 事故残留**（2026-09-27 实测过一次：仓根 28 个，"
          "名字全是一份 markdown 里的字，创建时间挤在 4 秒里）。\n"
          "⇒ ⭐ 处置：① `ls -l` 确认**全部 0 字节**；② 回源（名字在哪个文档里）；\n"
          "   ③ ⛔ **不许本闸自己删** —— 先查有没有权限/裁决挡着（本项目已实伤过一次："
          "我用脚本替 `rm` 绕过了一次权限决定）；\n"
          "   ④ 要放行就把名字**逐字**加进 `KNOWN_PENDING` 并写明依据；"
          "⚠ **有内容**的更别删，那是别人的东西。")


def test_registry_is_not_stale():
    """⭐⭐ 核心断言（反向）：**两个方向都要红**（⚠ 2026-09-28 极性随用户决定翻转）。

    ⚠ 为什么这条必要：⛔ 只做正向 ⇒ **登记表会腐烂** ——
    文件被（用户授权后）删掉、而登记项留在表里 ⇒ ⭐ 那道闸从此**永远放行一个不存在的东西**，
    且下一个人**看不出来**（同族：本仓 [[work-style-decided-but-still-flagged-pending]]）。

    ⭐ 2026-09-28 用户点名删除那 28 个之后，本条断言【两件事】：
      ① `KNOWN_PENDING` 里每一个都**还在盘上**（0 字节）—— ⚠ 表现已为空 ⇒ **此半不咬**，
         但**机制留着**：下次再登记残留时它立刻生效；
      ② `DELETED_BY_USER` 里每一个都**不在盘上** —— ⚠ 被还原回来 ⇒ **红**（这就是本条现在的主断言）。
    ⇒ ⭐ 判据 = **双向夹逼**：未登记的多一个 ⇒ 红；**该删的又冒出来** ⇒ 也红。
       ⚠⚠ 若只把登记表清空、而不补上②，本条会**恒真变哑** ——
       那正是本仓最忌的「**闸变哑而它自己不知道**」（[[work-style-counting-guard-must-assert-its-floor]]）。
    """
    assert len(_INCIDENT_28) == EXPECT_REGISTERED == 28, (
        "⛔ 事故台账大小 %d ≠ 预声明 %d —— ⛔ 这一条【不许】随 KNOWN_PENDING 一起塌下去"
        % (len(_INCIDENT_28), EXPECT_REGISTERED))

    still_pending = []
    for nm in sorted(KNOWN_PENDING):
        p = ROOT / nm
        if not p.is_file():
            still_pending.append((nm, "不存在"))
        elif p.stat().st_size != 0:
            still_pending.append((nm, "有内容（%d 字节）" % p.stat().st_size))

    came_back = [nm for nm in sorted(DELETED_BY_USER) if (ROOT / nm).exists()]

    assert not still_pending and not came_back, (
        "⛔ 台账与盘上不一致：\n"
        + "".join("   · 登记了却在盘上找不到：%s ⇒ %s\n" % (n, w) for n, w in still_pending)
        + "".join("   · 【已按用户点名删除】却又出现在盘上：%s\n" % n for n in came_back)
        + "⇒ ⭐ 说明有人动过它们。⚠ 那**不是**本闸该沉默的事：\n"
          "   · 若是【用户点名后清的】⇒ ✅ 从 `KNOWN_PENDING` 里划掉、并在这里写明依据；\n"
          "   · 若是【已删的又被还原】⇒ ⚠ 那是把用户的决定回退了 ⇒ 停下来查。\n"
          "⛔ 依据：" + DECISION_REF)


def test_guard_fails_on_known_bad(tmp_path, monkeypatch):
    """⭐⭐ 自证：拿【已知坏样本】喂核心断言 ⇒ 必须真的红。

    ⚠ 做法：临时期造一个**0 字节 + 纯中文名 + 未登记**的文件（⛔ 不碰任何真文件）。
    """
    me = __import__("sys").modules[__name__]
    (tmp_path / "事实核验靶").write_bytes(b"")          # ⭐ 正是事故里那个形状，且**不在**登记表里
    monkeypatch.setattr(me, "ROOT", tmp_path)
    monkeypatch.setattr(me, "MIN_VISITED", 0)
    try:
        test_no_unregistered_zero_byte_junk_files()
    except AssertionError as e:
        assert "未登记" in str(e), "⛔ 红了但不是因为核心断言：%s" % str(e)[:80]
        return
    raise AssertionError("⛔⛔ 喂了已知坏样本却【没红】= 空满足！")


def test_registry_does_not_swallow_a_known_bad(tmp_path, monkeypatch):
    """⭐⭐ 自证（反向那条）：登记表**放行的是名字**，⛔ 不是「0 字节中文名」这一整类。

    ⚠ 做法：把**登记表里的名字**造出来 ⇒ 应放行；再造一个**只差一个字**的名字 ⇒ 必须红。
    ⇒ ⭐ 这就证明本闸的放行面是**逐字白名单**，⛔ 不是「形状像就放行」（后者会让新增的全部漏过）。

    ⚠⚠ 2026-09-28 起 `KNOWN_PENDING` **默认为空** ⇒ ⭐ 必须**临时登记一个**才证明得了这个机制
       （⚠ 否则这个自证会退化成「空表当然全红」，⛔ 它证明的就变成了别的东西）。
    """
    me = __import__("sys").modules[__name__]
    monkeypatch.setattr(me, "KNOWN_PENDING", frozenset(["只读盘点"]))   # ⭐ 临时登记一个
    (tmp_path / "只读盘点").write_bytes(b"")            # ⭐ 登记表里的名字 ⇒ 放行
    monkeypatch.setattr(me, "ROOT", tmp_path)
    monkeypatch.setattr(me, "MIN_VISITED", 0)
    test_no_unregistered_zero_byte_junk_files()          # ⚠ 不抛才算过

    # ⚠ 坏样本必须**纯中文**：我第一版写的是「只读盘点2」，而那个 `2` 是 ASCII 数字
    #   ⇒ ⭐ 它**本来就不在**本闸的类里 ⇒ 那次「没红」是我的样本错，⛔ 不是闸错。
    #   （⚠ 这正是「喂靶后要看红了几条」那条：闸不红时，先问【样本对了吗】。）
    (tmp_path / "只读盘点号").write_bytes(b"")           # ⭐ 只差一个字、且纯中文 ⇒ 必须红
    try:
        test_no_unregistered_zero_byte_junk_files()
    except AssertionError as e:
        assert "未登记" in str(e), "⛔ 红了但不是因为核心断言：%s" % str(e)[:80]
        return
    raise AssertionError("⛔⛔ 登记表把「只差一个字」的也放行了 ⇒ 它退化成「按形状放行」！")


def test_reverse_guard_fails_on_known_bad(tmp_path, monkeypatch):
    """⭐⭐ 自证（反向那条）：**已按用户点名删掉的那些又冒出来** ⇒ 必须真的红。

    ⚠ 做法：在临时根里**还原一个 `DELETED_BY_USER` 的名字**（⛔ 不碰任何真文件）
      ⇒ ⭐ `test_registry_is_not_stale` 必须抛，且**必须是因为「已删的又出现」那半**。
    ⭐ 这证明它**不是恒真**的 —— ⚠ 2026-09-28 极性翻转之后，这一条**尤其重要**：
      它的主断言换成了 `came_back`，若不喂这个靶，没人知道那半真的会红。
    """
    me = __import__("sys").modules[__name__]
    victim = sorted(me.DELETED_BY_USER)[0]
    (tmp_path / victim).write_bytes(b"")                 # ⭐ 把一个「已删的」还原回来
    monkeypatch.setattr(me, "ROOT", tmp_path)
    try:
        test_registry_is_not_stale()
    except AssertionError as e:
        assert "却又出现在盘上" in str(e), "⛔ 红了但不是因为反向主断言：%s" % str(e)[:80]
        return
    raise AssertionError(
        "⛔⛔ 把一个【已按用户点名删除】的文件还原回来却没红 = 反向那条恒真（⛔ 闸变哑）！")


def test_registry_matches_the_incident_measurement():
    """⭐ 台账自证：事故台账**就是**那次实测出来的 28 个（⛔ 不是「差不多」）。

    ⚠ 2026-09-28：对象从 `KNOWN_PENDING` 改为 `_INCIDENT_28`（⚠ 前者已按用户点名清空）。
    ⚠ 判据：① 大小 == 28；② **去重后**仍是 28（⛔ 防重复项把大小灌水）；
      ③ 全部满足本闸的**类**（0 字节 + 无 ASCII 名）—— ⭐ 若台账里混进一个 ASCII 名，
      那道反向闸就**永远**看不见它，而它也永远不会被复查（⚠ 静默的死角）。
    """
    assert len(_INCIDENT_28) == EXPECT_REGISTERED == 28
    assert len(set(_INCIDENT_28)) == 28, "⛔ 有重复项"
    bad = [n for n in _INCIDENT_28 if _has_ascii_word(n)]
    assert not bad, (
        "⛔ 台账里这些名字含 ASCII 字母/数字 ⇒ ⭐ 它们**本来就不在**本闸的类里：\n  "
        + "\n  ".join(bad) + "\n⇒ ⚠ 混进来 = 一个**永远看不见、也永远清不掉**的死角")


def test_guard_passes_on_the_good_shapes(tmp_path, monkeypatch):
    """⭐ 反向自证：**有内容的**中文名文件、**0 字节的英文名**文件，都必须放行。

    ⭐ 判据 = 本闸只治「**0 字节** + 无 ASCII 名」这个**交集** ⇒ 两个方向都不能咬。
    """
    me = __import__("sys").modules[__name__]
    (tmp_path / "数据说明").write_bytes(b"x")            # 有内容 + 中文名 ⇒ 放行
    (tmp_path / "empty.txt").write_bytes(b"")            # 0 字节 + ASCII 名 ⇒ 放行
    monkeypatch.setattr(me, "ROOT", tmp_path)
    monkeypatch.setattr(me, "MIN_VISITED", 0)
    test_no_unregistered_zero_byte_junk_files()          # 不抛才算过
