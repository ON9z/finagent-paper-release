# -*- coding: utf-8 -*-
"""研究翼 R4 — **代码策略入口**：沙箱跑 LLM 代码 → 同一套 walk-forward 判分 → 台账。

    python scripts/run_code_strategy.py --protocol <12hex> --code <file.py> \
        --start <YYYY-MM-DD> [--end <YYYY-MM-DD>] \
        [--universe all] [--top-k 20] [--rebalance-days 5] [--entry score] \
        [--timeout-s 120] [--family-trial-count N] \
        [--dry-run] [--out result.json] [--db <market_data.db>]

## 与 R2b 的关系

R2b 跑的是**已登记 spec 文件**；本脚本跑的是**代码文件**。两者共用同一道闸：
``walk_forward.evaluate``（折 / 指标 / PBO / DSR / 机制一致性 / 判决），
``family`` / ``n_trials`` / ``pbo_variant`` 口径与 R2b **逐条相同**：

- ``family`` = ``protocol["family"]``（登记时冻结；缺 ⇒ rc 2）；
- ``n_trials`` = ``--family-trial-count`` 或 ``ledger.family_trial_count(family) + 1``；
- ``INVALID`` 不烧 trial ⇒ 落盘 ``metrics.n_trials`` 写运行前的族计数；
- **实现身份**：协议登记 ``implemented_by={"kind":"code","hash": H}``，其中
  ``H = canonical_hash(code_to_spec(code, <同一组参数>))``；``entry`` 也在哈希里
  （换入口 = 另一份实现）。本脚本用同一组参数重建 spec，``H`` 对不上 ⇒ **rc 2**
  （跑的那份代码 + 参数必须**就是**登记的那份）。

## 为什么要 ``--start``（而 R2b 不要）

R2b 的 spec 文件自带 ``start`` / ``end``。代码路径的 spec 是**从代码生成的**，
所以窗口必须由调用方显式给出（⛔ 不按数据库当前范围自动推导：数据一增长，同一份代码
就会在不同日子跑出不同窗口）。``--end`` 缺省 = 协议冻结的 ``holdout_lock_date``
（封存锁是**训练段**的上界；越过它需要 R3 的租约）。

## 拒绝 ≠ FAIL

| rc | 含义 |
|---|---|
| 0 | ``verdict ∈ {PASS, WEAK_PASS}`` |
| 1 | ``verdict == FAIL`` |
| 3 | ``verdict == INVALID``（折数 / 测试天数不足、score/fwd 不对齐） |
| 2 | 输入 / 沙箱 / 基础设施错误：代码被拒（静态 / 契约 / 超时 / 未来函数 / 新颖性）、
     协议读不到或哈希不符、spec 非法、封存期越界、面板列不支持、文件系统错误… |

**``--dry-run``**：只跑静态校验 + 沙箱执行 + 新颖性筛查，**不** ``walk_forward.evaluate``、
**不**写实验台账（``research_experiments`` 零行）、**不**落盘代码/spec 产物
（``artifacts_written=false``）。

⚠ 它**不是「完全不触库」**：dry-run 仍会 ``init_schema``（台账/封存表若不存在就建表），
仍会加载面板并过封存期守卫；``end`` 越过封存锁时 ``require_allowed`` 会照常往
``research_holdout_access`` 写一条 ``denied``，然后 rc 2。dry-run 保证的只有
「**不写 experiment 行、不落产物**」。

## 产物（R3 审计复跑）

非 dry-run 在 ``evaluate`` **之前**把输入原子落盘：

- ``<research_root>/code/<code_hash>.py`` —— 代码原文（sha256 与 ``metrics.code_hash`` 相同）；
- ``<research_root>/specs/<spec_hash>.json`` —— 规范化 spec（R3 的 ``_spec_by_hash_path``
  同一路径；``top_k`` / ``rebalance_days`` 只在这里，台账里没有）。

落盘失败 ⇒ **rc 2**（⛔ 不带着不可审计的实验继续跑）。``INVALID`` 也写（它有 experiment 行）。
结果 JSON 的 ``implemented_by`` = ``{kind, hash, code_path, spec_path}``；
这两个路径同样写进 ``metrics``，审计不必解析协议文件。

## 新颖性面板

新颖性用 **61 个因子 ``inputs`` 的并集**（:func:`code_spec.factor_input_columns`）+ 候选代码
引用列，并走 ``panel.load_panel(sample_every=5)``（R0b 同机制，日期子集**下推到 SQL**）。
⛔ 不拿判决面板（base + 代码引用）做新颖性：那会让大多数因子「没得比」，而「没得比」
不是「不像」。缺源/样本不足的因子逐条列在 ``metrics.novelty.factors_skipped``，
异常逐条列在 ``factors_error``；``judged_ratio`` 写 ``checked/61``。
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[1]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from src.research import code_spec, holdout, ledger, panel, protocol  # noqa: E402
from src.research import strategy_library  # noqa: E402
from src.research import walk_forward  # noqa: E402
from src.research.code_spec import CodeError  # noqa: E402
from src.research.spec import SpecInvalid, canonical_hash  # noqa: E402

RC_BY_VERDICT = {"PASS": 0, "WEAK_PASS": 0, "FAIL": 1, "INVALID": 3}

#: 与 R2b（``run_strategy_backtest._BASE_COLUMNS``）同一组基础列。
_BASE_COLUMNS = ("close", "open", "amount", "industry", "is_st")
#: 结构列：由加载器产出（``symbol`` / ``date``）或本层补的别名（``code``），不请求。
_STRUCTURAL = {"code", "date", "symbol"}

DEFAULT_TOP_K = 20
DEFAULT_REBALANCE_DAYS = 5


def _git_sha() -> str:
    """当前 HEAD；读不到 ⇒ ``"unknown"``（台账要求非空 str，⛔ 不静默成空）。"""
    try:
        out = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=str(_REPO_ROOT),
            capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return "unknown"
    sha = out.stdout.strip()
    return sha if out.returncode == 0 and sha else "unknown"


def required_columns(code: str, proto: dict) -> list[str]:
    """``_BASE_COLUMNS + 代码字面量引用的列 + 机制 metric 额外列``（**判决面板**）。

    ⚠ 静态只能看见字面量（``df["x"]`` / ``df.x``）；``df[col]``（变量）看不见 ——
    那种情况会在子进程里变成 ``KeyError``（``CodeError[sandbox_exit]``），
    ⛔ 不会被静默当成「列不存在 ⇒ 结果是 NaN」。
    """
    need = set(_BASE_COLUMNS)
    need |= set(code_spec.referenced_columns(code)) - _STRUCTURAL
    sig = proto.get("mechanism_signature") or {}
    if sig.get("metric") == "rank_ic_next_day_turnover":
        need |= {"turnover", "volume"}
    return sorted(need)


def novelty_columns(code: str) -> list[str]:
    """**新颖性面板**的列：61 因子 inputs 并集 + 候选代码引用列 + base。

    ⛔ 不能只用 ``required_columns``（base + 代码引用）：那会让绝大多数因子「没得比」，
    而「没得比」不是「不像」。这里请求的列 = 61 因子的输入并集，因此 ``judged``
    反映的是**数据可用性**（缺源/样本不足），不是本脚本的列选择。
    """
    supported = panel.supported_columns()
    need = set(_BASE_COLUMNS) | set(code_spec.factor_input_columns())
    need |= set(code_spec.referenced_columns(code)) - _STRUCTURAL
    return sorted(need & supported)


def _research_ledger_path() -> Path:
    return protocol.research_dir() / "ledger.db"


def _write_out(path: str | None, payload: dict) -> None:
    if not path:
        return
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
                 encoding="utf-8", newline="\n")


def _reject(code: str, detail: str = "") -> int:
    """拒绝的统一出口：``ERROR: code_rejected[<code>]: <detail>``（rc 2）。"""
    tail = f": {detail}" if detail else ""
    print(f"ERROR: code_rejected[{code}]{tail}", file=sys.stderr)
    return 2


def run(args: argparse.Namespace) -> int:
    code_path = Path(args.code)
    if not code_path.exists():
        print(f"ERROR: 代码文件不存在：{code_path}", file=sys.stderr)
        return 2
    try:
        code = code_path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as e:
        print(f"ERROR: 读代码文件失败：{type(e).__name__}: {e}", file=sys.stderr)
        return 2

    errors = code_spec.validate_code(code, entry=args.entry)
    if errors:
        return _reject("static", "; ".join(errors))

    if not args.start:
        print(
            "ERROR: 缺 --start。代码路径的 spec 是从代码生成的，窗口必须显式给出"
            "（⛔ 不按库的当前范围自动推导）",
            file=sys.stderr)
        return 2

    proto = protocol.load(args.protocol)          # 含哈希 + preregistry 链校验
    family = proto.get("family")
    if not isinstance(family, str) or not family.strip():
        print(
            "ERROR: 协议缺 family（R2b 之后的登记会冻结族名；旧版协议需重新登记）"
            f"：protocol={args.protocol}",
            file=sys.stderr)
        return 2
    family = family.strip()

    end = args.end or proto.get("holdout_lock_date")
    if not end:
        # ⛔ KeyError 会从 main 冒出去 ⇒ 进程 exit 1 被读成「verdict == FAIL」。
        print(
            "ERROR: 协议缺 holdout_lock_date，且未给 --end（封存锁必须是已冻结的值）",
            file=sys.stderr)
        return 2
    params_defaulted = []
    if args.end is None:
        params_defaulted.append("end(holdout_lock_date)")
    if args.top_k == DEFAULT_TOP_K:
        params_defaulted.append(f"top_k({DEFAULT_TOP_K})")
    if args.rebalance_days == DEFAULT_REBALANCE_DAYS:
        params_defaulted.append(f"rebalance_days({DEFAULT_REBALANCE_DAYS})")
    if args.universe == "all":
        params_defaulted.append("universe(all)")

    spec = code_spec.code_to_spec(
        code, universe=args.universe, start=args.start, end=end,
        top_k=args.top_k, rebalance_days=args.rebalance_days, entry=args.entry)
    spec_hash = canonical_hash(spec)

    impl = proto.get("implemented_by")
    impl_hash = impl.get("hash") if isinstance(impl, dict) else None
    impl_kind = impl.get("kind") if isinstance(impl, dict) else None
    if impl_kind != "code":
        print(
            "ERROR: 协议 implemented_by.kind 不是 'code' ⇒ 拒绝跑\n"
            f"  protocol kind = {impl_kind!r}",
            file=sys.stderr)
        return 2
    if impl_hash != spec_hash:
        print(
            "ERROR: 协议登记的 implemented_by.hash 与代码重建的 spec 不一致 ⇒ 拒绝跑\n"
            "  （代码正文或 --universe/--start/--end/--top-k/--rebalance-days 与登记时不同）\n"
            f"  protocol hash = {impl_hash}\n  rebuilt hash  = {spec_hash}",
            file=sys.stderr)
        return 2

    # 预注册漂移：与 R2b 同一口径（spec 的同名元数据必须等于登记时冻结的值）。
    drift = [
        f"{field}: spec={spec.get(field)!r} != protocol={proto.get(field)!r}"
        for field in ("universe", "benchmark")
        if spec.get(field) != proto.get(field)
    ]
    if drift:
        print(
            "ERROR: spec 与协议登记的元数据不一致（预注册漂移）⇒ 拒绝跑：\n  "
            + "\n  ".join(drift),
            file=sys.stderr)
        return 2

    budget = proto.get("iteration_budget")
    if family == proto.get("protocol_id") and isinstance(budget, int) and budget > 1:
        print(
            "WARNING: 协议的 family 未显式登记（默认 = protocol_id），而 "
            f"iteration_budget={budget} > 1 ⇒ DSR 的 n_trials 贴近 1（退化成 PSR）",
            file=sys.stderr)

    # ── 产物落盘（R3 审计复跑的唯一来源：台账只存哈希）──
    # ⚠ 在 evaluate 之前写 ⇒ INVALID 的实验同样可复跑（brief：即使 INVALID 也写）。
    # ⚠ dry-run 不落产物（它承诺「只做静态校验 + 沙箱 + 新颖性」，不制造可审计状态）。
    impl_block = {"kind": "code", "hash": spec_hash,
                  "code_path": str(code_spec.code_artifact_path(spec["score"]["code_hash"]))}
    if not args.dry_run:
        try:
            code_path = code_spec.write_code_artifact(code)
            spec_path = code_spec.write_spec_artifact(spec)
        except OSError as e:
            print(
                f"ERROR: 代码/规格落盘失败 ⇒ 拒绝继续（审计无法复跑）："
                f"{type(e).__name__}: {e}", file=sys.stderr)
            return 2
        impl_block["code_path"] = str(code_path)
        impl_block["spec_path"] = str(spec_path)

    db_path = _research_ledger_path()
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    try:
        ledger.init_schema(conn)
        holdout.init_schema(conn)   # denied 事件要落 research_holdout_access
        prior_trials = ledger.family_trial_count(conn, family)
        if args.family_trial_count is not None:
            n_trials = int(args.family_trial_count)
            if n_trials < 1:
                print("ERROR: --family-trial-count 须 >=1（DSR 的 n_trials 契约）",
                      file=sys.stderr)
                return 2
        else:
            n_trials = prior_trials + 1

        columns = required_columns(code, proto)
        df = panel.load_panel(
            args.start, end, columns=columns, universe=spec["universe"],
            db_path=args.db,
            assert_end=lambda d: holdout.require_allowed(
                conn, d, protocol_id=args.protocol))

        # ── 沙箱：执行 + 契约 + 扰动的未来函数检测（全部在子进程里）──
        try:
            fv = code_spec.run_code(code, df, timeout_s=args.timeout_s,
                                    entry=args.entry)
        except CodeError as e:
            return _reject(e.code, e.detail)

        # ── 新颖性面板：61 因子 inputs 并集（SQL 层 1/5 日期子样本）──
        # ⛔ 不拿上面那份判决面板做新颖性：它只有 base + 代码引用列 ⇒ 大多数因子没得比。
        n_cols = novelty_columns(code)
        try:
            novelty_df = panel.load_panel(
                args.start, end, columns=n_cols, universe=spec["universe"],
                db_path=args.db, sample_every=code_spec.NOVELTY_SAMPLE_EVERY,
                assert_end=lambda d: holdout.require_allowed(
                    conn, d, protocol_id=args.protocol))
        except (panel.UnsupportedColumn, sqlite3.Error, OSError) as e:
            return _reject(
                "novelty_panel",
                f"无法加载 61 因子筛查面板（{type(e).__name__}: {e}）；"
                "⛔ 不退回 base 列 —— 那只会把「没得比」伪装成「判过了」")
        try:
            novelty = code_spec.check_novelty(
                code, novelty_df, entry=args.entry,
                every_days=1,
                panel_sampled_every=code_spec.NOVELTY_SAMPLE_EVERY,
                timeout_s=args.timeout_s)
        except CodeError as e:
            return _reject(e.code, e.detail)
        if novelty["rejected"]:
            return _reject(
                "novelty",
                f"|Spearman|={novelty['max_abs_spearman']:.6f} >= "
                f"{novelty['threshold']}（最像 {novelty['most_similar']}）；"
                f"对照 {novelty['judged_ratio']} 个因子")
        if not novelty["judged"]:
            why = ("score 是常数（Spearman 未定义）" if novelty.get("score_constant")
                   else "所有因子都缺源/样本不足/常数")
            print(
                f"WARNING: 新颖性**未判**（{why}）"
                f"；judged={novelty['judged_ratio']}"
                f"，skipped={len(novelty['factors_skipped'])}"
                f"，errors={len(novelty['factors_error'])} —— "
                "⛔ 这不是「通过了新颖性」",
                file=sys.stderr)
        elif novelty["factors_checked"] < novelty["factors_total"] // 2:
            print(
                f"WARNING: 新颖性只判了 {novelty['judged_ratio']}（< 半数）—— "
                "其余因子缺源/样本不足，逐条见 metrics.novelty.factors_skipped；"
                "⛔ 这不是一次 61 因子全覆盖筛查",
                file=sys.stderr)

        score = code_spec.to_score_matrix(
            fv, df, winsor=spec["score"]["winsor"])

        payload_common = {
            "code_hash": code_spec.code_hash(code),
            "spec_hash": spec_hash,
            "protocol_id": args.protocol,
            "entry": args.entry,
            "window": {"start": spec["start"], "end": spec["end"]},
            "columns": columns,
            "novelty_columns": n_cols,
            "params_defaulted": params_defaulted,
            "n_rows": int(len(df)),
            "novelty": novelty,
            # ⚠ dry-run 不落盘 ⇒ code_path 只是**目标路径**（文件可能不存在）。
            "implemented_by": dict(impl_block),
            "artifacts_written": not args.dry_run,
        }

        if args.dry_run:
            # 只跑静态 + 沙箱 + 新颖性；⛔ 不 evaluate、⛔ 不写 research_experiments。
            payload = {
                "dry_run": True,
                "score_shape": list(score.shape),
                "score_dates": {
                    "n": int(len(score.index)),
                    "first": str(score.index[0])[:10] if len(score.index) else None,
                    "last": str(score.index[-1])[:10] if len(score.index) else None,
                },
                **payload_common,
            }
            _write_out(args.out, payload)
            print(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True))
            return 0

        t0 = time.time()
        result = walk_forward.evaluate(
            df, spec, proto, score_override=score,
            family_trial_count=n_trials, spec_hash=spec_hash)
        duration_s = time.time() - t0
        if result["verdict"] == "INVALID":
            # INVALID 不烧 trial（与 R2b 逐字同口径）。
            result["metrics"]["n_trials"] = prior_trials

        result["metrics"].update({
            "code_hash": payload_common["code_hash"],
            "implemented_by_kind": "code",
            "entry": args.entry,
            "params_defaulted": params_defaulted,
            "novelty": novelty,
            # R3 审计复跑：从这两条路径读回代码与 spec（台账本身只存哈希）。
            "code_path": impl_block["code_path"],
            "spec_path": impl_block["spec_path"],
            "artifacts_written": True,
        })
        result["implemented_by"] = dict(impl_block)

        row = {
            "protocol_id": args.protocol,
            "spec_hash": spec_hash,
            "git_sha": _git_sha(),
            "data_start": spec["start"],
            "data_end": spec["end"],
            "mechanism_family": family,
            "metrics_json": result["metrics"],
            "gate_margins_json": result["gate_margins"],
            "verdict": result["verdict"],
            "duration_s": duration_s,
        }
        experiment_id = ledger.record(conn, row)
        try:
            strategy_library.append_from_experiment(
                {**row, "experiment_id": experiment_id}, spec)
        except Exception as exc:  # noqa: BLE001
            print(f"[library] append skipped: {type(exc).__name__}: {exc}",
                  file=sys.stderr)
    finally:
        conn.close()

    _write_out(args.out, result)
    print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))
    return RC_BY_VERDICT[result["verdict"]]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="沙箱代码策略 → walk-forward 判决（研究翼 R4）")
    parser.add_argument("--protocol", required=True, help="12 位十六进制协议 id")
    parser.add_argument("--code", required=True, help="策略代码文件（def score(df)）")
    parser.add_argument("--start", default=None,
                        help="窗口起点（必填；与登记时 code_to_spec 的取值一致）")
    parser.add_argument("--end", default=None,
                        help="窗口终点（默认 = 协议冻结的 holdout_lock_date）")
    parser.add_argument("--universe", default="all", help="宇宙（须与协议一致）")
    parser.add_argument("--top-k", type=int, default=DEFAULT_TOP_K,
                        help=f"持仓数（默认 {DEFAULT_TOP_K}）")
    parser.add_argument("--rebalance-days", type=int, default=DEFAULT_REBALANCE_DAYS,
                        help=f"调仓间隔（默认 {DEFAULT_REBALANCE_DAYS}）")
    parser.add_argument("--entry", default="score",
                        help="入口函数名（默认 score；须恰好一个位置参数）")
    parser.add_argument("--timeout-s", type=int, default=120,
                        help="沙箱超时秒数（默认 120；超时杀进程树）")
    parser.add_argument("--family-trial-count", type=int, default=None,
                        help="DSR 的 n_trials（默认 = 台账族计数 + 1）")
    parser.add_argument("--dry-run", action="store_true",
                        help="只跑静态校验 + 沙箱 + 新颖性，不判决 / 不写实验台账")
    parser.add_argument("--out", default=None, help="把结果 JSON 另存到该路径")
    parser.add_argument("--db", default=None,
                        help="市场库路径（默认 panel.DEFAULT_DB / FINAGENT_MARKET_DB）")
    args = parser.parse_args(argv)
    try:
        return run(args)
    except (protocol.ProtocolNotFound, protocol.ProtocolTampered,
            protocol.ProtocolInvalid, SpecInvalid, holdout.HoldoutDenied,
            panel.UnsupportedColumn, panel.UnsupportedUniverse, CodeError,
            ValueError, sqlite3.Error, ledger.ExperimentConflict,
            RuntimeError,
            # 文件系统（代码文件 / 台账目录 / --out）⇒ rc 2，⛔ 不读成 FAIL。
            OSError) as e:
        print(f"ERROR: {type(e).__name__}: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
