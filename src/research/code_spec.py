# -*- coding: utf-8 -*-
"""研究翼 R4 — **LLM 写的策略代码**：静态校验 / 子进程沙箱 / 新颖性 → 同一套 walk-forward 闸。

## 为什么要一层 ``code_spec``（而不是让 ``spec`` 直接跑代码）

R2a 的 ``spec`` 只表达「命名因子 × 权重」的组合。代码策略多出来的只有一件事：
**一个任意函数** ``score(df) -> Series``。本模块把它变成 R2a 能消费的东西：

1. :func:`validate_code` —— 静态层（语法 / 沙箱黑名单 / 未来函数黑名单 / 入口签名）；
2. :func:`run_code` —— 动态层（子进程沙箱执行 + 输出契约 + **扰动式未来检测**）；
3. :func:`check_novelty` —— 与 ``factor_library`` 的 61 个因子比 |Spearman|（1/5 日期子样本）。
   ⚠ 必须喂**列齐全**的面板：:func:`factor_input_columns` 给的就是「61 因子 inputs 并集 ∩
   面板支持的列」；只喂 base 列会让 57 个因子「没得比」，那不是一次新颖性检查；
4. :func:`code_to_spec` / :func:`to_score_matrix` —— 把一次执行变成 ``spec`` + ``date × symbol``
   分数矩阵，交给 ``walk_forward.evaluate(..., score_override=...)``；
5. :func:`write_code_artifact` / :func:`write_spec_artifact` —— 把代码与规范化 spec
   **原子落盘**到 ``logs/research/code/<code_hash>.py`` / ``logs/research/specs/<spec_hash>.json``，
   R3 的审计复跑据此读回代码（台账只存哈希，没有代码就复跑不了）。

## 只读复用（⛔ 不重写）

- AST 黑名单 / 未来函数黑名单：``factor_generator.ast_scan_sandbox`` / ``ast_scan_future``；
- 输出契约：``factor_generator.validate_contract``；
- 扰动式未来检测：``factor_generator.check_future_dynamic``；
- **子进程 runner 模板**：``factor_generator._RUNNER``（未改一字；它算 ``compute(df)`` 与
  扰动后的 ``compute(df2)``）。本模块只在注入的代码**末尾**加一个 ``compute → entry`` 的别名，
  因此 ``_RUNNER`` 的语义（扰动 / 输出两列 ``fv``/``fv2``）原样成立。
  ⚠ 无法直接调用 ``FactorGenerator._run_sandbox``：那个方法把超时写死在模块常量
  ``TIMEOUT_S`` 里，且挂在需要 ``FactorBacktester`` 的实例上；本模块需要**每次调用可指定**
  ``timeout_s``，所以只复用它依赖的 ``_clean_env`` / ``_kill_process_tree`` 与 runner 模板。
- 新颖性的 Spearman：``factor_generator._spearman``；阈值 ``NOVELTY_HARD=0.95``。

## 沙箱的威胁模型（与 ``factor_generator`` 一致）

「非对抗、只防误」：只跑自家 LLM 写的代码。⛔ **这不是安全边界**。子进程用
``_clean_env()``（不注入 ``.env`` 的任何 key），超时杀**进程树**。

## 错误码（稳定 token，供「拒绝理由分布」计数）

静态（:func:`validate_code` 的返回元素）：

| code | 含义 |
|---|---|
| ``empty_code`` | 空串 / 非 str |
| ``syntax_error`` | 语法错 |
| ``forbidden_import:<mod>`` | import 网络/子进程/文件类模块 |
| ``forbidden_call:<name>`` | ``eval``/``exec``/``open``/``__import__``/``compile`` |
| ``forbidden_attr:<name>`` | ``.system``/``.popen``/``.spawn``/``.remove``/``.unlink``/``.rmdir`` |
| ``future:shift_negative`` / ``future:pct_change_negative`` / ``future:diff_negative`` | 负向 shift |
| ``future:bfill`` / ``future:backfill`` / ``future:fillna_bfill`` | 后向填充 |
| ``future:reverse_slice`` | ``[::-1]`` |
| ``missing_entry:<entry>`` | 没有顶层 ``def <entry>(df)`` |
| ``entry_signature:<entry>`` | 入口不是**恰好一个**位置参数 |
| ``sandbox_violation:<raw>`` / ``future_unknown:<raw>`` | 复用扫描器新增了未映射的消息（⛔ 不静默丢弃） |

运行期（:class:`CodeError` 的 ``code``）：
``rejected:<静态码>`` · ``panel`` · ``panel_duplicate`` · ``write_parquet`` · ``timeout`` ·
``sandbox_exit`` · ``readback`` · ``contract:length|index|dtype|nan_ratio|inf|max|other`` ·
``future_leak`` · ``future:no_pre_rows``（t0 之前 0 行 ⇒ 扰动测试无处可比，⛔ 不是通过）。

## 分数矩阵的语义（``code`` 分支）

``spec["score"]`` 允许一个可选分支 ``{"code_hash": <sha256(code)>}``。该分支下：

- ``terms`` 必须缺省或为**空表** —— code 策略没有命名因子项。⛔ 不许塞占位 term：
  ``walk_forward._term_matrices`` 会按 term 算「逐项覆盖率」，占位 term 会把一个
  不存在的覆盖主张变成一道**恒绿**闸。
- 因此 code 策略**没有逐项覆盖率闸**；覆盖率由输出契约兜底（NaN 占比 < 99%）。
- ``winsor`` / ``nan_policy`` 语义不变，由 :func:`to_score_matrix` 施加。
- :func:`src.research.strategy_engine.compute_scores` 遇到 code 分支会**抛**
  ``SpecInvalid``（它没有代码内容，只能给出全 0 ⇒ 那是「没算」被读成「分数是 0」）。
"""
from __future__ import annotations

import ast
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import textwrap
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from src.agent import factor_library as fl
from src.agent.factor_generator import (
    NOVELTY_HARD,
    PERTURB_QUANTILE,
    _RUNNER,
    _clean_env,
    _kill_process_tree,
    _spearman,
    ast_scan_future,
    ast_scan_sandbox,
    check_future_dynamic,
    validate_contract,
)
from src.research.spec import score_kind, validate_spec

__all__ = [
    "CodeError",
    "CodeSpec",
    "NOVELTY_MIN_ROWS",
    "NOVELTY_SAMPLE_EVERY",
    "check_novelty",
    "code_artifact_path",
    "code_hash",
    "code_to_spec",
    "factor_input_columns",
    "referenced_columns",
    "run_code",
    "spec_artifact_path",
    "spec_is_code",
    "to_score_matrix",
    "validate_code",
    "write_code_artifact",
    "write_spec_artifact",
]

#: 新颖性子样本：每 N 个交易日取 1 天（与 R0b 的 ``sample_every=5`` **同一口径**：
#: 「corr on ~1/5 trading days」）。⚠ 与 R0b 一样，**因子在被抽稀的面板上重算**
#: （替 R0b 省内存的那个近似；⛔ 不是完整面板上的相关系数）。
NOVELTY_SAMPLE_EVERY = 5
#: 少于这么多行**不判**新颖性（与 ``factor_generator.novelty`` 的 1000 行同量级）。
NOVELTY_MIN_ROWS = 1000
#: Spearman 的抽样上限（与 ``factor_generator.novelty`` 的 100k 同口径；只是提速）。
_NOVELTY_MAX_ROWS = 100_000
_NOVELTY_SEED = 42

#: 复用扫描器的消息 → 稳定错误码。⚠ 逐条显式；落在表外的一律带原文返回
#: （⛔ 不静默丢弃 —— 扫描器新增一条消息时，这里不会变成「看不见的放行」）。
_SANDBOX_ATTR_SUFFIX = "(os/subprocess 类)"
_FUTURE_PREFIX = "未来函数: "
_FUTURE_CODES = (
    ("未来函数: .shift(-k)", "future:shift_negative"),
    ("未来函数: .pct_change(-k)", "future:pct_change_negative"),
    ("未来函数: .diff(-k)", "future:diff_negative"),
    ("未来函数: .bfill() 后向填充", "future:bfill"),
    ("未来函数: .backfill() 后向填充", "future:backfill"),
    ("未来函数: fillna(method='bfill')", "future:fillna_bfill"),
    ("未来函数: [::-1] 倒序", "future:reverse_slice"),
)
_CONTRACT_CODES = (
    ("长度 ", "contract:length"),
    ("index ", "contract:index"),
    ("dtype ", "contract:dtype"),
    ("NaN 占比", "contract:nan_ratio"),
    ("含 inf", "contract:inf"),
    ("含极大值", "contract:max"),
)


class CodeError(RuntimeError):
    """代码被拒 / 沙箱失败。``code`` 是稳定 token（见模块 docstring 的表）。

    ⚠ 消费方**不得**把 ``CodeError`` 读成「策略没有 alpha」：它是**输入/基础设施**
    层面的拒绝，与 ``verdict == FAIL`` 是两件事（CLI 的 rc 也据此分开）。
    """

    def __init__(self, code: str, detail: str = ""):
        super().__init__(f"{code}: {detail}" if detail else code)
        self.code = code
        self.detail = detail


@dataclass(frozen=True)
class CodeSpec:
    """一份「代码型」策略：代码正文 + 其 sha256（+ 入口名 / 可用起点）。"""

    code: str
    code_hash: str
    entry: str = "score"
    available_since: str | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.code, str) or not self.code.strip():
            raise ValueError("CodeSpec.code 须为非空 str")
        actual = code_hash(self.code)
        if self.code_hash != actual:
            raise ValueError(
                f"CodeSpec.code_hash={self.code_hash!r} 与 sha256(code)={actual!r} 不符"
                "（⛔ 不许让哈希标识与正文脱钩）")
        if not isinstance(self.entry, str) or not self.entry.isidentifier():
            raise ValueError(f"CodeSpec.entry={self.entry!r} 须为合法标识符")

    @classmethod
    def build(cls, code: str, *, entry: str = "score",
              available_since: str | None = None) -> "CodeSpec":
        return cls(code=code, code_hash=code_hash(code), entry=entry,
                   available_since=available_since)


# ── 错误码映射（复用扫描器 → 稳定 token）────────────────────────────────────
def _sandbox_codes(message: str) -> list[str]:
    if message.startswith("语法错误"):
        return ["syntax_error"]
    if message.startswith("禁止 import "):
        return ["forbidden_import:" + message[len("禁止 import "):].strip()]
    if message.startswith("禁止调用 ."):
        rest = message[len("禁止调用 ."):]
        if rest.endswith(_SANDBOX_ATTR_SUFFIX):
            return ["forbidden_attr:" + rest[:-len(_SANDBOX_ATTR_SUFFIX)]]
        return ["forbidden_call:" + rest]
    if message.startswith("禁止调用 "):
        return ["forbidden_call:" + message[len("禁止调用 "):].strip()]
    return ["sandbox_violation:" + message]


def _future_codes(message: str) -> list[str]:
    for prefix, code in _FUTURE_CODES:
        if message.startswith(prefix):
            return [code]
    return ["future_unknown:" + message]


def _contract_code(message: str) -> str:
    for prefix, code in _CONTRACT_CODES:
        if message.startswith(prefix):
            return code
    return "contract:other"


# ── 静态校验 ────────────────────────────────────────────────────────────────
def _entry_codes(code: str, entry: str) -> list[str]:
    """顶层 ``def <entry>(df)`` 必须存在，且**恰好一个**位置参数。"""
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return []          # 语法错由 `ast_scan_sandbox` 报；这里不重复
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name == entry:
            args = node.args
            n_pos = len(args.posonlyargs) + len(args.args)
            if n_pos == 1 and args.vararg is None and args.kwarg is None:
                return []
            return [f"entry_signature:{entry}"]
    return [f"missing_entry:{entry}"]


def validate_code(code: str, *, entry: str = "score") -> list[str]:
    """静态校验；返回**错误码列表**（空 = 通过）。

    逐条复用 ``factor_generator`` 的两个扫描器（AST 黑名单 + 未来函数黑名单），
    再补一条入口检查。⚠ **纯静态**：不会执行代码，也看不到数据的真实形状
    —— 契约（长度/NaN/inf）与动态未来检测在 :func:`run_code` 里。
    """
    if not isinstance(code, str) or not code.strip():
        return ["empty_code"]
    out: list[str] = []
    for message in ast_scan_sandbox(code):
        out.extend(_sandbox_codes(message))
    for message in ast_scan_future(code):
        out.extend(_future_codes(message))
    out.extend(_entry_codes(code, entry))
    return out


def code_hash(code: str) -> str:
    """``sha256(code.encode("utf-8"))`` 的 hex（⛔ 不做归一化：空白也进哈希）。"""
    if not isinstance(code, str):
        raise TypeError(f"code 须为 str，得到 {type(code)!r}")
    return hashlib.sha256(code.encode("utf-8")).hexdigest()


# ── 面板准备 / 执行 ─────────────────────────────────────────────────────────
def _unique_dates(work: pd.DataFrame) -> list[str]:
    vals = pd.to_datetime(work["date"]).dropna().unique()
    return [str(v)[:10] for v in sorted(vals)]


def _pick_t0(dates: list[str]) -> str:
    """扰动切点 t0 = 日期 85% 分位（与 ``factor_generator`` 同一常量）。

    ⚠ 夹到 ``n-2``：必须**至少有一天在 t0 之后**，否则扰动为空、动态检测恒绿
    （「没跑」不等于「通过」）。
    """
    n = len(dates)
    if n == 0:
        raise CodeError("panel", "面板没有任何日期")
    idx = int(n * PERTURB_QUANTILE)
    idx = max(0, min(idx, n - 2)) if n >= 2 else 0
    return dates[idx]


def _prepare_for_sandbox(df: pd.DataFrame) -> pd.DataFrame:
    """面板 → 子进程输入：补 ``code`` 别名、数值列转 float64、index 归零。

    - ``code`` 列：``factor_library`` 的既有写法一律 ``groupby("code")``；研究面板的键列
      叫 ``symbol``。两者都保留，代码引用哪个都行。
    - int/bool 列：``_RUNNER`` 的扰动是「原列 + 正态噪声」——对 int64 列会
      **TypeError**（子进程直接失败）。⇒ 连续型整列转 float64；**bool 列保持 bool**
      （``_RUNNER`` 按 ``dtype.kind in ("f","i")`` 跳过 bool，⛔ 不把 ``is_st`` 加噪：
      那会让「按 ST 过滤」的合法代码在扰动后误报未来函数）。
    - index 归零：契约按**行**对齐；归零后 ``fv.index`` 可被 ``validate_contract`` 严格核对
      （能抓住返回 Series 被重排的写法）。
    """
    if not isinstance(df, pd.DataFrame):
        raise CodeError("panel", f"面板须为 DataFrame，得到 {type(df)!r}")
    if "date" not in df.columns:
        raise CodeError("panel", "面板缺 date 列（扰动检测需要它）")
    work = df.copy()
    if "symbol" in work.columns and "code" not in work.columns:
        work["code"] = work["symbol"].astype(str)
    for col in list(work.columns):
        kind = work[col].dtype.kind
        if kind == "b":
            continue                       # bool：runner 的扰动会跳过；保持原样
        if kind in ("i", "u"):
            work[col] = work[col].astype("float64")
    return work.reset_index(drop=True)


def _runner_source(code: str, entry: str) -> str:
    """``factor_generator._RUNNER`` 原文 + 注入的 ``score`` 代码 + ``compute`` 别名。"""
    body = textwrap.dedent(code).rstrip() + "\n"
    alias = ""
    if entry != "compute":
        if not entry.isidentifier():
            raise CodeError(f"entry_signature:{entry}", "入口名不是合法标识符")
        alias = f"\ndef compute(df):\n    return {entry}(df)\n"
    return _RUNNER.replace("__COMPUTE_CODE__", body + alias)


def _execute(work: pd.DataFrame, code: str, *, entry: str, timeout_s: int,
             dynamic: bool) -> tuple[pd.DataFrame, pd.Series]:
    """在子进程里跑一次代码；返回 (结果帧 fv/fv2, fv)。

    ``dynamic=True`` 时 ``fv2`` 是 ``t0`` 之后被扰动的重算结果（``_RUNNER`` 自带）。
    """
    if not isinstance(timeout_s, int) or isinstance(timeout_s, bool) or timeout_s < 1:
        raise ValueError(f"timeout_s 须为 >=1 的整数，得到 {timeout_s!r}")
    dates = _unique_dates(work)
    t0 = _pick_t0(dates)
    if dynamic:
        # ⚠ 扰动测试要求 t0 之前**至少有一行**可比。n<=2 时 `_pick_t0` 会把 t0 夹到首日
        #   ⇒ `date < t0` 零行 ⇒ 「扰动前后都没有格子可比」却返回「无未来依赖」。
        #   ⛔ 那是空过：这里 fail-closed（F2）。
        n_pre = int((work["date"] < t0).sum())
        if n_pre == 0:
            raise CodeError(
                "future:no_pre_rows",
                f"t0={t0} 之前有 0 行 ⇒ 扰动测试无从比较（面板只有 {len(dates)} 个日期）；"
                "⛔ 这不是「通过」")
    src = _runner_source(code, entry)
    with tempfile.TemporaryDirectory(prefix="code_spec_") as tmp:
        pq = os.path.join(tmp, "df.parquet")
        out = os.path.join(tmp, "out.parquet")
        runner = os.path.join(tmp, "runner.py")
        try:
            work.to_parquet(pq)
        except Exception as e:            # pyarrow dtype / 磁盘
            raise CodeError("write_parquet", f"{type(e).__name__}: {e}") from e
        Path(runner).write_text(src, encoding="utf-8")
        try:
            proc = subprocess.Popen(
                [sys.executable, "-X", "utf8", runner, pq, t0, out],
                stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                text=True, encoding="utf-8", errors="replace", env=_clean_env())
        except OSError as e:
            raise CodeError("sandbox_exit", f"启动子进程失败: {e}") from e
        try:
            _, err = proc.communicate(timeout=timeout_s)
        except subprocess.TimeoutExpired:
            _kill_process_tree(proc)
            proc.communicate()            # 回收管道（杀树后必须读干净）
            raise CodeError("timeout", f"沙箱超时(>{timeout_s}s)，进程树已杀")
        if proc.returncode != 0:
            tail = (err or "").strip()[-500:]
            raise CodeError("sandbox_exit", f"沙箱异常退出(rc={proc.returncode}): {tail}")
        try:
            res = pd.read_parquet(out)
        except Exception as e:
            raise CodeError("readback", f"读回结果失败: {e}") from e
        if "fv" not in res.columns:
            raise CodeError("readback", "输出缺 fv 列")
        if dynamic and "fv2" not in res.columns:
            raise CodeError("readback", "输出缺 fv2 列（扰动重算结果）")

    ok, message = validate_contract(res["fv"], work)
    if not ok:
        raise CodeError(_contract_code(message), message)
    if dynamic:
        ok, message = check_future_dynamic(res["fv"], res["fv2"], work, t0)
        if not ok:
            raise CodeError("future_leak", message)
    return res, res["fv"]


def run_code(code: str, df: pd.DataFrame, *, timeout_s: int = 120,
             entry: str = "score") -> pd.Series:
    """在**子进程沙箱**里执行 ``code``，返回与 ``df`` 逐行对应的 float Series。

    Raises
    ------
    CodeError
        静态校验不过（``rejected:<码>``）、超时（``timeout``）、子进程失败
        （``sandbox_exit``）、输出契约不过（``contract:*``）、或**动态未来函数**
        （``future_leak``）。
    """
    errors = validate_code(code, entry=entry)
    if errors:
        raise CodeError("rejected:" + errors[0], "; ".join(errors))
    work = _prepare_for_sandbox(df)
    _, fv = _execute(work, code, entry=entry, timeout_s=timeout_s, dynamic=True)
    # 契约已按 work.index（RangeIndex）严格核对 ⇒ 这里只换回调用方的 index。
    return pd.Series(fv.to_numpy(dtype="float64"), index=df.index, name="score")


# ── 新颖性 ──────────────────────────────────────────────────────────────────
def _novelty_frame(df: pd.DataFrame, every_days: int) -> pd.DataFrame:
    """按日期抽稀（``dates[::every_days]``）→ 与 ``walk_forward`` 同一套因子预处理。

    ⚠ 与 R0b 的 ``sample_every`` 同口径：**因子与候选代码都在这份抽稀面板上重算**
    （省内存的 screening 近似，⛔ 不是完整面板上的相关系数）。
    ⚠ CLI 走的是 ``panel.load_panel(sample_every=5)``（SQL 下推）+ ``every_days=1``；
    本函数的 ``every_days`` 是留给直接调用方的第二道（两者相乘 = 有效步长）。
    """
    ser = pd.to_datetime(df["date"])
    uniq = sorted(pd.Series(ser).dropna().unique())
    keep = set(uniq[::every_days])
    sub = df.loc[ser.isin(keep)].copy()
    # 延迟 import：walk_forward 会拖进 strategy_engine / simulation 一整条链。
    from src.research.walk_forward import _prepare_factor_frame
    prep = _prepare_factor_frame(sub)      # symbol → code，按 (code, date) 升序，index 归零
    prep["symbol"] = prep["code"].astype(str)  # 代码两个键名都能用
    return prep


def check_novelty(code: str, df: pd.DataFrame, *, entry: str = "score",
                  every_days: int = NOVELTY_SAMPLE_EVERY,
                  threshold: float = NOVELTY_HARD,
                  timeout_s: int = 120,
                  min_rows: int = NOVELTY_MIN_ROWS,
                  panel_sampled_every: int = 1) -> dict:
    """与 ``factor_library`` 的 61 个因子比 |Spearman|；``>= threshold`` ⇒ 判冗余。

    ⚠ 这是**新颖性筛查**，⛔ 不代替 :func:`run_code` 的扰动式未来检测（两者目的不同：
    一个问「是不是旧因子的马甲」，一个问「有没有用未来数据」）。

    ``df`` 应当是**列齐全**的面板（61 个因子的 ``inputs`` 并集 + 候选代码引用列）：
    只给 base 列会让 57 个因子「没得比」，而「没得比」不是「不像」。
    ``panel_sampled_every=n`` 表示 ``df`` 已经由 ``panel.load_panel(sample_every=n)``
    在 SQL 层抽稀过；此时传 ``every_days=1``，回到里的 ``novelty_subsample`` 仍写
    **有效**采样步长 ``n``。

    返回的 dict **如实**区分「比过」与「没得比」：

    - ``judged``：至少有一个因子真的被比过；``judged_ratio`` 写 ``checked/61``；
    - ``max_abs_spearman`` / ``most_similar``：只在 ``judged`` 时非空；
    - ``factors_checked`` / ``factors_total`` / ``factors_skipped``：缺输入列或样本不足的
      因子逐个列出（⛔ 不许把「没算」记成「不像」）；
    - ``factors_error``：计算时抛异常的因子（同样不算「不像」）。
    """
    if not isinstance(every_days, int) or every_days < 1:
        raise ValueError(f"every_days 须为 >=1 的整数，得到 {every_days!r}")
    if (not isinstance(panel_sampled_every, int) or panel_sampled_every < 1):
        raise ValueError(
            f"panel_sampled_every 须为 >=1 的整数，得到 {panel_sampled_every!r}")
    eff_every = int(every_days) * int(panel_sampled_every)
    errors = validate_code(code, entry=entry)
    if errors:
        raise CodeError("rejected:" + errors[0], "; ".join(errors))

    prep = _novelty_frame(df, every_days)
    if len(prep) == 0:
        return {"judged": False, "judged_ratio": f"0/{len(fl.FACTORS)}",
                "score_constant": None,
                "max_abs_spearman": None, "most_similar": None,
                "threshold": float(threshold), "rejected": False,
                "factors_checked": 0, "factors_total": len(fl.FACTORS),
                "factors_skipped": {}, "factors_error": {},
                "novelty_subsample": {
                    "every_days": eff_every,
                    "note": "corr on ~1/5 trading days" if eff_every > 1
                    else "corr on all trading days"}}
    work = _prepare_for_sandbox(prep)
    _, fv = _execute(work, code, entry=entry, timeout_s=timeout_s, dynamic=False)
    fv_arr = fv.to_numpy(dtype="float64")
    # ⚠ 常数 score ⇒ 与任何因子的 Spearman **未定义**（不是 0）。把 0 当「不像」会让
    #   一个常数因子大摇大摆通过新颖性 ⇒ 这里先判定，再逐因子把它们记进 skipped。
    fv_nonnull = fv_arr[~np.isnan(fv_arr)]
    score_constant = bool(fv_nonnull.size == 0 or float(np.nanstd(fv_nonnull)) == 0.0)

    skipped: dict[str, str] = {}
    errored: dict[str, str] = {}
    best, best_name = None, None
    checked = 0
    rng = np.random.default_rng(_NOVELTY_SEED)
    for name, meta in fl.FACTORS.items():
        need = set(meta.get("inputs") or ())
        lack = sorted(c for c in need if c not in work.columns)
        if lack:
            skipped[name] = "缺列:" + ",".join(lack)
            continue
        try:
            raw = fl.compute_factor(work, name, {})
        except Exception as e:
            errored[name] = f"{type(e).__name__}: {e}"
            continue
        arr = np.asarray(pd.to_numeric(pd.Series(np.asarray(raw)), errors="coerce"),
                         dtype="float64")
        if arr.shape != fv_arr.shape:      # 契约外的形状差：算错，⛔ 不当「不像」
            errored[name] = f"shape {arr.shape} != {fv_arr.shape}"
            continue
        ok = ~np.isnan(arr) & ~np.isnan(fv_arr)
        valid = np.where(ok)[0]
        if valid.size < min_rows:
            skipped[name] = f"有效行 {valid.size} < {min_rows}"
            continue
        if valid.size > _NOVELTY_MAX_ROWS:
            valid = rng.choice(valid, _NOVELTY_MAX_ROWS, replace=False)
        x, y = fv_arr[valid], arr[valid]
        # 任一侧在重叠行上常数 ⇒ Spearman 未定义 ⇒ ⛔ 不算「比过」（F8）
        if float(np.nanstd(x)) == 0.0:
            skipped[name] = "常数 score（Spearman 未定义）"
            continue
        if float(np.nanstd(y)) == 0.0:
            skipped[name] = "常数因子（Spearman 未定义）"
            continue
        r = abs(_spearman(x, y))
        if not np.isfinite(r):
            skipped[name] = "Spearman 未定义"
            continue
        checked += 1
        if best is None or r > best:
            best, best_name = float(r), name
    judged = checked > 0 and best is not None
    return {
        "judged": judged,
        "judged_ratio": f"{checked}/{len(fl.FACTORS)}",
        "score_constant": score_constant,
        "max_abs_spearman": best if judged else None,
        "most_similar": best_name if judged else None,
        "threshold": float(threshold),
        "rejected": bool(judged and best >= threshold),
        "factors_checked": checked,
        "factors_total": len(fl.FACTORS),
        "factors_skipped": skipped,
        "factors_error": errored,
        "novelty_subsample": {
            "every_days": eff_every,
            "note": "corr on ~1/5 trading days" if eff_every > 1
            else "corr on all trading days"},
    }


# ── 面板引用列 / 分数矩阵 / spec ─────────────────────────────────────────────
def _known_columns() -> frozenset[str]:
    """面板/因子库里**已知的列名**（供 ``df.<name>`` 属性写法与 ``groupby`` 等方法区分）。"""
    from src.research.panel import COLUMN_FAMILIES   # 延迟 import：只为一张名字表
    return frozenset(COLUMN_FAMILIES) | frozenset(c["name"] for c in fl.raw_columns())


def _root_name(node: Any) -> str | None:
    """表达式的最左根名（``df.groupby(..)[..]`` → ``"df"``；``x[..]`` → ``"x"``）。"""
    while True:
        if isinstance(node, ast.Call):
            node = node.func
        elif isinstance(node, (ast.Attribute, ast.Subscript)):
            node = node.value
        elif isinstance(node, ast.Name):
            return node.id
        else:
            return None


def referenced_columns(code: str) -> list[str]:
    """静态提取代码里**字面量**引用的列名（``df["x"]`` / ``df.x`` / ``df[["x","y"]]``）。

    下标按其**最左根名**判定：``df.groupby("code")["turnover"]`` 也算 ``df`` 的列
    （这是 ``factor_library`` / LLM 最常见的写法；只认 ``df[...]`` 直接下标会漏掉它，
    然后 ``load_panel`` 少请求一列 ⇒ 子进程 ``KeyError`` 误杀合法代码）。
    ⚠ 属性写法 ``df.x`` **只认已知列名**（``COLUMN_FAMILIES`` ∪ ``raw_columns``）：
    ``df.groupby`` / ``df.copy`` 是方法名，不是列 —— 不这样区分，合法代码会去
    ``load_panel`` 里请求一个不存在的列，变成 ``UnsupportedColumn`` 误杀。
    ⚠ 只能看见字面量：``df[col]``（变量）看不见。调用方必须把「动态列名」当成
    子进程里的 ``KeyError``（``sandbox_exit``），⛔ 不许假装这里列全了。
    """
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return []
    known = _known_columns()
    out: set[str] = set()

    def _add(node: Any) -> None:
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            out.add(node.value)

    for node in ast.walk(tree):
        if isinstance(node, ast.Subscript) and _root_name(node.value) == "df":
            sl = node.slice
            if isinstance(sl, (ast.Tuple, ast.List)):   # df[["a","b"]] / df["a","b"]
                for elt in sl.elts:
                    _add(elt)
            else:
                _add(sl)
        elif isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
            if node.value.id == "df" and node.attr in known:
                out.add(node.attr)
    return sorted(out)


def to_score_matrix(fv: pd.Series, df: pd.DataFrame, *,
                    winsor: tuple[float, float] | list[float] = (0.01, 0.99)
                    ) -> pd.DataFrame:
    """``run_code`` 的 Series + 面板 → ``date × symbol`` 分数矩阵。

    与 ``strategy_engine.compute_scores`` 的收尾**同一形状**：按 ``(date,symbol)``
    去重后 pivot、按日期排序、再按 ``winsor`` 分位裁剪。
    """
    if not isinstance(fv, pd.Series):
        raise CodeError("panel", f"fv 须为 Series，得到 {type(fv)!r}")
    for col in ("date", "symbol"):
        if col not in df.columns:
            raise CodeError("panel", f"面板缺 {col} 列")
    if len(fv) != len(df):
        raise CodeError("contract:length", f"fv 长度 {len(fv)} != df {len(df)}")
    lo, hi = float(winsor[0]), float(winsor[1])
    out = pd.DataFrame({
        "date": pd.to_datetime(df["date"]).astype("datetime64[ns]"),
        "symbol": df["symbol"].astype(str),
        "score": np.asarray(fv, dtype="float64"),
    })
    if out.duplicated(subset=["date", "symbol"]).any():
        raise CodeError("panel_duplicate",
                        "面板含重复 (date,symbol) ⇒ ⛔ 不静默去重（与 walk_forward 同口径）")
    if lo > 0.0 or hi < 1.0:
        # 与 ``strategy_engine.compute_scores`` 同一口径：先在长表上按日裁剪，再 pivot。
        gs = out.groupby("date", sort=False)["score"]
        lo_v = gs.transform(lambda s: s.quantile(lo))
        hi_v = gs.transform(lambda s: s.quantile(hi))
        out["score"] = out["score"].clip(lower=lo_v, upper=hi_v)
    mat = out.pivot(index="date", columns="symbol", values="score").sort_index()
    mat.index.name = "date"
    mat.columns.name = "symbol"
    return mat


def factor_input_columns() -> list[str]:
    """``factor_library`` 全部因子 ``inputs`` 的并集 ∩ 面板支持的列。

    R4 的新颖性筛查必须拿**这份**列清单去加载面板：只拿 base 列 + 代码引用列会让
    大多数因子「没得比」，而「没得比」不是「不像」（⛔ 那不是一次新颖性检查）。
    """
    from src.research.panel import supported_columns   # 延迟 import：一张名字表
    supported = supported_columns()
    need: set[str] = set()
    for meta in fl.FACTORS.values():
        need |= set(meta.get("inputs") or ())
    return sorted(need & supported)


# ── 产物落盘（R3 审计复跑需要）────────────────────────────────────────────────
def _research_root(root: str | Path | None) -> Path:
    if root is not None:
        return Path(root)
    from src.research.protocol import research_dir   # 调用时解析 FINAGENT_RESEARCH_DIR
    return research_dir()


def code_artifact_path(code_hash_value: str, *, root: str | Path | None = None) -> Path:
    """``<research_root>/code/<code_hash>.py``（R3 按它读代码复跑）。"""
    return _research_root(root) / "code" / f"{code_hash_value}.py"


def spec_artifact_path(spec_hash_value: str, *, root: str | Path | None = None) -> Path:
    """``<research_root>/specs/<spec_hash>.json``（R3 的 ``_spec_by_hash_path`` 同一路径）。"""
    return _research_root(root) / "specs" / f"{spec_hash_value}.json"


def _atomic_write_bytes(path: Path, payload: bytes) -> None:
    """写 ``.tmp`` → fsync → ``os.replace``；失败时回收临时文件。

    ⚠ ``os.replace`` 在同目录内是原子的（Windows 上是 MoveFileEx 的替换语义）⇒
    读者要么看到旧文件、要么看到完整的新文件，⛔ 看不到半个 JSON / 半个 .py。
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + f".tmp{os.getpid()}")
    try:
        with open(tmp, "wb") as f:
            f.write(payload)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    finally:
        if tmp.exists():
            tmp.unlink(missing_ok=True)


def write_code_artifact(code: str, *, root: str | Path | None = None) -> Path:
    """把代码**原样**（UTF-8，等于 ``code_hash`` 的输入字节）原子落盘，返回路径。

    ⚠ 读回时 ``sha256(read_text(path).encode("utf-8"))`` 必须等于 ``code_hash(code)``；
    用 ``\\n`` 写（``read_text`` 已经做过 universal-newline 归一化）。
    """
    h = code_hash(code)
    path = code_artifact_path(h, root=root)
    _atomic_write_bytes(path, code.encode("utf-8"))
    return path


def write_spec_artifact(spec: dict, *, root: str | Path | None = None) -> Path:
    """把**规范化** spec 原子落盘到 ``specs/<canonical_hash>.json``。

    R3 的 ``_find_spec`` 默认就看这个路径；没有它，审计只知道 ``spec_hash``，
    而 code 策略的 ``top_k`` / ``rebalance_days`` 不在台账里 ⇒ 无法重建 spec。
    """
    from src.research.spec import canonical_hash
    norm = validate_spec(spec)
    h = canonical_hash(norm)
    payload = (json.dumps(norm, ensure_ascii=False, sort_keys=True, indent=2) + "\n")
    path = spec_artifact_path(h, root=root)
    _atomic_write_bytes(path, payload.encode("utf-8"))
    return path


def code_to_spec(code: str, *, universe: str, start: str, end: str,
                 top_k: int, rebalance_days: int, entry: str = "score") -> dict:
    """代码 → **已规范化**的 StrategySpec 形状（``score.code_hash`` 分支）。

    冻结的口径（brief 只给了这五个参数；``entry`` 是 R4 review 追加的第六个）：

    - ``score.entry`` 默认 ``"score"``，**进规范化输出** ⇒ 进 ``canonical_hash``；
      同一份代码 + 同一组参数换入口 = 另一份实现，协议哈希必须随之变；
    - ``score.winsor`` = ``[0.01, 0.99]``，``nan_policy="drop"``；
    - ``portfolio.weighting="equal"`` / ``max_weight=1.0`` / ``industry_cap=1.0``；
    - ``regime=None``；``risk`` 全关（``cash_floor=0``）；
    - ``execution`` = ``signal_lag_days=1, fill="next_close", lot=100``；
    - ``benchmark="000300"``。

    ⇒ 登记协议时 ``implemented_by={"kind":"code",
    "hash":canonical_hash(code_to_spec(...))}``；CLI 用同一组参数重建这份 spec，
    哈希对不上就 rc 2（跑的那份代码/参数必须**就是**登记的那份）。
    """
    h = code_hash(code)
    raw = {
        "spec_version": 1,
        "universe": universe,
        "start": start,
        "end": end,
        "score": {"code_hash": h, "entry": entry,
                  "winsor": [0.01, 0.99], "nan_policy": "drop"},
        "portfolio": {"top_k": top_k, "weighting": "equal",
                      "rebalance_days": rebalance_days,
                      "max_weight": 1.0, "industry_cap": 1.0},
        "regime": None,
        "risk": {"stop_loss_pct": None, "trailing_pct": None,
                 "time_stop_days": None, "cash_floor": 0.0},
        "execution": {"signal_lag_days": 1, "fill": "next_close", "lot": 100},
        "benchmark": "000300",
    }
    return validate_spec(raw)          # ⛔ 不在这里吞 SpecInvalid


# 供 CLI / 测试做「这份 spec 是不是 code 策略」的单点判断（与 spec.score_kind 同源）。
def spec_is_code(spec: dict) -> bool:
    return score_kind(spec) == "code"
