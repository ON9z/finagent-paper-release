# -*- coding: utf-8 -*-
"""研究翼 R2b — **策略回测入口**：载协议 + spec → 载面板 → walk-forward 判分 → 台账。

    python scripts/run_strategy_backtest.py --protocol <12hex> --spec <file.json> \
        [--family-trial-count N] [--out result.json] [--db <market_data.db>]

## 退出码

| rc | 含义 |
|---|---|
| 0 | ``verdict ∈ {PASS, WEAK_PASS}`` |
| 1 | ``verdict == FAIL`` |
| 2 | 输入/环境错误（协议读不到或被篡改、spec 非法、协议 hash 不匹配、封存期越界、面板列不支持…） |
| 3 | ``verdict == INVALID``（折数 / 测试天数 / score-fwd 对齐不成立） |

## 口径（与 brief 逐字对应）

1. 先 ``protocol.load``（含哈希 + preregistry 链校验）与 ``spec.validate_spec``；
   ``protocol["implemented_by"]["hash"] != canonical_hash(spec)`` ⇒ **rc 2** —— 跑的那份
   规格必须**就是**登记的那份规格；``spec.universe`` / ``spec.benchmark`` 与协议同名字段
   不一致（预注册漂移）⇒ 同样 **rc 2**；
2. 把**规范化** spec 写到 ``<research_dir>/specs/<spec_hash>.json``（与
   ``run_research_audit.py`` 的默认查找路径同一处；⛔ 台账只存 hash，不写这份副本
   则审计无法无人值守）。即使 verdict=INVALID 也写；写失败 ⇒ rc 2；
3. ``load_panel(start, end, columns=spec 需要的列 + close/open/amount/industry/is_st,
   assert_end=holdout.require_allowed)</** —— end 越过封存锁且没有租约 ⇒ 拒（rc 2）；
4. ``evaluate(...)``；``ledger.record(...)``；stdout 打印 JSON。

## 台账落点（本脚本的选择，brief 未钉死）

- ``--db`` = **市场库**（``stock_daily_qfq`` 等；默认 ``panel.DEFAULT_DB`` / 环境变量
  ``FINAGENT_MARKET_DB``）；
- 研究台账 SQLite = ``<research_dir>/ledger.db``（``research_dir()`` 默认
  ``logs/research``，测试/运维可用 ``FINAGENT_RESEARCH_DIR`` 指到 tmp）。⛔ 不把台账写进
  市场库（它是只读数据面）。
- spec 副本 = ``<research_dir>/specs/<spec_hash>.json``（规范化 JSON；审计默认入口）。
- ``mechanism_family = protocol["family"]``：族名在**登记时**冻结进协议（省略 ⇒
  ``protocol_id``）。同一 family 下的多个协议 / 规格共享 trial 预算 ⇒
  ``family_trial_count`` 才能真的累计，DSR 的 ``n_trials`` 才不会恒等于 1。
  ⛔ 不再用 ``"protocol:<id>"`` —— 那会把「一个协议只能有一个 spec」（hash 必须相等）
  和「一个协议一族」锁在一起，族计数永远 0/1、DSR 退化成 PSR。
- ``n_trials``（DSR）= ``--family-trial-count`` 若给，否则
  ``ledger.family_trial_count(family) + 1`` —— **本次运行也是一个试验条件**，与
  ``factor_backtester._read_trial_count() + 1`` 同口径。重跑同条件会保守地多算一次
  （方向只收紧 DSR，⛔ 不放宽）。
- **INVALID 不烧 trial**：``ledger.family_trial_count`` 只数 PASS/WEAK/FAIL，所以
  INVALID 行落盘的 ``metrics.n_trials`` 是**运行前**的族计数（``prior``），不是
  ``prior + 1`` —— 否则 R3 审计会报族计数不一致。
- **默认族自指**：``family`` 省略（冻结成 ``protocol_id``）且 ``iteration_budget > 1``
  ⇒ stderr 告警；``metrics.family_defaulted`` 恒记录该事实（显式登记 family 才能让
  ``n_trials`` 跨协议累计）。
- rc 1 **只**表示 ``verdict == FAIL``。台账 / SQLite / **文件系统（OSError）** / 环境
  异常一律 rc 2（⛔ 不冒充 FAIL）。
"""
from __future__ import annotations

import argparse
import json
import os
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[1]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from src.agent import factor_library as fl  # noqa: E402
from src.research import holdout, ledger, panel, protocol  # noqa: E402
from src.research import strategy_library  # noqa: E402
from src.research import walk_forward  # noqa: E402
from src.research.spec import SpecInvalid, canonical_hash, validate_spec  # noqa: E402

_BASE_COLUMNS = ("close", "open", "amount", "industry", "is_st")

RC_BY_VERDICT = {"PASS": 0, "WEAK_PASS": 0, "FAIL": 1, "INVALID": 3}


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


def required_columns(spec: dict, proto: dict) -> list[str]:
    """``spec 需要的列 + close/open/amount/industry/is_st``（brief 逐字）。

    ⚠ 机制 metric 若要用「次日换手」，额外请求 ``turnover``（底层源自 ``volume``）；
      否则 ``evaluate_mechanism`` 会因缺列报错 —— 这是**数据契约**，不是静默降级。
    """
    need = set(_BASE_COLUMNS)
    for term in spec["score"]["terms"]:
        need |= set(fl.FACTORS[term["factor"]]["inputs"])
    sig = proto.get("mechanism_signature") or {}
    if sig.get("metric") == "rank_ic_next_day_turnover":
        need |= {"turnover", "volume"}
    return sorted(need)


def _research_ledger_path() -> Path:
    return protocol.research_dir() / "ledger.db"


def _spec_by_hash_path(spec_hash: str) -> Path:
    """审计的无人值守入口：``<research_dir>/specs/<spec_hash>.json``。"""
    return protocol.research_dir() / "specs" / f"{spec_hash}.json"


def _persist_spec(spec: dict, spec_hash: str) -> Path:
    """把**规范化** spec 落到 ``specs/<hash>.json``（与 ``run_research_audit.py`` 同一路径）。

    - 内容 = ``validate_spec`` 的输出，序列化与 :func:`src.research.spec.canonical_hash`
      同参（``sort_keys=True, separators=(",", ":")``，UTF-8，LF）⇒ 审计读回后
      ``canonical_hash(load) == spec_hash`` 恒成立；
    - 即使 verdict 为 INVALID 也写（审计需要一个可加载的 spec）；
    - 先写同目录临时文件再 ``os.replace``：审计并发读到的是完整旧/新文件，不是半截 JSON。
    - 任何 I/O 失败向上冒（``OSError``）⇒ ``main`` 统一 rc 2，⛔ 不静默跳过。
    """
    path = _spec_by_hash_path(spec_hash)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(spec, ensure_ascii=False, sort_keys=True,
                         separators=(",", ":")) + "\n"
    tmp = path.with_name(path.name + f".tmp-{os.getpid()}")
    try:
        tmp.write_text(payload, encoding="utf-8", newline="\n")
        os.replace(tmp, path)
    finally:
        if tmp.exists():
            try:
                tmp.unlink()
            except OSError:
                pass
    return path


def _write_out(path: str | None, payload: dict) -> None:
    if not path:
        return
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
                 encoding="utf-8", newline="\n")


def run(args: argparse.Namespace) -> int:
    spec_path = Path(args.spec)
    if not spec_path.exists():
        print(f"ERROR: spec 文件不存在：{spec_path}", file=sys.stderr)
        return 2
    try:
        raw_spec = json.loads(spec_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        print(f"ERROR: spec 不是合法 JSON：{e}", file=sys.stderr)
        return 2

    spec = validate_spec(raw_spec)
    spec_hash = canonical_hash(spec)
    proto = protocol.load(args.protocol)  # 含哈希 + preregistry 链校验

    impl = proto.get("implemented_by")
    impl_hash = impl.get("hash") if isinstance(impl, dict) else None
    if impl_hash != spec_hash:
        print(
            "ERROR: 协议登记的 implemented_by.hash 与 spec 的 canonical_hash 不一致 ⇒ 拒绝跑\n"
            f"  protocol hash = {impl_hash}\n  spec hash     = {spec_hash}",
            file=sys.stderr)
        return 2

    # 预注册漂移：跑的那份 spec 的同名元数据必须与登记时冻结的值一致。
    # ⛔ 只核 hash 不够 —— 同一份实现可以声明不同的 universe/benchmark，而判分与
    #    台账都按协议登记的口径解释结果。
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

    family = proto.get("family")
    if not isinstance(family, str) or not family.strip():
        print(
            "ERROR: 协议缺 family（R2b 之后的登记会冻结族名；旧版协议需重新登记）"
            f"：protocol={args.protocol}",
            file=sys.stderr)
        return 2
    family = family.strip()

    # 默认族自指告警：``family == protocol_id`` ⇒ 每个协议各自成族，后续同族候选规格
    # 不会累计 trial（``n_trials`` 恒 ≈1，DSR 退化成 PSR）。⛔ 不静默。
    budget = proto.get("iteration_budget")
    if family == proto.get("protocol_id") and isinstance(budget, int) and budget > 1:
        print(
            "WARNING: 协议的 family 未显式登记（默认 = protocol_id），而 "
            f"iteration_budget={budget} > 1 ⇒ 同族候选规格会各自成族，"
            "DSR 的 n_trials 贴近 1（退化成 PSR）；显式登记 family 才能跨协议累计试次",
            file=sys.stderr)

    # 审计无人值守入口：台账只存 spec_hash，审计默认按 hash 到这里取 spec。
    # ⚠ 必须在 evaluate 之前写、且 INVALID 也要写（审计需要一个可加载的 spec）；
    #   写失败 ⇒ OSError ⇒ main rc 2（⛔ 不静默跳过）。
    _persist_spec(spec, spec_hash)

    start, end = spec["start"], spec["end"]
    columns = required_columns(spec, proto)

    db_path = _research_ledger_path()
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    try:
        ledger.init_schema(conn)
        # holdout 的 denied/open 事件要落 research_holdout_access；它自己不建表
        # ⇒ 必须在 assert_end 可能被调用之前把 schema 建好，否则拒绝路径会崩在
        # 「no such table」而不是给出 HoldoutDenied（fail-closed 变成 fail-crash）。
        holdout.init_schema(conn)
        prior_trials = ledger.family_trial_count(conn, family)
        if args.family_trial_count is not None:
            n_trials = int(args.family_trial_count)
            if n_trials < 1:
                print("ERROR: --family-trial-count 须 >=1（DSR 的 n_trials 契约）",
                      file=sys.stderr)
                return 2
        else:
            n_trials = prior_trials + 1

        df = panel.load_panel(
            start, end, columns=columns, universe=spec["universe"],
            db_path=args.db,
            assert_end=lambda d: holdout.require_allowed(
                conn, d, protocol_id=args.protocol))

        t0 = time.time()
        result = walk_forward.evaluate(
            df, spec, proto, family_trial_count=n_trials, spec_hash=spec_hash)
        duration_s = time.time() - t0
        if result["verdict"] == "INVALID":
            # INVALID 不烧 trial（``ledger.family_trial_count`` 排除它）⇒ 落盘的值
            # 也必须是 prior：否则 R3 按 ``metrics.n_trials`` vs 台账族计数会报
            # ``family_trial_count_mismatch``。DSR 在 INVALID 分支根本没算，无副作用。
            result["metrics"]["n_trials"] = prior_trials

        row = {
            "protocol_id": args.protocol,
            "spec_hash": spec_hash,
            "git_sha": _git_sha(),
            "data_start": start,
            "data_end": end,
            "mechanism_family": family,
            "metrics_json": result["metrics"],
            "gate_margins_json": result["gate_margins"],
            "verdict": result["verdict"],
            "duration_s": duration_s,
        }
        experiment_id = ledger.record(conn, row)
        # 策略库只是台账的只读投影：沉淀失败不得改写判决，但必须可见。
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
        description="Walk-forward 策略回测 + 判决（研究翼 R2b）")
    parser.add_argument("--protocol", required=True, help="12 位十六进制协议 id")
    parser.add_argument("--spec", required=True, help="声明式策略 spec JSON 文件")
    parser.add_argument("--family-trial-count", type=int, default=None,
                        help="DSR 的 n_trials（默认 = 台账族计数 + 1）")
    parser.add_argument("--out", default=None, help="把结果 JSON 另存到该路径")
    parser.add_argument("--db", default=None,
                        help="市场库路径（默认 panel.DEFAULT_DB / FINAGENT_MARKET_DB）")
    args = parser.parse_args(argv)
    try:
        return run(args)
    except (protocol.ProtocolNotFound, protocol.ProtocolTampered,
            protocol.ProtocolInvalid, SpecInvalid, holdout.HoldoutDenied,
            panel.UnsupportedColumn, panel.UnsupportedUniverse, ValueError,
            sqlite3.Error, ledger.ExperimentConflict,
            # 台账完整性错误（如 INSERT OR IGNORE 吞掉 NOT NULL 违约后读不到行）也
            # 是基础设施失败：rc 1 必须专留给 ``verdict == FAIL``。
            RuntimeError,
            # 文件系统：spec 读不了 / 台账目录建不出 / ``--out`` 写不了。⛔ 这些
            # OSError 以前会从 main 冒出去 ⇒ 进程 exit 1 被读成「verdict == FAIL」。
            OSError) as e:
        print(f"ERROR: {type(e).__name__}: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
