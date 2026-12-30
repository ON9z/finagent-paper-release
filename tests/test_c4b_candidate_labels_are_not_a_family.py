# -*- coding: utf-8 -*-
"""`C-4b` 裁定的回归锁：**维持未登记 + 候选标签**（2026-09-26 用户裁决）。

## 裁定的逐字来源（⛔ 不是我推的）

用户执行表：「**C-4b | 维持未登记 + 候选标签 | 彩票偏好与低波不同源，不硬复用**」
外部意见落盘：`docs/audit-staleness-20260925/deepseek-verdict-c4b-family-names-20260926.md`
  · 「当前应**维持未登记**：不硬复用 17 族，也不正式新建 2 族。可在『待归类』中标注候选标签：
    **彩票偏好**、**困境-偿债**；**股东户数变化率单列待定**」
  · 「彩票偏好 ⋯ 与低波动 ⋯ **不等价** ⋯ **不是同一机制，不能互相替代，不应同族**」

## ⚠ 为什么这条裁定需要一把锁，而不是只写进文档

⚠ 它**什么都不改行为**（那 6 个仍然未登记）⇒ ⭐ 所以它**看起来像「已完成」，实际上
【没有任何东西】会阻止下一个人顺手把它们填进 `MECHANISM_FAMILY`**（⚠ 那正是 `#151` 要防的）。
⇒ ⭐ 本文件把裁定的两条要点变成**可查的不变量**：
  ① **维持未登记**：那 6 个在 `MECHANISM_FAMILY` 里**必须不存在**；
  ② **不硬复用**：候选标签与**任何**已存在的族名**不许相交**（⚠ 尤其 `lowvol`）。
⛔ 而且**不写库、不写文件** —— 纯只读断言。

## ⚠⚠ 本文件【不】走重路径

`env_map_one` 会调 `constraint_judge._load_daily`（实测 90 秒不返回，同 `A95`）
⇒ 与 `test_mechanism_family_defaulted_marker.py` 一样，**打桩成快速返回空**，
⚠ 而 `mechanism_candidate` 是在 `try` **之前**设的 ⇒ 早退也带得出来。

## ⭐ 自证（2026-09-26 已跑，⛔ 不是声称）—— 复现配方

⚠ 判据必须**真的会红**（准则 10）。⭐ 复现：**只在内存里**注入已知坏样本（⛔ 不碰任何文件），
跑完即弃：

```python
# 坏样本 A（leak）—— 期望 ① test_the_six_stay_unregistered FAILED
from src.agent import factor_env_map as fem
for f in ["idio_skewness","idio_vol","max_ret_20","current_ratio","quick_ratio","holder_change"]:
    fem.MECHANISM_FAMILY[f] = "流动性"          # ⛔ 已知坏：硬塞进一个已有族

# 坏样本 B（reuse）—— 期望 ② test_no_candidate_label_collides_... FAILED
fem.CANDIDATE_FAMILY["idio_vol"] = "流动性"      # ⛔ 已知坏：候选标签 = 已有族名
```

**实测输出（2026-09-26）**：
- A ⇒ `2 failed, 6 passed`，红的逐字 `⛔ current_ratio 的 mechanism_family 不是空串了：'流动性'`
- B ⇒ `2 failed, 6 passed`，红的逐字 `⛔ 这几条候选标签没有「候选:」前缀：['idio_vol']`
- 对照组（不注入）⇒ **`8 passed`** ✅ ⭐ 证明判据**不是恒红**的
"""
from __future__ import annotations

import ast
import pathlib

import pytest

from src.agent import factor_env_map as fem
from src.agent import factor_library as fl

_ROOT = pathlib.Path(__file__).resolve().parent.parent

# ⭐ 裁定点名的那 6 个（⚠ 逐字来自裁决 + 代码注释里那块裁定块）
_RULED_UNREGISTERED = {
    "idio_skewness", "idio_vol", "max_ret_20",      # 候选标签：彩票偏好
    "current_ratio", "quick_ratio",                  # 候选标签：困境-偿债
    "holder_change",                                 # ⭐ 裁定逐字「单列待定」
}


@pytest.fixture()
def fast(monkeypatch):
    """把重活打桩（⚠ marker 在 `try` 之前设 ⇒ 早退也带得出来）。"""
    from src.agent import constraint_judge as cj
    monkeypatch.setattr(cj, "_load_daily", lambda *a, **k: ([], None), raising=True)


# ── ① ⭐ 维持未登记：那 6 个不许出现在族名表里 ────────────────────────
def test_the_six_stay_unregistered():
    """⭐ 「维持未登记」的可测形式：它们在 `FACTORS` 里，⛔ 不在 `MECHANISM_FAMILY` 里。

    ⚠ 双向：**必须**在 `FACTORS` 里（否则这条会空满足 —— 一个不存在的因子当然也不会在族名表里）。
    """
    missing_from_factors = sorted(_RULED_UNREGISTERED - set(fl.FACTORS))
    assert missing_from_factors == [], (
        "⚠ 这 6 个里有的已经不在 FACTORS 里了：%r ⇒ ⭐ 那本条的下半就是空满足"
        "（不存在的因子当然也不在族名表里）" % missing_from_factors)
    leaked = sorted(_RULED_UNREGISTERED & set(fem.MECHANISM_FAMILY))
    assert leaked == [], (
        "⛔ 裁定是【维持未登记】，而这几个被填进 MECHANISM_FAMILY 了：%r\n"
        "⭐ 若真要做这事，先改裁定（用户 2026-09-26：不硬复用、不新建族名）" % leaked)


def test_env_map_one_still_reports_them_as_defaulted(fast):
    """⭐ 端到端那一半：`env_map_one` 对它们必须仍然 `mechanism_defaulted=True`、
    `mechanism_family==""`（⚠ 契约保留），**同时**带上候选标签。"""
    for f in sorted(_RULED_UNREGISTERED):
        r = fem.env_map_one(f)
        assert r["mechanism_family"] == "", (
            "⛔ %s 的 mechanism_family 不是空串了：%r ⇒ ⚠ 「维持未登记」被破坏" % (f, r["mechanism_family"]))
        assert r["mechanism_defaulted"] is True, (
            "⛔ %s 的 mechanism_defaulted 不是 True ⇒ 它在表里了？" % f)
        assert "mechanism_candidate" in r, (
            "⛔ %s 的输出里没有 mechanism_candidate ⇒ ⭐ 候选标签没有消费者（死数据）" % f)


# ── ② ⭐⭐ 不硬复用：候选标签与任何已有族名【不相交】──────────────────
def test_no_candidate_label_collides_with_any_existing_family_name():
    """⭐⭐ 这是本裁定**最该被机器守**的那一条：⛔ **不硬复用**。

    ⚠ 若哪天有人让某个候选标签等于一个已有族名 ⇒ **那 6 个就事实上被归族了**
    （⚠ 而 `MECHANISM_FAMILY` 却还是空的 ⇒ 两处说法不一，⭐ 比单纯填错更坏）。
    """
    family_names = set(fem.MECHANISM_FAMILY.values())
    assert family_names, "⚠ 读不到族名 ⇒ 本条会空满足"
    bad = sorted((k, v) for k, v in fem.CANDIDATE_FAMILY.items()
                 if v and v in family_names)
    assert bad == [], (
        "⛔ 候选标签与已有族名撞了：%r\n⭐ 裁定：「不硬复用 17 族」（DeepSeek 逐字"
        "「不是同一机制，不能互相替代，不应同族」）" % bad)


def test_the_lowvol_reuse_is_specifically_refused():
    """⭐⭐ 裁定**逐条否掉的**就是「复用 `lowvol`」这一条 ⇒ 单独钉它。

    ⚠ 而且本仓有一条**独立于文献**的理由（2026-09-26 实测，⭐ 可举证）：
    `lowvol` 那套族（`scripts/backtest_factor_families.py::FAMILIES`）的代理里有
    **`vol_ratio`（量比）**，而量比在 `MECHANISM_FAMILY` 里被归为 **流动性**
    ⇒ ⭐ **`lowvol` 这个族自己就跨了两个语义**，拿它装彩票偏好 = 再扩到第三义。
    ⭐ 所以这条断言**同时**钉两件事：① 标签里没有 `lowvol`；② 上面那个事实仍然成立。
    """
    # ① 标签里不许出现 lowvol（⚠ 双向：也不许出现它的同义拼写）
    for f in ("idio_skewness", "idio_vol", "max_ret_20"):
        cand = fem.CANDIDATE_FAMILY.get(f, "")
        assert "lowvol" not in cand.lower(), (
            "⛔ %s 的候选标签里出现了 lowvol：%r ⇒ ⚠ 这正是裁定否掉的那条候选①" % (f, cand))
        assert cand != "低波动" and cand != "低波", (
            "⛔ %s 被标成了「低波」⇒ 裁定逐字：「彩票偏好与低波【不同源】，不硬复用」" % f)

    # ② ⭐ 那个「可举证的仓内理由」本身也要仍然成立（⚠ 否则注释里的论证会悄悄失效）
    src = (_ROOT / "scripts" / "backtest_factor_families.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    families = None
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and any(
                getattr(t, "id", None) == "FAMILIES" for t in node.targets):
            families = ast.literal_eval(node.value)
            break
    assert families is not None and "lowvol" in families, (
        "⚠ 读不到 `FAMILIES['lowvol']` ⇒ ⭐ 注释里那条论证的依据变了，要重写它（⛔ 别默默删掉断言）")
    proxies = list(families["lowvol"].get("proxies") or [])
    assert proxies, "⚠ `lowvol` 的 proxies 是空的 ⇒ 本条无从谈起"
    spanned = {p: fem.MECHANISM_FAMILY.get(p, "") for p in proxies}
    non_vol = [p for p, fam in spanned.items() if fam not in ("", "低波动")]
    assert non_vol, (
        "⚠ `lowvol` 的代理 %r 现在全都落在同一个语义里了（%r）⇒ ⭐ 那条「它自己就跨语义」的"
        "论证**已被上游改动推翻** ⇒ ⚠ 要回去改注释，⛔ 不是让这条静静地绿着" % (proxies, spanned))
    # ⭐ 把事实摆出来（失败信息里也能看到）
    assert "vol_ratio" in proxies, (
        "⚠ `vol_ratio` 不在 lowvol 的代理里了（现在 %r）⇒ ⚠ 那条论证的具体形状变了" % (proxies,))


# ── ③ ⭐ 判据自证：拿已知坏样本喂一遍，它必须红（准则 10）──────────────
def test_the_collision_criterion_rejects_a_known_bad_table():
    """⭐ 上面 ② 的那条判据，必须**真的能红** —— ⛔ 否则它只是一句恒真的话。

    ⚠ 坏样本 = 「某个候选标签恰好等于一个已有族名」⇒ 判据必须判它 bad。
    """
    family_names = set(fem.MECHANISM_FAMILY.values())
    assert family_names, "⚠ 读不到族名 ⇒ 自证也做不了"

    def collides(table: dict) -> list:
        return sorted(k for k, v in table.items() if v and v in family_names)

    good = {"idio_vol": "候选:彩票偏好"}                 # ⭐ 真表里的形状
    bad = {"idio_vol": "流动性"}                          # ⛔ 已知坏：直接复用了一个已有族名
    assert collides(good) == [], "⚠ 判据对好样本误红 ⇒ 它恒红，也没用"
    assert collides(bad) == ["idio_vol"], "⛔ 判据对已知坏样本失明 ⇒ ② 是空的"


# ── ④ ⭐ 「单列待定」是裁决的产物，⛔ 不是「忘了填」──────────────────
def test_holder_change_is_explicitly_pending_not_forgotten():
    """⭐ 裁定逐字：「**股东户数变化率单列待定**」。

    ⚠⚠ **2026-09-26 夜订正（DeepSeek 补问第 (2) 条，我采纳）**：本条的**上一版是错的** ——
    它当时断言 `== ""`（用**空串当哨兵**）再靠测试区分「想过但待定」与「没想过」。
    该条咨询逐字说：「**测试只能兜底，不能承担语义。禁止空串作哨兵。**」
    ⇒ ⭐ 它对：那等于把语义**寄存在测试里** —— 任何人读表都看不出空串是裁决还是漏填。
    ⭐ 现在：待定用**显式状态值** `PENDING_LABEL`，⛔ 不留空串。
    """
    assert "holder_change" in fem.CANDIDATE_FAMILY, (
        "⛔ holder_change 不在候选表里 ⇒ ⚠ 那它与「压根没考虑过」不可区分"
        "（裁定明确说它要【单列待定】，不是不列）")
    v = fem.CANDIDATE_FAMILY["holder_change"]
    assert v == fem.PENDING_LABEL, (
        "⚠ 裁定说 holder_change 是【单列待定】⇒ 它的值应是显式的 %r，实得 %r"
        % (fem.PENDING_LABEL, v))
    assert v != "", "⛔ 又用空串当哨兵了 —— ⭐ 那是 DeepSeek 第 (2) 条点名禁止的形状"


def test_no_empty_string_sentinel_anywhere_in_the_table():
    """⛔⛔ **禁空串哨兵**（DeepSeek 补问第 (2) 条：`禁止空串作哨兵`）。

    ⭐ 理由：空串与「漏填 / 从未考虑」**在值上同形** ⇒ ⚠ 它会让「有记录」和「没记录」
    长得一模一样，而**只有跑测试才知道差别**。
    ⭐ 反向：本表的值必须**全非空** —— 要么是候选标签，要么是显式状态。
    """
    empties = sorted(k for k, v in fem.CANDIDATE_FAMILY.items() if v == "" or v is None)
    assert empties == [], (
        "⛔ 这些条目的值是空的（空串 / None）⇒ ⭐ 空串在这里是**哨兵**，"
        "与「漏填」「从未考虑」不可区分：%r" % empties)


# ── ⑥ ⚠ 复审 TTL：这张表不许静静地烂在那里（DeepSeek 补问第 (3) 条）──────────
def test_the_candidate_table_has_a_review_deadline_and_it_has_not_passed():
    """⚠ 咨询逐字：无消费者的记录「若必须建，需有 owner、**复审 TTL**、报告 diff/告警、清理规则」。

    ⭐ 本条就是那个 TTL：**到期后它会红** ⇒ ⛔ 不会变成永久垃圾。
    ⚠ 到期时的两个正当动作（写在这里，免得下一个人只会「把日期往后推」）：
      ① 把该归类的归类（→ 那时它是**裁决**，不是便利贴）；② **整个删掉本表**。
    """
    import datetime
    raw = fem.CANDIDATE_REVIEW_BY
    assert raw, "⚠ `CANDIDATE_REVIEW_BY` 是空的 ⇒ 本表永不过期（⭐ 那就是没有 TTL）"
    try:
        due = datetime.date.fromisoformat(raw)
    except ValueError:
        raise AssertionError("⚠ `CANDIDATE_REVIEW_BY` 不是 ISO 日期（`YYYY-MM-DD`）：%r" % raw)
    today = datetime.date.today()
    assert today <= due, (
        "⏰ **`CANDIDATE_FAMILY` 的复审日（%s）已过**（今天 %s）。\n"
        "⭐ 这**不是**一条「把日期往后推」的提醒，而是一个**待办**：\n"
        "   ① 把这 6 个里能归类的归类（→ 那时它是裁决，不是便利贴）；或\n"
        "   ② 整张表删掉（⚠ 那说明「维持未登记」已经是终态，候选标签没用了）。\n"
        "⚠ 判决依据见 `src/agent/factor_env_map.py` 里 `CANDIDATE_FAMILY` 上方的注释块。"
        % (raw, today.isoformat()))


# ── ⑦ ⚠ 单值映射的覆盖风险（DeepSeek 补问第 (1) 条）─────────────────────
def test_each_object_has_exactly_one_candidate_entry():
    """⚠ 咨询第 (1) 条点名：本表是**单值映射** `对象 -> 候选` ⇒
    「**候选不是对象属性，而是评审事件** ⋯ 未来多轮候选会**覆盖**或语义混乱」。

    ⭐ 本表**保留单值形状**（裁决是「维持未登记 + 候选标签」= 临时状态，且每条的来源
    都写在注释里，现在没丢信息），⛔ **但一旦真出现第二个候选，必须先改成记录列表**。

    ⚠ 本条锁两件事：① dict 的键**天然唯一**（⚠ 若有人把它改成 list-of-tuples，这条会失效
    ⇒ 那时要换成「按对象分组后每组长度为 1」的断言）；② 值的形状只有两类。
    """
    assert isinstance(fem.CANDIDATE_FAMILY, dict), (
        "⚠ 候选表不再是 dict 了 ⇒ ⭐ 本条的前提变了，要重写成「按对象分组」的形状")
    keys = list(fem.CANDIDATE_FAMILY)
    assert len(keys) == len(set(keys)), "⛔ 有重复的对象键 ⇒ 单值假设被破坏"
    shapes = set()
    for k, v in fem.CANDIDATE_FAMILY.items():
        if v == fem.PENDING_LABEL:
            shapes.add("pending")
        elif v.startswith("候选:"):
            shapes.add("candidate")
        else:
            raise AssertionError(
                "⚠ %s 的值既不等于 PENDING_LABEL（%r）也不以「候选:」开头：%r\n"
                "⭐ 两类之外的值 ⇒ ⚠ 它可能是有人加的**第二个候选**"
                "（那本该先把形状改成记录列表）" % (k, fem.PENDING_LABEL, v))
    assert shapes == {"candidate", "pending"}, (
        "⚠ 值的类别少了：%r ⇒ ⚠ 要么「候选」没了、要么「待定」没了" % shapes)


# ── ⑤ ⚠ 表形状：键集恰好是那 6 个（多一个/少一个都要发问）──────────────
def test_candidate_table_covers_exactly_the_six():
    assert set(fem.CANDIDATE_FAMILY) == _RULED_UNREGISTERED, (
        "⚠ 候选表的键集与裁定点名的 6 个不符：多 %r / 少 %r"
        % (sorted(set(fem.CANDIDATE_FAMILY) - _RULED_UNREGISTERED),
           sorted(_RULED_UNREGISTERED - set(fem.CANDIDATE_FAMILY))))
    extra = sorted(set(fem.CANDIDATE_FAMILY) - set(fl.FACTORS))
    assert extra == [], "⛔ 候选表里有 FACTORS 里不存在的键（拼错？）：%r" % extra


def test_candidate_labels_are_marked_as_candidates():
    """⭐ 值的形状：**候选标签**必须带「候选:」前缀 —— ⚠ 让它在**视觉上**就不会被当成族名读。

    ⚠ 这是「一批便利贴」与「一张族名表」在**同一个 dict 值域**里能共存的最低要求。
    ⚠ 2026-09-26 订正：`PENDING_LABEL`（「待定」）是**状态**，⛔ 不是候选标签
    ⇒ 它**本来就不该**有那个前缀 ⇒ 这里要把它排除（⛔ 否则本断言会把它误判成坏的）。
    """
    bad = sorted(k for k, v in fem.CANDIDATE_FAMILY.items()
                 if v != fem.PENDING_LABEL and not v.startswith("候选:"))
    assert bad == [], (
        "⛔ 这几条候选标签没有「候选:」前缀：%r ⇒ ⚠ 它长得就像个族名了" % bad)
    # ⭐ 反向：必须有**至少一条**真候选 —— ⛔ 否则「前缀」这条是空满足
    assert any(v.startswith("候选:") for v in fem.CANDIDATE_FAMILY.values()), (
        "⚠ 表里一条候选标签都没有 ⇒ ⭐ 本断言变成了空满足（它守着的东西不存在了）")
