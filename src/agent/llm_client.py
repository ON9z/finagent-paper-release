"""LLM API client with multi-provider support, retry, and structured output.

Supports DeepSeek, Qwen (Tongyi), GLM (Zhipu), OpenAI, and Ollama
via OpenAI-compatible /chat/completions endpoints.
"""

from __future__ import annotations

import json
import os
import time
from datetime import datetime
from typing import Any, Optional

import requests

from src.utils.logging_config import get_logger

logger = get_logger(__name__)


# ── Provider presets ──────────────────────────────────────────────────────────

PROVIDERS: dict[str, dict[str, str]] = {
    "deepseek": {
        "api_base": "https://api.deepseek.com/v1",
        # ⭐ 2026-09-26（账本 `A60`）：**用官方【规范名】** `deepseek-flash`。
        #   ⚠ 旧名 `deepseek-v4-flash` **仍被接受**，但官方页逐字：那对应的模型**已退役**，
        #   请求由 **DeepSeek-V4.1-Flash** 回答 ⇒ ⭐ 继续用旧名会**掩盖**能力/计费/速率的变化。
        #   ⭐ **⛔ 不自建「别名→当前版本」映射** —— 官方 `deepseek-flash` **本身已是滚动别名**
        #     （⚠ 它的失效模式是「名字不变、背后模型滚动」⇒ ⭐ 要靠**监控实际响应模型 + 成本/延迟回归**，
        #       ⛔ 不是再包一层）。警告：`llm_router.py:6/:36` 的注释与本表的**计价键**要同批跟改。
        "model": "deepseek-flash",
        "env_key": "DEEPSEEK_API_KEY",
    },
    # 旧 deepseek-reasoner 别名已退役(2026-07-24) → 高端推理档 V4-Pro
    "deepseek-reasoner": {
        "api_base": "https://api.deepseek.com/v1",
        "model": "deepseek-v4-pro",
        "env_key": "DEEPSEEK_API_KEY",
    },
    "qwen": {
        "api_base": "https://dashscope.aliyuncs.com/compatible-mode/v1",
        "model": "qwen-turbo",
        "env_key": "DASHSCOPE_API_KEY",
    },
    "qwen-plus": {
        "api_base": "https://dashscope.aliyuncs.com/compatible-mode/v1",
        "model": "qwen-plus",
        "env_key": "DASHSCOPE_API_KEY",
    },
    "qwen-max": {
        "api_base": "https://dashscope.aliyuncs.com/compatible-mode/v1",
        "model": "qwen-max",
        "env_key": "DASHSCOPE_API_KEY",
    },
    "glm": {
        "api_base": "https://open.bigmodel.cn/api/paas/v4",
        "model": "glm-4-flash",
        "env_key": "ZHIPUAI_API_KEY",
    },
    "openai": {
        "api_base": "https://api.openai.com/v1",
        "model": "gpt-4o-mini",
        "env_key": "OPENAI_API_KEY",
    },
    "ollama": {
        "api_base": "http://localhost:11434/v1",
        # ★ 2026-09-22：原写 `qwen2.5:7b` —— **本机并没有那个模型**（`ollama pull` 两次都卡在
        #   收尾，服务端日志有 `model show cloud cache hydration failed: context deadline exceeded`）。
        #   改用从 modelscope 取的 GGUF 本地构建（`ollama create`，见
        #   `D:/ollama_dist/models/Modelfile.qwen25-3b`）。
        #   ⇒ 判据：**provider 表里的 model 名必须与 `ollama list` 里的实名一致**，
        #     否则 L2 会在运行时 404（不是配置错，是根本没那个权重）。
        #   L2 立案文档要的对象本就是 1~3B（见 `docs/decision-llm-distillation-20260919.md` §三 L2）。
        "model": "qwen2.5-3b-instruct",
        "env_key": "",  # Ollama does not require an API key
    },
}

#: ⭐ **本地/自建** provider —— ⚠ 它们「本来就没有价」是**设计如此**（⛔ 不该在查不到价时告警）。
#: ⚠ 与之相对：**云端** provider 查不到价 ⇒ ⭐ **那是异常**（多半是 `PROVIDERS[...]['model']`
#:   与 `PRICING` 的键不同名）⇒ `get_cost` 会 `logger.warning`（⚠ 见那里）。
_LOCAL_PROVIDERS = frozenset({"ollama"})

# Pricing in CNY per 1M tokens (input, output)
#
# ── ⚠ 元数据（2026-09-26 补，账本 `A60`）────────────────────────────────────────
# 来源: https://api-docs.deepseek.com/quick_start/pricing
# 币种: **CNY**（⚠ 官方页标的是 **USD** ⇒ 换算需汇率，⭐ 汇率**不写在这里**，见下）
# 单位: 每 1M tokens，**cache-miss 目录价·谷价**（⚠ 高峰 = ×2，由 `is_deepseek_peak()` 处理）
# 抓取日: **2026-09-26**（⭐ 当天**强制刷新过**，非缓存：`cached=false` · `http_status=200`）
#
# ⚠⚠ **一条待核（⛔ 本轮【不改数值】）**：官方页 flash 的 cache-miss 是
#   **$0.15 in / $0.6 out（谷价）**。⚠ 按 ≈7.1 的汇率折 CNY 约为 **1.07 / 4.26** ——
#   ⭐ **输入 `1.0` 对得上**，⚠ **输出 `2.0` 与 4.26 差约 2.1×** ⇒ ⭐ 疑为过期或口径不同。
#   ⛔ **不改**的理由（照外部意见）：**「键可跟着模型名改，数值绝不在单位不明时改」** ——
#   ⚠ 汇率不是我核过的数，⛔ 拿它去改成本表等于把**一个假设**写进成本。⭐ 正确动作 = **标出来**
#   并用**官方账单 / 响应里的 `usage` 校准**（⚠ 本仓 `llm_calls` 台账可做这件事）。
#
# 注意: DeepSeek 2026-08-16 起实行峰谷定价, 高峰(北京 09:00-12:00 / 14:00-18:00)
#       = 2× 谷价; 下表为永久折扣后 cache-miss 目录价(谷价), FinAgent 盘中调用多在高峰。
PRICING: dict[str, tuple[float, float]] = {
    # ⭐ 键用官方【规范名】（`A60`）；⚠ 与 `PROVIDERS["deepseek"]["model"]` **必须同名**
    #   —— ⭐ `get_cost` 会先按 model 名查、再按 provider 名查、最后**子串匹配**，
    #   ⚠ 三级都落空时它**返回 0.0**（⚠ 静默零成本，比 KeyError 更坏）⇒ 有守卫见 `test_llm_model_name_is_canonical`。
    "deepseek-flash": (1.0, 2.0),
    "deepseek-v4-pro": (3.0, 6.0),
    "qwen-turbo": (0.8, 2.0),
    "qwen-plus": (2.8, 8.0),
    "qwen-max": (5.6, 16.0),
    "glm-4-flash": (0.0, 0.0),       # Zhipu free tier; adjust as needed
    "glm-4": (50.0, 50.0),
    "gpt-4o-mini": (1.1, 4.4),
    "gpt-4o": (18.2, 54.6),
}


# ── DeepSeek 峰谷定价 ─────────────────────────────────────────────────────────
# 2026-08-16 起 DeepSeek 实行峰谷价: 高峰(北京 09:00-12:00 / 14:00-18:00) = 2× 谷价。
# 用于 (a) 成本记账诚实化 (get_cost 高峰 ×2)、(b) 错峰调度判断 —— 非实时 LLM 任务
# (研究轨/反思轨/复盘合成) 应挪到 12:00-14:00 或 18:00 后, 成本腰斩; 实时任务(盘中排雷)无法错峰。
_PEAK_WINDOWS = ((9, 0, 12, 0), (14, 0, 18, 0))


def is_deepseek_peak(dt: Optional[datetime] = None) -> bool:
    """当前(或给定)北京时刻是否落在 DeepSeek 高峰计费时段。"""
    if dt is None:
        dt = datetime.now()
    hhmm = dt.hour * 60 + dt.minute
    return any(sh * 60 + sm <= hhmm < eh * 60 + em for sh, sm, eh, em in _PEAK_WINDOWS)


# ── Module-level .env loading (once) ──────────────────────────────────────────

_dotenv_loaded = False


def _ensure_dotenv_loaded() -> None:
    """Load `.env` **再** `.env.local`（后者 override；两份都由 `__file__` 推绝对路径）—— called at most once.

    ⚠ **2026-10-08 现状订正**（原文把 `P11` 的空壳设计当成**现状**在断言 —— 准则 19）：
    `git clean -X` **只删 ignored 且 untracked 的文件，⛔ 永远不碰 tracked 文件**。
    `P11`（2026-09-26，DeepSeek 咨询 `docs/audit-staleness-20260925/deepseek-p11-env-durability-20260926.md`）
    据此想把 `.env` 做成 **tracked 空壳**、真值只放 `.env.local` —— **当天即回退**（`994c8c8f`；
    当时是**半修复**：只换空壳、⛔ 没迁读者 ⇒ 大量读者拿空值静默失败）。
    ⇒ **今天**：`.env` 与 `.env.local` **都**是 ignored + untracked，且 **`.env` 自己持真值**；
    `.env.local` 2026-10-08 实测与 `.env` **逐字节相同**（对同一条 `clean` 两份一起死 ⇒ 韧性收益 0）。
    ⚠ 顺序「先 `.env`、后 `.env.local` 覆盖」保留，是为**万一**再启用空壳态时序仍正确 ——
    ⛔ 它**不代表**空壳态现在生效。
    ⚠ 路径由 `__file__` 推绝对路径（⛔ 不用裸 `".env"`：本仓有 `A-5e` 那条 cwd 依赖的实伤）。

    ⭐ **2026-11-05（`W10`）现状**：两份文件已**移出仓库**（`env_boot.secrets_dir()`）⇒ 上面的记载
    保留为**历史**（它解释「为什么顺序与回退是这个形状」），⛔ 不再是仓根 `.env` 的描述。
    """
    global _dotenv_loaded
    if _dotenv_loaded:
        return
    _root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    try:
        # 2026-11-05（`W10`）：凭据已**移出仓库**（`%LOCALAPPDATA%\FinAgent\secrets`）——
        #   顺序、过渡回退与 SUNSET 全部集中在 `src/utils/env_boot.py` 一处，⛔ 不再各写一遍。
        #   ⚠ 路径**不写死盘符**：2026-10-08 咨询 Q1 已否掉「<EXCLUDED_DATA_ROOT>/secrets」那种写法。
        from src.utils.env_boot import load_env
        load_env(_root)
    except Exception as _e:
        # ⚠ 原为裸 `except Exception: pass` ⇒ 加载失败**静默**、程序无 key 照跑。
        #   ⛔ 不改 fail-closed（那会让无 .env 的环境直接起不来），但**必须出声**：
        #   让「凭据没加载上」在日志里可见 —— 这是本仓反复踩的「静默降级」那一类。
        logger.warning("dotenv 加载失败（凭据可能未生效）：%s", _e)
    _dotenv_loaded = True


# ── Public helpers ────────────────────────────────────────────────────────────

def list_providers() -> list[str]:
    """Return available provider names."""
    return list(PROVIDERS.keys())


def get_env_key(provider: str) -> str:
    """Look up the environment-variable name a provider expects."""
    return PROVIDERS.get(provider, {}).get("env_key", "")


# ── Fallback simple embed ────────────────────────────────────────────────────

def _simple_embed(text: str, dim: int = 384) -> list[float]:
    """Hash-based text embedding fallback when sentence-transformers is absent.

    Tokenizes *text* into words, hashes each word to a vector position, and
    sums the resulting vectors.  The final vector is L2-normalised.

    This is NOT a semantic embedding – it is a deterministic fingerprint that
    lets the memory module work without GPU or heavy dependencies.
    """
    import hashlib
    import math

    vector = [0.0] * dim
    raw = text.lower()
    # Simple whitespace + punctuation split for CJK + Latin
    words: list[str] = []
    buf: list[str] = []
    for ch in raw:
        if ch.isalnum() or "一" <= ch <= "鿿" or "㐀" <= ch <= "䶿":
            buf.append(ch)
        else:
            if buf:
                words.append("".join(buf))
                buf.clear()
    if buf:
        words.append("".join(buf))

    for w in words:
        h = hashlib.md5(w.encode("utf-8", errors="replace")).hexdigest()
        idx = int(h, 16) % dim
        sign = 1.0 if int(h[:2], 16) % 2 == 0 else -1.0
        vector[idx] += sign

    # L2 normalise
    norm = math.sqrt(sum(v * v for v in vector))
    if norm > 0:
        vector = [v / norm for v in vector]
    return vector


# ── Client ────────────────────────────────────────────────────────────────────

_CALLS_DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
_MARKET_DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"


def calls_db_for(task: str | None) -> str | None:
    """Return the call-log DB for a task.

    Thesis/experiment runs must never write the production market DB.  They
    are disabled by default; an explicit FINAGENT_THESIS_LLM_CALLS_DB may
    point at a separate audit DB, but never at market_data.db.
    """
    if str(task or "") == "thesis":
        path = (os.environ.get("FINAGENT_THESIS_LLM_CALLS_DB") or "").strip()
        if not path:
            return None
        if os.path.abspath(path).lower() == os.path.abspath(_MARKET_DB).lower():
            raise RuntimeError("thesis call log must not be market_data.db")
        return path
    return os.environ.get("FINAGENT_LLM_CALLS_DB") or _CALLS_DB
_CALLS_DDL = """
CREATE TABLE IF NOT EXISTS llm_calls (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    ts             TEXT,
    provider       TEXT,
    model          TEXT,
    ok             INTEGER,          -- 1=HTTP 成功；0=重试耗尽
    error_type     TEXT,
    error_msg      TEXT,
    prompt_chars   INTEGER,
    response_chars INTEGER,
    finish_reason  TEXT,             -- stop / length / …
    empty_content  INTEGER,          -- 1 = 正文为空【且】无 tool_calls（2026-10-20 前历史行例外：tool_calls 也记 1）
    usage_json     TEXT,
    task           TEXT,             -- 哪个任务调的路由名（route_model 的入参）—— 2026-09-23 加
    account        TEXT,             -- 哪个账户（**调用方知道才填**，否则 NULL）—— 2026-09-23 加
    origin         TEXT DEFAULT 'unknown'   -- 调用【来源维】production/experiment/unknown —— 2026-10-10 加（账本 A131）
)
"""
_calls_ready = False
_calls_cols_ready = False

# ⚠⚠ 来源维的【进程级】默认（2026-10-10 · 账本 A131）——
#   ⭐ 为什么是【进程级】而不是【按构造点】：本仓 `LLMClient(` 构造点实测 **103 处**
#     ⇒ 逐点标注既漏又重；而「这次调用属于生产还是离线实验」是【进程的属性】，
#     不是【某一行的属性】⇒ 在**进程边界**声明一次即可。
#   ⭐ 默认**必须**是 `unknown`：⛔ 不许默认 `production` —— 「未知不能假装通过」
#     （外部顾问 2026-10-10 逐字：默认 `unknown`，⛔ 不默认 production）。
#   ⛔ 判别键**不是** `provider`（见下方「不手写名单」那条注释：只豁免某一种 provider
#     会在下一个本地 provider 上原样再犯）。
#   ✅ 用法：**生产入口**（`src/web_server.py` / `src/cli/app.py`）启动时调一次
#     `set_default_origin("production")`；**离线评测**在构造点传 `origin="experiment"`。
#     ⚠ 新增的**离线**脚本什么都不用做 ⇒ 落 `unknown`（诚实）；⚠ 新增的**生产**入口
#     若忘了调 ⇒ 也落 `unknown` ⇒ 守门传感器转红（**失败可见**，⛔ 不是静默通过）。
#
#   ⚠⚠ **为什么还留一个环境变量出口**（2026-10-10 当场发现，⛔ 不是猜的）：
#     跑评测的那个进程是 `evals/run.py` —— 而它**是【字节冻结】的**：
#       `evals/frozen/mc4_corpus_v1/MANIFEST.json` 与 `mc4_probe_v1/MANIFEST.json` 各记着
#       `"harness_sha256": "2a21386f…"`（实测 = 该文件 **LF 归一后**的 sha256，逐字节对上）。
#     ⇒ ⛔ **不许**为了让评测落 `experiment` 去改它一个字节（那会打断尺子的自证）。
#     ⇒ ✅ 改从**启动它的那一侧**注入：`FINAGENT_LLM_ORIGIN=experiment python evals/run.py --live …`
#        （⭐ 写侧显式、⛔ 依然不是「手写 provider 名单」）。
#     ⚠ 失败方向是安全的：没被标注的离线进程落 `unknown`（传感器判「判不出」，⛔ 不是假绿）。
_ORIGIN_DEFAULT = ""            # "" = 本进程【没】显式声明 ⇒ 才去看环境变量
ENV_ORIGIN = "FINAGENT_LLM_ORIGIN"


def set_default_origin(value: str) -> None:
    """**进程级**声明此后本进程内所有 `LLMClient` 的调用来源。⚠ 见上面那段理由。"""
    global _ORIGIN_DEFAULT
    _ORIGIN_DEFAULT = (value or "")


def resolve_origin(client=None) -> str:
    """这一行该落哪个 `origin`。⭐ 优先级（高 → 低）：

      ① 构造点**显式**给的（`LLMClient(origin=…)`）
      ② 进程内 `set_default_origin(…)` 显式声明的
      ③ 环境变量 `FINAGENT_LLM_ORIGIN`（⭐ 唯一能不碰冻结文件就给评测进程打标的通路）
      ④ `"unknown"`

    ⚠ 顺序的理由：**显式声明 > 继承来的环境**（一个生产进程即使用户 shell 里恰好设了
      `FINAGENT_LLM_ORIGIN=experiment`，它自己的 `set_default_origin("production")` 仍然赢）。
    ⛔ **任何一档缺省都不会变成 `production`** —— 未知不假装通过。
    """
    v = getattr(client, "origin", None) if client is not None else None
    if v:
        return str(v)
    if _ORIGIN_DEFAULT:
        return _ORIGIN_DEFAULT
    import os as _os
    v = (_os.environ.get(ENV_ORIGIN) or "").strip()
    return v or "unknown"


# 老表要补的列 + 各自的【完整列定义】。
# ⚠ `origin` **必须带 `DEFAULT 'unknown'`** ⇒ 它不能和 `task`/`account` 一样只写 `TEXT`：
#   ⭐ 库里**已有**的行（含此刻写着的那些）**没有 origin 这个值** —— 有了 DEFAULT，
#   SQLite 会对它们【就地读出 'unknown'】（= 诚实：我们真的不知道它们从哪来），
#   ⛔ 而不是 NULL、更⛔ 不是 'production'（那才是把未知假装成已知）。
_WANT_COLS = {"task": "TEXT", "account": "TEXT", "origin": "TEXT DEFAULT 'unknown'"}


def _ensure_calls_columns(conn) -> None:
    """给**已存在**的老表补列（幂等）。

    ⚠ **必须独立于 `_calls_ready`** —— 那个标志只保证"表存在"，而**表可以先于列存在**：
      `llm_calls` 是 2026-09-22 建的，`task`/`account` 是 2026-09-23 才加的。
      若把补列塞进 `if not _calls_ready:` 里，**第二次起的进程会跳过补列**（标志已是 True）
      ⇒ 老库永远缺列，且静默（正是"看起来在工作"那一族）。

    ⚠ **为什么要加这两列**（2026-09-23 结构审计）：
      `AI_SELECT_ENABLED` 那条 kill switch 明写「重新启用前必须先补上 **L0 评估集**
      与**双账户审计**」。L0 已有；**双账户审计缺的就是"这次调用属于哪个账户/哪个任务"**
      —— 老表 `llm_call_log` 把账户**硬编码成 portfolio_2**，本表原来又没有这个维度
      ⇒ 谁都答不出「这笔调用是谁发的」。
    ⚠⚠ **2026-09-23 自查修（我自己造的静默失败）**：第一版是
        `try: ALTER … except Exception: pass`，**然后无条件置位 `_calls_cols_ready = True`**。
      ⇒ `except: pass` 把**除「列已存在」之外的每一种失败**（库被锁 / 磁盘满 / 只读）
        **一并吞掉，然后照样置位** ⇒ 本进程内**永不重试**，此后每次调用都 INSERT 失败
        ⇒ **账本零记录**。这正是本项目一直在治的那一族：**看起来在工作**。
      ⇒ 修法三条：① 先读 `PRAGMA table_info` 判断缺哪列（别用异常做流程控制）；
        ② 只把 `duplicate column` 当预期，**其余失败打到 stderr**（不静默）；
        ③ **确认列真的在之后才置位** —— 否则保持 False，下次调用**还会重试**。
    """
    import sys as _sys
    global _calls_cols_ready
    if _calls_cols_ready:
        return
    try:
        have = {r[1] for r in conn.execute("PRAGMA table_info(llm_calls)")}
    except Exception as e:              # 读不到表结构 ⇒ **不置位**，下次重试
        print(f"[llm_calls] 补列前置失败（读不到表结构）：{type(e).__name__}: {e}",
              file=_sys.stderr)
        return
    for col, coltype in _WANT_COLS.items():
        if col in have:
            continue
        try:
            conn.execute(f"ALTER TABLE llm_calls ADD COLUMN {col} {coltype}")
        except Exception as e:
            # ⚠ **不能一律 pass** ——「列已存在」是预期的，其余必须说出来
            if "duplicate column" not in str(e).lower():
                print(f"[llm_calls] 补列 {col} 失败：{type(e).__name__}: {e}", file=_sys.stderr)
    try:
        have2 = {r[1] for r in conn.execute("PRAGMA table_info(llm_calls)")}
    except Exception:
        have2 = set()
    if set(_WANT_COLS) <= have2:         # ⚠ **只有确认在，才置位**
        _calls_cols_ready = True


def _record_llm_call(client, payload, ok: bool, body=None, error=None,
                     task: Optional[str] = None) -> None:
    """把**每一次** LLM 调用落一条（成功/失败都落）。

    ⚠ 2026-10-01（账本 `A131`）：新增 `task` 形参 = **按次覆盖**。`None` ⇒ 退回
      `getattr(client, "task")`（= 原行为，逐字不变）。⭐ 动机：`task` 原**只**来自客户端构造
      ⇒ 一个**被多个任务共用**的客户端（🌰 `orchestrator.self.llm` 同时服务 think/复盘/周总结）
      只能报出其中一个归属，其余全是错的（⚠ 而且**看起来完全正常** —— 与 `orchestrator.py:310-313`
      记的「缓存键必须含 task」是同一类病）。⚠ 按次覆盖**只影响这一行的 `task` 列**，
      ⛔ 不参与 provider/model/成本任何决策（见 `chat()` docstring）。

    ⚠ **为什么成功也落**（2026-09-22 实测驱动）：我们观测到的线上失败是
      `JSONDecodeError: char 0`（**空响应**：HTTP 200、内容为空）——
      它**不会**走到 `_completion` 的 `raise` ⇒ 只挂在那里的记录会**恰好漏掉它**。
      ⇒ 故成功路径也记，并显式标出 `empty_content` 与 `finish_reason`（截断可见）。

    ⚠ **绝不允许影响调用本身**：全程 try/except；**失败写 stderr（不静默）**，
      但**绝不抛出** —— 一个监控不该把被监控的东西弄挂。
    """
    global _calls_ready
    try:
        import sqlite3
        msgs = payload.get("messages") or []
        prompt_chars = sum(len(str(m.get("content") or "")) for m in msgs)
        row = {"provider": getattr(client, "provider", ""), "model": getattr(client, "model", ""),
               "ok": 1 if ok else 0, "prompt_chars": prompt_chars,
               # 归属维度（审计用）；取不到就 None ⇒ 落 NULL。**不猜、不填默认值。**
               # ⚠ `task` 可由调用方按次覆盖（`chat(task=…)`）；⚠ `account` 无按次覆盖
               #   —— 它**只有**调用方知道，本笔不新增它的通路（⛔ 不扩大改动面）。
               "task": task if task is not None else getattr(client, "task", None),
               "account": getattr(client, "account", None),
               # ⭐ **来源维**（2026-10-10 · 账本 A131）—— 判别「这笔调用是【生产】还是【离线实验】」。
               #   ⚠ 取值 = 构造点显式给的 → 进程级默认（`set_default_origin`）→ `"unknown"`。
               #   ⛔ 默认**必须**是 `unknown`：一个**没被标注过**的进程**不许**被读成生产
               #     （否则「生产通路还活着吗」那道闸又会由实验流量替它点亮）。
               "origin": resolve_origin(client)}
        if ok and isinstance(body, dict):
            ch = (body.get("choices") or [{}])[0]
            _msg = (ch.get("message") or {})
            content = (_msg.get("content") or "")
            # ⚠⚠ 2026-10-20 订正（**实测驱动**，见 `docs/lifecycle-face-census-20261018.md`
            #   `§复核㉙`）：`finish_reason='tool_calls'` 时 `content` **本来就是 None**
            #   —— 载荷在 `message.tool_calls` 里，调用方拿到的是工具调用，**不是空响应**。
            #   ⛔ 旧写法把这种行也记 `empty_content=1` ⇒ 读侧（`check_pending` /
            #   `post_deploy_verify._c_ann_reasoning_starved` / `degenerate_llm_response_report`）
            #   把它当失败：实测近 7 天 11 行 `empty_content=1` 里 **5 行**是这种
            #   （全是生产 `account='portfolio_2'`、`ok=1`、`finish_reason='tool_calls'`）。
            #   ⚠ 那一侧只能把**新**行记对；**历史行仍是 1** ⇒ 三个读侧各自按
            #   `finish_reason IS NOT 'tool_calls'` 排除（⛔ 不靠回填改历史）。
            _has_tools = bool(_msg.get("tool_calls"))
            row.update(response_chars=len(content), finish_reason=str(ch.get("finish_reason") or ""),
                       empty_content=1 if (not content.strip() and not _has_tools) else 0,
                       usage_json=json.dumps(body.get("usage") or {}, ensure_ascii=False))
        else:
            row.update(error_type=type(error).__name__ if error else "",
                       error_msg=str(error)[:400] if error else "")
        # ⚠ `timeout=1` 是**故意小**的：这是**监控**，不是数据。
        #   若库被写者占着，**宁可少记一条也不要等** —— 大 timeout 会把等待塞进
        #   **LLM 调用路径里面**，正是今天修过的「长等待饿死写者」那一类
        #   （`work-style-long-txn-across-io-starves-writers`）。
        #   少记的后果只是「账本偏下界」，而它**本来就是下界**。
        db_path = calls_db_for(row.get("task"))
        if not db_path:
            return
        conn = sqlite3.connect(db_path, timeout=1)
        try:
            if not _calls_ready:
                conn.execute(_CALLS_DDL)
                _calls_ready = True
            _ensure_calls_columns(conn)          # ⚠ 在 `if` **外面** —— 老表补列见其 docstring
            conn.execute(
                "INSERT INTO llm_calls (ts,provider,model,ok,error_type,error_msg,prompt_chars,"
                "response_chars,finish_reason,empty_content,usage_json,task,account,origin) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), row.get("provider"), row.get("model"),
                 row["ok"], row.get("error_type"), row.get("error_msg"), row.get("prompt_chars"),
                 row.get("response_chars"), row.get("finish_reason"), row.get("empty_content"),
                 row.get("usage_json"), row.get("task"), row.get("account"), row.get("origin")))
            conn.commit()
        finally:
            conn.close()
    except Exception as e:                      # ⚠ 不静默，但**绝不抛出**
        import sys as _sys
        print(f"[llm_calls] 记录失败(不影响调用): {type(e).__name__}: {e}", file=_sys.stderr)


# ══════════════════════════════════════════════════════════════════════════════
# 结构化输出闸门（账本 A129 第 1 步 · 2026-10-06）
#
# 动机（实测，非推断）：本仓写生产库的结构化调用 = `announcement_parser`，今天走
#   云 `json_mode=True` → `json.loads(raw)` → `d.get("summary")`。⚠ 键名错时 `.get()`
#   返回 None ⇒ `str(None or "")` = **把空串写进生产库**，且**不报错**。
#
# ⚠ **一条把方案砸掉的实测**：逐个 provider 发 `response_format=json_schema`——
#   本仓**唯一能连上的云 = deepseek**，而它（两个模型）都回 **HTTP 400
#   `This response_format type is unavailable now`**；本地 ollama 则 **200 且真的执行**
#   （判据见 `docs/audit-20261005/deepseek-a129-v2-shape-20261006.md`）。
#   ⇒ ⭐ 所以「云端不支持 schema」这件事**必须**被表达成 `degraded`，
#     ⛔ 而**不能**表达成「不支持 ⇒ 拒绝写」——那会让公告解析**永远停止写库**。
#
# ⚠ **`additionalProperties: False` ⛔ 不进本闸门**（顾问 2026-10-06 Q2 逐字）：
#   「额外键 **忽略，不判失败**，只记 warning」—— 因为云走的是 `json_object`，
#   **没有**语法约束 ⇒ 多吐一个键是**正常**的，判失败会**误拒真正常应答** = 制造停机。
#   → 语法层的严格（`additionalProperties: False`）只允许出现在 `wire_schema`（发给
#     支持 schema 的 provider 时），⛔ 不出现在**校验闸门**这一侧。
# ══════════════════════════════════════════════════════════════════════════════

_SCHEMA_CAPABILITY_SEED: dict[tuple[str, str], str] = {
    # ⚠ 只当 **seed**（初值），不当真理：运行时观测会覆盖它。
    # ⚠ 按 (provider, model) 键 —— ⛔ 不按 provider 名（同名 provider 换模型即失效）。
    ("deepseek", "deepseek-flash"): "unsupported",
    ("deepseek", "deepseek-v4-pro"): "unsupported",
    ("ollama", "qwen2.5-3b-instruct"): "supported",
}
#: 能力判定缓存：key=(provider,model) → (verdict, expire_ts)
_SCHEMA_CAP_CACHE: dict[tuple[str, str], tuple[str, float]] = {}
_SCHEMA_CAP_TTL = {"supported": 7 * 86400, "unsupported": 3600, "unknown": 300}


def validate_structured(obj: Any, schema: dict, *, path: str = "$") -> list[str]:
    """按 JSON Schema 的**子集**校验 ``obj``；返回错误列表（空 = 通过）。

    ⚠ 严格度按顾问 2026-10-06 Q2 的档位表（这是**写库闸门**，不是 wire 约束）：

    | 维度 | 档位 |
    |---|---|
    | required | 严格，缺一即失败 |
    | type | 严格，但 `importance: 3.0` 这类**无损整数化**放行 |
    | enum | 严格，先 strip |
    | range(min/max) | 严格 |
    | 空串 | **拒绝**（`summary=""` 视为失败） |
    | null | 必需字段为 null ⇒ **拒绝** |
    | 键序 | 忽略 |
    | **额外键** | **忽略，只记 warning**（⛔ 不判失败 —— 见上方大注） |

    ⛔ 不认识的 JSON Schema 关键字 ⇒ **报错**（不静默放行）——
    否则「我声明了 schema、校验器却看不懂那个关键字」会变成一个**看起来通过**的洞。
    """
    errs: list[str] = []
    unknown = set(schema) - _SCHEMA_GATE_KEYS
    if unknown:
        return [f"{path}: schema 含本闸门不认识的关键字 {sorted(unknown)}（⛔ 拒绝静默放行）"]

    t = schema.get("type")
    if t is not None:
        if t not in _TYPE_MAP:
            return [f"{path}: schema 里的 type={t!r} 不认识"]
        if obj is None:
            errs.append(f"{path}: 期望 {t} 实得 null")
        elif isinstance(obj, bool) and t in ("number", "integer"):
            errs.append(f"{path}: 期望 {t} 实得 bool")
        elif t == "integer" and isinstance(obj, float) and float(obj).is_integer():
            pass                                   # 无损整数化放行（顾问 Q2）
        elif not isinstance(obj, _TYPE_MAP[t]):
            errs.append(f"{path}: 期望 {t} 实得 {type(obj).__name__}")

    if "enum" in schema and not (isinstance(obj, str) and obj.strip() in schema["enum"]):
        errs.append(f"{path}: 值 {obj!r} 不在 enum {schema['enum']!r}")

    if isinstance(obj, (int, float)) and not isinstance(obj, bool):
        if "minimum" in schema and obj < schema["minimum"]:
            errs.append(f"{path}: {obj!r} < minimum {schema['minimum']!r}")
        if "maximum" in schema and obj > schema["maximum"]:
            errs.append(f"{path}: {obj!r} > maximum {schema['maximum']!r}")

    if isinstance(obj, dict):
        for k in schema.get("required", []) or []:
            if k not in obj:
                errs.append(f"{path}: 缺必填键 {k!r}")
            elif k in schema.get("properties", {}) and schema["properties"][k].get("type") == "string":
                if not isinstance(obj[k], str) or not obj[k].strip():
                    errs.append(f"{path}.{k}: 字符串为空 ⇒ 拒绝（顾问 Q2「空串拒绝」）")
        for k, sub in (schema.get("properties") or {}).items():
            if k in obj and obj[k] is not None:
                errs.extend(validate_structured(obj[k], sub, path=f"{path}.{k}"))
        if "additionalProperties" in schema:
            ap = schema["additionalProperties"]
            if ap is False:
                extra = sorted(set(obj) - set(schema.get("properties") or {}))
                if extra:
                    errs.append(f"{path}: 多出未声明的键 {extra}")
            elif ap is not True:
                errs.append(f"{path}: additionalProperties={ap!r} 这种形式本闸门未实现"
                            f"（⛔ 拒绝静默放行）")
    elif isinstance(obj, list) and "items" in schema:
        for i, v in enumerate(obj):
            errs.extend(validate_structured(v, schema["items"], path=f"{path}[{i}]"))
    return errs


_SCHEMA_GATE_KEYS = frozenset({"type", "properties", "required", "enum", "items",
                               "description", "minimum", "maximum", "additionalProperties"})
_TYPE_MAP = {"string": str, "number": (int, float), "integer": int,
             "boolean": bool, "array": list, "object": dict, "null": type(None)}


def schema_hash(schema: dict) -> str:
    """稳定的 schema 指纹（排序键 ⇒ 同一 schema 换书写顺序**不换**指纹）。"""
    import hashlib
    canon = json.dumps(schema, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(canon.encode("utf-8")).hexdigest()[:16]


def normalize_structured(obj: Any, schema: dict) -> Any:
    """写库前的归一：**只取 schema 白名单字段** + 去首尾空白 + 无损整数化。

    ⚠ 顾问 Q2 逐字：「额外键 … 只取白名单字段」—— 所以模型多吐的键**不进库**。
    ⚠ 它**只做形状归一，⛔ 不做校验**；调用前必须先过 `validate_structured`。
    """
    props = schema.get("properties") or {}
    if isinstance(obj, dict) and props:
        out: dict[str, Any] = {}
        for k, sub in props.items():
            if k not in obj or obj[k] is None:
                continue
            v = obj[k]
            if isinstance(v, str):
                v = v.strip()
            if sub.get("type") == "integer" and isinstance(v, float) and float(v).is_integer():
                v = int(v)
            out[k] = v
        return out
    if isinstance(obj, list) and "items" in schema:
        return [normalize_structured(v, schema["items"]) for v in obj]
    return obj


class LLMClient:
    """Unified LLM client for DeepSeek, Qwen, GLM, OpenAI, and Ollama.

    All providers are called through an OpenAI-compatible ``/chat/completions``
    endpoint, so switching providers only changes the base URL, model name, and
    API key.

    Parameters
    ----------
    provider:
        One of ``deepseek``, ``deepseek-reasoner``, ``qwen``, ``qwen-plus``,
        ``qwen-max``, ``glm``, ``openai``, or ``ollama``.
    model:
        Override the default model for the chosen provider.
    api_key:
        API key string.  If *None*, read from the environment variable
        associated with *provider* (e.g. ``DEEPSEEK_API_KEY``).
    api_base:
        Override the provider's default base URL.
    temperature:
        Sampling temperature (0.0 – 2.0).  Default 0.3 for financial use.
    max_tokens:
        Maximum completion tokens.  Default 4096.
    timeout:
        Request timeout in seconds.
    """

    _DEFAULT_RETRIES = 3
    _BACKOFF_BASE = 1.0  # seconds, doubles each attempt

    def __init__(
        self,
        provider: str = "deepseek",
        model: Optional[str] = None,
        api_key: Optional[str] = None,
        api_base: Optional[str] = None,
        temperature: float = 0.3,
        max_tokens: int = 4096,
        timeout: int = 60,
        task: Optional[str] = None,
        account: Optional[str] = None,
        origin: Optional[str] = None,
    ) -> None:
        # Ensure .env is loaded once (module-level init)
        _ensure_dotenv_loaded()

        if provider not in PROVIDERS:
            raise ValueError(
                f"Unknown provider '{provider}'. "
                f"Available: {list(PROVIDERS.keys())}"
            )
        cfg = PROVIDERS[provider]

        self.provider = provider
        # ⚠ 归属维度：**只用于审计**，不参与任何调用决策（2026-09-23 加）。
        #   调用方若知道自己的任务/账户就传；不知道就留 None —— **NULL 是诚实，不是错误**。
        self.task = task
        self.account = account
        # ⭐ **来源维**（2026-10-10 · 账本 A131）—— `production` / `experiment` / `unknown`。
        #   ⚠ 这里**故意不**在构造时解析默认值：留 `None` ⇒ 由 `_record_llm_call` 在**写入那一刻**
        #     去读**进程级**的 `_ORIGIN_DEFAULT`。⭐ 好处：生产入口先建了几个客户端、
        #     之后才调 `set_default_origin("production")` —— 那些客户端**照样**被标成生产
        #     （⛔ 而不是被"建早了"钉死在 unknown 上）。
        #   ⛔ 显式传了才生效；**传 `None` = 「我说不清」** ⇒ 落 `unknown`（诚实）。
        self.origin = origin
        self.model = model or cfg["model"]
        self.api_base = (api_base or cfg["api_base"]).rstrip("/")
        self.temperature = temperature
        self.max_tokens = max_tokens
        self.timeout = timeout

        # Resolve API key —— **只认这个 provider 自己的 `env_key`，不做跨 provider 兜底。**
        #
        # ⚠⚠ 2026-09-21 删掉了一段「兜底」代码，理由是它是**凭据外发陷阱**：
        #   原实现（本文件 :233-239）在 provider 自己的 key 缺失时，会去取
        #   `OPENAI_API_KEY` / `LLM_API_KEY` —— **但 `api_base` 仍是该 provider 的端点**。
        #   本机实测：`.env` 里 `DASHSCOPE_API_KEY` 是 0 行、而 `OPENAI_API_KEY` **存在**，
        #   且 `PROVIDERS["qwen"]["api_base"]` = `https://dashscope.aliyuncs.com/...`
        #   ⇒ 一旦有人按 `config/default.yaml:122` 的 `QWEN_API_KEY` 去"对齐名字"（最自然的修法），
        #     **真 OpenAI key 会被当作 Bearer 发往阿里云。**
        #   当前没引爆，只因 `llm_router.route_model()`（`llm_router.py:64`）把 qwen 短路成 deepseek
        #   —— **保险丝只有一行**。
        #
        # ⇒ 判据：**凭据与端点必须同源。** 一个 provider 拿不到自己的 key ⇒
        #   **显式失败（api_key=None，调用时报错）**，而不是去拿别家的。
        #   用户 2026-09-21 明确：「先不需要 OpenAI key 兜底，一个主 LLM 就行」。
        #
        # ⚠ 影响面已实测：`deepseek`/`openai` 各自都有 `env_key` ⇒ 走不到原兜底；
        #   `qwen` 从未被真正构造（`route_model` 短路）；`ollama` 本就被排除。
        #   ⇒ **删掉它不会让任何一条现有可用路径失效。**
        self.api_key: Optional[str] = api_key
        if self.api_key is None and cfg["env_key"]:
            self.api_key = os.getenv(cfg["env_key"])
        if self.api_key is None and provider != "ollama":
            logger.warning(
                "LLM provider %r 缺 %s —— 不再回退到其它 provider 的 key（凭据与端点必须同源）。"
                "该 client 将无凭据，调用会失败。", provider, cfg["env_key"])

        self._session = requests.Session()
        self._session.headers.update({"Content-Type": "application/json"})
        if self.api_key:
            self._session.headers.update({"Authorization": f"Bearer {self.api_key}"})

        # DeepSeek 上下文缓存命中统计(命中价是未命中的约 1/10)
        self._cache_hit_tokens = 0
        self.last_usage: dict = {}      # 见下方 usage 读取处：供 eval 算成本用
        self._cache_miss_tokens = 0

    def close(self):
        """Close the underlying HTTP session to prevent connection leaks."""
        if hasattr(self, '_session') and self._session:
            try:
                self._session.close()
            except Exception:
                pass

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()

    # NOTE: no __del__ — Python finalizers are unreliable and can mask resource
    # issues. Callers MUST explicitly call close() or use the context manager.

    # ── Public API ────────────────────────────────────────────────────────

    def cache_stats(self) -> dict:
        """返回 DeepSeek 上下文缓存命中统计。"""
        total = self._cache_hit_tokens + self._cache_miss_tokens
        hit_rate = round(self._cache_hit_tokens / total, 3) if total > 0 else 0.0
        return {
            "hit_tokens": self._cache_hit_tokens,
            "miss_tokens": self._cache_miss_tokens,
            "hit_rate": hit_rate,
        }

    def _completion(self, payload: dict[str, Any], task: Optional[str] = None) -> dict:
        """POST /chat/completions with retry; return the raw response body.

        Shared by chat() and chat_with_tools() — retry/backoff/cache-statistics
        live here so both entry points behave identically.

        *task*: 本**次**调用的归属名（审计用），随 `_record_llm_call` 落 `llm_calls.task`。
        ⚠ 默认 `None` ⇒ `_record_llm_call` 回退到客户端自身的 `task`。
        """
        url = f"{self.api_base}/chat/completions"
        last_error: Optional[Exception] = None
        for attempt in range(1, self._DEFAULT_RETRIES + 1):
            try:
                resp = self._session.post(url, json=payload, timeout=self.timeout)
                resp.raise_for_status()
                body = resp.json()
                # 统计缓存命中(DeepSeek 上下文缓存, 命中价约未命中的 1/10)
                try:
                    usage = body.get("usage") or {}
                    self._cache_hit_tokens += usage.get("prompt_cache_hit_tokens", 0) or 0
                    self._cache_miss_tokens += usage.get("prompt_cache_miss_tokens", 0) or 0
                    # ⚠ 2026-09-21 加：**把这一次的原始 usage 存下来**。
                    #   动机：L1 立案文档要求「准确率 / **成本** / **延迟** 三元组」（`:103`），
                    #   而原实现只累计缓存命中、**不保留总 token** ⇒ 成本算不出来。
                    #   ⇒ 纯**只读地存一份**，不改任何请求/重试/返回行为；
                    #     调用方（如 `evals/run.py --live`）据此算成本。
                    self.last_usage = usage if isinstance(usage, dict) else {}
                except Exception:
                    pass
                # ⚠ 2026-09-22 加：**每一次调用都落一条**（成功也落）。
                #   动机（实测）：线上 LLM 失败**零持久化** ——
                #     `llm_call_log` 只存 thinking/reasoning/recommendations，**无 prompt、无原始回复**；
                #     `agent_memories.outcome` 里**没有「LLM 错」这一类**；`setup_logging` 从不传 log_file
                #     ⇒ `web_server.out/err.log` 都是 0 字节。
                #   ⚠ **只记失败是不够的**：我们实际观测到的失败是
                #     `JSONDecodeError: char 0`（**空响应**，HTTP 200、内容为空）——
                #     它**不会**走到 `_completion` 的 `raise` ⇒ 只挂在那里的记录会**恰好漏掉它**。
                #   ⇒ 故在**成功路径**也记，并带上 `finish_reason` 与「内容是否为空」。
                _record_llm_call(self, payload, ok=True, body=body, task=task)
                choices = body.get("choices", [])
                if not choices:
                    raise KeyError("empty choices array in LLM response")
                return body
            except requests.exceptions.Timeout as exc:
                last_error = exc
            except requests.exceptions.HTTPError as exc:
                status = exc.response.status_code if exc.response is not None else 0
                # Do not retry client errors except 429 (rate-limit)
                if 400 <= status < 500 and status != 429:
                    raise RuntimeError(
                        f"LLM request failed with HTTP {status}: {exc}"
                    ) from exc
                last_error = exc
            except (requests.exceptions.ConnectionError, requests.exceptions.RequestException) as exc:
                last_error = exc
            except (KeyError, IndexError) as exc:
                raise RuntimeError(
                    f"Unexpected response structure from {self.provider}: {exc}"
                ) from exc

            if attempt < self._DEFAULT_RETRIES:
                wait = self._BACKOFF_BASE * (2 ** (attempt - 1))
                time.sleep(wait)

        _record_llm_call(self, payload, ok=False, error=last_error, task=task)
        raise RuntimeError(
            f"LLM request failed after {self._DEFAULT_RETRIES} attempts. "
            f"Last error: {last_error}"
        )

    def chat(
        self,
        prompt: str,
        system: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        json_mode: bool = False,
        task: Optional[str] = None,
    ) -> str:
        """Send a chat-completion request with automatic retry.

        Parameters
        ----------
        prompt:
            The user message text.
        system:
            Optional system-level instruction.
        temperature:
            Per-request override for sampling temperature.
        max_tokens:
            Per-request override for max completion tokens.
        json_mode:
            If *True*, request that the model return a JSON object
            (sets ``response_format={"type": "json_object"}``).
        task:
            Per-**call** attribution for the `llm_calls.task` audit column
            (账本 `A131`).  ``None`` ⇒ fall back to the client's own ``task``
            (exactly the pre-2026-10-01 behaviour).

            ⚠⚠ **它只影响那一行的 `task` 列** —— 已经构造好的客户端**不会**因此换
            provider/model，⛔ 也不改成本（`is_deepseek_peak` 的 ×2 与 `PRICING` 都
            只看 `self.provider`/`self.model`）。⭐ 模型选择发生在**构造**时
            （`LLMClient(provider=route_model(task), task=task)`，见 `llm_router`）
            ⇒ 「按次传 `task=`」与「构造时传 `task=`」**不是同一件事**：
            前者补归属，后者（配合 `route_model`）才改路由。
            ⚠ 所以本参数**不会**造成「输出质量变更」，可以安全地补在既有调用点上。

        Returns
        -------
        str
            The model's text response.

        Raises
        ------
        RuntimeError
            After all retry attempts are exhausted.
        """
        messages: list[dict[str, str]] = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})

        payload: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature if temperature is not None else self.temperature,
            "max_tokens": max_tokens if max_tokens is not None else self.max_tokens,
        }
        if json_mode:
            payload["response_format"] = {"type": "json_object"}

        body = self._completion(payload, task=task if task is not None else self.task)
        return body["choices"][0]["message"]["content"]

    # ── 结构化输出（账本 A129 第 1 步 · 2026-10-06）──────────────────────────
    # ⚠ 为什么是**新方法**而不是给 `chat()` 加形参（顾问裁决形状 B）：
    #   `chat()` 是 20+ 调用点的公共入口，加一个「有时给 schema、有时不给」的形参
    #   会把「provider 到底执行了 schema 没有」这一事实**藏进默认值**里。
    #   ⚠ 更坏的形状是把它塞进更下层（构造 payload 处）：上层以为「我给了 schema ⇒
    #   键名/枚举被保证」，而下层遇 provider 不支持时静默降级 ⇒ 调用方 `.get()` 全 None
    #   ⇒ **静默写空**，且**错得最晚**。

    def _schema_capability(self) -> str:
        """`"supported" | "unsupported" | "unknown"`（缓存 → seed → 一次廉价探测）。

        ⚠ 探测**绝不**把 429/5xx/超时/网络不可达读成 `unsupported`
        （顾问 Q1：那会「把一次抖动放大成长期降级」）。
        """
        key = (self.provider, self.model)
        now = time.time()
        hit = _SCHEMA_CAP_CACHE.get(key)
        if hit and hit[1] > now:
            return hit[0]
        seed = _SCHEMA_CAPABILITY_SEED.get(key)
        verdict = seed if seed else self._probe_schema_support()
        _SCHEMA_CAP_CACHE[key] = (verdict, now + _SCHEMA_CAP_TTL[verdict])
        return verdict

    def _probe_schema_support(self) -> str:
        """极小探测包（`max_tokens=1`）—— ⛔ 不拿生产请求当探测包（顾问 Q1）。"""
        payload = {"model": self.model, "max_tokens": 1,
                   "messages": [{"role": "user", "content": "ok"}],
                   "response_format": {"type": "json_schema", "json_schema": {
                       "name": "probe", "strict": True,
                       "schema": {"type": "object", "properties": {"a": {"type": "string"}},
                                  "required": ["a"]}}}}
        try:
            r = self._session.post(f"{self.api_base}/chat/completions",
                                   json=payload, timeout=min(30, self.timeout))
        except Exception:
            return "unknown"                       # 网络抖动 ≠ 不支持
        if r.status_code == 200:
            return "supported"
        if r.status_code == 400:
            low = (r.text or "").lower()
            if "response_format" in low and any(w in low for w in
                                                ("unavailable", "unsupported", "not support")):
                return "unsupported"
        return "unknown"                           # 401/403/404/429/5xx 一律 unknown

    def chat_structured(
        self,
        prompt: str,
        schema: dict,
        *,
        schema_name: str = "response",
        wire_schema: Optional[dict] = None,
        system: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        task: Optional[str] = None,
        retry: int = 1,
        fallback: str = "return",
    ) -> dict:
        """要一次**结构化**输出，返回带校验结论的**信封**（⛔ 不返回裸字符串）。

        ⚠ 调用方**必须**看 `schema_valid`（`ok`），⛔ **不能**再 `.get()` ——
        那正是本方法要杀掉的那条「键名错 ⇒ 写空串 ⇒ 不报错」的路。

        参数
        ----
        schema:
            **闸门 schema**（本地校验用）。⚠ **⛔ 不要**放 `additionalProperties: False`
            —— 额外键只记 warning（顾问 Q2；云走 `json_object`，多吐键是正常的）。
        wire_schema:
            可选；发给**支持** `json_schema` 的 provider 的**线格**（可以更严，
            例如含 `additionalProperties: False`）。`None` ⇒ 用 `schema`。
        retry:
            仅对 **schema 类**失败（parse/missing/enum/range/type）额外重试的次数。
            传输层失败由 `_completion` 自己的 3 次重试管，⛔ 不计入这里（顾问 Q2）。
        fallback:
            `"return"` —— 校验仍失败 ⇒ 返回 `ok=False` 的信封（**写库调用点用这个**：
                          逐条拒绝写、批次继续）。
            `"raise"`  —— 校验仍失败 ⇒ 抛 `RuntimeError`。

        返回信封（逐字含义见 `docs/audit-20261005/deepseek-a129-v2-shape-20261006.md`）::

            {raw, parsed, ok, schema_valid, errors, degraded, provider, model,
             requested_mode, actual_mode, capability, attempts, schema_hash, trace_id}

        `degraded=True` 当且仅当**拿到了内容**、但**没拿到调用方请求的完整结构化保证**：
        ① 请求 `json_schema` 而实际 `actual_mode != json_schema`；② capability 非
        `supported` 导致的**主动降级**；③ 首次校验失败、重试后成功（`attempts > 1`）；
        ④ `schema_valid=False` 且按策略接受（`fallback != "raise"`，仅非写库路径）。
        """
        import uuid
        messages: list[dict[str, str]] = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})

        cap = self._schema_capability()
        requested_mode = "json_schema"
        actual_mode = "json_schema" if cap == "supported" else "json_object"
        wire = wire_schema if wire_schema is not None else schema

        attempts = 0
        last_raw = ""
        last_parsed: Any = None
        last_errors: list[str] = ["未发起调用"]
        last_exc: Optional[Exception] = None

        for _ in range(max(1, 1 + int(retry))):
            attempts += 1
            payload: dict[str, Any] = {
                "model": self.model, "messages": messages,
                "temperature": temperature if temperature is not None else self.temperature,
                "max_tokens": max_tokens if max_tokens is not None else self.max_tokens,
            }
            if actual_mode == "json_schema":
                payload["response_format"] = {"type": "json_schema", "json_schema": {
                    "name": schema_name, "strict": True, "schema": wire}}
            else:
                payload["response_format"] = {"type": "json_object"}
            try:
                body = self._completion(payload, task=task if task is not None else self.task)
            except RuntimeError as exc:            # 传输层（已在其内部重试 3 次）
                last_exc = exc
                break
            last_raw = body["choices"][0]["message"].get("content") or ""
            try:
                last_parsed = json.loads(last_raw)
                last_errors = validate_structured(last_parsed, schema)
            except Exception as e:
                last_parsed = None
                last_errors = [f"parse_error: {type(e).__name__}: {e}"]
            if not last_errors:
                break

        if last_exc is not None:                   # ⛔ 不把传输失败伪装成「校验失败」
            raise last_exc

        ok = bool(last_parsed is not None and not last_errors)
        guarantee_lost = (requested_mode == "json_schema"
                          and (actual_mode != "json_schema" or cap != "supported"))
        degraded = bool((ok and (guarantee_lost or attempts > 1))
                        or (not ok and fallback != "raise"))
        env = {
            "raw": last_raw, "parsed": last_parsed, "ok": ok, "schema_valid": ok,
            "errors": last_errors, "degraded": degraded,
            "provider": self.provider, "model": self.model,
            "requested_mode": requested_mode, "actual_mode": actual_mode,
            "capability": cap, "attempts": attempts,
            "schema_hash": schema_hash(schema), "trace_id": uuid.uuid4().hex[:12],
        }
        if not ok and fallback == "raise":
            raise RuntimeError(
                f"chat_structured: 结构化校验失败 after {attempts} attempts: {last_errors}")
        return env

    def chat_with_tools(
        self,
        messages: list[dict],
        tools: Optional[list[dict]] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        task: Optional[str] = None,
    ) -> dict:
        """Send messages with function-calling tools; return normalized assistant message.

        *messages* is a full OpenAI-format list (system/user/assistant/tool). When
        *tools* is non-empty the payload requests tool use (``tool_choice="auto"``).

        *task*: 与 `chat()` 同义的**按次**归属（审计用）。⚠ 2026-10-01（账本 `A131`）
        补这个形参的理由：`chat_with_tools` 是**第二个 LLM 入口**，⭐ 而全仓（实测）
        `orchestrator.py:1086/:1119` 正在`self.llm.chat_with_tools(…)` 上调用 ——
        那个客户端**没有** `task=` ⇒ ⛔ 不走这条路补，归属面就**只修了一半**
        （[[work-style-fix-class-then-regrep]]）。

        Returns:
            {"role": "assistant", "content": str|None,
             "tool_calls": [{"id", "name", "arguments"(dict)}]}
        """
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature if temperature is not None else self.temperature,
            "max_tokens": max_tokens if max_tokens is not None else self.max_tokens,
        }
        if tools:
            payload["tools"] = tools
            payload["tool_choice"] = "auto"

        body = self._completion(payload, task=task if task is not None else self.task)
        message = body["choices"][0]["message"]
        tool_calls: list[dict] = []
        for tc in message.get("tool_calls") or []:
            fn = tc.get("function") or {}
            name = fn.get("name", "")
            args_raw = fn.get("arguments", "{}") or "{}"
            try:
                args = json.loads(args_raw) if isinstance(args_raw, str) else args_raw
            except (json.JSONDecodeError, TypeError):
                args = {}
            if not isinstance(args, dict):
                args = {}
            tool_calls.append({"id": tc.get("id", ""), "name": name, "arguments": args})
        return {
            "role": "assistant",
            "content": message.get("content"),
            "tool_calls": tool_calls,
        }

    def chat_with_context(
        self,
        system_prompt: str,
        user_prompt: str,
        context_data: Optional[dict[str, Any]] = None,
        task: Optional[str] = None,
    ) -> str:
        """Chat with structured context appended to the user prompt.

        *context_data* is formatted as a Markdown code fence containing JSON
        and placed before *user_prompt*.  This keeps the conversational
        interface clean while giving the model rich structured input.

        *task*: 原样转发给 `chat()`（审计归属，见那里的说明）；⛔ 不在这里落任何默认值
        —— 让「归属缺失」在源码层面**看得见**（`tests/test_llm_chat_call_sites_pass_task.py` 守它）。
        """
        parts: list[str] = []
        if context_data:
            parts.append("```json")
            parts.append(json.dumps(context_data, ensure_ascii=False, indent=2))
            parts.append("```")
            parts.append("")
        parts.append(user_prompt)

        full_prompt = "\n".join(parts)
        return self.chat(prompt=full_prompt, system=system_prompt, task=task)

    def count_tokens(self, text: str) -> int:
        """Estimate token count with a heuristic biased toward Chinese.

        * Chinese / CJK characters are counted as 1 char per ~2 tokens.
        * ASCII / Latin characters are counted as 1 char per ~4 tokens.
        * Digits and punctuation contribute ~1 token per character.

        This is a rough approximation; for billing-critical code use a
        proper tokeniser (e.g. ``tiktoken``).
        """
        if not text:
            return 0

        cjk_ranges = [
            (0x4E00, 0x9FFF),
            (0x3400, 0x4DBF),
            (0x20000, 0x2A6DF),
            (0xF900, 0xFAFF),
            (0x2F800, 0x2FA1F),
        ]

        cjk_count = 0
        ascii_count = 0
        other_count = 0

        for ch in text:
            cp = ord(ch)
            is_cjk = any(lo <= cp <= hi for lo, hi in cjk_ranges)
            if is_cjk:
                cjk_count += 1
            elif 0x20 <= cp <= 0x7E:
                ascii_count += 1
            else:
                other_count += 1

        # Heuristic: CJK ~2 chars/token, ASCII ~4 chars/token, rest ~1 char/token
        est = (cjk_count / 2.0) + (ascii_count / 4.0) + other_count
        return max(1, int(round(est)))

    def get_cost(self, input_tokens: int, output_tokens: int) -> float:
        """Estimate API cost (CNY) based on provider pricing.

        Returns 0.0 for providers without pricing data (e.g. local Ollama).
        """
        model_name = self.model.lower()
        # Try exact match first, then partial
        prices = PRICING.get(model_name) or PRICING.get(self.provider)
        if prices is None:
            # Walk the pricing table for a key contained in model_name
            for pm, (pi, po) in PRICING.items():
                if pm in model_name:
                    prices = (pi, po)
                    break

        if prices is None:
            # ⚠⚠ 2026-09-26（账本 `A60`）：这里原来**裸 `return 0.0`** —— ⚠ 而 0.0 有两个意思：
            #   ① 「这个 provider 本来就没有价」（⭐ docstring 举的例子：本地 Ollama）✅
            #   ② 「有价但**我没查到**」（⚠ 改名/改键不同步、或键拼错）⚠ ⇒ **静默零成本**
            # ⭐ 这两件事**必须可分辨**（本仓最忌把判不了写成结论）⇒ 只在「**本该有价**」时出声。
            #   ⚠ 判据：本地/自建 provider 不出声；**云端 provider 查不到价 = 出声**。
            if self.provider not in _LOCAL_PROVIDERS:
                logger.warning(
                    "成本查不到价（⚠ 会记成 0.0，不是「免费」）：provider=%r model=%r "
                    "⇒ 检查 PROVIDERS[...]['model'] 与 PRICING 的键是否同名",
                    self.provider, self.model)
            return 0.0

        input_price, output_price = prices
        cost = (input_tokens / 1_000_000) * input_price + (
            output_tokens / 1_000_000
        ) * output_price
        # DeepSeek 峰谷价: 高峰时段成本 ×2 (见 is_deepseek_peak)
        if self.provider in ("deepseek", "deepseek-reasoner") and is_deepseek_peak():
            cost *= 2.0
        return round(cost, 6)

    def __repr__(self) -> str:
        return (
            f"LLMClient(provider={self.provider!r}, model={self.model!r}, "
            f"api_base={self.api_base!r})"
        )
