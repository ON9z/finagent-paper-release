"""打新(新股申购)提醒 — 09-03 非量化③制度红利落地。

背景: 数据审计+验证结论(见记忆 finagent-nonquant-research-20260903)——打新是 A 股唯一的
「零预测、零资金占用(市值配售不冻结现金)、零新数据(tushare new_share 免费)」的结构性红利,
历史每万元市值期望收益 2020/21 达 17%, 注册制收紧后 5-8% 但仍为正。不是盈利主线, 是「持股市值
的免费彩票」, 值得做成每日提醒(选择性申购)。

选择性申购规则(来自实测破发率):
  - 主板(沪60/深00): 破发率 ~0-0.7% → 照打。
  - 创业板(30): 破发率 8.8% → 谨慎(高PE/未盈利跳过)。
  - 科创板(688): 破发率 13.8% → 谨慎(未盈利/高PE跳过, 且需 50 万资产权限)。
  - 北交所(8/4/92): 现金申购非市值配售, 且 FinAgent 不做, 跳过。

用法:
  python -m src.agent.ipo_reminder          # 查今日可申购
  python -m src.agent.ipo_reminder --date 2026-09-03
"""
from __future__ import annotations

import argparse
import os
import sys
from datetime import date, datetime

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

from src.utils.logging_config import get_logger

logger = get_logger(__name__)
# ⚠ 2026-09-26（`P11`）：原来是裸 `load_dotenv(".env")` —— ⛔ cwd 相关（本仓有 `A-5e` 那条 cwd 依赖实伤）。
#   ⇒ 改成「由 `__file__` 推绝对路径 + 先读 `.env`、再读 `.env.local`（覆盖）」。
#   ⚠ **2026-10-08 现状订正**：原文接着写「`.env`（tracked 空壳）+ `.env.local` 真值」——
#     那个空壳设计**当天即回退**（`994c8c8f`）⇒ 今天两份**都**是 ignored + untracked，且 `.env` **自己持真值**。
#   ⛔ 「先 `.env` 后 `.env.local`、顺序不可反」这条**仍然成立**（防万一再启用空壳态时壳盖住真值）。
_ENV_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
# 2026-11-05（`W10`）：顺序/过渡回退/SUNSET 统一在 `src/utils/env_boot.py`，⛔ 不各写一遍。
from src.utils.env_boot import load_env
load_env(_ENV_ROOT)

# 缓存: new_share 全天不变, 当日只拉一次
_cache: dict = {"date": None, "df": None}

# ══ 账户级科创板决策(解耦悖论) ══
# 打新市值配售是账户级: 科创(688)打新需开通科创板权限(50万+2年), 且破发率 13.8% 高。
# 「是否打科创」是账户级、显式、预承诺的决策, 归属本模块(打新), 不归属选股器。
# 它直接决定沪市打新期望: 含科创 8.5%/年(近三年) vs 剔除科创 1.75%/年 — 100% 由科创贡献。
#   STAR_MARKET=True  → 沪市吃科创溢价, 选股器「等权重沪(沪5深3)」的打新 tailwind 成立。
#   STAR_MARKET=False → 沪市打新只剩主板 1.75%(< 深市 4.84%), 最优打新额度应重深;
#                       但「重深」是执行层的事(用非底仓资金增配深市/深市ETF), 不改底仓
#                       (底仓=防御β一阶, 打新=政策彩票二阶, 别为二阶扭曲一阶)。
STAR_MARKET = True


def _pro():
    token = os.getenv("TUSHARE_TOKEN", "")
    if not token or "your" in token:
        return None
    import tushare as ts
    ts.set_token(token)
    return ts.pro_api()


def _iso(ymd) -> str:
    ymd = str(ymd).strip()
    if len(ymd) == 8 and ymd.isdigit():
        return f"{ymd[:4]}-{ymd[4:6]}-{ymd[6:]}"
    return ymd


def board_of(ts_code: str) -> str:
    c = ts_code.split(".")[0]
    if c.startswith("688"):
        return "科创板"
    if c.startswith("30"):
        return "创业板"
    if c.startswith(("60", "90")):
        return "沪主板"
    if c.startswith(("00", "001", "002", "003")):
        return "深主板"
    if c.startswith(("8", "4", "92")):
        return "北交所"
    return "其他"


def load_new_share(force: bool = False):
    """拉全量新股列表(缓存当日)。"""
    today = date.today().isoformat()
    if not force and _cache["date"] == today and _cache["df"] is not None:
        return _cache["df"]
    pro = _pro()
    if pro is None:
        logger.warning("TUSHARE_TOKEN 未设置(.env), 打新提醒不可用")
        return None
    df = pro.new_share()
    _cache["date"] = today
    _cache["df"] = df
    return df


def _pe_num(v):
    try:
        f = float(v)
        return None if f != f else f
    except (TypeError, ValueError):
        return None


def _advice(board: str, pe) -> tuple[str, str]:
    """按板块+PE 给选择性申购建议。返回 (动作, 理由)。"""
    if board == "科创板" and not STAR_MARKET:
        return "跳过", "未开通/回避科创板(账户级决策; 沪市打新期望由 8.5%→1.75%)"
    if board in ("沪主板", "深主板"):
        return "打", "主板破发率≈0%, 稳赚"
    if board in ("创业板", "科创板"):
        if pe is None or pe <= 0:
            return "跳过", "未盈利/亏损发行(pe<=0), 注册制破发高发区"
        if pe > 80:
            return "谨慎", f"高PE {pe:.0f}, 破发风险偏高(注册制)"
        return "打", f"PE {pe:.0f} 合理, 可打(注意注册制首日无涨跌幅)"
    if board == "北交所":
        return "跳过", "现金申购非市值配售, 不做"
    return "跳过", "非沪深主板/注册制标的"


def get_ipo_reminder(target: date | None = None) -> dict:
    """今日可申购新股列表 + 选择性建议。返回结构化 dict。"""
    target = target or date.today()
    df = load_new_share()
    if df is None:
        return {"ok": False, "reason": "tushare 不可用(TUSHARE_TOKEN 未设置)"}

    # 只保留「申购日(issue_date) == 目标日」的
    d = df.copy()
    d["issue_date_iso"] = d["issue_date"].astype(str).map(_iso)
    d = d[d["issue_date_iso"] == target.isoformat()]
    if len(d) == 0:
        return {"ok": True, "date": target.isoformat(), "count": 0, "items": [],
                "summary": f"{target.isoformat()} 无可申购新股(issue_date 无匹配)。"}

    items = []
    for _, r in d.iterrows():
        board = board_of(r["ts_code"])
        pe = _pe_num(r.get("pe"))
        act, why = _advice(board, pe)
        items.append({
            "ts_code": r["ts_code"], "name": r.get("name"), "board": board,
            "price": _pe_num(r.get("price")), "pe": pe,
            "limit_amount": _pe_num(r.get("limit_amount")),
            "ballot": _pe_num(r.get("ballot")),
            "action": act, "why": why,
        })

    n_hit = sum(1 for i in items if i["action"] == "打")
    n_care = sum(1 for i in items if i["action"] == "谨慎")
    summary = (f"{target.isoformat()} 可申购新股 {len(items)} 只: "
               f"建议打 {n_hit} 只, 谨慎 {n_care} 只, 跳过 {len(items)-n_hit-n_care} 只。")
    return {"ok": True, "date": target.isoformat(), "count": len(items),
            "items": items, "summary": summary}


def render(rem: dict) -> str:
    if not rem.get("ok"):
        return f"[打新提醒] 不可用: {rem.get('reason')}"
    if rem["count"] == 0:
        return rem["summary"]
    lines = [rem["summary"]]
    for i in rem["items"]:
        pe = f"{i['pe']:.0f}" if i["pe"] is not None else "—"
        px = f"{i['price']:.2f}" if i["price"] is not None else "—"
        lim = f"{i['limit_amount']:.0f}万" if i["limit_amount"] is not None else "—"
        lines.append(f"  [{i['action']}] {i['ts_code']} {i['name']} ({i['board']}) "
                     f"发行价{px} PE{pe} 申购上限{lim}股 — {i['why']}")
    lines.append("  注: 打新=市值配售零资金占用; 科创板需50万/创业板需10万资产权限。")
    if not STAR_MARKET:
        lines.append("  ⚠ 已关闭科创板: 沪市打新期望从 8.5% 跌到 1.75%/年(近三年)。"
                     "若仍想补打新额度, 用非底仓资金增配深市/深市ETF, 别动红利低波底仓。")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", default=None, help="YYYY-MM-DD, 默认今日")
    args = ap.parse_args()
    target = date.fromisoformat(args.date) if args.date else date.today()
    rem = get_ipo_reminder(target)
    print(render(rem))


if __name__ == "__main__":
    main()
