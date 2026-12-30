# 分片报告：mem-audit-w

> 队：session-36378bd5
> 描述：Audit memory for unverified assertions B
> 分身文件：`agent-amem-audit-w-c697a3a523296fa1.jsonl`
> 来源：该 transcript 的最后一条 assistant 文本（未改动一字）

---

补发已发出。要点：

**前提纠正**：那张「仍然成立」表**没有**被截断 —— 我发出的是全 8 行，末行就是 `env-google-blocked-cn.md:14-17`。所以没有"剩余行"可补发。

**但你的追问查出了真漏报**：该表只覆盖 **3/5** 个 `env-*` 文件，`env-model-download-cn.md` 与 `env-tasklist-unreliable.md` 我读了却**没进任何一节**。这是覆盖缺口，不是渲染问题。

补发的三条增量：

1. **`env-tasklist-unreliable.md:30-32` 存疑** — 它引用的本地化串 `2026年9月17日` 今日**未复现**（实测 RAW=`09/23/2026 13:08:29`，美式格式）。但该条**建议本身仍成立**（格式确实不稳定，必须显式 `ToString`）⇒ 证据句过期，结论不受影响。同文件 `:34-35` 的 `Get-CimInstance → CommandLine` 手段**复现 ✅**。

2. **git flag 根因**：shell 现实无歧义 —— finagent 是真仓库（`.git` 真目录、toplevel 正确、`status` 可跑、无 `GIT_DIR` 覆盖）。关键线索：本会话**项目目录名 `C--Users-<USER>` = `C:/Users/<USER>`**（finagent 的**父目录**），而我实测该父目录 **`fatal: not a git repository`** ⇒ 若 harness 取项目根而非 cwd，false 可被完全解释。**两半都实测，harness 取哪个我没读实现 ⇒ 标【未核·假说】。** 副产品：`HEAD` 在 **`nightly/20260922-fixes`**，不是默认分支。

3. **未核清单 7 条**已完整列出，含 `ollama` 是否仍安装（"不在 PATH"是**双向可错**的代理量，我**没下结论**）与弱词命中未穷举的覆盖缺口。

全程只读，未写任何文件、未做 git 写操作；标【未核】的均未当结论使用。
