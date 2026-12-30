# 两条实测发现（2026-09-25，来自未收口核验片 3）

> ⚠ 两条都是**别人测出来、我独立复算过**的。⛔ 不是转述。

## 发现一：钩子目录是 `.githooks`，而 `.git/hooks/` 下只有 `*.sample`

**实测**：
```
$ git config --get core.hooksPath          → .githooks
$ ls .githooks/                            → pre-commit
$ ls .git/hooks/ | grep -v '\.sample$'     → （空）
```

⚠ **危害**：**看错目录会得出【相反的结论】** —— 查 `.git/hooks/` 的人会认定「本仓库没有 pre-commit」，
于是**绕闸/关闸**；而真正的三道闸在 `.githooks/pre-commit` 里**每一秒都在跑**。

⭐ **它与今天另一处同族**：`backup/`（单数，只有 rollback tsv）vs `backups/`（复数，`backup_data.py:18` 的真输出目录）
—— **一天之内两例「同一语义、两个目录」**。
⇒ 判据：**凡「某机制在不在」的断言，先取出它的【配置里写死的那个路径】**（`core.hooksPath` / 代码里的常量），
⛔ 别按**约定俗成的默认位置**去找。默认位置**不报错，只会给你一个「不存在」**。

## 发现二：pre-commit 的**其中一条**自出处方会**循环**

`.githooks/pre-commit:250-251` 打印的处方是：
```
python scripts/audit_write_paths.py --no-diff
git add docs/write-path-audit.snapshot.json
（然后）再 commit
```
而 `scripts/audit_write_paths.py:503` 的 `_load_prev()` **只读** `git show HEAD:<快照>`
⇒ ⚠ **快照此刻还没进 HEAD** ⇒ **再来一次 commit 时基准仍是旧快照 ⇒ 同一处差异仍在 ⇒ 再被拦** ⇒ **该处方会转圈**。

✅ **对的那条在 `.githooks/pre-commit:215`**（含 `--no-verify`）：
> 「**correct: commit the snapshot alone (--no-verify), then the code through this hook.**」

⚠ **危害的形状**：本仓的规矩是「**闸门会自己给处方，⛔ 别自己想办法绕**」——
而**两条处方里有一条是错的**，且**更显眼的那条（`250-251`，靠后=最后打印）是错的那条**。
⇒ 照它做的人会**反复被拦**，直到要么放弃、要么去用 `--no-verify` 把闸整个绕过（**那正是最坏的结果**）。

### 状态：⛔ 本轮**未改**（只登记）

⚠ 改它 = **改钩子行为** ⇒ 属本仓「写面/闸门」范畴，**需用户点名那个动作**。
可选的修法（⛔ 未实施，仅列出）：
- (a) 把 `:250-251` 的处方改成与 `:215` 一致（加上「**先 `--no-verify` 单独提交快照**」那一步）；
- (b) 或让 `_load_prev()` 在 `HEAD` 没快照时**读工作区**（⚠ 但那会削弱「必须单独提交」的设计 ⇒ 不建议）。

## 附：一条同批的**未核**（如实标）

核验片 3 报「`#151` 记『因子 33 vs 登记 32，缺 holder_change』⇒ 实测 **44 vs 32，缺 12**」。
⚠ **我按名字 import 复算失败**（`MECHANISM_FAMILY` 不在 `src/agent/factor_generator`）⇒ **未核**。
⛔ 既不采信也不否认；下一轮要复算须先**找到那个符号真正的定义处**。
