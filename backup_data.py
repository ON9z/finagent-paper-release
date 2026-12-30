"""FinAgent 数据备份脚本 — 分层备份到本地备份目录。

优先级:
  P0: 模型文件 + agent_memory.db (小, 不可恢复, 每次训练后)
  P1: market_data.db (日线/交易, 每日)
  P1: minute_bars.db (训练数据, 每周, 增量)

用法:
    python backup_data.py            # 备份 P0+P1
    python backup_data.py --all      # 含 minute_bars
    python backup_data.py --list     # 查看备份历史
"""

import os, shutil, sqlite3, sys, json
from datetime import datetime
from pathlib import Path

BACKUP_DIR = Path(r"<EXCLUDED_DATA_ROOT>\backups")
DATA_DIR = Path(r"<EXCLUDED_DATA_ROOT>")
PROJECT_DIR = Path(r"C:/Users/<USER>\finagent")

# 备份清单: (源, 是否关键, 备注, 稳定 id)
# ⭐ 2026-09-30（账本 `A119`，用户授权裁）—— **取「乙」**：⛔ 不改中文 key，
#   而是给每一项配一个**稳定英文 id**，另落一个顶层字段 `item_ids`（`{中文备注: id}`）✓
#   WHY：`#134` 的后半自陈它是「**已声明延后**」——「改名会动到**人会读的**那份可读性」
#     ⇒ 故**两个都要**：中文备注留给人、稳定 id 给程序 ✓
#   ⚠⚠ **为什么不把 id 做成 `items` 的 key**：本文件 `:138-139` 逐字写着
#     「`items` 的形态**一个字没动**，因为 `cleanup_old` 的守卫正是读它的 `… MB` 尾部」
#     ⇒ ⭐ **`items` 有消费者**（`:202` `ok = [k for k, v in results.items() if str(v).endswith(" MB")]`）
#     ⇒ ⭐ **改它就是改一个在用的形状** ⇒ ⛔ **不做**；改用**只增不改**（同 `src_bytes` 的先例）✓
#   ⚠ 而「**零程序消费者**」那句（`:144`）说的是**字符串 `manifest.json` 在 `src/`+`scripts/`
#     的引用为空** —— ⚠ **那不等于「没人读它的内容」**：`cleanup_old` 读的是**内存里的
#     `results`**（`:223/:227` 传的是 `results=results`）⇒ ⭐ **两个说法不矛盾，但只有后者决定形状** ✓
BACKUP_ITEMS = [
    # (path, critical, description)
    (DATA_DIR / "models", True, "ML模型文件", "ml_models"),
    # ⚠ 2026-09-19 订正（A2）：原来指 `PROJECT_DIR / "agent_memory.db"` —— 那是**陈旧死文件**。
    #   实测：`C:/Users/<USER>\finagent\agent_memory.db` = 139,264 B（09-04 后没再动），
    #   而**活库** `<EXCLUDED_DATA_ROOT>\database\agent_memory.db` = 1,536,000 B（11 倍差）。
    #   `src/agent/memory.py:200` 明确返回的是后者 ⇒ 备份一直在归档错的文件，
    #   而 manifest 照样记「成功」。⇒ 与 A3（裸拷丢 WAL）同族：**备份成功但内容是错的**。
    (DATA_DIR / "database" / "agent_memory.db", True, "AI记忆", "agent_memory"),
    (DATA_DIR / "database" / "market_data.db", True, "日线+交易记录", "market_data"),
    (DATA_DIR / "minute_bars.db", False, "分钟线训练数据(大)", "minute_bars"),
    # ⭐ 2026-11-02（账本 `A135`，用户裁决 = **甲**，`.env` 单列）—— 源码与文档**进备份**。
    #   WHY：`A135` ① 逐字「`docs/` / `scripts/` / `src/` / `.env` **不在 `BACKUP_ITEMS` 的任何一项里**」
    #     ⇒ 一次**手工**快照（`<EXCLUDED_DATA_ROOT>/docs-archive-20261030`）**不算覆盖**（无调度/无到期/无验证）。
    #   ⚠ 实测体量（2026-11-02）：docs **5520 文件 / 154.3 MB** · scripts **1806 / 34.7 MB** ·
    #     src **554 / 12.0 MB** ⇒ 合计 ~201 MB，对 D: 的 353 GB 空闲无压力；
    #     单项空间闸（`_need×1.2 + 500MB`）对最大的一项 docs 只要求 ~685 MB ✓
    #   ⛔ **`.env` 不进这里** —— 用户逐字「先定加密与权限」，那是**另一条**（见 `A135` 末格）。
    (PROJECT_DIR / "docs", True, "项目文档/研究/锚点", "docs"),
    (PROJECT_DIR / "scripts", True, "项目脚本", "scripts"),
    (PROJECT_DIR / "src", True, "项目源码", "src"),
]

# ⚠ 目录备份的忽略表 —— 只排除**可再生成的**字节码/缓存，⛔ 不排除任何源文件。
_COPY_IGNORE = shutil.ignore_patterns("__pycache__", "*.pyc", ".pytest_cache", ".mypy_cache")

def _copy_sqlite(src, dest) -> None:
    """SQLite **热备** —— 必须用在线 backup API，**不能 `shutil.copy2`**。

    为什么（2026-09-19 实测，A3「备份对 WAL 活库做撕裂拷贝」）：
      库是 **WAL 模式**。已提交但**尚未 checkpoint** 的事务只存在于 `-wal` 文件里。
      实测当时 `PRAGMA wal_checkpoint(PASSIVE)` 返回 `(0, 187, 0)` —— **187 帧未落主库
      （≈770 KB）**。而 `shutil.copy2("market_data.db")` **不带 `-wal`** ⇒
      **备份「成功」却少掉最新事务**，manifest 还报一个正常大小 ⇒ **静默失真**。
      15:30 备份时 WAL 里是一整天的 post_market 写入 ⇒ 影响是每天一次的。

    `Connection.backup()` 走 SQLite 的在线备份 API，**会把 WAL 内容一并读出来**，
    产出一个自洽的独立文件（且对并发写者安全）。
    """
    dst = sqlite3.connect(str(dest))
    try:
        src_conn = sqlite3.connect(f"file:{src}?mode=ro", uri=True)
        try:
            src_conn.backup(dst)
        finally:
            src_conn.close()
        # 产出**单文件**备份：backup 会连库头的 journal_mode=WAL 一起带过来，
        # 于是备份件旁边又会出现 `-wal` ⇒ 下一个人再单独拷那个 .db 时**同样的坑再踩一次**。
        # 显式切回 DELETE 模式会把它 checkpoint 进主文件 ⇒ 备份 = 一个自洽文件。
        dst.execute("PRAGMA journal_mode=DELETE")
    finally:
        dst.close()


def _src_size_bytes(path):
    """源对象要占多少字节（文件 = size；目录 = 递归求和）。供 #129 的空间预检用。"""
    if path.is_file():
        return path.stat().st_size
    return sum(f.stat().st_size for f in path.rglob("*") if f.is_file())


def backup(critical_only: bool = True, only_ids: set | None = None) -> dict:
    """执行备份。critical_only=True 跳过 minute_bars。

    `only_ids`（可选，稳定 id 集合）—— **只备这几项**。⚠ 供**验证/演练**用（例如证明新加的
    `docs`/`scripts`/`src` 三项真的能备出来），⛔ **不是**日常入口；⚠ 用了它**必须跳过
    `cleanup_old`**（否则「只备了 3 项」的一次运行会照常删旧备份 ⇒ 两头空）。

    ⚠ 2026-09-22 订正：原 docstring 写「跳过 minute_bars(514MB)」——
    **实测 10.31 GB（10,308,653,056 B），差 20 倍**。这个数正是「跳过它没关系」
    这个判断的依据，而它错了两个数量级，于是「每周五跑一次就够」被当成安全边际。
    **⇒ 不许再写死大小**：要判断就现量（`_src_size_bytes` / `shutil.disk_usage`）。
    """
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_dir = BACKUP_DIR / timestamp
    backup_dir.mkdir(parents=True, exist_ok=True)

    results = {}
    # ⚠ `#134`（2026-09-25）：另记【源大小】与【实际产出字节】，让「本次是空的」在 manifest 里可见。
    _produced: dict = {}
    src_bytes: dict = {}
    # ⭐ `A119`：`{中文备注: 稳定 id}` —— ⚠ **只增不改**，⛔ 不动 `items` 的形状 ✓
    item_ids: dict = {}

    # ⭐ 下界 + 唯一性断言（⚠ 本仓明训：**一个「数出来的」闸必须断言下界**，
    #   否则它塌到 0 也全绿；而 id 撞车会让「稳定 id」这件事静默失效）✓
    _ids = [it[3] for it in BACKUP_ITEMS]
    assert len(BACKUP_ITEMS) >= 4, f"⛔ 备份清单只有 {len(BACKUP_ITEMS)} 项（应为 ≥4）"
    assert len(set(_ids)) == len(_ids), f"⛔ 稳定 id 有重复：{_ids}"

    for path, critical, desc, item_id in BACKUP_ITEMS:
        if only_ids is not None and item_id not in only_ids:
            results[desc] = "skipped (--only 未选中)"
            continue
        item_ids[desc] = item_id
        if critical_only and not critical:
            results[desc] = "skipped (large, use --all)"
            continue
        # ⚠ 量源大小（⛔ 独立 try：量不出来记 null，⛔ 不许因此中断备份）
        try:
            src_bytes[desc] = _src_size_bytes(path)
        except Exception:
            src_bytes[desc] = None

        if not path.exists():
            results[desc] = "missing"
            continue

        # ⚠ #129（2026-09-19 修，审计发现）：**先查可用空间**。
        #   备份目录与 `market_data.db` **同在 D: 盘** ⇒ 盘满不只是「备份失败」，
        #   而是**活库写不进去**（SQLite 报错/锁异常）⇒ **打爆实盘**。
        #   判据：需要「源大小 × 1.2 + 500 MB 余量」的可用空间；不够就**跳过该件并写明**，
        #   而不是开始写、写到一半把盘填满。
        #   ⚠ 量不出来时**不阻断**（保守：让后面的拷贝自己失败，行为与改动前一致）。
        try:
            _need = _src_size_bytes(path)
            _free = shutil.disk_usage(backup_dir).free
            _margin = 500 * 1024 * 1024
            if _free < _need * 1.2 + _margin:
                results[desc] = (f"SKIPPED 空间不足: 需 {_need / 2**30:.2f}GB(×1.2) + "
                                 f"0.5GB 余量, 可用 {_free / 2**30:.2f}GB")
                continue
        except Exception:
            pass

        try:
            dest = backup_dir / path.name
            if path.is_dir():
                shutil.copytree(path, dest, dirs_exist_ok=True, ignore=_COPY_IGNORE)
                sz = sum(f.stat().st_size for f in dest.rglob("*") if f.is_file()) / 1024 / 1024
            elif path.suffix == ".db":
                _copy_sqlite(path, dest)          # ⚠ 不能 shutil.copy2，见函数注释
                sz = dest.stat().st_size / 1024 / 1024
            else:
                shutil.copy2(path, dest)
                sz = dest.stat().st_size / 1024 / 1024
            results[desc] = f"{sz:.1f} MB"
            _produced[desc] = round(sz, 3)
        except Exception as e:
            results[desc] = f"FAILED: {e}"

    # 写备份清单
    # ⚠⚠ 2026-09-25（`#134`，独立复核 + 我读码复核）：原 manifest **只记中文 key + 一个状态串**，
    #   ⛔ **不记源大小、也不记实际产出字节** ⇒ 事后**分不出**「备份成功」与「拷贝出 0 字节」。
    #   ✅ 本次**只增不改**（⚠ 向后兼容：`items` 的形态**一个字没动**，因为 `cleanup_old` 的守卫
    #   正是读它的 `… MB` 尾部）⇒ 新增两个独立字段：
    #     · `src_bytes`  = 每个源的**字节数**（`_src_size_bytes`，量不出来则 null）
    #     · `produced_bytes` = 本次**实际写出**的字节数（⚠ 缺项 = 该项没产出任何东西）
    #   ⭐ 于是「**本次备份是空的**」在 manifest 里**看得见** —— 与 `#132`（全空仍删旧）的守卫配套。
    #   ⚠ **未做**：`#134` 的另一半「中文 key」⇒ 改名会动到**人会读的**那份可读性，
    #     且当前**零程序消费者**（两条通路：`grep -rn "manifest.json"` 于 `src/`+`scripts/` 均空）
    #     ⇒ 属**格式变更**，归用户裁；本轮**不动**。
    # ⭐ 2026-09-30（`A119`）—— 加 `item_ids`：⭐ **只增不改**，`items` 一个字未动 ✓
    #   ⚠ 本条那半「中文 key」由此**两全**：人会读的 `items` 保持中文，
    #     程序要依赖的稳定标识走 `item_ids` ✓
    manifest = {"timestamp": timestamp, "items": results,
                "item_ids": item_ids,
                "src_bytes": src_bytes, "produced_bytes": _produced}
    with open(backup_dir / "manifest.json", "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)

    return results

def list_backups():
    """列出所有备份历史。"""
    if not BACKUP_DIR.exists():
        print("无备份历史")
        return
    for d in sorted(BACKUP_DIR.iterdir(), reverse=True):
        if d.is_dir():
            sz = sum(f.stat().st_size for f in d.rglob("*") if f.is_file()) / 1024 / 1024
            print(f"  {d.name}: {sz:.1f} MB")

def cleanup_old(max_keep: int = 10, results: dict | None = None):
    """保留最近 max_keep 个备份，删除更早的。

    ⚠⚠ **2026-09-25 加固（`#132`，独立复核发现 + 我读码复核）**：原实现**无条件**删——
    两个调用点（`:161`/`:167`）都在 `backup()` 之后**直接**调它，而 `results`（**自带每项状态**，
    失败值是 `"FAILED: {e}"`，见 `:124`）**只被打印、从没被判断**。
    ⇒ ⭐ **最坏形态：本次备份【全败】，它照样把最旧的 max_keep 之外的备份全删掉
       ⇒ 唯一的备份链断裂**（旧删了、新没有）。
    ⚠ **危险是靠什么挡着的**（准则 20）—— ⚠⚠ **原写法「`--all` 从未跑过」已【腐烂】**：
      它当时写「复核实测 `grep -c 全量备份 backup_log.txt` = **0**」，⛔ **而那是一个【值】，
      不是命令** ⇒ 09-25 15:37:39 那次全量备份一跑，这句话就成了**假陈述**。
      ⭐ **订正（2026-09-26）**：⛔ **不写值，写命令** ——
        `grep -c 全量备份 backup_log.txt`（每次现算；本仓准则：人手维护的数必然腐烂）
      ⭐ **而真正的答案【比原来更强】**：`--all` **已经跑过，且那一次跑在本加固【之后】**：
        · 本加固提交 = `85cc67c` **2026-09-25 11:45:38**
        · 那次全量备份 = **2026-09-25 15:37:39**（晚 3h52m）⇒ **跑的是已加固的版本** ✓
        · 日志自证（`backup_log.txt` 的「=== 全量备份 2026-09-25 15:37:39 ===」段）：
          **每一项都有字节数**（`分钟线训练数据(大): 10029.9 MB`，⛔ **不是 skipped**）
          ⇒ **无 FAILED ⇒ 清理被允许** ✓ 且 `删除旧备份: 20260915_153002` ✓
        ⇒ ⭐ **即：这条加固【已经历过一次真实的全量备份检验】**
          —— 这比原来的「从未执行」是**更强的证据**，⛔ 不是更弱的。
    ✅ **修法**：把 `results` 传进来，**至少一项产出了真实大小（`… MB`）才允许清理**，
      否则跳过并明说 —— 判据 = 「本次**有没有真的备到东西**」（见下方「判据加宽」注释）。
    ⚠ **失败方向是安全的**：这个改动只会让它**少删**（⛔ 不会多删）——
      代价是旧备份多留几个（`max_keep` 之外），下周成功后再清 ✓。
    ⚠ **⛔ 不按具体失败类型判**（`FAILED`/`missing`/`SKIPPED`/`skipped (large, …)`）—— 那会
      重犯「白名单漏类」的旧病；只看**有没有一项真的产出** ⇒ **全项「SKIPPED 空间不足」也拦** ✓。
    """
    if results:
        # ⚠⚠ **判据加宽（2026-09-25 二次加固）**：原只拦 `FAILED`，⚠ **漏了 09-19 记录的另一半**
        #   —— `evidence-20260919-defect-census.md:106` 逐字：「`:35` mkdir 在拷贝**前** ⇒
        #   **空目录+manifest 占排序首位 ⇒ 两头空**」⇒ ⭐ 目录按**时间戳名倒序**排，一个刚建的
        #   **空**目录照样**吃掉一个 max_keep 名额**，把最旧的挤出去 ⇒ **新的是空的、旧的被删**。
        #   ⚠ 而「全项 `missing`/`SKIPPED`」时它**不会** `FAILED` ⇒ 原判据**放行** ⇒ **漏**（准则 17）。
        # ⭐ 正确判据 = 「本次**有没有真的备到东西**」：**至少一项产出了大小**（`f"{sz:.1f} MB"`）
        #   才允许清理。⛔ 不看具体失败类型 —— 那会重犯「白名单漏类」的旧病。
        # ⚠⚠ **再收一格（我自证的 ⑤ 暴露了自己准则 18 复发）**：我原来把 `SKIPPED 空间不足`
        #   也算"产出" —— ⛔ **错**：那条恰恰是「**盘满了、什么都没拷**」⇒ ⭐ 这正是**最不该删旧备份**
        #   的时刻（新的是空的、删旧就是两头空）。⭐ **产出只认「真的产出了大小」**（`… MB`）。
        ok = [k for k, v in results.items() if str(v).endswith(" MB")]
        if not ok:
            print(f"  ⚠ 本次备份**没有任何一项产出**（⛔ 不清理：新的是空的、删旧会两头空）: "
                  f"{ {k: str(v)[:40] for k, v in results.items()} }")
            return
    if not BACKUP_DIR.exists():
        return
    dirs = sorted([d for d in BACKUP_DIR.iterdir() if d.is_dir()], reverse=True)
    for d in dirs[max_keep:]:
        shutil.rmtree(d)
        print(f"  删除旧备份: {d.name}")

if __name__ == "__main__":
    if "--list" in sys.argv:
        print("=== 备份历史 ===")
        list_backups()
    elif "--all" in sys.argv:
        print(f"=== 全量备份 {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} ===")
        results = backup(critical_only=False)
        for desc, status in results.items():
            print(f"  {desc}: {status}")
        cleanup_old(results=results)
    else:
        print(f"=== 关键备份 {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} ===")
        results = backup(critical_only=True)
        for desc, status in results.items():
            print(f"  {desc}: {status}")
        cleanup_old(results=results)
    print("\n完成")
