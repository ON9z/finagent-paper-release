"""因子生成闭环(立项B): LLM 写因子代码 → 沙箱执行 → 未来函数检测 → backtest_generated → 人审。

借用 RD-Agent「假设→写码→回测→反馈」骨架, 但回测/闸门用 FinAgent 自有 factor_backtester 全套
(PBO/permutation/DSR去膨胀/覆盖/缺失机制/数据契约), 沙箱用 subprocess+timeout(非 Docker)。
研究轨 record-only, observe-first 人审半自动, **不自动接线**。见 docs/factor-generation-loop-design.md。

关键设计(已评审): 沙箱威胁模型=「非对抗只防误, 非安全边界」(只跑自家 DeepSeek 代码);
未来函数=静态 AST 黑名单 + 动态扰动测试两层; 新颖性=|spearman| 三档(≥0.95 硬拦/0.80-0.95 灰区);
生成的因子经 backtest_generated 复用 _backtest_series+_finalize+_verdict 全闸门, 与手写因子同审判零新造。
"""
from __future__ import annotations

import ast
import hashlib
import json
import os
import re
import subprocess
import sys
import textwrap
import time
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

from src.agent import factor_library as fl
from src.agent.factor_backtester import FactorBacktester
from src.utils.st_filter import LIMITED_PIT  # ⭐ 总账 #201：转存 `_finalize` 的 ST 口径标记
# ⚠ 白名单【审计模式】(2026-09-24 用户授权, 第一阶段) —— ⛔ **只记录, 不参与任何判定**。
#   ⚠ 它【不是】安全边界(与上面第 7 行的威胁模型一致); 目的是**累积误杀率样本**
#   (用户定: 4 周内 <50 样本则不做第二阶段决策)。
from src.agent.sandbox_whitelist_audit import audit_nonblocking as _wl_audit_nonblocking

# ── 常量 ───────────────────────────────────────────────────────────────────────
DEFAULT_DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
DEFAULT_OUT = "generated_factors"
TIMEOUT_S = 120              # 沙箱子进程超时(秒)
NOVELTY_HARD = 0.95          # 新颖性硬闸: |spearman| >= 0.95 → 旧因子马甲, 直接拒
NOVELTY_GRAY = 0.80          # 新颖性灰区: 0.80-0.95 → redundant_risk=high, 人审重点看
NAN_RATIO_MAX = 0.99         # 输出契约: NaN 占比 >= 99% = 因子无覆盖, 直接 reject
DEFAULT_SINCE = "2018-01-01"  # 生成因子回测起点(避开 2016-17 早期数据真实性争议期)
PERTURB_QUANTILE = 0.85      # 扰动测试切点 t0 = 日期 85% 分位(~15% 数据在其后)
_PERTURB_SEED = 20260912

# ── 审计 / 状态(设计文档 §4.8) ────────────────────────────────────────────────
# 账本 `#206` 的判据（格尾，2026-09-29 订正后）三件【必须一起落】：
#   ㈠ `generation_audit.jsonl` 每条候选带「**尝试序号(trial_index)**」与「**prompt 摘要**」；
#   ㈡ `generation_state.json` 存在且含「当前轮 / 候选 / 尝试总数」三键；
#   ㈢ 跑到一半中断后【重跑不重算已完成的候选】（⛔ 幂等续跑，不是可选项）。
# ⚠ 三件一起落的理由（[[work-style-fix-class-then-regrep]]）：只补 `trial_index` =
#   在**没有续跑保护**的管线上给审计加一个字段 ⇒ 把「看得见的噪声」换成「看不见的污染」。
PROMPT_SUMMARY_MAX = 200     # 审计记录里 prompt 摘要的字符上限(⛔ 不落整段 prompt)
STATE_SCHEMA = "factor_generation_state/1"


def _summarize_prompt(prompt: str, limit: int = PROMPT_SUMMARY_MAX) -> str:
    """prompt 摘要(设计 §4.8 逐字要求「prompt 摘要」)：压成单行 + 截断到 `limit` 字符。

    ⚠ 为什么必须**有界**：`_build_prompt` 的输出含**整个数据字典**（48 列 + 28 因子名 +
      无泄露铁律），实测 ~2–3 KB ⇒ 逐条候选抄一遍等于把 `generation_audit.jsonl`
      变成 **prompt 的副本**（⚠ 11 条候选就是 ~30 KB 的同文重复），而那个文件是给**人**读的。
    ⚠ 截断**如实标出丢了多少字**（⛔ 不静默截断）：静默截断会让读者以为这就是 prompt 全部
      —— 本仓记过的「看起来在工作」那一族。
    ⚠ `json.dumps` 落盘时本函数返回的是**单行**（换行被压成空格）⇒ 一条记录一行仍然成立。
    """
    flat = " ".join(str(prompt).split())
    if len(flat) <= limit:
        return flat
    return flat[:limit] + f"…(+{len(flat) - limit}字未列)"


def _empty_state() -> dict:
    """状态文件初值（设计 §4.8：当前轮 / 候选 / 尝试总数）。

    ⚠ `total_attempts` 的定义（⛔ 不要与 DSR 的 T 混为一谈）：
      ⭐ 它是**生成器自己的尝试计数**（每处理完一条候选 +1，跨轮累计）；
      ⛔ **不是** `_verdict` gate7 去膨胀用的 T —— T 的**唯一**出处是
      `factor_backtester._increment_trial_count()`（落 `factor_trial_count.json`）。
      ⚠ 本文件另存 `last_trial_index`，只为让 T 与本地尝试**可对照**（⭐ 那正是
      `#206` 的 α 后果：每条候选不带 `trial_index` ⇒ T 的【出处】不可审）。
    """
    return {"schema": STATE_SCHEMA, "round": 0, "candidates": [], "total_attempts": 0,
            "pending": [], "prompt_summary": "", "last_trial_index": None, "updated_at": None}

# 沙箱 AST 黑名单(防误写网络/子进程/文件, 非安全边界 —— 只跑自家代码, 防误不防敌)
_FORBIDDEN_IMPORTS = {"socket", "requests", "urllib", "http", "client", "httpx", "aiohttp",
                      "subprocess", "pathlib", "shutil", "os"}
_FORBIDDEN_CALLS = {"eval", "exec", "__import__", "open", "compile"}
_FORBIDDEN_ATTRS = {"system", "popen", "spawn", "remove", "unlink", "rmdir"}

# 子进程最小环境: 只保留运行 Python 必需的键, 不注入 .env 任何 key(TUSHARE/DEEPSEEK/同花顺等)。
_ENV_KEEP = {"PATH", "SYSTEMROOT", "SystemRoot", "TEMP", "TMP", "PATHEXT",
             "COMSPEC", "WINDIR", "USERPROFILE", "HOME"}


# ── 沙箱 runner(子进程内执行 LLM 代码) ────────────────────────────────────────
# df.parquet(只读) → compute(df) → fv; 再扰动 t0 后数据重算 → fv2(供未来函数动态检测)。
# 两个 fv 写入同一输出 parquet(带 index), 父进程读回校验输出契约。
_RUNNER = r'''# -*- coding: utf-8 -*-
import sys
import numpy as np
import pandas as pd

df = pd.read_parquet(sys.argv[1])
t0 = sys.argv[2]
out_path = sys.argv[3]

__COMPUTE_CODE__

fv = compute(df)

# 扰动: 把 t0 之后的数值列加噪声(固定 seed, 确定性)。因果因子在 t<t0 的值不应因此改变。
df2 = df.copy()
mask = df2["date"] >= t0
if bool(mask.any()):
    rng = np.random.default_rng(%d)
    for c in df2.columns:
        if df2[c].dtype.kind not in ("f", "i"):
            continue
        col = df2[c].to_numpy(dtype=float, na_value=np.nan)
        std = np.nanstd(col[mask.to_numpy()])
        if std and not np.isnan(std) and std > 0:
            df2.loc[mask, c] = df2.loc[mask, c] + rng.normal(0.0, std, size=int(mask.sum()))
fv2 = compute(df2)

# 保留 fv 自身 index(不强制 df.index): 若 LLM 返回错位 index, 父进程 validate_contract 能抓到
out = pd.DataFrame({"fv": fv, "fv2": fv2})
out.to_parquet(out_path)
print("RUNNER_OK")
''' % _PERTURB_SEED


# ── AST 静态扫描 ───────────────────────────────────────────────────────────────

def ast_scan_sandbox(code: str) -> list[str]:
    """沙箱黑名单(防误写网络/子进程/文件)。返回违规列表(空=通过)。"""
    try:
        tree = ast.parse(code)
    except SyntaxError as e:
        return [f"语法错误: {e}"]
    violations: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                if a.name.split(".")[0] in _FORBIDDEN_IMPORTS:
                    violations.append(f"禁止 import {a.name}")
        elif isinstance(node, ast.ImportFrom):
            if (node.module or "").split(".")[0] in _FORBIDDEN_IMPORTS:
                violations.append(f"禁止 import {node.module}")
        elif isinstance(node, ast.Call):
            fn = node.func
            if isinstance(fn, ast.Name) and fn.id in _FORBIDDEN_CALLS:
                violations.append(f"禁止调用 {fn.id}")
            elif isinstance(fn, ast.Attribute):
                if fn.attr in _FORBIDDEN_CALLS:
                    violations.append(f"禁止调用 .{fn.attr}")
                if fn.attr in _FORBIDDEN_ATTRS:
                    violations.append(f"禁止调用 .{fn.attr}(os/subprocess 类)")
    return violations


def ast_scan_future(code: str) -> list[str]:
    """未来函数静态黑名单: shift(-k)/pct_change(-k)/diff(-k)/bfill/[::-1]。返回违规列表。"""
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return []
    violations: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            name = node.func.attr
            if name in ("shift", "pct_change", "diff"):
                a0 = node.args[0] if node.args else None
                neg = (isinstance(a0, ast.UnaryOp) and isinstance(a0.op, ast.USub)) or (
                    isinstance(a0, ast.Constant) and isinstance(a0.value, (int, float)) and a0.value < 0)
                if neg:
                    violations.append(f"未来函数: .{name}(-k)")
            if name in ("bfill", "backfill"):
                violations.append(f"未来函数: .{name}() 后向填充")
            if name == "fillna":
                for kw in node.keywords:
                    if kw.arg == "method" and isinstance(kw.value, ast.Constant) and kw.value.value in ("bfill", "backfill"):
                        violations.append("未来函数: fillna(method='bfill')")
        if isinstance(node, ast.Subscript):
            sl = node.slice
            if isinstance(sl, ast.Slice) and sl.step is not None:
                if isinstance(sl.step, ast.UnaryOp) and isinstance(sl.step.op, ast.USub):
                    violations.append("未来函数: [::-1] 倒序")
    return violations


# ── 输出契约 / 未来函数动态检测 / 新颖性 ───────────────────────────────────────

def validate_contract(fv: pd.Series, df: pd.DataFrame) -> tuple[bool, str]:
    """沙箱输出契约(设计 4.3): 长度/index/dtype/NaN占比/有限性。任一违反=代码 bug, reject。"""
    if len(fv) != len(df):
        return False, f"长度 {len(fv)} != df {len(df)}"
    if not fv.index.equals(df.index):
        return False, "index 与 df 不对齐"
    if not pd.api.types.is_float_dtype(fv):
        return False, f"dtype {fv.dtype} 非 float"
    vals = fv.to_numpy(dtype=float, na_value=np.nan)
    nan_ratio = float(np.isnan(vals).mean())
    if nan_ratio >= NAN_RATIO_MAX:
        return False, f"NaN 占比 {nan_ratio:.1%} >= {NAN_RATIO_MAX:.0%}(无覆盖)"
    if np.isinf(vals).any():
        return False, "含 inf"
    if np.nanmax(np.abs(vals)) > 1e12:
        return False, "含极大值(>1e12)"
    return True, "契约通过"


def check_future_dynamic(fv: pd.Series, fv2: pd.Series, df: pd.DataFrame, t0: str) -> tuple[bool, str]:
    """动态扰动测试(主检测): 因果因子在 t<t0 的值不应受 t>=t0 数据扰动影响。"""
    mask = df["date"] < t0
    a = fv[mask]
    b = fv2[mask]
    same = (a.isna() & b.isna()) | (a.notna() & b.notna() & (a.to_numpy() == b.to_numpy()))
    n_diff = int((~same).sum())
    if n_diff > 0:
        return False, f"未来函数: t<{t0} 有 {n_diff} 行值依赖未来数据"
    return True, "无未来依赖"


def _spearman(a: np.ndarray, b: np.ndarray) -> float:
    try:
        from scipy.stats import spearmanr
        r, _ = spearmanr(a, b)
        return float(r) if r == r else 0.0  # NaN → 0
    except Exception:
        return float(pd.Series(a).corr(pd.Series(b), method="spearman") or 0.0)


def novelty(fv_arr: np.ndarray, existing: dict[str, np.ndarray]) -> tuple[float, str | None]:
    """|spearman| vs 28 现有因子(子采样 100k 行保速), 返回 (max_corr, most_similar)。"""
    fv_arr = np.asarray(fv_arr, dtype=float)
    valid = np.where(~np.isnan(fv_arr))[0]
    if valid.size < 1000:
        return 0.0, None
    if valid.size > 100_000:
        valid = np.random.default_rng(42).choice(valid, 100_000, replace=False)
    fv_sub = fv_arr[valid]
    best, best_name = 0.0, None
    for name, arr in existing.items():
        if arr is None:
            continue
        arr_sub = arr[valid]
        ok = ~np.isnan(arr_sub)
        if ok.sum() < 1000:
            continue
        r = abs(_spearman(fv_sub[ok], arr_sub[ok]))
        if r > best:
            best, best_name = r, name
    return float(best), best_name


# ── 进程树杀 / 干净环境 ────────────────────────────────────────────────────────

def _clean_env() -> dict:
    return {k: os.environ[k] for k in _ENV_KEEP if k in os.environ}


def _kill_process_tree(proc: subprocess.Popen) -> None:
    """杀直接子进程 + 整棵进程树(防生成代码 spawn 的孙子进程漏杀)。"""
    try:
        proc.kill()
    except Exception:
        pass
    try:
        subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"],
                       capture_output=True, timeout=30)
    except Exception:
        pass


# ── 数据字典 prompt ────────────────────────────────────────────────────────────

def _format_columns() -> str:
    lines = []
    by_family: dict[str, list[str]] = {}
    for c in fl.raw_columns():
        by_family.setdefault(c["family"], []).append(
            f"{c['name']}({c['meaning']}{','+c['unit'] if c['unit'] else ''})"
            + (f" ⚠{c['caveat']}" if c.get("caveat") else ""))
    for fam, cols in by_family.items():
        lines.append(f"- {fam}: " + "  ".join(cols))
    return "\n".join(lines)


_SYSTEM_PROMPT = (
    "你是 A 股横截面因子研究员。任务: 提出「新经济逻辑」的因子假设, 并写出可直接回测的 compute(df) 代码。"
    "严格按 NAME/RATIONALE/CODE 标记格式输出, 不要用 JSON(代码里的引号/换行会被 JSON 转义破坏, 之前就因此解析失败)。"
    "代码必须是无未来函数(no look-ahead)的因果计算。"
)


def _build_prompt(n: int) -> str:
    existing = ", ".join(f"{f['name']}" for f in fl.list_factors())
    return (
        "# 数据字典(df 里可引用的原始列, 量纲与因果纪律见每列注释)\n"
        f"{_format_columns()}\n\n"
        f"# 已有 28 个因子(避免换写法重复, 新颖性闸门也会拦 |r|>=0.95 的马甲): {existing}\n\n"
        "# 无泄露铁律(违反会被静态/动态检测拦下)\n"
        "1. 时间序列一律 .rolling/.shift 只用过去: shift(1)=昨日(合法), shift(-1)=未来(非法)。\n"
        "2. 横截面统计只在同一天内: 用 groupby('date') 做当日内标准化, 禁全样本(全时间轴) mean/std 回填。\n"
        "3. 盘后披露列(inst_net/insider_net/block_wp/block_amt/block_inst_net/upgrade/downgrade)必须 shift(1)。\n"
        "4. 返回值 NaN = 该 (code,date) 不进横截面(与现有因子语义一致)。\n\n"
        f"# 任务: 提出 {n} 条「新经济逻辑」因子假设(不是 28 个已死因子的排列组合)。\n"
        f"# 严格按以下格式输出 {n} 个假设, 每个假设一段, 都以 NAME: 开头:\n\n"
        "NAME: earnings_revision_momentum\n"
        "RATIONALE: 一句话经济逻辑(为什么有 alpha)\n"
        "CODE:\n"
        "```python\n"
        "def compute(df):\n"
        "    ...  # 完整 Python 代码, 返回与 df 同 index 的 pd.Series, 值域有限\n"
        "```\n\n"
        "(下一个假设另起一段, 同样以 NAME: 开头。代码必须完整可运行, 只写 def compute(df) 这一个函数, 不要省略、不要用 JSON。)"
    )


def _parse_hypotheses(text: str) -> list[dict]:
    """从 LLM 自由文本解析假设块(NAME/RATIONALE/```python``` 标记, 不依赖 JSON 转义)。"""
    parts = re.split(r"^\s*NAME\s*[:：]\s*", text, flags=re.IGNORECASE | re.MULTILINE)
    out: list[dict] = []
    for part in parts[1:]:  # 第一个元素是首个 NAME 之前的前言, 丢弃
        name_m = re.match(r"([^\n]+)", part)
        name = name_m.group(1).strip() if name_m else "unnamed"
        # ⚠⚠ 2026-09-29 —— 【账本 `#352` 的「全轨迹落库」第一步】：原模式 `(.+)$` + `re.MULTILINE`
        #   ⇒ ⭐ **只抓【一行】** ⇒ 模型写多段 rationale 时**第 2 行起静默丢弃**。
        #   ⭐ 复现（喂**真函数**，⛔ 不是自编正则 —— [[work-style-authority-source-bypassed]]）：
        #     3 行的样本 ⇒ 只活下来第一行（**18 字符**）✓
        #     而产物里 11 条的 rationale 长度 34–94 ⇒ ⭐ 与「只取第一行」一致。
        #   ⚠ 而此前的记录把它写成「rationale 只是个摘要字段」—— ⭐ **结论对、机制错**
        #     （[[work-style-mechanism-must-be-measured]]）⇒ 真机制是【这行正则截断】✓
        #   ⇒ 改成【抓到代码围栏或文末】的非贪婪捕获；⚠ 边界 = lookahead 停在 ``` 或 `\Z`
        #     ⇒ ⛔ 不会吞掉代码块（喂靶验过）✓
        #   ⛔ **仍未做的一半（照实）**：`parts[0]`（首个 `NAME:` 之前的**前言**）**依然被丢弃**
        #     —— ⭐ 那需要**新增一个字段**（= 改审计记录的形状）⇒ 单独立项，⛔ 不混在本笔里。
        rat_m = re.search(r"^\s*RATIONALE\s*[:：][ \t]*(.+?)(?=\n\s*```|\Z)",
                          part, re.IGNORECASE | re.MULTILINE | re.DOTALL)
        rationale = rat_m.group(1).strip() if rat_m else ""
        code_m = re.search(r"```(?:python)?\s*\n(.*?)```", part, re.DOTALL)
        code = code_m.group(1).strip() if code_m else ""
        out.append({"name": name, "rationale": rationale, "code": code})
    return out


# ── 主类 ───────────────────────────────────────────────────────────────────────

class FactorGenerator:
    """生成闭环编排: 读字典→LLM写码→沙箱→未来检测→新颖性→backtest_generated→落盘。"""

    def __init__(self, db_path: str = DEFAULT_DB, out_dir: str = DEFAULT_OUT,
                 since: str = DEFAULT_SINCE, direction: str = "high",
                 selection: float = 0.10, horizon: int | None = None,
                 novelty_hard: float = NOVELTY_HARD, novelty_gray: float = NOVELTY_GRAY):
        self.db_path = db_path
        self.out_dir = Path(out_dir)
        self.since = since
        self.direction = direction
        self.selection = selection
        self.horizon = horizon
        self.novelty_hard = novelty_hard
        self.novelty_gray = novelty_gray
        (self.out_dir / "rejected").mkdir(parents=True, exist_ok=True)
        (self.out_dir / "survived").mkdir(parents=True, exist_ok=True)
        self.audit_path = self.out_dir / "generation_audit.jsonl"
        # ⚠ 设计 §4.8「状态文件 `generation_state.json`：当前轮/候选/尝试总数快照
        #   （**幂等续跑、崩溃可恢复**）」—— 账本 `#206` 实测该文件**整个不存在**（代码零命中）。
        self.state_path = self.out_dir / "generation_state.json"
        self.bt = FactorBacktester(db_path)
        # ⚠ 在 `__init__` 里落初值：与本类既有行为一致（上面两个 mkdir 也是构造期产物），
        #   且 ⭐ 让「状态文件缺失」这件事**只可能出现在首次构造之前**。
        self._state = self._load_or_init_state()

    # ── 状态文件(设计 §4.8, 账本 #206 ㈡㈢) ──
    def _read_audit_records(self) -> list[dict]:
        """读回 `generation_audit.jsonl`（坏行跳过，⛔ 不抛）。"""
        if not self.audit_path.exists():
            return []
        out: list[dict] = []
        with open(self.audit_path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    r = json.loads(line)
                except (ValueError, TypeError):
                    continue
                if isinstance(r, dict):
                    out.append(r)
        return out

    def _load_or_init_state(self) -> dict:
        """读 `generation_state.json`；⚠ 不存在 ⇒ **从审计流水派生**初值（⛔ 不凭空写 0）。

        ⚠ 为什么派生而不是写 `{round:0, candidates:[], total_attempts:0}`：
          `generation_audit.jsonl` 是**durable record**（实测 11 条历史候选），状态文件是
          **checkpoint**。缺失时写全 0 = **声称「从没跑过」**，与产物面**直接矛盾**
          ⇒ ⭐ 那正是本仓记过的「把不知道写成知道」（而 0 会让历史候选全部**可被重算**）。
        ⚠ 从审计面能派生的只有**下界**：`round` 由「有几个不同的运行日」估（实测 11 条全在
          同一天 ⇒ 估 1 轮）；`total_attempts` = 审计条数；`candidates` = 每条
          `(name, code_sha256, status, ts)`。⛔ 真实轮次**不可从审计面还原** ⇒ 如实标在
          `derived_from` 里，⛔ 不冒充已核。
        ⚠ 派生**只在本文件不存在（或读不出来）时**发生；此后一律以状态文件为准
          （⛔ 不每次构造都重算，否则状态文件永远覆盖不掉派生值）。
        ⚠ 文件**坏掉**（非 JSON / 非 dict）时也走**派生**这条路（⛔ 不静默当成空状态）：
          跳过集从**审计流水**重建 —— ⭐ 那正是「审计是 durable record、状态只是 checkpoint」
          的用处（⚠ 并把它被重建过这件事写进 `derived_from`，⛔ 不冒充正常读取）。
        """
        broken = False
        if self.state_path.exists():
            try:
                raw = json.loads(self.state_path.read_text(encoding="utf-8"))
                if isinstance(raw, dict):
                    st = _empty_state()
                    st.update(raw)              # ⚠ 缺键用默认补齐（旧 schema 也能读）
                    # ⚠ 类型归一：这两个键下游按 list[dict] 用（`.get`）⇒ 形状不对时**别让它
                    #   在续跑判定里炸**（⛔ 崩在 `_completed_shas` 里等于续跑保护失效）。
                    for k in ("candidates", "pending"):
                        if not isinstance(st.get(k), list):
                            st[k] = []
                    st["candidates"] = [c for c in st["candidates"] if isinstance(c, dict)]
                    st["pending"] = [h for h in st["pending"] if isinstance(h, dict)]
                    st.setdefault("derived_from", None)
                    return st
                broken = True
            except (ValueError, OSError, TypeError):
                broken = True
        st = _empty_state()
        recs = self._read_audit_records()
        if recs:
            st["candidates"] = [
                {"name": r.get("name"), "code_sha256": r.get("code_sha256"),
                 "status": r.get("status"), "ts": r.get("ts")} for r in recs]
            st["total_attempts"] = len(recs)
            days = {str(r.get("ts") or "")[:10] for r in recs}
            st["round"] = len({d for d in days if d}) or 1
            st["derived_from"] = (f"generation_audit.jsonl 的 {len(recs)} 条流水"
                                  f"（⚠ 轮次/尝试数只是【下界估计】，⛔ 非已核）"
                                  + ("；⚠ 原 generation_state.json 读不出来 ⇒ 已按审计重建"
                                     if broken else ""))
        else:
            st["derived_from"] = "⚠ 原 generation_state.json 读不出来，且审计流水为空" if broken else None
        self._save_state(st)
        return st

    def _save_state(self, state: dict | None = None) -> None:
        """原子落盘（写 `.tmp` → `os.replace`）+ 回收临时文件。

        ⚠ 必须**原子**：本文件的整个用途是「崩溃可恢复」—— 若写到一半被 kill（本机已被
          内存临界杀过任务），半个 JSON 会让**下一次续跑读不出来** ⇒ 那比没有状态文件更坏
          （⚠ 因为那时「有文件」会让人以为有保护）。
        ⚠ `finally` 回收 `.tmp`（同 `_run_sandbox` 的 `#205` 修法）：⛔ 不留临时文件。
        """
        st = self._state if state is None else state
        st["updated_at"] = datetime.now().isoformat()
        tmp = self.state_path.with_name(self.state_path.name + ".tmp")
        try:
            tmp.write_text(json.dumps(st, ensure_ascii=False, indent=2, default=str),
                           encoding="utf-8")
            os.replace(tmp, self.state_path)
        finally:
            Path(tmp).unlink(missing_ok=True)

    def _completed_shas(self) -> set[str]:
        """已**跑完**的候选身份集合（= 幂等续跑的跳过集）。

        ⚠ 身份取 `code_sha256`（= 代码内容）而非 `name`：实测历史 11 条里
          `accrual_quality` **出现过两次而代码不同**（sha 不同）⇒ 用名字当身份会**误跳**。
        """
        return {c.get("code_sha256") for c in (self._state.get("candidates") or [])
                if c.get("code_sha256")}

    def _mark_done(self, rec: dict) -> None:
        """一条候选**跑完** ⇒ 落 checkpoint（候选 +1 · 尝试总数 +1 · 从 pending 移除）。

        ⚠ 只在这**一个**地方写状态（由 `generate` 的循环调用）：候选通路有 **7 个出口**
          （schema/sandbox_ast/future_static/sandbox_runtime/output_contract/future_function/
          novelty/backtest），逐个补**必漏** —— [[work-style-fix-class-then-regrep]]。
        ⚠ 顺序：`generate` **先** `_audit(rec)`（durable record）**再** `_mark_done`。
          两侧都可能失败，取「宁可重复一条审计、不可丢一条审计」。
        """
        sha = rec.get("code_sha256")
        self._state.setdefault("candidates", []).append({
            "name": rec.get("name"), "code_sha256": sha, "status": rec.get("status"),
            "ts": rec.get("ts"), "trial_index": rec.get("trial_index"),
            "reject_stage": rec.get("reject_stage"),
        })
        self._state["total_attempts"] = int(self._state.get("total_attempts") or 0) + 1
        ti = rec.get("trial_index")
        if ti is not None:
            self._state["last_trial_index"] = ti
        self._state["pending"] = [h for h in (self._state.get("pending") or [])
                                  if h.get("code_sha256") != sha]
        self._save_state()

    # ── LLM ──
    def _llm_propose(self, prompt: str, n: int) -> list[dict]:
        """调 LLM 提假设。⚠ `prompt` 由 `generate` 构造后**传进来**（⛔ 不在这里现造）。

        动机（设计 §4.8「prompt 摘要」）：审计记录要带 prompt 摘要 ⇒ 构造 prompt 的地方与
        调 LLM 的地方必须在**同一处能看到它**，否则摘要只能靠回头复算（⛔ 复算会漂）。
        """
        from src.agent.llm_client import LLMClient
        from src.agent.llm_router import route_model
        llm = LLMClient(provider=route_model("factor_generator"), task="factor_generator")
        # ⚠ 2026-10-01（账本 `A131`）：`task=` **按次**也传一遍 —— 与上面构造时的 `task=`
        #   同值（⭐ 不是新归属）；理由是**源码级**要看得见归属（守卫
        #   `tests/test_llm_chat_call_sites_pass_task.py` 默认拒绝「不带 `task=` 的 `.chat(`」），
        #   ⛔ 且按次传**不改路由/模型/成本**（见 `LLMClient.chat` docstring）。
        resp = llm.chat(prompt=prompt, system=_SYSTEM_PROMPT, task="factor_generator",
                        temperature=0.7, max_tokens=16000, json_mode=False)
        # ⚠⚠ 2026-10-14（静默失败片 · 用户已批「批准修复运行期失败、**空响应**与异常终态」）：
        #   **两条返回 `[]` 的路都必须留痕** —— 原形状两条**都静默** ⇒
        #   `logs/factor_generation.log` 里「本批 N 条」与「生成闭环: 0 候选」之间
        #   **一行都没有** ⇒ ⭐「LLM 挂了」与「LLM 说没有新因子」**不可分**。
        #   ⭐ 实证：2026-10-13 22:02 那轮 = **本批 5 条 → 0 候选**、中间零输出；
        #   而 2026-10-14 拿**同一个** `_build_prompt(5)` 复跑 ⇒ 返回 **5 条全可解析**
        #   （raw len=2524，落 `logs/tmp/_fg_probe/raw_response.txt`）
        #   ⇒ 那次 0 候选是**瞬时空响应**，⛔ 不是题面/格式问题 ⇒ 可重跑。
        #   ⛔ 本笔**只加留痕**：返回值、重试、判定语义一律不变。
        if not resp or not resp.strip():
            print(f"[factor_generator] ⚠ LLM **空响应**（len={len(resp) if resp else 0}）"
                  f"⇒ 本批 0 候选；⚠ 这**不是**「没有新因子」，是 LLM 没回话 ⇒ 可重跑。")
            return []
        cands = _parse_hypotheses(resp)
        if not cands:
            print(f"[factor_generator] ⚠ LLM 有响应但**解析出 0 条**"
                  f"（len(resp)={len(resp)}）；前 200 字: {resp[:200]!r}")
        return cands

    # ── 沙箱 ──
    def _write_parquet(self, df: pd.DataFrame) -> str:
        """df 写一次 parquet(子进程只读缓存)。丢 object 列(report_date/delist), 避免 pyarrow dtype 坑。"""
        drop = [c for c in ("delist", "report_date") if c in df.columns]
        sub = df.drop(columns=drop) if drop else df
        p = self.out_dir / "df.parquet"
        sub.to_parquet(p)
        return str(p)

    def _run_sandbox(self, parquet_path: str, code: str, t0: str, out_path: str) -> tuple[pd.Series | None, pd.Series | None, str | None]:
        """subprocess 跑 LLM 代码: 得 (fv, fv2, err)。err 非 None = 沙箱失败。

        ⚠ 2026-09-29 `#205`：临时脚本原先**从不回收** ⇒ `generated_factors/` 里积了 **11 个**
        `.tmp_*.parquet.runner.py`（⭐ 且已被**提交进仓**）。本函数现在用 **`finally`** 回收它。
        ⚠ 用 `finally` 而**不是**逐 `return` 补 —— 本函数有 **3 个** return 点，逐个补**必漏**
        （[[work-style-fix-class-then-regrep]]：只改一处 = 把看得见的噪声换成看不见的污染）。
        """
        code = textwrap.dedent(code)
        runner = _RUNNER.replace("__COMPUTE_CODE__", code)
        tmp_py = out_path + ".runner.py"
        try:
            with open(tmp_py, "w", encoding="utf-8") as f:
                f.write(runner)
            proc = subprocess.Popen(
                [sys.executable, "-X", "utf8", tmp_py, parquet_path, t0, out_path],
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace", env=_clean_env())
            try:
                out, err = proc.communicate(timeout=TIMEOUT_S)
            except subprocess.TimeoutExpired:
                _kill_process_tree(proc)
                out, err = proc.communicate()
                return None, None, f"沙箱超时(>{TIMEOUT_S}s), 进程树已杀"
            if proc.returncode != 0:
                tail = (err or "").strip()[-500:]
                return None, None, f"沙箱异常退出(rc={proc.returncode}): {tail}"
            try:
                res = pd.read_parquet(out_path)
            except Exception as e:
                return None, None, f"读回结果失败: {e}"
            if "fv" not in res or "fv2" not in res:
                return None, None, "输出缺 fv/fv2 列"
            return res["fv"], res["fv2"], None
        finally:
            # ⭐ 回收临时脚本（⚠ `missing_ok=True`：产物被外部清掉时，⛔ 不该在这里抛）
            Path(tmp_py).unlink(missing_ok=True)

    # ── 审计 / rejected / survived ──
    def _sha256(self, code: str) -> str:
        return hashlib.sha256(code.encode("utf-8")).hexdigest()[:16]

    def _audit(self, rec: dict) -> None:
        with open(self.audit_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False, default=str) + "\n")

    def _save_rejected(self, code: str) -> None:
        h = self._sha256(code)
        (self.out_dir / "rejected" / f"{h}.py").write_text(code, encoding="utf-8")

    def _wl_probe(self, code: str) -> dict:
        """白名单【审计模式】取证 —— ⛔ **结果不参与任何判定**（2026-09-24 用户授权，第一阶段）。

        ⚠ 用户 09-24 三条条件：① 验证器**完全隔离**（异常/超时**不传播**，500ms）
          ② 产出**三度量**（误杀率 · 拒绝原因分布 · 被拒代码人工抽样）③ 2–4 周 / <50 样本不决策。

        ⚠ `audit_nonblocking` 自身**从不抛异常**；这里再包一层 try 是**双保险** ——
          ⚠ 因为**审计器一旦拖住/炸掉生成管线，就是它最该避免的伤害**。
        ⚠ `allowed` 是**三值**：`None` = 判不了 ⇒ ⛔ 不许记成 False（那会污染误杀率）。

        ⚠⚠ **两套规则① 都记**（`v1`/`v2`，见 `sandbox_whitelist_audit` docstring 的表）：
          v1「深度>1 一律拒」误杀了 `df.close.abs()`（**属性写法**的普通因子，`df.close.rolling(5).mean()` 深度 3）；
          v2「只拒根为 import 别名的深链」修好它。⚠ 而**用现有样本量不出真实频率**
          ⇒ ⭐ **两套都算，把"哪套对"交给真实样本回答**，⛔ 不由我按一批有偏样本拍板。
        """
        out = {}
        for v in ("v1", "v2"):
            try:
                r = _wl_audit_nonblocking(code, variant=v)
            except BaseException as e:                    # ⚠ 含 SystemExit
                out[v] = {"allowed": None, "classes": [], "reason_class": "verifier_error",
                          "depth_max": 0, "elapsed_ms": 0.0,
                          "verifier_error": f"{type(e).__name__}: {e}"}
                continue
            out[v] = {k: r.get(k) for k in
                      ("allowed", "classes", "reason_class", "depth_max", "elapsed_ms")}
        return out

    def _save_survived(self, rec: dict) -> None:
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        name = str(rec.get("name", "candidate"))
        p = self.out_dir / "survived" / f"{name}_{ts}.json"
        p.write_text(json.dumps(rec, ensure_ascii=False, default=str, indent=2), encoding="utf-8")

    # ── 主循环 ──
    def generate(self, n: int, resume: bool = True) -> list[dict]:
        """生成 N 条候选, 走完整闭环。返回每条候选的落盘记录摘要。

        ⚠⚠ 2026-10-01（账本 `#206` ㈢，设计 §4.8「幂等续跑、崩溃可恢复」）：
        **续跑语义** ——
          ① `round` 每调用一次 +1，且**先落盘**（⚠ 崩溃后能看出跑过第几轮）；
          ② 本轮提出的候选进 `pending`（带 `code`）⇒ **中断后重跑不再问 LLM**，
             直接从 `pending` 续（⭐ 那才是「崩溃可恢复」：真 LLM 重问会给出**不同的**候选，
             只靠 sha 去重是**挡不住**重复劳动的）；
          ③ 已跑完的候选（`candidates` 里的 `code_sha256`）**一律跳过**，⛔ 不重算、⛔ 不重复落审计；
          ④ 每跑完一条 **立刻** checkpoint（`_mark_done`）⇒ 中断点最多丢**当前那一条**。

        `resume=False` = 强制开新一批（丢弃 `pending`，重问 LLM）；⚠ 已完成候选**仍然**按 sha 跳过
        （⛔ 那个跳过集不是「续跑开关」，是**幂等**本身）。
        `n` 只在**新一轮**（`pending` 为空）时决定提议条数。

        ⚠ 一个**故意的**不对称（⛔ 别当 bug 修）：续跑时**不会**给「中断前已跑完的候选」补一条
          `skipped_completed` 记录 —— ⭐ 它们已经**不在 `pending` 里**（`_mark_done` 当场摘掉），
          其痕在 `generation_audit.jsonl` 与 `state.candidates` 两处。⚠ 补一条 stub 会让人
          以为「这一轮又跑过它」⇒ 那才是污染的来源。`skipped_completed` **只**用于
          「模型这次又提了同一条已完成的候选」（见下面的 sha 分支）。
        """
        self._state["round"] = int(self._state.get("round") or 0) + 1
        self._save_state()

        pending = list(self._state.get("pending") or []) if resume else []
        if not pending:
            prompt = _build_prompt(n)
            self._state["prompt_summary"] = _summarize_prompt(prompt)
            pending = self._propose(prompt, n)
            self._state["pending"] = pending
            self._save_state()

        prompt_summary = self._state.get("prompt_summary") or ""
        completed = self._completed_shas()
        records: list[dict] = []

        # ① 已完成的候选：跳过（⭐ 幂等续跑的核心；⛔ 不重算、⛔ 不重落审计 —— 重落 = 同一条两行）
        todo = []
        for h in pending:
            sha = h.get("code_sha256")
            if sha in completed:
                records.append({
                    "ts": datetime.now().isoformat(), "name": h.get("name"),
                    "rationale": h.get("rationale"), "code_sha256": sha,
                    "prompt_summary": prompt_summary, "status": "skipped_completed",
                    "resumed": True,
                    "note": "已在 generation_state.json::candidates 里 ⇒ 幂等续跑跳过(⛔ 未重算)"})
                self._state["pending"] = [x for x in (self._state.get("pending") or [])
                                          if x.get("code_sha256") != sha]
            else:
                todo.append(h)
        if records:
            self._save_state()

        if not todo:
            return records

        # ② 只有**真有活要干**时才付数据面的代价（⚠ 全跳过的续跑 ⇒ 连 db/parquet 都不碰）
        df = self.bt._data()["df"]
        parquet_path = self._write_parquet(df)
        dates = np.array(sorted(df["date"].unique()))
        t0 = str(dates[int(len(dates) * PERTURB_QUANTILE)])

        # 预计算 28 现有因子值(新颖性比对)
        try:
            fdf = fl.compute_all_factors(df)
            existing = {c: fdf[c].to_numpy(dtype=float, na_value=np.nan) for c in fdf.columns}
        except Exception as e:
            existing = {}
            print(f"[warn] 预计算现有因子失败(新颖性闸门降级为跳过): {e}", flush=True)

        ctx = {"df": df, "parquet_path": parquet_path, "t0": t0,
               "existing": existing, "prompt_summary": prompt_summary}
        for h in todo:
            rec = self._run_candidate(h, ctx)      # ⚠ 异常**不吞** —— 吞掉就等于「跳过了一条」
            self._audit(rec)                       #   而它仍留在 pending ⇒ 下次续跑会重试它 ✓
            self._mark_done(rec)
            records.append(rec)
        return records

    def _propose(self, prompt: str, n: int) -> list[dict]:
        """提议候选 + 补上**续跑所需的身份字段**（`code_sha256` / `prompt_summary`）。

        ⚠⚠ `code`/`name`/`rationale` 在这里**就 `strip()`**（⛔ 不是留给 `_run_candidate`）：
          身份 `code_sha256` 必须与 `_run_candidate` 落进审计/状态的**逐字同一个值**，
          否则 `pending` 里的 sha 与 `candidates` 里的 sha 会**差一个首尾空白**
          ⇒ ⭐ 跳过集**永远命不中** ⇒ 幂等续跑**静默失效**（⚠ 而且一切看起来都正常）。
        """
        prompt_summary = _summarize_prompt(prompt)
        out = []
        for h in self._llm_propose(prompt, n):
            code = str(h.get("code", "") or "").strip()
            out.append({"name": str(h.get("name", "unnamed") or "unnamed").strip(),
                        "rationale": str(h.get("rationale", "") or "").strip(),
                        "code": code, "code_sha256": self._sha256(code),
                        "prompt_summary": prompt_summary})
        return out

    def _run_candidate(self, h: dict, ctx: dict) -> dict:
        """跑**一条**候选的完整闭环（原 `generate` 循环体，逐字搬来，⛔ 判据未改）。

        ⚠ 每个出口**只** `return rec`（⛔ 不再在 7 处各自 `self._audit` + `records.append`）：
        审计与 checkpoint 由 `generate` 的循环统一做 ⇒ 「漏一个出口」这个失败模式从
        **7 个可能点**收敛到 **1 个**（[[work-style-fix-class-then-regrep]]）。
        """
        df = ctx["df"]
        t0 = ctx["t0"]
        existing = ctx["existing"]
        name = str(h.get("name", "unnamed")).strip()
        code = str(h.get("code", "")).strip()
        rationale = str(h.get("rationale", "")).strip()
        rec = {"ts": datetime.now().isoformat(), "name": name, "rationale": rationale,
               # ⚠ 与 `_propose` 逐字同源（同一 strip 后的 code）⇒ 跳过集才对得上
               "code_sha256": self._sha256(code), "status": "proposed",
               # ⭐ 设计 §4.8 逐字要求「prompt 摘要」（账本 `#206` 实测**该键不存在**）
               "prompt_summary": h.get("prompt_summary") or ctx.get("prompt_summary") or ""}
        if not code or "def compute" not in code:
            rec.update(status="rejected", reject_stage="schema", reject_reason="缺 def compute 函数体")
            return rec

        # ⚠⚠ 白名单【审计模式】取证 —— 位置在【schema 闸门之后】：此处 code 已是
        #   "像因子代码的东西"(非空 + 含 def compute) ⇒ ⚠ 只有它才可能是【误杀】的候选。
        #   ⛔ 不放在 schema 闸门之前: 空代码/缺函数体者被真管线拒是【正确】的, 记进来只会
        #      把"误杀率"的分母灌水（⚠ 分母一脏, 那个指标就再也救不回来了）。
        #   ⛔ 本行**不改变**下面任何 continue —— 纯粹落一个字段。
        rec["wl_audit"] = self._wl_probe(code)

        # 静态 AST: 沙箱黑名单 + 未来函数黑名单
        sandbox_v = ast_scan_sandbox(code)
        if sandbox_v:
            rec.update(status="rejected", reject_stage="sandbox_ast", reject_reason="; ".join(sandbox_v))
            self._save_rejected(code)
            return rec
        future_v = ast_scan_future(code)
        if future_v:
            rec.update(status="rejected", reject_stage="future_static", reject_reason="; ".join(future_v))
            self._save_rejected(code)
            return rec
        rec["status"] = "sandboxed"

        # 沙箱执行(含扰动重算 fv2)
        out_path = str(self.out_dir / f".tmp_{self._sha256(code)}.parquet")
        fv, fv2, err = self._run_sandbox(ctx["parquet_path"], code, t0, out_path)
        if err:
            rec.update(status="rejected", reject_stage="sandbox_runtime", reject_reason=err)
            self._save_rejected(code)
            return rec
        ok, note = validate_contract(fv, df)
        if not ok:
            rec.update(status="rejected", reject_stage="output_contract", reject_reason=note)
            self._save_rejected(code)
            return rec

        # 未来函数动态检测
        fok, fnote = check_future_dynamic(fv, fv2, df, t0)
        if not fok:
            rec.update(status="rejected", reject_stage="future_function", reject_reason=fnote)
            self._save_rejected(code)
            return rec
        rec["status"] = "futurechecked"

        # 新颖性闸门
        max_corr, most = novelty(fv.to_numpy(dtype=float, na_value=np.nan), existing)
        rec["novelty_max_corr"] = round(max_corr, 4)
        rec["novelty_most_similar"] = most
        if max_corr >= self.novelty_hard:
            rec.update(status="rejected", reject_stage="novelty_duplicate",
                       reject_reason=f"|r|={max_corr:.3f} >= {self.novelty_hard} vs {most}(旧因子马甲)")
            self._save_rejected(code)
            return rec
        if max_corr >= self.novelty_gray:
            rec["redundant_risk"] = "high"
            rec["note"] = f"高度相关已有因子 {most}(|r|={max_corr:.3f}), 人审重点看增量经济逻辑"

        # 回测(复用全闸门)
        rec["status"] = "backtested"
        res = self.bt.backtest_generated(fv, name, self.since, direction=self.direction,
                                         selection=self.selection, horizon=self.horizon)
        # ⭐ 设计 §4.8 逐字要求「尝试序号(trial_index)」—— 账本 `#206` 格尾订正后：
        #   ⛔ **不是**要新造计数器，而是把 `backtest_generated` **已经算好并返回的**
        #   `trial_index`（= `factor_backtester._increment_trial_count()` 的返回值，
        #   也是 gate7 DSR 去膨胀那个 T 的出处）**抄进审计记录** ✓
        # ⚠ 空样本早退路径（`{"error": …}`）**不返回** trial_index（那是 backtester 侧的
        #   信息丢失，⛔ 不在本笔写面内）⇒ 此处**如实缺键**，⛔ 不填 None 冒充「已知为无」。
        ti = res.get("trial_index")
        if ti is not None:
            rec["trial_index"] = ti
        v = (res.get("verdict") or {}).get("verdict")
        rec["verdict"] = v
        rec["test_excess"] = (res.get("test") or {}).get("excess_per_horizon")
        rec["test_t"] = (res.get("test") or {}).get("excess_t")
        rec["coverage"] = (res.get("full") or {}).get("coverage")
        rec["failed_gates"] = (res.get("verdict") or {}).get("failed_gates")
        # ⭐ 总账 `#201`（2026-10-09 用户逐字裁「as_of+limited_pit 做」）：本处原是
        #   **挑键**转存（`rec[...] = res.get(...)`）⇒ `_finalize` 加的 `limited_pit`
        #   在这一条路上会被**静默丢掉**（准则 09 接线≠生效 / 17 半个修复更误导）。
        #   ⇒ 补转一次。⚠ 与上面 `trial_index` 同一纪律：**有才抄**，⛔ 不填 None 冒充「已核」。
        if LIMITED_PIT in res:
            rec[LIMITED_PIT] = res[LIMITED_PIT]
        if v in ("PASS", "NARROW"):
            rec["status"] = "survived"
            rec["code"] = code
            self._save_survived(rec)
        else:
            rec["status"] = "rejected"
            rec["reject_stage"] = "backtest"
            rec["reject_reason"] = f"verdict={v}"
            self._save_rejected(code)
        return rec


def summarize(records: list[dict]) -> None:
    """打印一批候选的摘要。"""
    n = len(records)
    n_surv = sum(1 for r in records if r.get("status") == "survived")
    print(f"\n=== 生成闭环: {n} 候选 | 存活 {n_surv} ===")
    for r in records:
        mark = "★" if r.get("status") == "survived" else " "
        print(f"  {mark} {r.get('name','?'):32s} {r.get('status','?'):12s} "
              f"verdict={r.get('verdict','-')} "
              + (f"| r={r.get('novelty_max_corr')} vs {r.get('novelty_most_similar')}" if r.get('novelty_max_corr') is not None else ""))
