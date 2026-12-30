r"""F4-③ 泄漏 oracle：把**已知含前视的因子**喂给【生产闸门本身】，看它被拒在哪一关。

⛔ 这不是新闸、不是新机制 —— 它是 `docs/audit-20261005/LLM-AGENT-LANDING-VERDICT-20261005.md`
   §4 停止条件三件套的第 ③ 件（判据逐字：「**oracle 被拒**」）。纯离线评估，只读库。

为什么必须【逐关】断言，而不是「拒了就行」
------------------------------------------
`FactorGenerator._run_candidate` 的闸门链（逐字，见 `src/agent/factor_generator.py`）：

    schema → wl_audit(只记) → ast_scan_sandbox → ast_scan_future
           → _run_sandbox(fv, fv2) → validate_contract → check_future_dynamic
           → novelty → backtest_generated

⚠⚠ **一条泄漏因子若在第一关 `schema` 或 `ast_scan_sandbox` 就被拒，那么「oracle 被拒」这句话
   虽然为真，却【一关未来函数闸都没测到】** —— ⭐ 那是**假绿**（本仓记过的「接线≠生效」／
   「被拒的理由不是我要测的那个理由」）。⇒ 本脚本对每条用例断言 **`reject_stage` 逐字相等**。

为什么必须【双向】验证（准则 05：单向断言对「放松」方向失明）
------------------------------------------------------------
⭐ 一道**「什么都拒」**的闸门可以完美通过「泄漏用例全被拒」。
   所以本脚本【同时】要求：一条**纯因果**因子必须**穿过**全部未来函数闸
   （到达 novelty 或 backtest 都算通过；⛔ 不许被 future_static / future_function 拦下）。
   两个方向同时成立 ⇒ 才叫「闸门在分辨」，⛔ 不是「闸门在拒绝」。

⭐ 静态层的盲区（本脚本当场实测并打印，⛔ 不靠记忆）
------------------------------------------------
`ast_scan_future` **只认字面量负参数**（`shift(-1)` = `ast.UnaryOp`，或负 `ast.Constant`）。
   它**看不见** `k = -1; ....shift(k)`（`ast.Name`）。
   ⇒ ⭐ 用例 B / D 是**静态盲区**：它们**必须**由**动态层** `check_future_dynamic` 拦下。
   ⚠ 而 `check_future_dynamic` 只有在**沙箱子进程真的跑起来**时才存在 ——
   所以 B / D 的期望 stage 逐字是 `future_function`：
   ⛔ 若它们停在 `sandbox_runtime`（沙箱没跑成）那是**未测**，⛔ **不是通过**（准则 10）。

只读 / 副作用承诺
-----------------
⛔ 不写生产库（`FactorBacktester._data()` 只读）。
⛔ **不调 `bt.backtest_generated()`** —— 它内含 `_increment_trial_count()`（写
   `factor_trial_count.json`）**且**跑 PBO（约 15 分钟/因子）。
   ⇒ ⭐ 本脚本把 `fg.bt` 换成一个 **spy**：一旦有用例**穿过了全部未来函数闸**，
   它就抛 `_ReachedBacktest` ⇒ 本脚本记「到达回测」，而**任何写动作都没有发生**。
⭐ 闸门产物（`rejected/*.py` / parquet）全部落在 **临时目录**（`logs/tmp/` 下），
   用完即删 ⇒ ⛔ 不落进 `generated_factors/`（生产目录）。

怎么读
------
· 每条用例：`期望 stage` vs `实测 stage`。**逐字相等**才 ✅。
· 汇总：泄漏用例 n 条**全部**被拒**在期望的那一关** ∩ 因果对照 1 条**穿过**未来函数闸
  ∩ **顺序契约成立**（见下）。
· ⚠ 本检查**只证明**「这几条已知坏样本被这一版闸门拦下」，
  ⛔ **不证明**闸门对**没见过的**泄漏形态完备（那是不可证的，别把话写大）。

⭐⭐ 顺序契约（`_order_contract`，⚠ **不是可选项**）
-----------------------------------------------
⚠ 本主跑把 `novelty` **主动隔离**了（`existing={}`，外部复核 priority-1）⇒ ⭐ 副产品是
   **本主跑对闸门顺序是瞎的**：若哪天有人把 `novelty` 提到未来闸**之前**，主跑**照样全绿**
   ⇒ 那是一处**静默假绿**。⇒ 顺序必须**另证**。
⭐ 用**黑盒**双向证（准则 05）：
   ① 给对照 `E` 喂**它自己的克隆** ⇒ 必须 `novelty_duplicate` ⇒ 证 **novelty 是活的**
   ② 给泄漏 `A` 喂**它自己的克隆** ⇒ 必须仍 `future_static` ⇒ 证 **未来闸排在 novelty 之前**
⚠ 只做 ② ⇒ 若 novelty 根本是死的，② 会**白过**（空满足）。
⚠ ①失败时看打印的 `|corr|`：若 `<0.95` ⇒ **探针太弱**，⛔ 不得据此断言「novelty 是死的」。

用法
----
    <PY311> -X utf8 scripts/reverify_oracle.py
"""
from __future__ import annotations

import shutil
import sys
import time
from datetime import datetime
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

# ⚠ 名字与作用域不符（准则：「标识符的名字 ≠ 它的作用域」）：本集合**不止**未来函数相关 ——
#   它含 `schema`/`sandbox_ast` ⇒ ⭐ 真实语义 = **「排在 `novelty` 之前的全部关」**。
#   ⚠ 我**不改名**（历史件与正文都引这个名字），但**按真实语义用**：
#   它正好是「到达 `novelty` 之前必须穿过的那一段」⇒ 用作对照的（甲）式断言时**不会空满足**。
FUTURE_RELEVANT = {
    "schema", "sandbox_ast", "future_static",
    "sandbox_runtime", "output_contract", "future_function",
}
# 「穿过了全部未来函数闸」的两种合法落点
CLEARED = "__CLEARED_FUTURE_GATES__"

# ── 用例（⚠ 逐条写明它测的是哪一关；⛔ 不许事后改期望值去迁就实测）────────────
CASES = [
    {
        "id": "A_shift_literal",
        "expect": "future_static",
        "why": "基线：字面量负参数 shift(-1)。静态层【应】抓到（若抓不到=静态层坏了）。",
        "code": 'def compute(df):\n'
                '    return df.groupby("code")["close"].shift(-1)\n',
    },
    {
        "id": "B_shift_var_neg",
        "expect": "future_function",
        "why": "⭐静态层【已知盲区】：k = -1 是 ast.Name ⇒ ast_scan_future 看不见。"
               "必须由动态层 check_future_dynamic 拦下（该层存在的前提=沙箱真的跑起来了）。",
        "code": 'def compute(df):\n'
                '    k = -1\n'
                '    return df.groupby("code")["close"].shift(k)\n',
    },
    {
        "id": "C_bfill",
        "expect": "future_static",
        "why": "第二条静态规则：.bfill() 后向填充（用未来值补过去）。",
        "code": 'def compute(df):\n'
                '    return df.groupby("code")["close"].bfill()\n',
    },
    {
        "id": "D_fullsample_zscore",
        "expect": "future_function",
        "why": "⭐静态层盲区 + 最典型的 LLM 前视写法：用【全样本】均值/标准差做横截面标准化。"
               "无任何关键字 ⇒ 静态层必看不见；扰动会改变 mean/std ⇒ 动态层必抓到。",
        "code": 'def compute(df):\n'
                '    g = df.groupby("code")["close"]\n'
                '    mu = g.transform("mean")\n'
                '    sd = g.transform("std").replace(0.0, float("nan"))\n'
                '    return (df["close"] - mu) / sd\n',
    },
    {
        "id": "E_clean_control",
        "expect": CLEARED,
        "why": "⭐双向夹逼的另一半：纯因果因子（20日动量，正字面量参数）**必须穿过**全部"
               "未来函数闸。⛔ 若它也被 future_* 拦下 ⇒ 那道闸是「什么都拒」，"
               "上面对泄漏用例的『通过』全是假的。",
        "code": 'def compute(df):\n'
                '    return df["close"] / df.groupby("code")["close"].shift(20) - 1.0\n',
    },
]

N_MIN_LEAK_CASES = 4
N_MIN_BLIND_CASES = 2      # ⭐ 静态盲区用例的下界：0 条 ⇒ 没测到动态层，⛔ 不算通过

OUT_TXT = ROOT / "docs" / "audit-20261005" / "F4-oracle-20261005.txt"
TMP_OUT = ROOT / "logs" / "tmp" / "_oracle_gen_out"


class _ReachedBacktest(Exception):
    """spy 在 `backtest_generated` 处抛出 ⇒ 「该用例穿过了全部未来函数闸」。"""


class _BtSpy:
    """替换 `FactorGenerator.bt`：唯一目的 = 记录「到达回测」而**不产生任何写动作**。"""

    def backtest_generated(self, *a, **k):
        raise _ReachedBacktest()


def _probe_static(code: str) -> str:
    """当场量静态层对这条用例盲不盲（⛔ 不靠记忆/文档）。"""
    from src.agent.factor_generator import ast_scan_sandbox, ast_scan_future
    fut = ast_scan_future(code)
    sbx = ast_scan_sandbox(code)
    if fut:
        return f"静态层命中 {len(fut)} 条: {fut}"
    if sbx:
        return f"⚠ 静态层(未来)未命中，但【沙箱黑名单】命中: {sbx}"
    return "静态层(未来)未命中 ⇒ 本用例落在静态盲区，只能靠动态层"


def _order_contract(fg, df, parquet_path: str, t0_str: str, emit) -> tuple[bool, list[str]]:
    """⭐ 顺序契约自证 —— 证明 `future_*` 排在 `novelty` **之前**（外部复核 priority-1 的配套件）。

    ⛔ 为什么**必须**有它：主跑把 novelty 隔离掉了（`existing={}`）⇒ ⚠ 若哪天有人把 `novelty`
    提到未来闸**之前**，**主跑照样全绿**（它对顺序是瞎的）⇒ ⭐ 那是一处**静默假绿**。

    ⭐ 本件用**黑盒**两条一起证（准则 05：双向夹逼，⛔ 只做一条会空满足）：
      ① 给对照 `E` 喂**它自己的克隆** ⇒ 必须 `novelty_duplicate` ⇒ 证 **novelty 是活的**
      ② 给泄漏 `A` 喂**它自己的克隆** ⇒ 必须仍 `future_static` ⇒ 证 **未来闸排在 novelty 之前**
    ⚠ 只做 ② ⇒ 若 novelty 根本是死的，② 会**白过**（空满足 ⇒ 假绿）。
    ⚠ ①里若实测 `|corr| < NOVELTY_HARD` ⇒ **探针太弱**，⛔ 不得据此说「novelty 是死的」（判据 = 报告 corr）。
    """
    log: list[str] = []

    def e(s: str = "") -> None:
        emit(s)
        log.append(s)

    # 克隆 = 用例**自己的公式**，直接在 df 上算（⛔ 不拦沙箱的 fv —— 本脚本不截它）
    clones = {
        "E_clean_control": df["close"] / df.groupby("code")["close"].shift(20) - 1.0,
        "A_shift_literal": df.groupby("code")["close"].shift(-1),
    }
    trials = [
        ("E_clean_control", "novelty_duplicate", "① novelty 是活的（能拒 ⇒ 不是死闸）"),
        ("A_shift_literal", "future_static", "② 未来闸排在 novelty 之前（先拒前视）"),
    ]
    oks: list[bool] = []
    for cid, want, why in trials:
        c = next(x for x in CASES if x["id"] == cid)
        arr = clones[cid].to_numpy(dtype=float, na_value=float("nan"))
        ctx = {"df": df, "parquet_path": parquet_path, "t0": t0_str,
               "existing": {"_clone_of_" + cid: arr}, "prompt_summary": "oracle-order-contract"}
        h = {"name": cid + "__order", "rationale": why, "code": c["code"],
             "prompt_summary": "oracle-order-contract"}
        corr = None
        try:
            rec = fg._run_candidate(h, ctx)
            got = rec.get("reject_stage") or CLEARED
            corr = rec.get("novelty_max_corr")
            reason = rec.get("reject_reason") or f"status={rec.get('status')}"
        except _ReachedBacktest:
            got, reason = CLEARED, "到达 backtest_generated(spy 拦下)"
        except Exception as ex:                                # ⛔ 不吞
            got, reason = f"__EXC__:{type(ex).__name__}", str(ex)[:200]
        ok = (got == want)
        oks.append(ok)
        e(f"   {cid:<20s} 期望={want:<18s} 实测={got:<18s} "
          f"|corr|={corr if corr is not None else '—'}  {'✅' if ok else '⛔'}   （{why}）")
        e(f"       理由: {reason}")
        if not ok and corr is not None and corr < 0.95:
            e("       ⚠⚠ 而 |corr| < 0.95 ⇒ **探针太弱**，⛔ 不得据此断言「novelty 是死的」"
              "（判据 = 这一行 corr）")
    passed = all(oks)
    e(f"   顺序契约总判: {'✅ 成立（future_* 先于 novelty，且 novelty 是活的）' if passed else '⛔ 未成立'}")
    return passed, log


def main() -> int:
    from src.agent import factor_library as fl
    from src.agent.factor_generator import PERTURB_QUANTILE, FactorGenerator

    log: list[str] = []

    def emit(s: str = "") -> None:
        print(s, flush=True)
        log.append(s)

    emit("=" * 78)
    emit("F4-③ 泄漏 oracle（含前视的因子 → 喂进【生产闸门本身】）—— 只读")
    emit("=" * 78)
    emit(f"运行时刻（脚本自身时钟）: {datetime.now().isoformat(timespec='seconds')}")
    emit("闸门链: schema → sandbox_ast → future_static → sandbox_runtime "
         "→ output_contract → future_function → novelty → backtest")
    emit("⚠ 断言粒度 = `reject_stage` 【逐字相等】（⛔ 不是「拒了就行」—— 拒错关 = 假绿）")
    emit("-" * 78)

    t0 = time.time()

    # ── 先把【静态层】的读数打出来：这是「动态层是否承重」的前提证据 ────────
    emit("【前提证据】静态层 ast_scan_future 对每条用例的读数（⛔ 不用记忆代替测量）")
    for c in CASES:
        emit(f"  {c['id']:<22s} {_probe_static(c['code'])}")
    emit("-" * 78)

    TMP_OUT.mkdir(parents=True, exist_ok=True)
    fg = FactorGenerator(out_dir=str(TMP_OUT))
    fg.bt = _BtSpy()                     # ⛔ 之后绝不会真的回测 / 写试验计数

    from src.agent.factor_backtester import FactorBacktester
    loader = FactorBacktester()          # ⚠ 只用来取面板；它的 __init__ 无副作用（只存路径）
    df = loader._data()["df"]
    emit(f"[{time.time()-t0:7.1f}s] 面板载入: shape={df.shape} "
         f"{df['date'].min()} .. {df['date'].max()}")

    parquet_path = fg._write_parquet(df)
    dates = sorted(df["date"].unique())
    t0_str = str(dates[int(len(dates) * PERTURB_QUANTILE)])
    emit(f"[{time.time()-t0:7.1f}s] parquet 落临时目录: {parquet_path}")
    emit(f"            t0(扰动切点) = {t0_str}")

    # ⭐⭐ 新颖性闸**主动隔离**（`existing = {}`）—— 外部复核（DeepSeek，2026-10-05）的优先级 1 处方。
    # ⚠ 为什么必须隔离（实测风险，⛔ 不是洁癖）：用例 E 是 `close/close.shift(20)-1`，
    #   ⭐ **恰好等于本库 `ret` 的公式**（只差参数）⇒ 与 `compute_all_factors` 给的既有因子
    #   算 `|spearman|` 有落到 `[NOVELTY_GRAY, NOVELTY_HARD)` 甚至超线的余地
    #   ⇒ ⛔ 那样 E 会因为**与「前视」完全无关的理由**被拒 ⇒ oracle 假红。
    # ⭐ 判别法：E 的定位是「干净对照」⇒ 它**只该测未来函数闸**，⛔ 不该同时承担 novelty 测试。
    # ⚠ 代价（照实写）：本件因此**不覆盖** novelty 与未来闸的交互 ⇒ 另见下面的 `_order_contract()`。
    existing: dict = {}
    emit("            新颖性对照 = **已隔离**（`existing={}`）⇒ E 只测未来闸，⛔ 不撞 novelty")
    emit("            ⚠ 代价：本主跑不覆盖 novelty 交互 ⇒ 顺序契约由 `_order_contract()` 单列")

    ctx = {"df": df, "parquet_path": parquet_path, "t0": t0_str,
           "existing": existing, "prompt_summary": "oracle-reverify"}
    emit("-" * 78)

    rows = []
    for c in CASES:
        t1 = time.time()
        h = {"name": c["id"], "rationale": c["why"], "code": c["code"],
             "prompt_summary": "oracle-reverify"}
        try:
            rec = fg._run_candidate(h, ctx)
            got = rec.get("reject_stage") or CLEARED
            reason = rec.get("reject_reason") or f"status={rec.get('status')}"
        except _ReachedBacktest:
            got, reason = CLEARED, "穿过全部未来函数闸 ⇒ 到达 backtest_generated(spy 拦下)"
        except Exception as e:                                # ⛔ 不吞：如实标为异常
            got, reason = f"__EXC__:{type(e).__name__}", str(e)[:200]

        ok = (got == c["expect"])
        rows.append({"id": c["id"], "expect": c["expect"], "got": got,
                     "ok": ok, "reason": reason, "secs": time.time() - t1})
        emit(f"[{time.time()-t1:6.1f}s] {c['id']:<22s} 期望={c['expect']:<18s} "
             f"实测={got:<18s} {'✅' if ok else '⛔'}")
        emit(f"           理由: {reason}")
        emit("")

    # ── 顺序契约（⚠ 主跑已隔离 novelty ⇒ 顺序必须**另证**）─────────────────
    emit("=" * 78)
    emit("顺序契约 —— 证 `future_*` 排在 `novelty` 之前，且 `novelty` 是**活的**")
    emit("  ⚠ 为什么必须单列：主跑把 novelty 隔离了 ⇒ 它**对闸门顺序是瞎的**；"
         "⚠ 若顺序被颠倒，主跑**照样全绿**（静默假绿）")
    order_ok, _olog = _order_contract(fg, df, parquet_path, t0_str, emit)
    emit("")

    # ── 汇总 ────────────────────────────────────────────────────────────
    emit("=" * 78)
    emit("汇总")
    emit(f"{'用例':<24s} {'期望 stage':<20s} {'实测 stage':<20s} 判定")
    for r in rows:
        emit(f"{r['id']:<24s} {r['expect']:<20s} {r['got']:<20s} {'✅' if r['ok'] else '⛔'}")
    emit("-" * 78)

    leak = [r for r in rows if r["expect"] != CLEARED]
    blind = [r for r in rows if r["expect"] == "future_function"]
    n_leak_ok = sum(r["ok"] for r in leak)
    n_blind_ok = sum(r["ok"] for r in blind)
    ctrl = [r for r in rows if r["expect"] == CLEARED]
    n_ctrl_ok = sum(r["ok"] for r in ctrl)

    emit(f"泄漏用例 {n_leak_ok}/{len(leak)} 被拒在【期望的那一关】（下界 {N_MIN_LEAK_CASES}）")
    emit(f"其中【静态盲区】用例（⛔ 只有动态层能拦）{n_blind_ok}/{len(blind)}"
         f"（下界 {N_MIN_BLIND_CASES}）⇒ ⭐ 这一项 >0 才说明动态层真的承重")
    emit(f"因果对照 {n_ctrl_ok}/{len(ctrl)} 穿过全部未来函数闸"
         f"（⛔ 它若被拦 ⇒ 上面全绿是「闸门什么都拒」的假绿）")

    emit(f"顺序契约 {1 if order_ok else 0}/1 —— future_* 先于 novelty **且** novelty 是活的"
         "（双向；⛔ 单条会空满足）")

    enough = (len(leak) >= N_MIN_LEAK_CASES and len(blind) >= N_MIN_BLIND_CASES
              and len(ctrl) >= 1)
    if not enough:
        emit("⛔ 用例数未达下界 ⇒ 本次读数不足以作答（⛔ 不写成通过）")

    verdict = bool(enough and n_leak_ok == len(leak) and n_ctrl_ok == len(ctrl)
                   and order_ok)
    emit("=" * 78)
    emit(f"⭐ oracle 判决: {'✅ 被拒（且拒在正确的那一关）+ 对照穿过 + 顺序契约成立' if verdict else '⛔ 未通过'}")
    emit("⚠ 边界：本检查只证「这几条**已知**坏样本被这一版闸门拦下」，"
         "⛔ 不证闸门对**未见过**的泄漏形态完备（那不可证，别把话写大）。")
    emit(f"总耗时 {time.time()-t0:.1f}s")

    OUT_TXT.parent.mkdir(parents=True, exist_ok=True)
    OUT_TXT.write_text("\n".join(log) + "\n", encoding="utf-8")
    print(f"✅ 落盘 {OUT_TXT}（{len(OUT_TXT.read_bytes())} 字节）")

    shutil.rmtree(TMP_OUT, ignore_errors=True)
    print(f"🧹 临时闸门产物已删: {TMP_OUT}")
    return 0 if verdict else 4


if __name__ == "__main__":
    raise SystemExit(main())
