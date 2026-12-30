"""迁移 FileCache (11K JSON文件) → SQLiteCache (单文件).

步骤:
  1. 读取所有 *.json 文件
  2. 导入 SQLiteCache
  3. **逐条回读**验证
  4. 只删除**确实导入成功**的那些

⚠⚠ **2026-09-26 加固（账本 `#118`）—— 原版是【会删错文件的破坏性脚本】**

原版逐字的两处缺陷（⛔ 我未运行它，读码定案）：

**① 删错集合**：原 `for f in json_files:` ⇒ 删的是**全部扫到的**文件，
⚠ 而 `json_files` 里有**两类【从未被导入】的文件**：
  · `skipped_expired`（原 `:42-43` `continue` —— **过期跳过，根本没 import**）
  · `errors`（原 `:49-50` —— **解析失败**）
⇒ ⭐ **它们在【没被导入】的情况下被删掉了 ⇒ 永久丢数据。**

**② 校验弱**：原 `if imported > 0 and stats['entry_count'] >= imported:` ——
⚠ `entry_count` 是**缓存库里的总行数**，**含迁移前就存在的行** ⇒
⭐ **分母不是「本次导入了多少」** ⇒ 这个比较**证明不了**本次导入成功。

⇒ 本版三条：
  ① **默认 dry-run**（⛔ 不加 `--apply` 一个文件都不删）—— 与 `clean_test_orders.py` /
     `rollback_300438.py` 同一处方：**危险动作必须显式**；
  ② **只删 `imported_files`**（成功导入时才 append）；
  ③ **逐条回读**：`sqlite_cache.get(f.stem)` 必须非 None，缺任一 ⇒ **不删**并列出。

⚠ **`CACHE_DIR` 保持【模块级常量】**（这是本条能被安全测试的前提）——
⚠ 若哪天有人把它挪进函数体，本文件的所有测试会**静默地对真目录动手** ⇒
`tests/test_migrate_cache_deletes_only_imported.py` 里有一条**静态断言**守着这件事。

用法:
    python migrate_cache.py            # 只看会删哪些（默认，⛔ 不删）
    python migrate_cache.py --apply    # 真删（需显式）
"""
import argparse
import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, ".")
from src.utils.sqlite_cache import SQLiteCache

CACHE_DIR = Path(r"<EXCLUDED_DATA_ROOT>\cache")


def migrate(apply: bool = False) -> dict:
    print("=== Cache Migration: FileCache → SQLiteCache ===\n")

    # 1. 统计旧文件
    json_files = list(CACHE_DIR.glob("*.json"))
    print(f"[1/4] 旧 FileCache: {len(json_files)} 个 JSON 文件")

    # 2. 导入到 SQLiteCache
    sqlite_cache = SQLiteCache(CACHE_DIR)
    imported = 0
    skipped_expired = 0
    errors = 0
    imported_files: list[Path] = []          # ★ #118 ①：只记【真的导入成功】的

    for f in json_files:
        try:
            with open(f, "r", encoding="utf-8") as fh:
                entry = json.load(fh)

            data = entry.get("data")
            cached_at = entry.get("_cached_at", 0)
            ttl = entry.get("_ttl", sqlite_cache.default_ttl)

            # 检查是否过期
            if time.time() - cached_at > ttl:
                skipped_expired += 1
                continue                          # ⚠ 过期 ⇒ ⛔ 不进 imported_files

            # key 是文件名的 MD5 哈希
            key = f.stem
            sqlite_cache.set(key, data, ttl=int(ttl))
            imported += 1
            imported_files.append(f)              # ★ 只有走到这里才算「可删」
        except (json.JSONDecodeError, OSError):
            errors += 1                           # ⚠ 解析失败 ⇒ ⛔ 不进 imported_files

    print(f"[2/4] 导入结果: {imported} 导入, {skipped_expired} 过期跳过, {errors} 错误")

    # 3. ★ #118 ②：**逐条回读**验证 —— ⛔ 不再用「库内总行数」当分母
    missing = [f.stem for f in imported_files if sqlite_cache.get(f.stem) is None]
    stats = sqlite_cache.stats()
    print(f"[3/4] SQLiteCache: {stats['entry_count']} 条, "
          f"{stats['total_size_bytes']/1024/1024:.1f} MB")
    print(f"      本次导入 {imported} 条 · 回读缺失 {len(missing)} 条")

    # 4. 删除旧文件 —— ⚠ 只删【导入成功且回读得上】的那些
    if missing:
        print(f"[4/4] ⚠ 回读缺失 {len(missing)} 条 ⇒ **保留全部旧文件**，一个都不删")
        print(f"      missing[:20] = {missing[:20]}")
        return {"imported": imported, "deleted": 0, "missing": missing,
                "dry_run": not apply}

    if not imported_files:
        print("[4/4] 本次没有成功导入任何文件 ⇒ ⛔ 无物可删")
        return {"imported": 0, "deleted": 0, "missing": [], "dry_run": not apply}

    if not apply:
        print(f"[4/4] [dry-run] 将删除 {len(imported_files)} 个旧 JSON 文件"
              f"（⛔ 过期/错误的 {skipped_expired + errors} 个**不在其中**）；"
              f"确认后加 `--apply`。")
        return {"imported": imported, "deleted": 0, "missing": [],
                "dry_run": True, "would_delete": len(imported_files)}

    removed = 0
    for f in imported_files:                  # ★ 只遍历 imported_files
        if f.name == "cache.db":              # ⚠ 保留原判据（虽然 .json glob 本不会命中）
            continue
        try:
            f.unlink()
            removed += 1
        except OSError:
            pass
    print(f"[4/4] 删除 {removed} 个文件（⛔ 过期/错误的 {skipped_expired + errors} 个已保留）")

    print("\n=== 完成 ===")
    return {"imported": imported, "deleted": removed, "missing": [], "dry_run": False}


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="FileCache → SQLiteCache 迁移（默认只预览）")
    ap.add_argument("--apply", action="store_true",
                    help="真的删除旧 JSON 文件。⛔ 不加就只有预览。")
    a = ap.parse_args()
    migrate(apply=a.apply)
