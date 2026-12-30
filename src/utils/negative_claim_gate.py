"""负面结论闸门 — 收尾自动断言, 防「单源就下『不可/不存在/已死』结论」。

背景: 09-07 分钟线「不可补」误判 = 只测了 Baostock 一个源就下结论, 漏了
scripts/backfill_minute.py(Sina getKLineData, 表里 5.7M 行就是它写的)。三类根因:
  1. 源空间没穷举(只查一个源)  2. 时间采样错误(当天0行≠永远没有)  3. 记忆scope泛化
本模块把前两类固化成可复用的收尾断言, 在回测/回补脚本输出负面结论前自动喊出
「还有哪些源没试 / 是不是还没更新」。

用法:
    from src.utils.negative_claim_gate import gate_negative, render
    report = gate_negative(
        claim="今日分钟线不可补",
        domain="minute_bars",
        checked=["Sina getKLineData (scale=5)"],
    )
    print(render(report))
    # report["status"] == "DOWNGRADE" → 结论应降级为「未知/待查」, 别写「不可补」。

规则:
  - domain 在 SOURCE_REGISTRY 里, 且存在「未出现在 checked」的源 → status=DOWNGRADE。
  - 域内任一源 latency 含「盘后/T+1/晚上」→ 追加时间采样提示。
  - checked 若空(什么都没试) → 直接 DOWNGRADE。
  - **domain 未指明(None/空) → 直接 DOWNGRADE**(2026-09-23 加)。
    理由: 本闸**只覆盖 SOURCE_REGISTRY 里登记的【数据域】**。对
    「**本项目有没有某个【代码机制】**」这类**代码空间**的否定论断, 它**没有 registry 可穷举**
    ⇒ 那时**不能判 OK**。⚠ 修之前 `domain=None` 会落到最后的 else 分支,
    打印「已穷举域内 **0** 个源, 负面结论成立」并判 **OK** ——
    即**「一个域都没报」被读成「域内没有源」**, 属「判据可被空满足」。
    未指明域时**必须自己换 ≥2 处通路穷举**, 并在结论里写明搜了哪几处。
"""

from __future__ import annotations

# 数据域 → 已知全部源。name 为 canonical 键, 传 checked 时用同一 name。
# latency 标注「盘后/晚上/T+1」的源用于触发时间采样提示。
SOURCE_REGISTRY: dict[str, list[dict]] = {
    "minute_bars": [
        {"name": "Sina getKLineData (scale=5)",
         "script": "scripts/backfill_minute.py",
         "semantic": "历史~35天, 不复权, 写 live minute_bars", "latency": "实时+盘后"},
        {"name": "live 采集 SinaClient.get_stock_quotes",
         "script": "src/ml/minute_collector.py",
         "semantic": "实时, 不复权, 累计量, 每5分钟", "latency": "盘中实时"},
        {"name": "Baostock get_minute_history (5min)",
         "script": "backfill_minute_history.py",
         "semantic": "前复权/增量量, 写 minute_bars_hist 训练表", "latency": "晚上更新"},
        {"name": "tushare stk_mins",
         "script": "backfill_minute_tushare.py",
         "semantic": "付费档500次/分, 免费1次/小时", "latency": "历史2009起"},
        {"name": "akshare/东财 stock_zh_a_hist_min_em",
         "script": "scripts/backfill_minute.py 的 akshare 分支",
         "semantic": "历史很浅(2016直连报错)", "latency": "-"},
    ],
    "money_flow": [
        {"name": "新浪 zjlrqs",
         "script": "backfill_money_flow_sina.py",
         "semantic": "仅~2.6年回溯(2016-2023 缺)", "latency": "盘后"},
        {"name": "tushare pro moneyflow",
         "script": "tushare moneyflow 接口(需5000积分)",
         "semantic": "2010年起, 补2016-2023", "latency": "盘后"},
    ],
    "fund_holdings": [
        {"name": "akshare fund_portfolio_hold_em (东财)",
         "script": "backfill_fund_holdings_2016.py",
         "semantic": "基金前10重仓, 每年4季度", "latency": "季度披露(T+1)"},
        {"name": "tushare fund_portfolio (公募基金持仓)",
         "script": "tushare 接口(需积分)",
         "semantic": "持仓明细, 需积分开通", "latency": "季度披露"},
    ],
    # 更多数据域在此扩展。加一个新域 = 一行 dict, 闸门自动生效。
}


def _time_hint(domain: str) -> str | None:
    """域内若有「盘后/晚上/T+1」源 → 返回时间采样提示, 防「当天0行=永远没有」误判。"""
    entries = SOURCE_REGISTRY.get(domain, [])
    for e in entries:
        lat = (e.get("latency") or "")
        if any(k in lat for k in ("盘后", "晚上", "T+1", "次日")):
            return ("⚠️ 时间采样: 部分源是盘后/晚上更新(当天查 0 行 ≠ 该源没有)。"
                    "若现在是盘中/午休, 结论只能写「尚未更新」, 不能写「不可补」。")
    return None


def gate_negative(claim: str, domain: str | None = None,
                  checked: list[str] | None = None) -> dict:
    """对一条负面结论做闸门审查。返回结构化报告, status=DOWNGRADE 时应改口径。"""
    checked = [c for c in (checked or []) if c]
    entries = SOURCE_REGISTRY.get(domain, []) if domain else []

    unchecked: list[dict] = []
    if domain and domain in SOURCE_REGISTRY:
        checked_names = set(checked)
        unchecked = [e for e in entries if e["name"] not in checked_names]
    elif domain and domain not in SOURCE_REGISTRY:
        # 域未知 → 无 registry 可查, 提示人工补 registry
        unchecked = [{"name": f"(域 {domain!r} 未登记 SOURCE_REGISTRY, 请人工补)",
                      "script": "-", "semantic": "registry 缺此域", "latency": "-"}]

    # ⚠⚠ 2026-09-23 修（**「判据可被空满足」**，喂靶见 tests/test_negative_claim_gate.py）
    #   洞: `domain=None` 时 `entries=[]`、两个 `if domain ...` 分支**都被跳过**
    #   ⇒ `unchecked=[]` ⇒ 落到最后的 else ⇒ **status="OK"**，而 reason 打印
    #   「已穷举域内 **0** 个源, 负面结论成立」 —— **把「一个域都没报」读成了「域内没有源」。**
    #   ⚠ 危险方向正是放松：**未登记的域（尤其"本项目有没有某个【代码机制】"这类）
    #     一律静默放行**，且它给的理由听起来像已经穷举过了。
    #   ⚠ 与「报了未登记的域 ⇒ DOWNGRADE」**不对称** —— 那个不对称本身说明这是疏漏，不是设计。
    #   ⚠ 生产上零影响：两个消费者（backfill_minute / backfill_money_flow_sina）**都传了 domain**；
    #     它只在**有人临时拿它审"缺某机制"类论断**时咬人（我就是那样踩到的）。
    no_domain = not domain

    # 什么都没试 → 最硬的降级
    if not checked:
        status = "DOWNGRADE"
        reason = "checked 为空: 没有任何源被实测, 无从下负面结论。"
    elif no_domain:
        status = "DOWNGRADE"
        reason = ("未指明 domain: 本闸只覆盖 SOURCE_REGISTRY 里登记的【数据域】,"
                  "对「本项目有没有某个【代码机制】」这类论断【不覆盖】"
                  "⇒ 不得据此判 OK。须自行换 ≥2 处通路穷举后再下结论。")
    elif unchecked:
        status = "DOWNGRADE"
        reason = f"存在 {len(unchecked)} 个源未试, 不能断言「{claim}」。"
    else:
        status = "OK"
        reason = f"已穷举域内 {len(entries)} 个源, 负面结论成立。"

    return {
        "claim": claim,
        "domain": domain,
        "status": status,
        "checked": checked,
        "unchecked": [e["name"] for e in unchecked],
        "unchecked_detail": unchecked,
        "time_hint": _time_hint(domain) if domain else None,
        "reason": reason,
    }


def render(report: dict) -> str:
    """把闸门报告渲染成可打印的多行提示(跑完自动喊)。"""
    lines = []
    head = "✅" if report["status"] == "OK" else "🚨"
    lines.append(f"{head} [负面结论闸门] 结论「{report['claim']}」→ {report['status']}")
    lines.append(f"   已实测源: {', '.join(report['checked']) or '(无)'}")
    if report["unchecked"]:
        lines.append(f"   ⚠️ 未试的源({len(report['unchecked'])}):")
        for e in report["unchecked_detail"]:
            lines.append(f"      - {e['name']}  [{e.get('script', '-')}] {e.get('semantic', '')}")
    if report["time_hint"]:
        lines.append(f"   {report['time_hint']}")
    lines.append(f"   → {report['reason']}")
    if report["status"] == "DOWNGRADE":
        lines.append("   → 结论应降级为「未知/待查」, 禁止写「不可补/不存在/已死」。")
    return "\n".join(lines)


if __name__ == "__main__":
    import sys
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    print("=" * 64)
    print("自检 1: 只试了一个源(应 DOWNGRADE)")
    print(render(gate_negative("今日分钟线不可补", domain="minute_bars",
                               checked=["Sina getKLineData (scale=5)"])))
    print()
    print("自检 2: 什么都没试(应 DOWNGRADE)")
    print(render(gate_negative("今日分钟线不可补", domain="minute_bars", checked=[])))
    print()
    print("自检 3: 穷举了全部源(应 OK)")
    all_src = [e["name"] for e in SOURCE_REGISTRY["minute_bars"]]
    print(render(gate_negative("今日分钟线不可补", domain="minute_bars", checked=all_src)))
