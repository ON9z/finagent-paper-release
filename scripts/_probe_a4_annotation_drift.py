# -*- coding: utf-8 -*-
"""A4 探针（只读）：`.githooks/pre-commit` 失败消息里那 12 行【注解】相对【常跑名单】是否已经漂移。

⭐ 复用已有尺子：把 tests/test_precommit_guard_list_entries_exist.py 的
   _guard_list_entries 直接 import 过来，⛔ 不另写一个解析器（准则：先问谁已经产生过它）。

⚠ 本文件【只读】—— 默认连 .githooks/pre-commit 都不改；喂靶是在内存里改字符串。

## 判据（为什么这里必须自证）
它原本只会 print。⚠ 而 print 版的坏法 = **空满足**：正则一旦写错，ann 解析成 []
⇒ `missing` 也是 [] ⇒ 与「真的没有漂移」**打印完全相同**。
⇒ 所以本文件跑完主体后**喂一个已知坏样本**（把一条注解改成不存在的测试名），
  要求它**必须**报出那一条。答不出 ⇒ 这条判据是哑的，⛔ 它的「0 漂移」不算证据。

## 判据（两条，互相独立）
① 注解里的名字必须 ∈ 常跑名单（否则消息在描述一个已不存在的守卫）
② 注解里的名字必须有对应 tests/<名字>.py（否则它在描述一个没有实现的守卫）
"""
import importlib.util
import pathlib
import re
import sys

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
HOOK = ROOT / ".githooks" / "pre-commit"
TEST = ROOT / "tests" / "test_precommit_guard_list_entries_exist.py"

spec = importlib.util.spec_from_file_location("_pgle", TEST)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

# 注解行形状：  echo "    * test_xxx = 人话"
ANN = re.compile(r'echo "\s*\* (test_[a-z0-9_]+)\s*=')


def drift(text):
    """→ (常跑名单, 注解, 注解不在名单的, 注解没有测试文件的)"""
    loop = mod._guard_list_entries(text)
    ann = ANN.findall(text)
    missing = [a for a in ann if a not in loop]
    nofile = [a for a in ann if not (ROOT / "tests" / (a + ".py")).is_file()]
    return loop, ann, missing, nofile


def main():
    text = HOOK.read_text(encoding="utf-8")
    loop, ann, missing, nofile = drift(text)

    print("常跑名单条目数 :", len(loop))
    print("注解行数       :", len(ann))
    print("注解去重后     :", len(set(ann)))
    print("注解有重复项吗 :", len(ann) != len(set(ann)))
    print("注解里【不在常跑名单】的条目 :", missing, "=> 个数", len(missing))
    print("注解里【没有测试文件】的条目 :", nofile, "=> 个数", len(nofile))
    print("名单里【没有注解】的条目数 :", len([e for e in loop if e not in set(ann)]))
    for i, l in enumerate(text.split("\n"), 1):
        if "_grn} ran just now" in l:
            print("声明行 :%d : %s" % (i, l.strip()))

    # ⭐ 自证：注释里那条 "test_gf_corpus_matches_registry" 在名单里是 `...registry \`（续行），
    #    在注解里是 `...registry =`（等号）⇒ 带等号的这个串只在注解里出现一次。
    bad = "test_bogus_zzz_nonexistent ="
    mut = text.replace("test_gf_corpus_matches_registry =", bad)
    if mut == text:
        print("⛔ 喂靶失败：锚点串没找到 ⇒ 钩子被改过 ⇒ 本次「0 漂移」不作数（⚠ 不是通过）")
        return 2
    _, _, b_missing, b_nofile = drift(mut)
    print("---- 喂靶（把一条注解改成假名）----")
    print("missing :", b_missing)
    print("nofile  :", b_nofile)
    want = ["test_bogus_zzz_nonexistent"]
    if b_missing != want or b_nofile != want:
        print("⛔ 判据对已知坏样本没红 ⇒ 它是哑的 ⇒ 上面那个 0/0 不算证据")
        return 3
    print("✅ 判据自证通过：喂靶后 missing/nofile 都恰好命中那一条")
    return 0


if __name__ == "__main__":
    sys.exit(main())
