# -*- coding: utf-8 -*-
"""轮 177 · 冻结问题② —— 把两个【非权威】备份目录并入权威目录 B。

⭐ 权威判定（⛔ 不自创）：本仓被跟踪代码里 **只有一行** 提到这个名字 ——
   `scripts/_cleanup_23_20260929.py:27` 指向 `~/.claude/projects/C--Users-<USER>/memory-backups`（= B）。
   且常驻规则 NOW.md 逐字写「备份写进 `memory-backups/`，⛔ 别落 `memory/`」⇒ B 合规、C（在 memory/ 里）违规。

⭐⭐ 三条实测（⛔ 不是假设）：
   ① A∩B 同名 0 个 / 同内容 0 个；C∩B 同名 0 个 / 同内容 0 个 ⇒ **没有任何东西会被覆盖**。
   ② 全仓 11 处扫记忆目录的代码 **全是** 非递归 `glob("*.md")`，`rglob` **0 处**；
      C 里 4 个文件的名字**连 `.md` 结尾都不是** ⇒ C 对索引 **结构性不可见** ⇒ 它是「脏」不是「危害」。
   ③ ⚠ A 在两次测量之间从 25 → 27 个文件 ⇒ **还有对等窗口在写它** ⇒ ⛔ 本次移动是【半个修复】，
      另一半（写者）在 git 里改不到 ⇒ 必须在锚点里写死**权威路径**，并【下一轮复量 A 是否回长】。

⚠ 纪律：枚举成**显式清单**（⛔ 不用通配符）· **只移动不删除** · 逐个核对 sha256 · 默认干跑，`--apply` 才动。
"""
from __future__ import annotations

import hashlib
import pathlib
import shutil
import sys

HOME = pathlib.Path(r"C:/Users/<USER>/.claude")
B = HOME / "projects" / "C--Users-<USER>" / "memory-backups"          # ⭐ 权威（唯一被跟踪代码指向）
A = HOME / "memory-backups"                                          # ⚠ 全局目录（我的临时脚本写的）
C = HOME / "projects" / "C--Users-<USER>" / "memory" / "memory-backups"   # ⚠ 在扫描命名空间里


def sha(p: pathlib.Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main() -> int:
    dry = "--apply" not in sys.argv
    for nm, d in (("A", A), ("B", B), ("C", C)):
        print("%s = %s  存在=%s" % (nm, d, d.exists()))
    if not B.is_dir():
        print("⛔ 权威目录 B 不存在 ⇒ 停")
        return 1

    b_before = sorted(p.name for p in B.iterdir() if p.is_file())
    b_hash = {p.name: sha(p) for p in B.iterdir() if p.is_file()}
    print("\nB 改前：文件数 %d · 总字节 %d" % (len(b_before), sum(p.stat().st_size for p in B.iterdir() if p.is_file())))

    moved = []
    for nm, src in (("A", A), ("C", C)):
        if not src.is_dir():
            print("%s 不存在 ⇒ 跳过" % nm)
            continue
        # ⭐ 显式清单，⛔ 不用通配符
        files = sorted(p for p in src.iterdir() if p.is_file())
        subs = [p for p in src.iterdir() if p.is_dir()]
        print("\n--- %s：%d 个文件 · %d 个子目录 ---" % (nm, len(files), len(subs)))
        if subs:
            print("   ⚠ 子目录:", [p.name for p in subs], "⇒ ⛔ 停（不在本轮范围）")
            return 2
        for p in files:
            dst = B / p.name
            if p.name in b_hash:
                same = b_hash[p.name] == sha(p)
                print("   ⛔ 重名: %s（同内容=%s）⇒ 停（本轮要求的 0 冲突不再成立）" % (p.name, same))
                return 3
            h = sha(p)
            print("   %-72s %7d B  sha=%s" % (p.name[:72], p.stat().st_size, h[:12]))
            moved.append((nm, p, dst, h, p.stat().st_size))

    print("\n待移动：%d 个 · 共 %d 字节" % (len(moved), sum(m[4] for m in moved)))
    if dry:
        print("(dry-run ⇒ ⛔ 未动。加 --apply 才动)")
        return 0

    done = 0
    for nm, src, dst, h, sz in moved:
        shutil.move(str(src), str(dst))          # ⭐ 只移动
        if not dst.exists() or sha(dst) != h or dst.stat().st_size != sz:
            print("⛔ 移动后校验失败:", dst)
            return 4
        if src.exists():
            print("⛔ 源仍在:", src)
            return 4
        done += 1
    print("✅ 移动并逐个核对 sha：%d/%d" % (done, len(moved)))

    b_after = sorted(p.name for p in B.iterdir() if p.is_file())
    print("\nB 改后：文件数 %d（+%d）· 总字节 %d" % (
        len(b_after), len(b_after) - len(b_before), sum(p.stat().st_size for p in B.iterdir() if p.is_file())))
    print("B 原有文件仍在:", all(n in b_after for n in b_before))
    print("B 原有文件未被改:", all(sha(B / n) == b_hash[n] for n in b_before))

    # ⚠ C 必须【离开】被扫描的命名空间 ⇒ 空目录删掉（空目录的删除可逆：mkdir 即可）
    for nm, src in (("A", A), ("C", C)):
        if src.is_dir():
            left = list(src.iterdir())
            if not left:
                if nm == "C":
                    src.rmdir()
                    print("C 空目录已删（⛔ 在 memory/ 里）⇒ 现在还在吗:", src.exists())
                else:
                    print("A 空目录【保留】（⚠ 对等窗口可能还在写它；删了会让它的 mkdir 缺省行为不确定）")
            else:
                print("⚠ %s 还剩 %d 项（⛔ 没搬空）" % (nm, len(left)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
