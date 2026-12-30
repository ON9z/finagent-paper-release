"""采集东财概念板块成分 → 落库 stock_board_concept 表(多对多)。

概念(机器人/人形机器人/AI算力/低空经济等)是跨行业主题, 一只股票属于多个概念,
故用 join 表而非 stocks 单列(申万 L1/L2/L3 是互斥行业, 已落 stocks 单列, 见 collect_industry*.py)。

用法:
    python collect_concept_boards.py            # 全量 ~500 概念
    python collect_concept_boards.py --only 机器人,人形机器人,AI算力   # 只采指定几个

数据源: 东财 push2.eastmoney.com(标准源)。**注意: 本机(校园网)当前封禁东财/同花顺
概念端点(push2/q.10jqka 均 RemoteDisconnected), 需换网络或加代理才能跑。**
同花顺降级: stock_board_concept_name_ths / stock_board_concept_cons_ths。
"""
import sqlite3
import sys
import time

sys.path.insert(0, '.')

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS stock_board_concept (
    code TEXT NOT NULL,            -- 6 位股票代码
    concept_name TEXT NOT NULL,    -- 概念名称(如 机器人)
    src TEXT NOT NULL DEFAULT 'eastmoney',
    PRIMARY KEY (code, concept_name, src)
) WITHOUT ROWID;
"""


def _concept_list(ak) -> list[tuple[str, str]]:
    """概念列表 [(名称, 代码)], 东财优先, 同花顺降级。"""
    try:
        df = ak.stock_board_concept_name_em()
        cols = {c: c for c in df.columns}
        name_col = next((c for c in df.columns if '名称' in c), df.columns[1])
        code_col = next((c for c in df.columns if '代码' in c), df.columns[0])
        return [(str(r[name_col]), str(r[code_col])) for _, r in df.iterrows()]
    except Exception as e:
        print(f"  [降级] 东财概念列表失败({type(e).__name__}), 试同花顺...", flush=True)
        df = ak.stock_board_concept_name_ths()
        name_col = next((c for c in df.columns if '概念名称' in c or '名称' in c), df.columns[0])
        return [(str(r[name_col]), '') for _, r in df.iterrows()]


def _cons(ak, concept_name: str, code: str, src: str) -> list[str]:
    """一个概念的成分股代码列表。"""
    try:
        if src == 'eastmoney':
            df = ak.stock_board_concept_cons_em(symbol=concept_name)
            code_col = next((c for c in df.columns if '代码' in c), df.columns[0])
            return [str(c).split('.')[0].zfill(6) for c in df[code_col]]
        else:
            df = ak.stock_board_concept_cons_ths(symbol=concept_name)
            code_col = next((c for c in df.columns if '代码' in c), df.columns[0])
            return [str(c).split('.')[0].zfill(6) for c in df[code_col]]
    except Exception:
        return []


def main() -> None:
    import akshare as ak
    only = None
    if '--only' in sys.argv:
        i = sys.argv.index('--only')
        only = set(sys.argv[i + 1].split(','))

    conn = sqlite3.connect(DB)
    conn.execute("PRAGMA busy_timeout=10000")
    conn.executescript(SCHEMA)

    concepts = _concept_list(ak)
    src = 'eastmoney'
    print(f"概念列表 {len(concepts)} 个", flush=True)
    if only:
        concepts = [(n, c) for n, c in concepts if n in only]
        print(f"筛选后 {len(concepts)} 个: {[n for n, _ in concepts]}", flush=True)

    total = 0
    for name, code in concepts:
        codes = _cons(ak, name, code, src)
        for c in codes:
            conn.execute(
                "INSERT OR IGNORE INTO stock_board_concept(code, concept_name, src) VALUES(?,?,?)",
                (c, name, src))
        total += len(codes)
        time.sleep(0.2)   # 限频防封
        if len(codes):
            print(f"  {name}: {len(codes)} 只", flush=True)
    conn.commit()

    n = conn.execute("SELECT COUNT(*) FROM stock_board_concept").fetchone()[0]
    nc = conn.execute("SELECT COUNT(DISTINCT concept_name) FROM stock_board_concept").fetchone()[0]
    nstk = conn.execute("SELECT COUNT(DISTINCT code) FROM stock_board_concept").fetchone()[0]
    print(f"\n完成: 概念数={nc}  覆盖股票={nstk}  关系行={n}", flush=True)
    conn.close()


if __name__ == '__main__':
    main()
