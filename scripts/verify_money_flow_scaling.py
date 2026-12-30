# -*- coding: utf-8 -*-
"""盘中实时对比 get_flow(f169 单只) vs get_flow_by_codes(f184 批量) 的主力净占比缩放。

用途: 决定是否把 get_flow_by_codes(ulist.np 批量接口, 1 请求/100 只)接入 daemon,
替换 _apply_money_flow_filter 的逐只 get_flow。接入前必须确认 f184 与 f169 的
主力净占比缩放一致(都是「% 浮点」, 而非一个 ×100 整数一个浮点)。

必须在开盘时段(9:30-15:00)跑, push2 收盘后断连无数据。
"""
import sys, io, datetime
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
sys.path.insert(0, r"C:/Users/<USER>\finagent")

OUT = r"C:/Users/<USER>\finagent\scripts\verify_money_flow_scaling_out.txt"

# 覆盖不同市场: 沪主板 / 深主板 / 创业板 / 科创板 / ETF
CODES = ["600519", "000001", "300750", "688981", "159915", "000725", "601318", "002594"]

def main():
    lines = []
    def p(s=""):
        print(s)
        lines.append(str(s))

    from src.data.money_flow import MoneyFlowFetcher
    mf = MoneyFlowFetcher()

    p(f"资金流缩放对比 f169(单只) vs f184(批量)  @ {datetime.datetime.now():%Y-%m-%d %H:%M:%S}")
    p("=" * 64)

    # 1) 单只 get_flow(f169, 已 _parse_pct ÷100)
    single = {}
    for c in CODES:
        try:
            f = mf.get_flow(c, force=True)
            single[c] = f.get("main_net") if f else None
        except Exception as e:
            single[c] = None

    # 2) 批量 get_flow_by_codes(f184, 原始值未经 ÷100)
    batch = {}
    try:
        batch = mf.get_flow_by_codes(CODES)
    except Exception as e:
        p(f"批量接口异常: {type(e).__name__}: {e}")

    p(f"{'code':<8} {'f169单只':>10} {'f184批量(原始)':>15} {'比值':>8}  判定")
    ok = 0; mismatched = 0; none = 0
    for c in CODES:
        s = single[c]
        b = batch.get(c, {}).get("main_net") if c in batch else None
        if s is None or b is None:
            none += 1
            p(f"{c:<8} {str(s):>10} {str(b):>15} {'—':>8}  无数据(收盘断连?)")
            continue
        ratio = (s / b) if b else None
        # 判定: ratio≈1 → 同缩放(都浮点%); ratio≈100 或 0.01 → 缩放差 100 倍; 其他 → 字段语义不同
        if ratio is not None and 0.5 <= ratio <= 2.0:
            ok += 1; verdict = "一致"
        elif ratio is not None and (0.005 <= ratio <= 0.02 or 50 <= ratio <= 200):
            mismatched += 1; verdict = "缩放差100x"
        else:
            mismatched += 1; verdict = "字段语义不同?"
        p(f"{c:<8} {s:>10.2f} {b:>15.2f} {str(round(ratio, 3) if ratio is not None else '—'):>8}  {verdict}")

    p("=" * 64)
    p(f"结果: 一致 {ok} / 不一致 {mismatched} / 无数据 {none}")
    if ok > 0 and mismatched == 0:
        p("结论: f184 与 f169 缩放一致(都 % 浮点) → 可把 get_flow_by_codes 接入 daemon")
    elif mismatched > 0 and ok == 0:
        p("结论: 缩放不一致, 接入前需在 get_flow_by_codes 内对 f184 ÷100(或改 fltt)")
    elif none > 0 and ok == 0 and mismatched == 0:
        p("结论: 无数据(收盘后 push2 断连), 需盘中重跑")
    else:
        p("结论: 部分一致部分不一致/无数据, 需人工看上方逐行判定")

    with open(OUT, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    p(f"\n输出已写 {OUT}")

if __name__ == "__main__":
    main()
