# -*- coding: utf-8 -*-
"""账本 `#206`（设计文档 §4.8）的三条**可复跑判据** —— 审计字段 · 状态文件 · 幂等续跑。

## 出处（⛔ 不是我自己发明的规格）
`docs/backlog-master-20260917.md` 的 `#206` 格尾（2026-09-29 03:5x **订正后**）逐字给三条判据：
  ㈠ **产物面**：`generation_audit.jsonl` **全部**记录的**键并集**含 `trial_index` **且**含
     `prompt_summary`（或规格同义名）⇒ 期望 True（⚠ 改前实测 False / False）。
  ㈡ **状态文件面**：`generated_factors/generation_state.json` 存在且含「当前轮/候选/尝试总数」三键。

## ⭐⭐ 2026-10-05 收紧（⚠ 上述 ㈠/㈡ 的**原措辞**是空满足的；本文件的实现已按下面两条改）
外部顾问 `docs/audit-20261004/deepseek-206-criteria-20261005.md`（第五方案 `b+d`）点出两处形状缺陷：
- ⭐ **㈠ 的「键并集含 X」是 `∃`，不是 `∀`** —— 只要**未来一条**记录带该键，并集即为真，
  而旧记录仍可**全不合格** ⇒ ⛔ 不能靠并集洗白。**已改成逐条判**（见 `_audit_violations`）。
- ⭐ **㈡ 的「存在且含三键」可被 `None` / `""` 空满足** —— ⚠ 2026-10-05 实测**真实产物就是这个形状**
  （`last_trial_index=None` · `prompt_summary=""`）⇒ **已改成状态感知**：
  `total_attempts == 0`（没跑过）⇒ 允许空；`> 0`（跑过）⇒ 必须非空且类型正确。
  ⭐ 判据 = 「**缺失/空 与 required 状态不可区分**才是洞」（⛔ optional 键缺失不是洞）。
⚠ 两条收紧的**证明**各有喂靶测试（`*_is_not_vacuous_*`），⛔ 不是只改措辞。
  ㈢ **续跑面**：造一次「跑到一半中断」的样本（⚠ **⛔ 不许真跑 LLM**）⇒ 断言**重跑时不会把
     已完成的候选再算一遍**。
并且本文件把 `#206` 的另一半也锁住 —— **`trial_index` 不是新造的计数器**，而是
`factor_backtester.backtest_generated` **已经算好并返回的**那个值（判据见
`test_trial_index_comes_from_backtest_generated_not_a_new_counter`）。

## ⛔ 本文件**不**碰真东西（硬边界）
⛔ 无真 LLM 调用（`_llm_propose` 被替换）· ⛔ 无真沙箱子进程（`_run_sandbox` 被替换）
· ⛔ 无真回测/无真数据库（`bt._data` / `bt.backtest_generated` 被替换）
· ⛔ 不碰 `<EXCLUDED_DATA_ROOT>\\database\\*`（含 DSR 的全局 T 计数器 `factor_trial_count.json`）
· ⛔ 不写 `generated_factors/`（全程 `tmp_path`）。

## ⚠ 判据形状（双向）
⛔ 只断言「重跑能跑通」是不够的（那对「**重算了一遍**」这个危险方向**失明**）⇒
所以续跑那条**同时**断言：⑴ 已完成的候选**没有被再喂进沙箱/回测** ⑵ **没有重问 LLM**
⑶ 审计**没有多出一行** ⑷ 未完成的候选**确实被补跑了**（⛔ 不是「整个跳过」冒充成功）。
"""
from __future__ import annotations

import ast
import json
import pathlib
import sys

import pandas as pd
import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.agent import factor_generator as fg  # noqa: E402
from src.agent.factor_generator import (  # noqa: E402
    PROMPT_SUMMARY_MAX,
    STATE_SCHEMA,
    FactorGenerator,
    _build_prompt,
    _summarize_prompt,
)

# ── 假候选：真代码形状（过 schema / AST / 契约三闸），⭐ 两条**互不相同** ──────────────
CODE_A = 'def compute(df):\n    return df["close"].shift(1) / df["close"]\n'
CODE_B = 'def compute(df):\n    return (df["close"] - df["close"].shift(5)) / df["close"].shift(5)\n'
HYP = [{"name": "probe_alpha", "rationale": "理由A", "code": CODE_A},
       {"name": "probe_beta", "rationale": "理由B", "code": CODE_B}]
# ⚠ 第二轮用**另一批**候选（⛔ 不是同一批重跑）—— 用来证明「尝试总数」数的是
#   **真跑过管线的候选**，而不是「提议过的候选」（⭐ 后者会把跳过的那批也算进去）。
CODE_C = 'def compute(df):\n    return df["close"].rolling(3).mean() / df["close"]\n'
CODE_D = 'def compute(df):\n    return df["close"].shift(2) - df["close"].shift(1)\n'
HYP2 = [{"name": "probe_gamma", "rationale": "理由C", "code": CODE_C},
        {"name": "probe_delta", "rationale": "理由D", "code": CODE_D}]


def _make_df(n_dates: int = 20, n_codes: int = 3) -> pd.DataFrame:
    rows = []
    for d in range(n_dates):
        for c in range(n_codes):
            rows.append({"code": f"{c:06d}", "date": f"2020-01-{d + 1:02d}",
                         "close": 10.0 + d + c})
    return pd.DataFrame(rows)


DF = _make_df()


class Fake:
    """把闭环里**所有**外部依赖换成探针（⚠ 探针本身也是判据的一部分）。"""

    def __init__(self, fail_sandbox_on_call: int | None = None, hypotheses=None):
        self.propose_calls = 0
        self.sandbox_calls: list[str] = []
        self.backtest_calls: list[str] = []
        self.fail_sandbox_on_call = fail_sandbox_on_call
        self.hypotheses = hypotheses if hypotheses is not None else HYP
        self._trial = 4000

    # 真 LLM 逐字替身
    def propose(self, prompt: str, n: int) -> list[dict]:
        self.propose_calls += 1
        return [dict(h) for h in self.hypotheses[:n]]

    # 真沙箱子进程逐字替身
    def sandbox(self, parquet_path, code, t0, out_path):
        self.sandbox_calls.append(code)
        if self.fail_sandbox_on_call and len(self.sandbox_calls) == self.fail_sandbox_on_call:
            raise RuntimeError("⛔ 模拟「跑到一半被中断」（⛔ 非真 LLM / 非真沙箱）")
        fv = pd.Series([0.05] * len(DF), index=DF.index, dtype="float64")
        return fv, fv.copy(), None

    # 真回测逐字替身（⭐ 但 trial_index 的形状与真 backtest_generated 一致：由外部计数器产出）
    def backtest(self, fv, name, since, direction="high", selection=0.10, horizon=None):
        self.backtest_calls.append(name)
        self._trial += 1
        return {"factor": name, "generated": True, "trial_index": self._trial,
                "test": {"excess_per_horizon": -1e-4, "excess_t": -0.5},
                "full": {"coverage": 0.98},
                "verdict": {"verdict": "FAIL", "failed_gates": ["test超额>0且|t|>=2"]}}


def _wire(gen: FactorGenerator, fake: Fake, monkeypatch) -> None:
    monkeypatch.setattr(gen, "_llm_propose", fake.propose)
    monkeypatch.setattr(gen, "_run_sandbox", fake.sandbox)
    monkeypatch.setattr(gen, "_write_parquet", lambda df: str(gen.out_dir / "_fake.parquet"))
    monkeypatch.setattr(gen, "_wl_probe", lambda code: {"v1": {"allowed": True},
                                                       "v2": {"allowed": True}})
    monkeypatch.setattr(gen.bt, "_data", lambda: {"df": DF})
    monkeypatch.setattr(gen.bt, "backtest_generated", fake.backtest)
    monkeypatch.setattr(fg.fl, "compute_all_factors",
                        lambda df: pd.DataFrame({"roa": [0.1] * len(df)}, index=df.index))


@pytest.fixture()
def gen(tmp_path, monkeypatch):
    g = FactorGenerator(db_path=":memory:", out_dir=str(tmp_path / "gf"))
    f = Fake()
    _wire(g, f, monkeypatch)
    return g, f


def _audit_lines(gen: FactorGenerator) -> list[dict]:
    if not gen.audit_path.exists():
        return []
    return [json.loads(l) for l in gen.audit_path.read_text(encoding="utf-8").splitlines() if l.strip()]


def _state(gen: FactorGenerator) -> dict:
    return json.loads(gen.state_path.read_text(encoding="utf-8"))


# ── 判据的**唯一实现**（⚠ 正向测试与喂靶**共用同一个函数** —— 准则 32：量到的那一份
#    必须就是写下的那一份，⛔ 不许两处各算一遍再预测它们相等）──────────────────────────

def _audit_violations(recs: list[dict]) -> list[str]:
    """㈠（**2026-10-05 收紧：`∃` 键并集 → `∀` 逐条**）：每条记录都须有
    `trial_index`（`int`、非 `bool`、`>= 0`）与**非空**的 `prompt_summary`（`str`）。

    ⚠ 作用域由**调用方**给 —— 本函数只管「传进来的这批」，
      ⛔ 不在这里做 cutover / legacy 过滤（那是调用方的事；见账本 `#206` 与顾问答案的
      「旧记录要么迁移/回填，要么显式标 legacy 并排除」）。
    """
    out: list[str] = []
    for i, r in enumerate(recs):
        tag = "%s[%d] %s" % ("⛔", i, r.get("name"))
        t = r.get("trial_index", "<缺>")
        # ⚠ `isinstance(True, int)` 为真 ⇒ 必须单独排 bool（否则 True 会冒充 trial_index=1）
        if not isinstance(t, int) or isinstance(t, bool) or t < 0:
            out.append("%s: trial_index 坏值 %r" % (tag, t))
        s = r.get("prompt_summary")
        if not isinstance(s, str) or not s.strip():
            out.append("%s: prompt_summary 空/缺/错类型 %r" % (tag, s))
    return out


_STATE_REQUIRED = (("round", int), ("candidates", list), ("total_attempts", int))


def _state_violations(st: dict) -> list[str]:
    """㈡（**2026-10-05 收紧：状态感知**）：三键类型正确；⭐ 且**跑过了就必须留下 T 的出处**。

    ⚠ 判据（顾问逐字）：「**缺失/空 与 required 状态不可区分**才是洞」⇒
      · `total_attempts == 0`（没跑过）⇒ 允许 `last_trial_index=None` / `prompt_summary=""`
        （= **合法初始态**，⛔ 判它是洞就是造假红）
      · `total_attempts > 0`（跑过）⇒ 二者**必须**非空 —— 否则「这个 T 是哪几次构成的」不可审
    """
    out: list[str] = []
    for k, t in _STATE_REQUIRED:
        if k not in st:
            out.append("缺键 %s" % k)
        elif not isinstance(st[k], t) or isinstance(st[k], bool):
            out.append("%s 类型错：%s（期望 %s）" % (k, type(st[k]).__name__, t.__name__))
    if isinstance(st.get("total_attempts"), int) and st["total_attempts"] > 0:
        if st.get("last_trial_index") is None:
            out.append("跑过（total_attempts>0）却没有 last_trial_index ⇒ T 的出处不可审")
        s = st.get("prompt_summary")
        if not isinstance(s, str) or not s.strip():
            out.append("跑过却没有非空 prompt_summary：%r" % (s,))
    return out


# ── 判据 ㈠：审计记录的字段 ────────────────────────────────────────────────────

def test_audit_each_record_carries_trial_index_and_prompt_summary(gen):
    """⭐ `#206` 判据 ㈠（**2026-10-05 收紧：`∃` 键并集 → `∀` 逐条 + 要求非空**）。

    ⚠ 原名 `test_audit_key_union_has_trial_index_and_prompt_summary`（键并集版）——
      并集是 `∃`：只要一条记录带键就为真，⛔ 会把「另 10 条都没有」洗白。
    """
    g, f = gen
    g.generate(2)
    recs = _audit_lines(g)
    assert len(recs) == 2, f"审计行数应 2（实得 {len(recs)}）"
    v = _audit_violations(recs)
    assert not v, "⛔ 逐条判据不通过：\n  " + "\n  ".join(v)


def test_audit_trial_index_equals_the_value_the_backtester_returned(gen):
    """⭐ `trial_index` 必须是**回测返回的那个值**（⛔ 不是自己数出来的 1/2/3）。"""
    g, f = gen
    g.generate(2)
    got = [r.get("trial_index") for r in _audit_lines(g)]
    assert got == [4001, 4002], f"⛔ 抄进来的值与回测返回值不一致：{got}（期望 [4001, 4002]）"


def test_prompt_summary_is_bounded_and_single_line(gen):
    """⭐ 「prompt 摘要」必须**有界**（⛔ 不许把整段 ~KBs 的 prompt 抄进每条记录）。"""
    g, f = gen
    g.generate(2)
    for r in _audit_lines(g):
        s = r.get("prompt_summary") or ""
        assert s, "⛔ prompt_summary 为空"
        assert "\n" not in s, "⛔ prompt_summary 含换行 ⇒ 一条记录一行会被破坏"
        assert len(s) <= PROMPT_SUMMARY_MAX + 24, f"⛔ prompt_summary 未截断：len={len(s)}"


def test_summarizer_uses_the_REAL_prompt_builder_not_a_toy_string():
    """⚠ 喂靶：摘要器要对着**真 `_build_prompt` 的输出**有界（⛔ 不是对着我编的短串）。"""
    real = _build_prompt(3)
    assert len(real) > PROMPT_SUMMARY_MAX, (
        f"⚠ 真 prompt 只有 {len(real)} 字 ⇒ 截断这件事在这份样本上**测不出来**（喂靶无效）")
    s = _summarize_prompt(real)
    assert len(s) <= PROMPT_SUMMARY_MAX + 24
    assert "未列" in s, f"⛔ 截断未如实标注（静默截断）：{s[-40:]!r}"
    short = "很短的一句话"
    assert _summarize_prompt(short) == short, "⚠ 不该截断的被截断了"


# ── 判据 ㈡：状态文件 ─────────────────────────────────────────────────────────

def test_state_file_exists_with_round_candidates_and_total_attempts(gen):
    """⭐ `#206` 判据 ㈡（**2026-10-05 收紧：状态感知**）—— 三键 + 跑过了必须留 T 的出处。"""
    g, f = gen
    assert g.state_path.exists(), "⛔ generation_state.json 不存在（构造期就该落初值）"
    g.generate(2)
    st = _state(g)
    v = _state_violations(st)
    assert not v, "⛔ 状态判据不通过：\n  " + "\n  ".join(v)
    assert {"round", "candidates", "total_attempts"} <= set(st), f"⛔ 缺三键：{sorted(st)}"
    assert st["schema"] == STATE_SCHEMA
    assert st["round"] == 1, f"⛔ 轮次应 1（实得 {st['round']}）"
    assert len(st["candidates"]) == 2, f"⛔ 候选应 2（实得 {len(st['candidates'])}）"
    assert st["total_attempts"] == 2, f"⛔ 尝试总数应 2（实得 {st['total_attempts']}）"
    # ⚠ 三键之外：T 的出处（`#206` 的 α 后果）也要能对照 ⇒ last_trial_index 落盘
    assert st["last_trial_index"] == 4002, f"⚠ last_trial_index 应 4002：{st['last_trial_index']}"


def test_state_round_increments_per_run(gen):
    """⚠ 反向：`round` / `total_attempts` 必须**真的在数**（⛔ 不许是常量）。"""
    g, f = gen
    g.generate(2)
    f.hypotheses = HYP2                      # 第二轮 = 另一批候选
    g.generate(2, resume=False)              # ⚠ 强制新一轮（⛔ 否则 pending 非空 ⇒ 不重问）
    st = _state(g)
    assert st["round"] == 2, f"⛔ 第二轮后 round 应 2（实得 {st['round']}）"
    assert st["total_attempts"] == 4, f"⛔ 尝试总数应累计到 4（实得 {st['total_attempts']}）"
    assert len(st["candidates"]) == 4, f"⛔ 候选应累计到 4（实得 {len(st['candidates'])}）"
    assert st["last_trial_index"] == 4004, f"⚠ T 的出处应跟到 4004：{st['last_trial_index']}"


def test_skipped_candidates_do_not_count_as_attempts(gen):
    """⭐ 口径锁：`total_attempts` 数的是**真跑过管线的候选**（⛔ 不是「提议过的候选」）。

    ⚠ 为什么值得单锁：把跳过的那批也算进去 ⇒ 这个数会**虚高**，而它正是「这次放量试了多少次」
      的那个数 ⇒ 虚高会让后续按它做的判断全部偏。
    """
    g, f = gen
    g.generate(2)
    f.hypotheses = HYP                        # 同一批（模拟模型又提了一样的）
    records = g.generate(2, resume=False)
    st = _state(g)
    assert st["round"] == 2, "⚠ 轮次仍然要 +1（跑过就是跑过）"
    assert st["total_attempts"] == 2, f"⛔ 跳过的候选不该计入尝试（实得 {st['total_attempts']}）"
    assert [r.get("status") for r in records] == ["skipped_completed"] * 2


def test_state_is_bootstrapped_from_audit_when_missing(tmp_path, monkeypatch):
    """⭐ 状态文件缺失时**从审计流水派生**（⛔ 不许凭空写「从没跑过」= 全 0）。"""
    out = tmp_path / "gf2"
    out.mkdir()
    (out / "generation_audit.jsonl").write_text(
        json.dumps({"ts": "2026-09-12T22:07:56", "name": "old_one",
                    "code_sha256": "be2b99e326b7ff44", "status": "rejected"},
                   ensure_ascii=False) + "\n", encoding="utf-8")
    g = FactorGenerator(db_path=":memory:", out_dir=str(out))
    st = _state(g)
    assert st["total_attempts"] == 1, f"⛔ 应从审计派生 1 次尝试（实得 {st['total_attempts']}）"
    assert [c["code_sha256"] for c in st["candidates"]] == ["be2b99e326b7ff44"]
    assert st["derived_from"], "⚠ 派生值必须自报出处（⛔ 不冒充已核）"


def test_corrupt_state_file_is_rebuilt_from_audit_not_silently_zeroed(tmp_path, monkeypatch):
    """⚠ 状态文件**坏掉**时：从审计流水重建跳过集（⛔ 不许静默当空 ⇒ 那会让历史候选全可重算）。"""
    out = tmp_path / "gf3"
    out.mkdir()
    (out / "generation_audit.jsonl").write_text(
        json.dumps({"ts": "2026-09-12T22:07:56", "name": "old_one",
                    "code_sha256": "be2b99e326b7ff44", "status": "rejected"},
                   ensure_ascii=False) + "\n", encoding="utf-8")
    (out / "generation_state.json").write_text('{"round": 1, "candidates": [', encoding="utf-8")
    g = FactorGenerator(db_path=":memory:", out_dir=str(out))
    st = _state(g)
    assert st["total_attempts"] == 1, f"⛔ 坏文件后应从审计重建（实得 {st['total_attempts']}）"
    assert "重建" in (st["derived_from"] or ""), (
        f"⚠ 没标出「原文件读不出来」这件事：{st['derived_from']!r}")


# ── 判据 ㈢：幂等续跑（⚠ 本文件的核心；⛔ 全程无真 LLM） ────────────────────────

def test_resume_after_midrun_interruption_does_not_recompute_completed(tmp_path, monkeypatch):
    """⭐ `#206` 判据 ㈢ —— **跑到一半中断 ⇒ 重跑不重算已完成的候选**。

    中断的造法：让**第 2 条**候选在沙箱那一步抛（⭐ 模拟真崩溃的**位置**：
    第 1 条已经跑完并 checkpoint，第 2 条刚开始）。
    """
    g = FactorGenerator(db_path=":memory:", out_dir=str(tmp_path / "gf"))
    f1 = Fake(fail_sandbox_on_call=2)
    _wire(g, f1, monkeypatch)

    with pytest.raises(RuntimeError, match="模拟"):
        g.generate(2)

    # ── 中断点的现场：第 1 条已完成（含 checkpoint）、第 2 条仍在 pending ──
    st = _state(g)
    assert len(st["candidates"]) == 1, f"⛔ 中断时应恰好 checkpoint 1 条：{st['candidates']}"
    assert st["total_attempts"] == 1
    assert [h["name"] for h in st["pending"]] == ["probe_beta"], \
        f"⛔ pending 里应剩第 2 条：{[h.get('name') for h in st['pending']]}"
    assert len(_audit_lines(g)) == 1
    # ⚠ 状态文件必须是**完整 JSON**（原子落盘：半截 JSON 比没有文件更坏）
    assert isinstance(st, dict) and st["schema"] == STATE_SCHEMA
    assert not (g.out_dir / (g.state_path.name + ".tmp")).exists(), "⛔ 残留了 .tmp 临时文件"

    # ── 重跑（⚠ 换一个**不会失败**的替身；⛔ 真 LLM 全程未被调用） ──
    f2 = Fake()
    _wire(g, f2, monkeypatch)
    records = g.generate(2)

    assert f2.propose_calls == 0, (
        "⛔ 续跑**重问了 LLM** ⇒ 真 LLM 会给出**不同的**候选，只靠 sha 去重挡不住重复劳动"
        "（那正是「崩溃可恢复」要求 pending 快照的理由）")
    assert f2.sandbox_calls == [CODE_B.strip()], (
        f"⛔ 已完成的候选被**重算**了（沙箱调用 {len(f2.sandbox_calls)} 次）："
        f"{[c[:24] for c in f2.sandbox_calls]}")
    assert f2.backtest_calls == ["probe_beta"], f"⛔ 回测重算了：{f2.backtest_calls}"

    # ⭐ 反向（⚠ 更重要）：未完成的那条**确实被补跑了**（⛔ 不许「整个跳过」冒充成功）
    assert [r.get("name") for r in records] == ["probe_beta"], \
        f"⛔ 续跑这一批应只处理未完成的那条：{[r.get('name') for r in records]}"
    assert records[0]["status"] == "rejected" and records[0].get("verdict") == "FAIL"
    # ⚠ 并且**没有**给已完成的那条补 stub（见 `generate` docstring 里那条故意的不对称）
    assert not [r for r in records if r.get("status") == "skipped_completed"], \
        "⚠ 中断前已完成的候选不该出现在本批记录里（它已不在 pending）"
    # ⚠ 审计不许因为续跑而重复落同一条
    lines = _audit_lines(g)
    assert len(lines) == 2, f"⛔ 审计行数应 2（实得 {len(lines)}）⇒ 续跑重复落了行"
    assert len({r["code_sha256"] for r in lines}) == 2, "⛔ 审计里出现同 sha 两行"
    st2 = _state(g)
    assert st2["total_attempts"] == 2 and len(st2["candidates"]) == 2
    assert st2["pending"] == [], f"⛔ 跑完应清空 pending：{st2['pending']}"


def test_sha_dedupe_also_holds_when_the_llm_returns_the_same_candidate_again(tmp_path, monkeypatch):
    """⭐ 另一半机制：**即便 pending 被清掉**（= 真 LLM 重答），同 sha 的候选仍然不重算。"""
    g = FactorGenerator(db_path=":memory:", out_dir=str(tmp_path / "gf"))
    f1 = Fake()
    _wire(g, f1, monkeypatch)
    g.generate(2)
    # 模拟「新一轮 + 模型又提了同一条」：清 pending、强制重问
    st = _state(g)
    st["pending"] = []
    g.state_path.write_text(json.dumps(st, ensure_ascii=False), encoding="utf-8")
    g._state = g._load_or_init_state()

    f2 = Fake()
    _wire(g, f2, monkeypatch)
    records = g.generate(2, resume=False)

    assert f2.propose_calls == 1, "⚠ 本用例要的就是「重问一次」这条路"
    assert f2.sandbox_calls == [], (
        f"⛔ 两条都已完成 ⇒ 一条都不该再进沙箱（实得 {len(f2.sandbox_calls)} 次）")
    assert [r.get("status") for r in records] == ["skipped_completed"] * 2, \
        f"⛔ 两条都该判 skipped_completed：{[r.get('status') for r in records]}"


def test_a_failed_candidate_is_not_marked_done(tmp_path, monkeypatch):
    """⚠ 反向边界：**抛异常的那条不算完成**（⛔ 否则崩溃点会被永久跳过 = 静默丢失）。"""
    g = FactorGenerator(db_path=":memory:", out_dir=str(tmp_path / "gf"))
    f = Fake(fail_sandbox_on_call=1)
    _wire(g, f, monkeypatch)
    with pytest.raises(RuntimeError):
        g.generate(2)
    st = _state(g)
    assert st["candidates"] == [] and st["total_attempts"] == 0, \
        f"⛔ 崩在第 1 条 ⇒ 不该有任何 checkpoint：{st['candidates']}"
    assert [h["name"] for h in st["pending"]] == ["probe_alpha", "probe_beta"], \
        "⛔ 两条都该留在 pending（下次续跑要重试它们）"


# ── 喂靶：证明「重跑不重算」这条判据**不是空满足**的 ────────────────────────────

def test_resume_assertion_is_not_vacuous_feeding_a_no_checkpoint_state(tmp_path, monkeypatch):
    """⭐⭐ 喂靶（准则 10）：**把 checkpoint 拿掉** ⇒ 必须**看得见重算**。

    ⚠ 为什么必须立这一条：`test_resume_after_midrun_interruption_*` 断言的是
      「沙箱只被喂了第 2 条」—— ⚠ 而「**一条都没喂**」也能让它过（如果哪次改动让整个
      `pending` 被清空/候选被静默丢掉）。⇒ 本用例故意把状态改成「**没有 incremental
      checkpoint**」（`candidates=[]` + `pending` 仍是两条 = 崩溃后什么都没记住的样子），
      ⭐ 断言这时**两条都被重算** ⇒ 证明上一条判据对「重算」这个危险方向**是灵敏的** ✓
    """
    g = FactorGenerator(db_path=":memory:", out_dir=str(tmp_path / "gf"))
    f1 = Fake(fail_sandbox_on_call=2)
    _wire(g, f1, monkeypatch)
    with pytest.raises(RuntimeError):
        g.generate(2)

    st = _state(g)
    # ⛔ 假装 checkpoint 机制坏了：候选一条都没记住、pending 还是**两条**（= 崩溃后什么都
    #    没落盘的样子）。⚠ 只清 `candidates` 是不够的 —— `_mark_done` 还会把跑完的那条
    #    从 `pending` 摘掉，所以「没记住」必须**两处一起**还原。
    st["candidates"] = []
    st["total_attempts"] = 0
    st["pending"] = [{"name": h["name"], "rationale": h["rationale"], "code": h["code"].strip(),
                      "code_sha256": g._sha256(h["code"].strip()),
                      "prompt_summary": st.get("prompt_summary", "")} for h in HYP]
    g.state_path.write_text(json.dumps(st, ensure_ascii=False), encoding="utf-8")
    g._state = g._load_or_init_state()

    f2 = Fake()
    _wire(g, f2, monkeypatch)
    g.generate(2)
    assert f2.sandbox_calls == [CODE_A.strip(), CODE_B.strip()], (
        "⚠ 去掉 checkpoint 后**没有**看到重算 ⇒ 上一条判据可能对「重算」失明："
        f"{[c[:20] for c in f2.sandbox_calls]}")


# ── `trial_index` 的**出处**锁（⚠ `#206` 格尾订正的那一半：⛔ 不是新造计数器） ──
def test_trial_index_comes_from_backtest_generated_not_a_new_counter():
    """⭐ 值必须来自 `factor_backtester.backtest_generated`（⛔ 本笔不许自己造计数器）。

    ⚠ 为什么用**源码形状**断言而不是跑一次真回测：真回测要载 `<EXCLUDED_DATA_ROOT>` 的面板，
    且 `_increment_trial_count()` 会写**生产侧的全局 T 计数器**（`factor_trial_count.json`）
    —— ⭐ 而 T 直接决定 gate7 DSR 的判决 ⇒ 测试**绝不许**碰它。
    链条两段各锁一处：⑴ `backtest_generated` 调 `_increment_trial_count()` 并把它塞进
    `_finalize` 的 meta；⑵ `_finalize` 用 `res.update(meta)` 把 meta 抬到顶层返回值。
    """
    from src.agent.factor_backtester import FactorBacktester
    import inspect

    src_gen = inspect.getsource(FactorBacktester.backtest_generated)
    assert "trial_index = _increment_trial_count()" in src_gen, \
        "⛔ backtest_generated 不再 increment T ⇒ 本锁的前提要重核"
    assert '"trial_index": trial_index' in src_gen, \
        "⛔ backtest_generated 没把 trial_index 交给 _finalize ⇒ 生成器无从抄起"
    src_fin = inspect.getsource(FactorBacktester._finalize)
    assert "res.update(meta)" in src_fin, \
        "⛔ _finalize 不再把 meta 抬到顶层 ⇒ 返回值里没有 trial_index"

    src_fg = pathlib.Path(fg.__file__).read_text(encoding="utf-8")
    # ⚠ 用 **AST 不用 grep**：本文件的注释里就逐字写着 `_increment_trial_count()`
    #   （讲「T 的唯一出处」），grep 会**假红**；反之注释里写一句也别让 grep **假绿**
    #   —— 同一课在本仓 `tests/test_llm_router_registry.py` 的 docstring 里写着
    #   「注释/docstring 里出现 `route_model(` 会让 grep 假绿（A16 的教训）」✓
    tree = ast.parse(src_fg)
    own_calls = [n.lineno for n in ast.walk(tree)
                 if isinstance(n, ast.Call) and getattr(n.func, "id", None) == "_increment_trial_count"]
    assert not own_calls, (
        f"⛔ factor_generator 里出现了自己的 trial 计数器（行 {own_calls}）—— "
        "`#206` 的订正逐字要求「把已有值落进审计」，⛔ 不是新造计数器（那会**重复计数** T）")
    writes = [t.lineno for n in ast.walk(tree) if isinstance(n, ast.Assign) for t in n.targets
              if isinstance(t, ast.Subscript) and isinstance(t.value, ast.Name)
              and t.value.id == "rec" and isinstance(t.slice, ast.Constant)
              and t.slice.value == "trial_index"]
    assert writes, "⛔ 生成器没有把回测返回的 trial_index 抄进审计记录 `rec`"


# ── 喂靶：证明 ㈠ ㈡ 这两条判据**不是空满足的**（⚠ 顾问第五方案的 `b` 那一半）──────────
# ⚠ 为什么必须立：`#206` 的 10-02 append 逐字记着「㈡ 的 True 是【空满足】」——
#   而 ㈠ ㈢ 里**只有 ㈢ 有喂靶**。㈠/㈡ 当时**没有任何负例** ⇒ 一个空串就能让它们假绿。

def test_audit_criterion_is_not_vacuous___feeding_empty_missing_and_wrong_types():
    """⭐⭐ 喂靶（准则 10）：把**空值 / 缺键 / 错类型**逐个喂给 ㈠ ⇒ 每一条都必须**被看见**。

    ⚠ 判据若只写「含键」，则 `{"trial_index": 4002, "prompt_summary": ""}` 会**通过** ——
      而它恰恰是**实测到的真实产物形状**（见文件头与账本 `#206`）。
    """
    good = {"name": "ok", "trial_index": 4002, "prompt_summary": "有内容"}
    assert _audit_violations([good]) == [], "⛔ 好样本被判坏 ⇒ 判据太宽，喂靶无效"
    bad = [
        {},                                                     # 两键都缺
        {"trial_index": 4002},                                  # 缺 prompt_summary
        {"prompt_summary": "有内容"},                            # 缺 trial_index
        {"trial_index": None, "prompt_summary": "有内容"},        # None（真实产物同款）
        {"trial_index": 4002, "prompt_summary": ""},             # 空串（真实产物同款）
        {"trial_index": 4002, "prompt_summary": "   "},          # 纯空白
        {"trial_index": "4002", "prompt_summary": "有内容"},      # 错类型：str
        {"trial_index": True, "prompt_summary": "有内容"},        # ⚠ bool 会冒充 int(1)
        {"trial_index": -1, "prompt_summary": "有内容"},          # 越界
    ]
    for c in bad:
        b = dict(c)
        b.setdefault("name", "bad")
        assert _audit_violations([b]), f"⛔ 这个坏样本**没被看见**：{c}"


def test_state_criterion_is_not_vacuous___but_the_legal_initial_state_is_not_a_hole():
    """⭐⭐ 喂靶（**双向**）：㈡ 要对「跑过却留 `None`/空串」变红，⛔ 而**不得**把
    「没跑过的合法初始态」判成洞（⚠ 单向断言会在**放松**那个方向失明 —— 准则 05）。

    ⚠ 反向那一半更贵：若「没跑过」也判红，则任何**全新**的 `generation_state.json`
      一生成就红 ⇒ 那是**假红**，而假红会被用「加个豁免」治掉 ⇒ 判据退化。
    """
    ok = {"round": 1, "candidates": [{"a": 1}], "total_attempts": 1,
          "last_trial_index": 4002, "prompt_summary": "有内容"}
    assert _state_violations(ok) == [], "⛔ 好样本被判坏 ⇒ 喂靶无效"
    # ⭐ 合法初始态（没跑过）⇒ 允许空，⛔ 不是洞
    fresh = {"round": 1, "candidates": [], "total_attempts": 0,
             "last_trial_index": None, "prompt_summary": ""}
    assert _state_violations(fresh) == [], (
        "⛔ 把「没跑过的合法初始态」判成洞 ⇒ 这条判据会造假红")
    bad = [
        # ⚠ 形状 = 实测到的真实产物：跑过 11 次，却 last_trial_index=None / prompt_summary=""
        {"round": 1, "candidates": [{"a": 1}], "total_attempts": 11,
         "last_trial_index": None, "prompt_summary": ""},
        {"round": 1, "candidates": [{"a": 1}], "total_attempts": 1,
         "last_trial_index": None, "prompt_summary": "有内容"},
        {"round": 1, "candidates": [{"a": 1}], "total_attempts": 1,
         "last_trial_index": 4002, "prompt_summary": ""},
        {"round": 1, "candidates": [{"a": 1}], "total_attempts": 1},          # 两键都缺
        {"round": 1, "candidates": "notalist", "total_attempts": 1,
         "last_trial_index": 4002, "prompt_summary": "有内容"},                # 错类型
        {"round": 1, "total_attempts": 1,
         "last_trial_index": 4002, "prompt_summary": "有内容"},                # 缺 candidates
    ]
    for c in bad:
        assert _state_violations(c), f"⛔ 这个坏样本没被看见：{c}"


def test_the_OLD_wording_would_have_passed_the_empty_sample():
    """⭐⭐ 喂靶（准则 10 的「**旧口径必须红**」那一半）：内嵌**旧措辞**，证明它会被空值骗过。

    ⚠ 旧措辞（㈠/㈡ 的原字面，⛔ 不用 `git show HEAD:` —— 本仓明文：一提交它就变成好样本）：
      · ㈠「全部记录的**键并集**含 `trial_index` 且含 `prompt_summary`」
      · ㈡「存在且含『当前轮/候选/尝试总数』三键」
    ⭐ 本用例喂的是**两种形状**，并把它们**分开**：
      (A) **键缺**（= 那 11 条历史记录）⇒ 旧 ㈠ 判 **False**（它本来就红，⛔ 不是洞）
      (B) **键在、值是空**（= 那个 `generation_state.json`）⇒ 旧 ㈡ 判 **True** ⇒ ⭐ **这才是洞**
    """
    # ── (A) 键缺：旧 ㈠ 已经会红 ⇒ ⛔ 不是空满足 ──
    legacy = [{"name": "old_one", "ts": "2026-09-12T22:07:56", "status": "rejected"}] * 11
    keys_a: set[str] = set()
    for r in legacy:
        keys_a |= set(r)
    assert ("trial_index" in keys_a) is False and ("prompt_summary" in keys_a) is False, \
        "⚠ 样本 A 应缺两键（它代表那 11 条历史记录）"
    # ⚠ 收紧后的判据对 A **也**红 —— 但红的**理由不同**（缺键，而非空值）
    assert _audit_violations(legacy), "⛔ 收紧后的 ㈠ 必须看得见「缺键」"

    # ── (B) 键在、值是空：⭐ 旧 ㈠ 与旧 ㈡ **都**判 True ⇒ 空满足 ──
    vacuous_audit = [{"name": "x", "trial_index": None, "prompt_summary": ""}]
    keys_b: set[str] = set()
    for r in vacuous_audit:
        keys_b |= set(r)
    old_a = ("trial_index" in keys_b) and ("prompt_summary" in keys_b)         # ⛔ 只问「在不在」
    assert old_a is True, "⚠ 旧 ㈠ 在「键在、值为空」上应**通过**（= 假绿）"

    real_state = {"round": 1, "candidates": [{"a": 1}], "total_attempts": 11,
                  "last_trial_index": None, "prompt_summary": ""}
    old_b = {"round", "candidates", "total_attempts"} <= set(real_state)      # ⛔ 只问「在不在」
    assert old_b is True, "⚠ 旧 ㈡ 在「键在、值为空」上应**通过**（= 假绿）"

    # ⭐ 而它其实**是坏的**：跑过 11 次却没有 T 的出处 ⇒ 收紧后的两条都必须看得见
    assert _audit_violations(vacuous_audit), "⛔ 收紧后的 ㈠ 必须看得见「空串/None」"
    assert _state_violations(real_state), "⛔ 收紧后的 ㈡ 必须看得见「跑过却是 None/空串」"
