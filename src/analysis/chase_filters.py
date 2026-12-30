"""追涨硬闸门 #24~#30 — 鳄鱼(portfolio_2)/猎豹(main_paper)追涨否决, 供盘中 daemon 与盘后 orchestrator 共用。

背景(见 memory `finagent-chase-tail-filters` + `finagent-overfalsification-review`): 双账户此前无
「追涨上限」, 回测证伪「买强势尾巴」的宽泛版本, 真凶是窄尾段。8 道过滤器:
  #23 冲高未涨停     → trading_daemon._scan_signals(盘中, 两账户共用, 不在此模块)
  #24 多日动量尾段   → 近5日对数收益≥15% 且近20日≥30%
  #25 温和逆势反弹   → 单日+1.5%~3% 但近5日动量为负
  #26 基本面硬闸门   → pe_ttm<0(亏损) 或 >200(高估)
  #27 主力净流出     → 近5日主力净流入占比累计<-15% 且当日<0 (仅股票)
  #28 ETF溢价        → premium_rate>5% (仅ETF)
  #29 板块内胜者     → 个股近10日相对同板块等权收益≥+11% (追涨胜者负α NWt-8.4, size中性)
  #30 资金流追高     → 近5日主力净流入占比均值>+8% (追高接盘马甲 t≈-8~-12)

设计原则:
  - OR 关系: 任一命中即否决(返回原因字符串), 硬删不降分。
  - 降级安全: 数据不足(<3日/<20日)或表缺失 → 返回 None 放行(宁漏不误杀)。
  - 无状态: 纯函数, 只读 market_data.db, 不写不缓存(盘中高频调用, 每次现查)。
"""

from typing import Optional

_DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"


def apply_chase_filters(symbol: str) -> Optional[str]:
    """对单个 symbol 跑 #24~#28 追涨闸门。

    Returns:
        拒绝原因字符串(非 None = 否决); None = 全部通过, 放行。
    """
    import sqlite3 as _sql
    import math as _math

    # ── #24 多日动量尾段 + #25 温和逆势反弹 (共享近20日 change_pct 查询) ──
    # 回测: 「5日>15% & 20日>30%」强势尾段 5日前向 -0.29%; 鳄鱼多日持仓(时间止损
    # 最长15天), 5日反转吃掉次日溢价 → 极端动量尾段禁买。#25 卡 1.5%~3% 温和区间
    # (#24 只卡 tr5≥15% 极端尾段, 卡不到温和逆势反弹)。_tr5 = 含当日近5日累计对数收益。
    #
    # ⚠ 2026-09-30（账本 `#37`，⚠ 本笔**只加这一段注释**，⛔ 未改上面任何字、⛔ 未改行为）：
    #   上面那个「15 天」是**回测叙述**；它的**出处**是 `src/agent/intelligent_sell.py` 里
    #   那条**字面量比较式** `if holding_days > 15 and gain_pct < 0:`（牛市延长持有分支）。
    #   ⭐ 同族的还有 `dead_days = 5 if is_small else 20` 那一支、`holding_days > 5 ...` 两支、
    #     以及 `trading_daemon.py` 的 `holding_days > 10 and abs(pnl_pct) < 0.03`。
    #   ⛔ 它们是**字面量、不是具名常量** ⇒ 按 `TIME_STOP` / `MAX_HOLD` 这类**常量名**
    #     grep 是**找不到**的（⭐ 本仓实测：那类名字全仓 0 命中）⇒ 想核这个数，
    #     **只能从「卖出/止损模块」里读比较式**（⚠ 这正是当年判「代码无此常量」时的失手处）。
    #   ⚠ 所以「这个数字对不对」的可核形式 = **指向那条比较式本身**。
    #     ⛔ **不要写行号** —— 本仓实测过「一个指向行号的指针，只要周围插过任何一行就等于没有指针」
    #     （同一处表行一天内被四个来源写成四个不同行号）。
    #   ⚠⚠ **精度**：「最长 15 天」这个说法**不精确** —— 上面那族里 `dead_days` 那支可达 20。
    #     本笔**不动这句叙述**（它记的是回测原意，⛔ 抹掉会把一条真规则变成没有出处的话），
    #     只把出处与这条不精确一并写在这里，供读码的人判断。
    try:
        _conn = _sql.connect(_DB)
        _chgs = _conn.execute(
            "SELECT change_pct FROM stock_daily WHERE code=? AND close>0 "
            "AND change_pct IS NOT NULL AND change_pct>-90 AND change_pct<90 "
            "ORDER BY date DESC LIMIT 20", (symbol,)).fetchall()
        _conn.close()
        if len(_chgs) >= 20:
            _lr = [_math.log(1.0 + _r[0] / 100.0) for _r in _chgs]
            _tr5 = _math.exp(sum(_lr[:5])) - 1.0
            _tr20 = _math.exp(sum(_lr)) - 1.0
            if _tr5 >= 0.15 and _tr20 >= 0.30:
                return f"多日动量尾段 近5日{_tr5 * 100:+.1f}% 近20日{_tr20 * 100:+.1f}%"
            _day_chg = _chgs[0][0]  # 当日 change_pct(%)
            if 1.5 <= _day_chg <= 3.0 and _tr5 < 0:
                return f"温和逆势反弹 当日{_day_chg:+.1f}% 近5日{_tr5 * 100:+.1f}%"
    except Exception:
        pass

    # ── #26 基本面硬闸门: 亏损(pe_ttm<0) 或 PE>200 高估 → 否决 ──
    # 88.doc: 688017(PE 404)/688702(PE -961 亏损) 追涨次日均大跌。估值表只覆盖精选池
    # (~54只), 无数据放行不误杀冷门股。pe_ttm=0=ETF/无PE, 不属亏损, 放行。
    try:
        _conn = _sql.connect(_DB)
        _vr = _conn.execute(
            "SELECT pe_ttm FROM valuation_daily WHERE symbol=? "
            "AND pe_ttm IS NOT NULL ORDER BY date DESC LIMIT 1", (symbol,)).fetchone()
        if _vr is None:
            _vr = _conn.execute(
                "SELECT pe_ttm FROM valuation_baostock_daily WHERE symbol=? "
                "AND pe_ttm IS NOT NULL ORDER BY date DESC LIMIT 1", (symbol,)).fetchone()
        _conn.close()
        if _vr is not None:
            _pe = _vr[0]
            if _pe < 0:
                return f"亏损(pe_ttm={_pe:.0f})"
            if _pe > 200:
                return f"PE={_pe:.0f}>200 高估"
    except Exception:
        pass

    # ── #27 主力净流出(仅股票) / #28 ETF溢价(仅ETF) ──
    # 占比%本身左偏(全市场中位数-3.9%, 47%股票<-5%), 故阈值取累计<-15%而非<-5%。
    # 要求当日也<0确认方向未反转(如爱尔当日+5.4%主力回流则不拦)。ETF(5/1开头)无可靠
    # 资金流, 交给#28: 溢价率=(二级价-净值)/净值×100%, 中位数0.00%, >5%仅1.3%(全QDII)。
    try:
        _conn = _sql.connect(_DB)
        if symbol[0] in ("5", "1"):
            # 2026-10-05 换源 (U16=B)：读新 NAV 口径表。旧 etf_premium_daily 上游约 09-18 死 ⇒ 冻结，
            #   继续读它会静默吃 2 周前的旧值。⚠ 上方注释本就写「溢价率=(二级价-净值)」= NAV 口径
            #   ⇒ 换表是【对齐注释】，不是改口径。5% 阈值原样保留（实测两口径中位差 −0.0013pp）。
            _er = _conn.execute(
                "SELECT premium_rate FROM etf_premium_nav_daily WHERE symbol=? "
                "AND basis='NAV' AND premium_rate IS NOT NULL ORDER BY date DESC LIMIT 1",
                (symbol,)).fetchone()
            _conn.close()
            if _er is not None and _er[0] > 5.0:
                return f"ETF溢价{_er[0]:.1f}%>5%"
        else:
            _mfrows = _conn.execute(
                "SELECT main_net FROM money_flow_daily WHERE symbol=? "
                "AND main_net IS NOT NULL ORDER BY date DESC LIMIT 5", (symbol,)).fetchall()
            _conn.close()
            if len(_mfrows) >= 3:
                _mf5 = sum(_r[0] for _r in _mfrows)
                _mf_today = _mfrows[0][0]
                if _mf5 < -15.0 and _mf_today < 0:
                    return f"主力净流出 近{len(_mfrows)}日累计{_mf5:.1f}%"
    except Exception:
        pass

    # ── #30 资金流追高: 近5日主力净流入占比均值 > +8%(≈p95) → 追高接盘 ──
    # 主力净流入高组 = 追高马甲(t≈-8~-12, 与价格动量 Spearman +0.59 有 41% 独立)。
    # 与 #27 是同一 main_net 的两端: #27 卡流出, #30 卡流入追高(散户接力接盘)。
    _r30 = _check_money_flow_chase(symbol)
    if _r30:
        return _r30

    # ── #29 板块内胜者追高: 个股近10日相对同板块等权收益 ≥ +11%(≈p95) → 回避 ──
    _r29 = _check_sector_winner(symbol)
    if _r29:
        return _r29

    return None


def _check_money_flow_chase(symbol: str) -> Optional[str]:
    """#30 资金流追高(仅股票, 非ETF): 近5日主力净流入占比均值 > +8%(≈p95) → 追高接盘。

    主力净流入高组 = 追高马甲(t≈-8~-12)。ETF(5/1开头)无可靠资金流 → 放行。
    """
    if symbol[0] in ("5", "1"):
        return None
    import sqlite3 as _sql
    try:
        _conn = _sql.connect(_DB)
        _mfrows = _conn.execute(
            "SELECT main_net FROM money_flow_daily WHERE symbol=? "
            "AND main_net IS NOT NULL ORDER BY date DESC LIMIT 5", (symbol,)).fetchall()
        _conn.close()
        if len(_mfrows) >= 3:
            _mf_mean = sum(_r[0] for _r in _mfrows) / len(_mfrows)
            if _mf_mean > 8.0:
                return f"资金流追高 近{len(_mfrows)}日主力净流入均值{_mf_mean:+.1f}%"
    except Exception:
        pass
    return None


def _check_sector_winner(symbol: str) -> Optional[str]:
    """#29 板块内胜者追高: 个股近10日相对同板块等权收益 ≥ +11%(≈p95) → 回避。

    sector_rel_ret 高组 = 板块内追涨胜者, 系统性负α(做多胜者 -1.5% NWt-8.4, size中性不缩水)。
    同板块等权收益无落库表, 现场查该行业所有股票近11日 change_pct 再 Python 聚合(与探针同口径:
    每只股票取近10段对数累计, 跳过最早一天)。行业无数据(<5只有效) → 放行不误杀。
    """
    import sqlite3 as _sql
    import math as _math
    try:
        _conn = _sql.connect(_DB)
        _ind = _conn.execute(
            "SELECT industry_sw_l1 FROM stocks WHERE code=? AND industry_sw_l1 IS NOT NULL "
            "AND industry_sw_l1 != '' AND industry_sw_l1 != '未知'", (symbol,)).fetchone()
        _dts = [r[0] for r in _conn.execute(
            "SELECT DISTINCT date FROM stock_daily WHERE close>0 "
            "ORDER BY date DESC LIMIT 11").fetchall()]
        if _ind is not None and len(_dts) >= 6:
            _ind_name = _ind[0]
            _ph = ",".join("?" * len(_dts))
            _rows = _conn.execute(
                f"SELECT s.code, d.date, d.change_pct FROM stock_daily d "
                f"JOIN stocks s ON s.code=d.code WHERE s.industry_sw_l1=? "
                f"AND d.date IN ({_ph}) AND d.close>0 AND d.change_pct IS NOT NULL "
                f"AND d.change_pct>-90 AND d.change_pct<90",
                [_ind_name] + _dts).fetchall()
            _conn.close()
            _per = {}
            for _c, _dt, _chg in _rows:
                _per.setdefault(_c, []).append((_dt, _chg))
            _cums = []
            _self_cum = None
            for _c, _pairs in _per.items():
                if len(_pairs) < 3:
                    continue
                _pairs.sort()  # 按日期升序
                _cum = sum(_math.log(1.0 + _chg / 100.0) for _dt, _chg in _pairs[1:])
                _cums.append(_cum)
                if _c == symbol:
                    _self_cum = _cum
            if len(_cums) >= 5 and _self_cum is not None:
                _sector_cum = sum(_cums) / len(_cums)
                _rel = (_self_cum - _sector_cum) * 100.0
                if _rel >= 11.0:
                    return f"板块内胜者 近10日相对{_ind_name}{_rel:+.1f}%"
        else:
            _conn.close()
    except Exception:
        pass
    return None


def apply_chase_filters_hunter(symbol: str) -> Optional[str]:
    """#29+#30 多维追涨闸门 — 猎豹(main_paper)专用。

    猎豹追涨负α主源(一个月 -6.7%)此前只有 #23冲高未涨停(单维价格) + 软资金流 ±0.08,
    未接多维。现补 #29板块内胜者 + #30资金流追高(两维与价格动量正交, 独立抓板块普涨里
    的补涨追高 + 资金流追高接盘)。不含 #24~#28(鳄鱼多日持仓专用)。
    """
    _r30 = _check_money_flow_chase(symbol)
    if _r30:
        return _r30
    return _check_sector_winner(symbol)
