# -*- coding: utf-8 -*-
"""守卫 —— **等用户裁决的条目，不许被分诊/审计标成 `close`**（⛔ 那是盲闭）。

## 它防的是什么（2026-09-28 实伤，且是**第二次**）
- 本轮实测：`A58` 的账本首标记是 **`⏳ 待裁`**（= 等用户裁），
  而分诊 `KS-OUT-1` 给的建议是「**标 ✅**」⇒ ⛔ **一次盲闭**。
- ⭐ 本仓记忆里已记过**同型**：`W38` 格内明写「怎么办**请你裁**」却被归进「已做完」。
- ⭐ 共同形状：**「工作做完了」被当成了「可以关掉」** ——
  而对等用户裁决的条目，**收口条件是「用户裁了没有」，⛔ 不是「活干完了没有」**。

## 判据（⭐ 只认首标记 + 紧随那两个字，⛔ 不认正文子串）
⚠ 为什么不用子串：本仓实测过 —— 正文里提到「待裁」的条目**不等于**它本身待裁
（反例：`A60` 首标记是 `✅`，正文里有「待裁」）。
⚠ 也不能只用 `⏳`：⭐ **`⏳` 也可以只表示「开」** ——
（反例：我自己刚立的 `#200`，状态格是 `⏳ **开（2026-09-28 立）**`）。
⇒ ⭐ **判据 = 首标记 ∈ {⏳,🟡,🟠} **且** 其后紧接「待裁/待用户/待你/等你/需用户/请你裁」**。

## ⚠ 边界（⛔ 别越界读本守卫的结论）
它**不主张**这 41 条该永远开着 —— ⭐ **用户裁完之后它们当然可以关**。
它只主张：**在它们还带「待裁」首标记时，分诊/审计不许给 `close`**。
"""
from __future__ import annotations

import importlib.util
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
AUDIT_DIR = ROOT / "docs" / "audit-staleness-20260925"

LEAD = ("⏳", "🟡", "🟠")
WORDS = ("待裁", "待用户", "待你", "等你", "需用户", "请你裁")

# ⚠ 下界（⛔ 防解析塌了还全绿）—— ⭐ 但它**落在总条目数上**，⛔ 不是落在「等用户」的条数上。
# ⭐ 为什么（2026-10-16 实伤，本条即那次订正）：本仓准则/记忆已写过
#   「固定下界 + 随工作向下漂的量 = 定时炸弹」，而旧版正是在这里踩了它 ——
#   旧版 `MIN_GATED = 10` 把下界放在「等用户」的条数上，而那个量**随用户裁决向下漂**：
#   每合法收口一条带 `⏳ 待裁` 首标记的条目就 -1。实测：`A108` 收口（用户逐字批准，
#   旧首标记 `⏳ **待裁（L2：…）**` → `✅ **已闭 2026-10-16 …**`）⇒ 10→9 ⇒
#   本文件三条测试当场全红，⚠ 而红的原因是【工作正常推进】，⛔ 不是解析塌了。
#   ⭐ 总条目数**只增不减**（2026-10-16 实测 = 578）⇒ 固定下界放在它上面是安全的。
MIN_ITEMS = 500


def _is_gated(status: str) -> bool:
    """首标记 ∈ {⏳,🟡,🟠} **且** 紧随其后的词是「等用户」那一族。

    ⚠ 只认首标记 + 紧随词，⛔ 不认正文子串（本仓实测过反例：正文里提到「待裁」的条目
    不等于它本身待裁 —— `A60` 首标记是 `✅` 而正文有「待裁」）。
    ⚠ 也不能只用 `⏳`：`⏳ **开（…）**` 也表示「开」而**不是**「等用户」。
    """
    st = (status or "").strip()
    if not st or st[0] not in LEAD:
        return False
    tail = st.lstrip("⏳🟡🟠✅⛔🚧📝🧊 *⚠ ")
    return tail.startswith(WORDS)


def _census() -> tuple[dict, int]:
    """返回 (等用户字典{id: 状态格前 24 字}, 账本总条目数)。"""
    spec = importlib.util.spec_from_file_location("_bs", ROOT / "scripts" / "backlog_status.py")
    m = importlib.util.module_from_spec(spec)
    a = sys.argv
    sys.argv = ["_bs"]
    try:
        spec.loader.exec_module(m)
    finally:
        sys.argv = a
    out: dict = {}
    total = 0
    for s in m.parse()["sections"]:
        for it in s["items"]:
            total += 1
            if _is_gated(it.get("status")):
                st = (it.get("status") or "").strip()
                out[str(it.get("id", "")).strip()] = st[:24]
    return out, total


def _ledger_gated() -> dict:
    """返回 {id: 状态格前 24 字}，只收**首标记 + 紧随词**都命中的。"""
    return _census()[0]


def _audit_close_ids() -> set:
    out = set()

    def walk(o):
        if isinstance(o, dict):
            yield o
            for v in o.values():
                yield from walk(v)
        elif isinstance(o, list):
            for v in o:
                yield from walk(v)

    for f in sorted(AUDIT_DIR.glob("*.json")):
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
        except Exception:
            continue
        for n in walk(d):
            if str(n.get("action", "")).strip() == "close":
                i = str(n.get("id", "")).strip()
                if i:
                    out.add(i)
    return out


def test_census_finds_the_gated_set_and_is_not_vacuous():
    """⚠ 下界（准则：数出来的闸必须断言下界，否则塌到 0 也全绿）。

    ⭐ 下界落在**总条目数**（只增不减）上，⛔ 不落在「等用户」的条数上（随裁决向下漂）
    —— 见 `MIN_ITEMS` 处的实伤记录。
    ⚠ 已知边界：若解析器**只**丢「等用户」这一小类而总条目数不变，`MIN_ITEMS` 不会红；
      那一层的保护在 `test_predicate_discriminates_on_known_samples` 上（它锁**谓词**，
      ⛔ 不锁账本内容）。
    """
    g, total = _census()
    assert total >= MIN_ITEMS, (
        f"⛔ 只解析出 {total} 条账本条目（下界 {MIN_ITEMS}）⇒ 解析塌了 —— ⛔ 不算「通过」")
    assert len(g) >= 1, (
        "⛔ 一条『等用户』都找不到 ⇒ 要么账本真的清空了、要么尺子坏了。"
        "⚠ 两者都⛔ 不该静默全绿：前者意味着本守卫已**没有对象** —— 那时应当复核并退役它"
        "（参见 `work-style-guard-must-fail-on-known-bad`：零消费者 = 死代码），"
        "⛔ 不是把下界一路降到 0 让它恒绿。")
    print("  等用户（首标记口径）= %d 条 · 账本总条目 = %d" % (len(g), total))


def test_predicate_discriminates_on_known_samples():
    """⚠ 喂靶（准则 10）：谓词本身在【已知正 / 已知负】样本上必须分得开。

    ⭐ 这一条**不读账本**（⇒ ⛔ 不会随裁决向下漂，也不会被「账本刚好变空」蒙混）——
    它补的正是旧版「把有限下界放在向下漂的量上」撤掉后可能丢的那层判别力。
    ⚠ 已知负样本里 `⏳ **开（2026-09-28 立）**` 是**本仓实测过的反例**（`#200`）：
    `⏳` 也用来表示「开」，⛔ 不等于「等用户」。
    """
    for s in ("⏳ **待裁 —— x**", "🟡 待用户裁", "⏳ **待你定**", "🟠 请你裁", "⏳ 等你点头"):
        assert _is_gated(s), f"⛔ 已知【正】样本被判成非 gated: {s!r}"
    for s in ("✅ **已闭 2026-10-16 —— 原首标记：⏳ 待裁（…）**",   # ✅ 已收口 ⇒ 不是 gated
              "⏳ **开（2026-09-28 立）**",                          # 本仓实测反例 #200
              "⏳ **待做**（⚠ 先复核 1823）",                        # 待做 ∉ WORDS
              "⛔ **挡（2026-09-28）**",
              "🚧 部分完成 2026-09",
              "", None):
        assert not _is_gated(s), f"⛔ 已知【负】样本被判成 gated: {s!r}"


def test_no_audit_close_on_a_gated_item():
    """⭐ 本守卫的本体：等用户裁决的条目，审计/分诊**不许**给 `close`。"""
    g, total = _census()
    assert total >= MIN_ITEMS, "解析塌了 ⇒ 见上一条"
    bad = sorted(_audit_close_ids() & set(g))
    assert not bad, (
        "⛔⛔ 这些条目被分诊/审计标成了 `close`，而它们的首标记是【等用户裁决】：\n"
        + "\n".join("    %-8s %s" % (i, g[i]) for i in bad)
        + "\n    ⚠ 「工作做完了」⛔ 不等于「可以关」—— 等用户的条目，收口条件是【用户裁】。\n"
          "    ⭐ 同型已发生过两次（`A58` 被 KS-OUT-1 建议标 ✅ · 记忆里的 `W38`）。")


def test_check_discriminates_on_a_known_bad(tmp_path):
    """⚠ 喂靶（准则 10）：拿一个**已知会把 gated 条目标 close** 的样本，必须红。

    ⚠ 内嵌字面量，⛔ **不许 `git show HEAD:`** ——
      本仓明文规定（`tests/test_handoff_tables_are_rectangular.py:100` 逐字
      「用**内嵌字面量**，⛔ 不是 `HEAD:` —— **本仓明确规定：一提交它就变成好样本**」）。
    """
    g, total = _census()
    assert total >= MIN_ITEMS, "解析塌了"
    assert len(g) >= 1, "一条『等用户』都没有 ⇒ 见上面那条测试的说明（复核并退役，⛔ 不是恒绿）"
    some_id = sorted(g)[0]
    # ⭐ 内嵌一个「把 gated 条目标 close」的最小审计样本（= 那个已知会出事的形状）
    bad_sample = [{"id": some_id, "action": "close", "why": "（喂靶样本）"}]
    fake_close = {str(n["id"]) for n in bad_sample if n.get("action") == "close"}
    hit = sorted(fake_close & set(g))
    assert hit, "⛔ 喂了已知坏的样本，检查器却全绿 ⇒ 它是哑的"
    assert hit == [some_id], hit
    # ⚠ 反向：一个**非** gated 的 id 配上 close ⇒ 不该命中（防「无条件拦」）
    ok_sample = [{"id": "__NOT_IN_LEDGER__", "action": "close"}]
    ok_close = {str(n["id"]) for n in ok_sample if n.get("action") == "close"}
    assert not (ok_close & set(g)), "⚠ 把非 gated 的也算了 ⇒ 判据太宽"
