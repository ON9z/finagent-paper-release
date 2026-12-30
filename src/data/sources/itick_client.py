# -*- coding: utf-8 -*-
"""itick 全球行情 REST 客户端(免费套餐, 5次/分限速)。

背景: itick 是 FinAgent 覆盖**海外宏观/贵金属/外汇/全球指数**真空域的唯一免费源
(港美股/外汇/贵金属/加密, 现有源不覆盖)。本客户端只做取数, 不含落库。

契约(2026-09-16 实测确认, 别凭注释/记忆):
  - base: {ITICK_BASE_URL}/{product}  product ∈ stock/forex/indices/crypto/future/fund
  - 鉴权: header `token: <ITICK_TOKEN>` + `accept: application/json`
  - 单数 kline : GET /{product}/kline?region=&code=&kType=&limit=&et=  → **尊重 et**, 能翻历史
  - 批量 klines: GET /{product}/klines?region=&codes=&kType=&limit=&et= → **et 被忽略**, 只回最新 ≤10 根
  - symbol/list : GET /symbol/list?type=&region=&code= (标的产品目录)
  - kType: 8=日K 9=周K 10=月K
  - 响应: {"code":0,"data":{"<code>":[{t,o,h,l,c,v,tu},...]}}  t=毫秒时间戳(UTC), 升序
  - 坑: Free 套餐 limit 硬顶 10 根/请求; 翻历史必须用**单数** kline + et 向前翻页。

限速: REST 5次/分 → 每次调用间隔 ≥ 15s(4次/分留余量)。模块级节流 + 429 退避重试。
观察层 record-only, 不写账本/不 place_order。
"""

from __future__ import annotations

import json
import os
import threading
import time
import urllib.request
from typing import Iterator, Optional

KTYPE_DAY = 8
KTYPE_WEEK = 9
KTYPE_MONTH = 10

_MIN_INTERVAL = 15.0  # 5次/分 = 12s; 用 15s(=4次/分)留 3s 余量, 防固定窗口边界误触 429

_token: Optional[str] = None
_base: Optional[str] = None
_lock = threading.Lock()
_last_call = 0.0


def _load_env() -> dict[str, str]:
    # 2026-11-05（`W10`）：凭据已**移出仓库** ⇒ 从 `env_boot.secrets_dir()` 读，
    #   ⛔ 不再读仓根 `.env` / 硬编码路径（那两条在切割后都不存在，而本函数的失败形状是**抛异常**，
    #   所以它只会「响亮地坏」，⛔ 不会静默降级 —— 但仍应指向新位置）。
    from src.utils.env_boot import secrets_dir

    env: dict[str, str] = {}
    d = secrets_dir()
    # 顺序 = 优先级：先 `.env`、后 `.env.local`（后者覆盖），与 `env_boot` 一致
    for p in (os.path.join(d, ".env"), os.path.join(d, ".env.local")):
        if not os.path.exists(p):
            continue
        for line in open(p, encoding="utf-8"):
            line = line.strip()
            if "=" in line and not line.startswith("#"):
                k, v = line.split("=", 1)
                env[k] = v
    return env


def _cfg() -> tuple[str, str]:
    """惰性加载 (token, base_url), 缓存到模块级。token 不打印。"""
    global _token, _base
    if _token is None:
        env = _load_env()
        _token = env.get("ITICK_TOKEN", "").strip()
        _base = env.get("ITICK_BASE_URL", "https://api-free.itick.org").strip().rstrip("/")
        if not _token:
            raise RuntimeError("缺少 ITICK_TOKEN(见 .env)。")
    return _token, _base


def _throttle() -> None:
    global _last_call
    with _lock:
        wait = _MIN_INTERVAL - (time.time() - _last_call)
        if wait > 0:
            time.sleep(wait)
        _last_call = time.time()


def _call(url: str, retries: int = 3) -> dict:
    """带 429 退避的 GET。429(限速)时等 65s(1 个限速窗口)重试, 不立即放弃。

    免费套餐 REST 5次/分; 即使 15s 节流, 固定窗口边界/残留额度仍可能偶发 429。
    """
    token, _ = _cfg()
    for attempt in range(retries + 1):
        _throttle()
        req = urllib.request.Request(
            url, headers={"token": token, "accept": "application/json"}
        )
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            if e.code == 429 and attempt < retries:
                time.sleep(65)  # 等 1 个限速窗口重置后再试
                continue
            raise


def _bars(resp: dict, code: str) -> list[dict]:
    """从响应里抽 {code} 的 bar 列表, 兼容 data 为 dict/list 两种形态。"""
    if resp.get("code") != 0:
        raise RuntimeError(f"itick code={resp.get('code')} msg={resp.get('msg')}")
    data = resp.get("data") or {}
    if isinstance(data, list):
        return data
    bars = data.get(code)
    if bars is None and data:
        bars = next(iter(data.values()))
    return bars or []


def kline(product: str, region: str, code: str, ktype: int = KTYPE_DAY,
          limit: int = 10, et: Optional[int] = None) -> list[dict]:
    """单数 kline: 拉单个标的, **尊重 et**(能翻历史)。返回升序 bar 列表 [{t,o,h,l,c,v,tu}]。"""
    token, base = _cfg()
    url = f"{base}/{product}/kline?region={region}&code={code}&kType={ktype}&limit={limit}"
    if et is not None:
        url += f"&et={et}"
    return _bars(_call(url), code)


def klines(product: str, region: str, codes: list[str], ktype: int = KTYPE_DAY,
           limit: int = 10) -> dict[str, list[dict]]:
    """批量 klines: 一次拉多标的**最新** ≤10 根(忽略 et)。返回 {code: bars}。

    用途: 每日增量快照(9 标的一次调用取齐最新, 不翻历史)。
    """
    _, base = _cfg()
    url = (f"{base}/{product}/klines?region={region}&codes={','.join(codes)}"
           f"&kType={ktype}&limit={limit}")
    resp = _call(url)
    if resp.get("code") != 0:
        raise RuntimeError(f"itick klines code={resp.get('code')} msg={resp.get('msg')}")
    return resp.get("data") or {}


def symbol_list(product: str, region: str = "", code: str = "") -> list[dict]:
    """标的产品目录: GET /symbol/list?type=&[region=&][code=&]。

    ⚠ 09-17 修 #126: 原来**无条件**拼 `&region=&code=`, 而服务端在 region 为空串时
    **返回 0 行**(不是报错, 是静默空)。实测: `?type=indices` → 177 条;
    `?type=indices&region=&code=` → **0 条**。故本函数的「列目录」能力一直是坏的
    —— 它会让人以为 itick 没有标的可拉(实际 indices 177 / forex 330 / stock 57526)。
    修法: 空参**根本不拼**, 而不是拼成空值。
    """
    _, base = _cfg()
    url = f"{base}/symbol/list?type={product}"
    if region:
        url += f"&region={region}"
    if code:
        url += f"&code={code}"
    resp = _call(url)
    if resp.get("code") != 0:
        raise RuntimeError(f"itick symbol/list code={resp.get('code')} msg={resp.get('msg')}")
    data = resp.get("data") or []
    return data if isinstance(data, list) else []


def history(product: str, region: str, code: str, ktype: int = KTYPE_DAY,
            start_ms: Optional[int] = None, max_calls: Optional[int] = None,
            et: Optional[int] = None) -> Iterator[list[dict]]:
    """流式翻单个标的全历史(单数 kline + et 向前翻页到空)。

    逐页 yield(每页 ≤10 根, 页内升序; **页与页之间新→旧倒序**)。不一次性 collect——
    供消费方逐页落库(INSERT OR REPLACE 幂等去重, 无需显式 dedup/sort), 可观测进度、
    可中断续跑。每页 1 次 API 调用, 5次/分限速下历史越深越慢。

    et: 续跑起点(毫秒时间戳)。给定时从此往前翻(跳过已拉的历史), 默认 None=从现在开始。
    """
    et = int(time.time() * 1000) if et is None else et
    calls = 0
    while True:
        bars = kline(product, region, code, ktype, limit=10, et=et)
        calls += 1
        if not bars:
            break
        page = [b for b in bars
                if b.get("t") is not None
                and (start_ms is None or b["t"] >= start_ms)]
        if page:
            yield page
        # ⚠⚠ 2026-09-26 修（账本 `#106` 子项③）：原来逐字是 `min(b["t"] for b in bars)`
        #   —— ⛔ **判据与上面建 `page` 的那句【不同】**（那句是 `b.get("t") is not None`）。
        #   ⭐ 三个后果（前两个是抛点、第三个是它俩的共同后果）：
        #     ① bar **缺 "t" 键** ⇒ `b["t"]` 抛 **KeyError**（而 `page` 用 `.get` 静默放行）；
        #     ② 混合页（有 None 也有真值）⇒ `min` 比较时抛 **TypeError**；
        #     ③ ⭐ **整页全 None** ⇒ `min` **单元素不比较、直接返回 None**
        #        ⇒ ⚠ **`min` 不抛**，异常改在下面 `et = earliest - 1` 抛 TypeError
        #        ⇒ ⭐ **抛出点有两个，而处方只点了 `min` 那一个。**
        #   ⚠ 抛出范围（取证复核过的，⛔ 不是"整个 symbol 全丢"）：`_fetch_symbol` 内无 try
        #     ⇒ 上溯到 `update()` 的 per-symbol `try/except` ⇒ **只中断这一个 symbol**；
        #     且异常在 **`yield` 之后** ⇒ ⭐ **已落库的那几页不丢**，丢的是**更早的历史（截断）**。
        #   ⇒ 修法：**用与 `page` 同一个判据**取时间戳，并显式处理「一个可用的都没有」。
        #     ⚠ 正常路径（bars 全带 t）行为**逐字不变** ⇒ 这不是行为变更。
        _ts = [b.get("t") for b in bars if b.get("t") is not None]
        if not _ts:
            # ⚠ 整页没有一个可用时间戳 ⇒ 无法再往前翻。
            #   ⛔ 不能让 `min()` 对空序列抛 `ValueError`，也⛔ 不能让 `earliest=None`
            #   走到下面 `earliest - 1`（那正是后果 ③ 的形态）。
            break
        earliest = min(_ts)
        if start_ms is not None and earliest <= start_ms:
            break
        et = earliest - 1
        if max_calls is not None and calls >= max_calls:
            break
