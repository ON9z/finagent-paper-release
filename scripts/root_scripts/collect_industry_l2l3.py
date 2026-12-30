"""补全 stocks 表的申万二级/三级行业分类(industry_sw_l2 / industry_sw_l3)。

从 akshare 获取申万二级(131)+三级(335)行业成分股, UPDATE stocks 对应列。
此前这两列全 NULL(仅一级 industry_sw_l1 已补全, 见 collect_industry.py)。
补全后「半导体」等 L2 行业、以及 L3(集成电路/分立器件)可供板块轮动/行业中性化回测。

用法:
    python collect_industry_l2l3.py [--l2-only]

约束:
  - index_component_sw 逐行业拉成分, 131+335 ≈ 466 次请求, 0.3s 限频 + 重试, 防封。
  - 只取当前成分(无历史 PIT), 退市股不在内——这是已知 look-ahead 局限, 不是 bug。
"""
import sqlite3
import sys
import time

sys.path.insert(0, '.')

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"


def _fetch_components(ak, sw_code: str, tries: int = 3) -> list[str]:
    """拉一个申万行业代码的成分股(6位码), 失败重试。"""
    for i in range(tries):
        try:
            df = ak.index_component_sw(symbol=sw_code)
            codes = [str(c).split('.')[0].zfill(6) for c in df['证券代码']]
            return codes
        except Exception as e:
            if i == tries - 1:
                return []
            time.sleep(1.0 * (i + 1))
    return []


def collect_level(ak, level: str, col: str, conn: sqlite3.Connection, delta: bool = False) -> int:
    """level='L2'/'L3'; 拉列表+成分, UPDATE 对应列, 返回补全股票数。

    delta=True: 只 UPDATE 该列仍为 NULL 的行(增量, 避免重写已分类的 5214 行)。
    用于周期刷新(申万成分季度更新 + 新 IPO 纳入), 非每日必要。
    """
    if level == 'L2':
        info = ak.sw_index_second_info()
    else:
        info = ak.sw_index_third_info()

    code_map: dict[str, str] = {}
    failed = []
    for _, row in info.iterrows():
        sw_code = str(row['行业代码']).split('.')[0]   # 去 .SI
        name = row['行业名称']
        codes = _fetch_components(ak, sw_code)
        if not codes:
            failed.append(name)
            print(f"  [{level}] {name}({sw_code}) 拉取失败/空", flush=True)
        for c in codes:
            code_map[c] = name
        time.sleep(0.3)

    updated = 0
    where = f"{col} IS NULL" if delta else "1=1"
    for code, name in code_map.items():
        cur = conn.execute(
            f"UPDATE stocks SET {col}=? WHERE code=? AND {where}", (name, code))
        updated += cur.rowcount
    conn.commit()

    print(f"[{level}] 行业数={len(info)}  成分股(去重)={len(code_map)}  "
          f"UPDATE命中={updated}  失败行业={len(failed)}  delta={delta}", flush=True)
    return updated


def main() -> None:
    import akshare as ak
    only_l2 = '--l2-only' in sys.argv
    delta = '--delta' in sys.argv
    conn = sqlite3.connect(DB)
    conn.execute("PRAGMA busy_timeout=10000")

    t0 = time.time()
    print(f"=== 申万 L2 行业分类补全 {time.strftime('%H:%M:%S')} ===", flush=True)
    collect_level(ak, 'L2', 'industry_sw_l2', conn, delta=delta)

    if not only_l2:
        print(f"\n=== 申万 L3 行业分类补全 {time.strftime('%H:%M:%S')} ===", flush=True)
        collect_level(ak, 'L3', 'industry_sw_l3', conn, delta=delta)

    # 统计
    for col, label in (('industry_sw_l2', 'L2'), ('industry_sw_l3', 'L3')):
        n = conn.execute(
            f"SELECT COUNT(*) FROM stocks WHERE {col} IS NOT NULL AND {col} != ''").fetchone()[0]
        total = conn.execute("SELECT COUNT(*) FROM stocks").fetchone()[0]
        print(f"{label}: 已分类 {n}/{total} 只 ({100.0*n/total:.1f}%)")
    conn.close()
    print(f"完成, 耗时 {time.time()-t0:.0f}s", flush=True)


if __name__ == '__main__':
    main()
