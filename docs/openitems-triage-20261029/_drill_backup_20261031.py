"""A135 恢复演练（只读）—— 2026-10-31 支线① 一次性探针。

只做三件事，全部只读：
  1) 逐备份目录：manifest.produced_bytes(MB) vs 盘上文件实字节（准则 32）
  2) 最新周备份里的三个 .db：打开并读 sqlite_master / 小表行数 / quick_check
  3) 同名表行数：备份 vs 活库（mode=ro）

⛔ 不写任何库 · ⛔ 不复制文件 · ⛔ 不碰期货。
"""
import json, os, sqlite3, sys
from pathlib import Path

BK = Path(r"<EXCLUDED_DATA_ROOT>\backups")
LIVE = {
    "market_data.db": Path(r"<EXCLUDED_DATA_ROOT>\database\market_data.db"),
    "agent_memory.db": Path(r"<EXCLUDED_DATA_ROOT>\database\agent_memory.db"),
    "minute_bars.db": Path(r"<EXCLUDED_DATA_ROOT>\minute_bars.db"),
}
MANIFEST_FOR = {
    "日线+交易记录": "market_data.db",
    "AI记忆": "agent_memory.db",
    "分钟线训练数据(大)": "minute_bars.db",
}


def ro(p):
    return sqlite3.connect(f"file:{p}?mode=ro", uri=True)


def counts(p):
    c = ro(p)
    try:
        tabs = [r[0] for r in c.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]
        out = {}
        for t in tabs:
            try:
                out[t] = c.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]
            except Exception as e:
                out[t] = f"ERR:{e}"
        return tabs, out
    finally:
        c.close()


def main():
    print("== 1) manifest 声称 vs 盘上实字节 ==")
    dirs = sorted([d for d in BK.iterdir() if d.is_dir() and (d / "manifest.json").exists()])
    drift = 0
    for d in dirs:
        m = json.load(open(d / "manifest.json", encoding="utf-8"))
        pb = m.get("produced_bytes", {})
        for cn, fn in MANIFEST_FOR.items():
            f = d / fn
            if not f.exists():
                continue
            claimed = pb.get(cn)
            actual_mb = f.stat().st_size / (1024 ** 2)
            if claimed is None:
                print(f"  {d.name:20s} {fn:18s} manifest 无 produced_bytes 项；盘上 {actual_mb:,.1f} MB")
                continue
            delta = actual_mb - float(claimed)
            flag = "OK" if abs(delta) < 0.05 else "DRIFT"
            if flag == "DRIFT":
                drift += 1
            print(f"  {d.name:20s} {fn:18s} 声称 {float(claimed):,.1f} MB · 盘上 {actual_mb:,.1f} MB ⇒ {flag} ({delta:+.3f})")
    print(f"  ⇒ drift 条目 = {drift}")

    weekly = None
    for d in reversed(dirs):
        m = json.load(open(d / "manifest.json", encoding="utf-8"))
        if "skipped" not in str(m.get("items", {}).get("分钟线训练数据(大)", "skipped")):
            weekly = d
            break
    if weekly is None:
        print("\n!! 找不到任何真正含 minute_bars 的备份")
        return 1
    print(f"\n== 2) 最新周备份 = {weekly.name} ==")
    for fn in ("agent_memory.db", "market_data.db", "minute_bars.db"):
        f = weekly / fn
        if not f.exists():
            print(f"  {fn}: 不在该目录")
            continue
        tabs, cnt = counts(f)
        print(f"  {fn}: 表数 {len(tabs)} · 字节 {f.stat().st_size:,}")
        if fn == "agent_memory.db":
            c = ro(f)
            try:
                print("    quick_check =", c.execute("PRAGMA quick_check").fetchone()[0])
            finally:
                c.close()
        small = sorted(cnt.items(), key=lambda kv: (isinstance(kv[1], str), kv[1] if isinstance(kv[1], int) else 0))[:4]
        print("    最小 4 表行数:", small)

    print("\n== 3) 同名表行数：备份 vs 活库 ==")
    for fn in ("market_data.db", "agent_memory.db", "minute_bars.db"):
        b = weekly / fn
        l = LIVE.get(fn)
        if not b.exists() or l is None or not l.exists():
            print(f"  {fn}: 跳过（备份或活库不在）")
            continue
        tb, cb = counts(b)
        tl, cl = counts(l)
        only_b = sorted(set(tb) - set(tl))
        only_l = sorted(set(tl) - set(tb))
        diff = [(t, cb[t], cl[t]) for t in sorted(set(tb) & set(tl))
                if isinstance(cb[t], int) and isinstance(cl[t], int) and cb[t] != cl[t]]
        print(f"  {fn}: 表 {len(tb)} vs {len(tl)} · 仅备份有 {only_b[:5]} · 仅活库有 {only_l[:5]}")
        big = sorted(diff, key=lambda x: -abs(x[1] - x[2]))[:6]
        print(f"    行数不同 {len(diff)} 张；差异最大的 6 张 (表, 备份, 活库): {big}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
