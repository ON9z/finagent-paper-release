# DeepSeek 咨询（2026-09-29 · 第六轮）：测试本身那 16.3 s —— snapshot 落地 + 下一个大头

> ⚠ 提问已**抽象化**（⛔ 不含项目内部路径、⛔ 不含凭据、⛔ 不含用户数据）。
> ⚠ 用户逐字：「**优化解决，提高效率，优化 token，减少冗余、大幅度减少机制拖累任务执行速度**」。

## 我的提问（全文）

> ⭐ 直接给结论与可执行形状，⛔ 不要长篇推理。
> 
> 【已落地并实测】上一轮你给的「合并 pytest 调用」我已落地：**21,101 → 17,237 ms（N=3，省 18.3%）**，
> 三个喂靶全过（干净绿 / 故意红且指名 / fail closed）。⚠ 但那 17.2 s 里**约 16.3 s 是测试本身**。
> 
> ════ 我这一轮新量的数（⚠ 全部实测，⛔ 不是估算）════
> **A. 分离 collection 与 run（每个测试文件各跑一次）**：
> `--collect-only -q` 恒定 **632–657 ms**（8 个样本）· `-q` 为 **728–3,679 ms**。
> ⇒ ⭐ **12 文件 × ~640 ms ≈ 7.7 s** 是「进程启动 + 收集」那一块（⚠ 已被上一轮的合并解掉大部分）。
> 
> **B. 一次性跑 12 个文件：共 15.58 s / 54 passed / 1 xfailed**，最慢的 12 条 durations：
> ```
> 2.06s  <被测对象 A>  ::test_every_call_passes_skip_slippage_explicitly_KNOWN_RED
> 2.02s  <被测对象 A>  ::test_census_is_not_vacuous
> 0.90s  <被测对象 B>  ::test_census_is_not_vacuous
> 0.79s  <被测对象 C>  ::test_task_name_census_is_not_vacuous
> 0.77s  <被测对象 C>  ::test_no_ops_doc_names_a_phantom_task
> 0.76s  <被测对象 C>  ::test_checker_is_not_vacuous_on_a_known_bad_line
> 0.75s  <被测对象 B>  ::test_no_new_readers_beyond_the_allowlist
> 0.65s  <被测对象 B>  ::test_allowlist_entries_still_exist
> 0.48s/0.47s/0.46s/0.40s  （四个更小的）
> ```
> ⭐⭐ **关键观察**：⭐ **`test_census_is_not_vacuous` 这个形状出现在【4 个不同的测试文件】里**
> （⚠ 分别 2.02s / 0.90s / 0.79s / 0.40s）⇒ ⭐ **它们各自都在【独立扫全仓的跟踪文件】** ✓
> 
> **C. 这些测试在干什么**（⚠ 从它们的 docstring 读来的）：都在**扫跟踪文件**——
> 统计某类东西（0 字节垃圾 / 悬空引用 / 幽灵任务名 / 死读者 / 账本标记歧义），
> ⭐ 而且**每一条都自己带一个「下界断言」**（`visited >= 3000` 之类）防「扫描器坏了 ⇒ 空满足」。
> 
> ════ 问题 ════
> 【Q1】⭐⭐ 请给**落地形状**（⚠ 你的上一轮回复里给了 `conftest.py` 的 session-scoped snapshot +
>   `repo_unchanged` 断言；这次请给**能不能用、以及要改哪些地方**）：
>   ⇒ ⭐ 12 个测试文件里**有几个能改用同一个 snapshot**？⚠ 请给**判定规则**
>   ⚠ 特别是：有的测试**可能故意要看「未经快照」的原始状态**（⚠ 例如「0 字节垃圾」那条要能看见**新冒出来的**文件）
>   ⇒ ⭐ **快照该在什么时候取**（⚠ 取早了会看不见「跑测试期间被创建的东西」）✓
> 【Q2】⭐ **喂靶设计**：⚠ 我上一轮踩过一个坑（⚠ 我的探针文件名带扩展名 ⇒ 扩展名里的 ASCII 字母让它**恒不为命中** ⇒
>   我以为「闸坏了」）⇒ ⭐ **请给这套改动的喂靶清单**，⚠ 并特别指出**「快照改坏了会怎么表现」**（⚠ 我担心它变成**静默漏扫**）。
> 【Q3】⭐⭐ **「大幅减少机制拖累」的下一个大头在哪？** ⚠ 请给**排序**（⚠ 我现在的账）：
>   · 提交前钩子 **17.2 s/次**（⚠ 本会话 76 笔 ≈ 22 分钟）—— ⚠ 其中测试本身 ~16.3 s
>   · 会话启动链 **3.46 s/次**
>   · 每会话自动加载 **约 28 KB**（项目指令 11.1 KB + 记忆索引热层 17 KB）—— ⚠ 从 52.3 KB 降下来的
>   · ⭐ 记忆索引的**匹配能力弱**（⚠ 独立查询集上 recall@5 仅 0.25；⚠ 你上一轮算过：覆盖只解释 ~8.5pp，匹配弱是大头）
>   · ⚠ 本会话 76 笔提交里「机制类」= 49 笔（⚠ 但那是我自己分类的，**是代理量**）
> 【Q4】⭐ **token 方向**：⚠ 上面「自动加载 28 KB」是**字节**，⛔ 不是 token ⇒
>   ⭐ **请给一个「在无外部工具的情况下，估 token」的可执行形状**（⚠ 我要的是**同口径可比**，⛔ 不是精确）。
> 【Q5】⚠ **我漏了什么**？（请主动列，⛔ 别只答我问的。）
> 【Q6】⚠ **为假条件**：什么观察会证明你给的方案是错的？
> 
> ════ 共同约束 ════
> · 单人系统，注意力是唯一稀缺资源 ⇒ 便宜可维护，⛔ 不接受「要天天盯」。
> · 元规则：**先量再改**·「跑了」≠「数据变了」· ⛔ 不许静默降级。
> · ⚠ 我今晚**同一个形状的仪器错犯了 7 次**（⚠ 内容没变，是我的尺子/引用/比较坏了）⇒
>   ⭐ 所以**凡是你给的判据，请连「怎么知道它坏了」一起给** ✓

### 结论（`content`）

## Q1 落地形状：能用，但只先改 4/12

**结论**：先只把 4 个 `test_census_is_not_vacuous` 视为可共享 session snapshot 的候选。其余 8 个逐个按下面规则判；不要一次全改。

**判定规则，全满足才可共享同一个 session snapshot**  
| 条件 | 可共享 |
|---|---|
| 只读，不写真实仓 | ✅ |
| 输入只看 tracked 文件列表 + 内容 | ✅ |
| 不要求看见 pytest 运行期间新建/修改的文件 | ✅ |
| 不依赖 untracked / ignored / mtime / 权限 / git index 临时态 | ✅ |
| 有 `visited >= N` 下界，且额外有目标类别命中 >=1 | ✅ |
| 测试自己创建真实仓内文件 | ❌ 改 `tmp_path` 或 fresh snapshot |
| 要看“新冒出来的 0 字节垃圾” | ❌ 不能用早先 snapshot |
| 扫 untracked/ignored | ❌ 除非 snapshot 明确包含同口径 |
| 只读固定文件/已知坏行 | 不需要全仓 snapshot |

**快照取时**：pytest collection 后、第一个测试前，session-scoped autouse guard 取 state；`repo_snapshot` 第一次被请求时取内容。不要跨 session 持久缓存。需要看运行中新建文件的测试，用 function-scoped fresh 或实时扫描。

**改哪些地方**  
1. 加 `conftest.py`。  
2. 把测试里的 `git ls-files` + 逐文件读替换成 `repo_snapshot.files` / `repo_snapshot.read(rel)`。  
3. 保留每个测试自己的下界；再加 `target_hits >= 1`。  
4. 写仓测试改 `tmp_path` 或标记 fresh。  
5. `repo_state_guard` 排除 `.pytest_cache` / `__pycache__`。

```python
# conftest.py
import subprocess, pathlib, pytest

ROOT = pathlib.Path.cwd()

def _git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)

def _tracked():
    out = _git("ls-files", "-z")
    return [p for p in out.decode().split("\0") if p]

def _state():
    return b"\0".join([
        _git("rev-parse", "HEAD"),
        _git("status", "--porcelain=v1", "-z", "--untracked-files=all"),
        _git("ls-files", "-z"),
    ])

class Snapshot:
    def __init__(self):
        self.root = ROOT
        self.files = _tracked()
        self.state = _state()
        self.text = {}
        for rel in self.files:
            p = ROOT / rel
            if p.is_file():
                self.text[rel] = p.read_text(encoding="utf-8", errors="surrogateescape")
        if len(self.files) < 3000:          # 按你项目真实下界改
            raise RuntimeError(f"snapshot too small: {len(self.files)}")

    def read(self, rel):
        if rel not in self.text:
            raise FileNotFoundError(rel)     # fail closed，禁止默认空串
        return self.text[rel]

@pytest.fixture(scope="session")
def repo_snapshot():
    return Snapshot()

@pytest.fixture(scope="session", autouse=True)
def repo_state_guard():
    start = _state()
    yield
    if _state() != start:
        raise AssertionError("repo changed during pytest session")
```

---

## Q2 喂靶清单 + 快照坏法

**喂靶清单**  
1. 干净绿：正常全跑，期望 54 passed / 1 xfailed。  
2. 快照空/截断：把 `snapshot.files` 砍到 0 或少量，期望所有依赖测试红，且报 `snapshot too small` / `visited < N`。  
3. 目标删除：从 snapshot 删掉一个已知 0 字节/幽灵任务/死读者文件，期望对应 census 红并指名路径。  
4. 内容截断：把某目标文件内容置空，期望内容相关测试红。  
5. 新建可见：测试内创建真实目标文件，旧 session snapshot 下应红；fresh 扫描下应绿。若旧 snapshot 下绿 = 静默漏扫。  
6. 污染仓：测试中写一个真实 tracked 文件，期望 session teardown 红。  
7. 探针过滤：先让 scanner 打印候选，确认探针在列。不要用 `.probe`；用真实模式，如 0 字节文件、精确 phantom 名、精确 allowlist 假读者。  
8. 指名失败：每个探针必须让特定测试失败，stderr 含探针相对路径 + 类别名。  
9. fail closed：snapshot 读不存在文件必须抛错，不能返回 `""`、不能 skip、不能 xfail。

**快照改坏的典型表现**  
- 静默漏扫：测试仍绿，`visited` 仍过下界，总时间下降。  
- 防法：每个 census 必须有 `target_hits >= 1`；删目标文件必须红；`len(snapshot.files)` 取时和 `git ls-files` 同口径校验。  
- 只靠 `visited >= 3000` 不够：漏掉 1 个目标文件时它不会触发。

---

## Q3 下一个大头排序

| 排名 | 项目 | 判断 | 下一步 |
|---|---|---|---|
| 1 | pre-commit 每次全量跑 | 17.2s × 76 ≈ 22min | 分层：commit 跑 fast/受影响；push/手动跑 full。已知红靶必须在 fast 红 |
| 2 | 测试本身重复全仓扫描 | 4 个 census 已 4.11s，其他慢扫更多 | 先改 4 个 session snapshot，预计省 3–5s/次 |
| 3 | 记忆索引 recall@5 0.25 | 不直接耗时，但造成重复找/机制类提交 | 优先改查询生成与匹配，不先扩覆盖 |
| 4 | 会话启动链 3.46s/次 | 次数多才有意义 | 懒加载、缓存，但必须 fail closed |
| 5 | 自动加载 28KB | 先估 token 再砍 | 砍高频不用的片段，不砍安全规则 |

机制类提交 49/76 是结果指标，不是直接优化对象。根因优先看：pre-commit 等待、索引召回差、模板重复。

---

## Q4 token 估法：固定公式，同口径

无外部工具时，不要用 `bytes/4` 混叫 token。固定这个：

```python
def est_tokens(s: str) -> int:
    ascii_chars = sum(1 for c in s if ord(c) < 128)
    non_ascii = len(s) - ascii_chars
    return (ascii_chars + 3) // 4 + non_ascii
```

命令形状：

```bash
python - <<'PY'
import pathlib, sys
def est(s):
    a=sum(1 for c in s if ord(c)<128)
    n=len(s)-a
    return (a+3)//4 + n
for f in sys.argv[1:]:
    s=pathlib.Path(f).read_text(encoding='utf-8')
    print(f, len(s.encode('utf-8')), est(s))
PY 项目指令 记忆索引热层
```

记录 `bytes` 和 `est_tokens` 两个数。以后只比 `est_tokens`。28KB 不能直接叫 28k token；中文多时按此公式可能约 9k 量级。

---

## Q5 你漏了什么

- `.pytest_cache` / `__pycache__` 会让 `repo_unchanged` 误报，必须排除。  
- xdist：每个 worker 一份 session snapshot，guard 会互相误报；单人先禁用或隔离。  
- snapshot 可能只省 I/O，不省 CPU 正则/解析；先量构建 snapshot 时间。  
- untracked / ignored：若扫描包含它们，snapshot 必须同口径包含，否则漏扫。  
- mtime / 权限 / symlink / CRLF / git index 状态：只存文本会漏。  
- 测试顺序 / 随机化：写仓测试会污染后续。  
- 子进程和 cwd：snapshot 不能替代 subprocess 行为。  
- 失败未指名：红但不指名，仪器仍坏。  
- pre-commit 分层若漏跑已知红靶，就是静默降级。  
- 记忆 recall 提升后，若机制类提交不降，说明根因不只在索引。

---

## Q6 为假条件

- 干净跑 `repo_state_guard` 就红：排除规则不足，方案不可用。  
- snapshot 构建时间 > 节省时间：ROI 判断错。  
- 删除 snapshot 中目标文件后测试仍绿：下界/目标命中断言不足。  
- 新建目标文件在旧 session snapshot 下仍绿：静默漏扫，不能共享。  
- pre-commit fast 分层漏过已知红靶：分层错。  
- recall@5 提升到明显更高但机制类提交不降：索引不是大头。  
- token 估法排序与真实 token 排序反转：公式不可比。  
- 12 文件里多数必须 fresh/实时：session snapshot 不是下一个大头。

### 推理链（`reasoning_content`）

我们需要回答用户。用户要求直接给结论与可执行形状，不要长篇推理。需要用中文。需要针对 Q1-Q6 给出落地形状、判定规则、喂靶清单、排序、token估法、遗漏、为假条件。必须简洁，但覆盖。需要理解上下文：上一轮给了合并 pytest 调用，现已落地。现在测试总时间 15.58s 12 files 54 passed 1 xfailed。关键 test_census_is_not_vacuous 4 files 各自扫全仓。他们想用 session-scoped snapshot + repo_unchanged 断言，但担心某些测试需看未快照原始状态，比如 0字节垃圾需要看见新冒出来文件。问 12 个测试文件有几个能改用同一 snapshot？判定规则。快照什么时候取（取早看不见跑测试期间创建东西）。喂靶设计，包括快照改坏表现，担心静默漏扫。Q3 下一个大头排序。Q4 token估法无外部工具，同口径。Q5遗漏。Q6为假条件。约束：单人系统，便宜可维护，不天天盯。元规则先量再改，跑了≠数据变了，不许静默降级。仪器错7次，判据连坏法。

需要设计具体方案。可能用户希望具体落地形状：conftest.py session fixture snapshot; 判定规则 based on test nature: 只读扫描且不写仓? 需要区分测试是否依赖“当前工作区完整未过滤列表” vs “测试期间创建文件”。快照如果只捕获 tracked files? 他们提到扫跟踪文件。test_census_is_not_vacuous 统计某类东西（0字节垃圾/悬空引用/幽灵任务名/死读者/账本标记歧义）。有的可能故意要看“未经快照”原始状态，例如 0 字节垃圾那条要能看见新冒出来的文件。若要能看见测试期间新创建东西，则不能使用早先快照，除非测试自身创建文件后立即调用扫描函数而不是读取 snapshot。关键：snapshot 应缓存的是“扫描结果/文件列表内容”，不是替代扫描函数对实时文件系统的读取？ 如果测试是验证扫描器非空，它们调用扫描器函数（可能读 git ls-files / 文件内容）。若我们在 session 开始时把扫描器输出缓存，那测试期间创建文件将不可见；如果是防静默漏扫，不该缓存。更好的方案：缓存昂贵的“仓库只读扫描原料”：git ls-files + 每个 tracked file 的内容哈希/文本？ 但测试可能只需列表和某些解析。需要具体。用户上一轮已有 session-scoped snapshot + repo_unchanged 断言。他们问能不能用、改哪些地方。12文件里有几个能改用同一个 snapshot？判定规则。我们可以给：不能一刀切；能用的只限“只读、且断言语义是历史/全仓快照一致性，不要求观察本次 pytest 运行期间创建的新文件；并且在 fixture 取 snapshot 到测试读取之间仓库不应变化”。对于会创建/删除文件、monkeypatch 文件系统、依赖实时 mtime/git status/未跟踪文件的测试，不能用早先 snapshot。判定规则：
1) 测试是否自己写仓？是 -> 不用共享 snapshot，或使用它自己的临时仓/子进程。
2) 测试是否要求“运行中新建文件可见”？是 -> 不用早先 snapshot；要么在测试内取新 snapshot，要么调用实时 scanner。
3) 被测函数是否接受 repo root / file list / content provider？若是纯函数，可传 snapshot。
4) 断言是否是下界 visited >= N 防真空？若是，快照 + repo_unchanged 可保留 visited 下界，但必须让 visited 来自 snapshot 尺寸，且对快照取后变化 fail closed。
5) 测试是否依赖 git 未跟踪/ignored/零字节? 如果扫 tracked only，snapshot 可。若扫工作树包含 untracked，不能用缓存的 git ls-files 或需 snapshot include untracked。
6) 测试是否在 session 内会改变文件内容/任务名？如果 pytest 里其他 fixture 或测试创建文件，快照必须取在“所有会改仓的测试之前”，否则只能用于只读分组；但若测试只读且按顺序，快照可以先取，run 后 repo_unchanged 断言。但若前面测试已创建文件，快照晚了会污染。所以最好 autouse session fixture 在最早取 snapshot，并在每个使用 snapshot 的测试前后? 但 repo_unchanged 在 session 结束断言：如果测试期间合法创建临时文件在 tmp_path，不在 repo，则 ok。如果任何测试写 repo，则 repo_unchanged 会失败；这正好 fail closed。但有些测试可能故意写仓？从描述看这些测试是检查器，可能不写项目仓。但 pytest 可能缓存 .pytest_cache，需排除。需定义 repo_unchanged 忽略 .pytest_cache, __pycache__, .mypy_cache等。

具体数量：12个文件里几个能改用同一 snapshot？我们不能知道具体文件。需要给判定方法并给一个保守数字？用户要求“有几个能改用同一个 snapshot”。我们可以说无法从你给的信息精确数；按关键观察，至少那 4 个 test_census_is_not_vacuous 形状能优先试，但只当它们只扫 tracked 且不要求运行中新建。其余 8 个要按规则过。若必须给结论：保守：4/12 可先改；乐观最多 12/12 只有在所有都是只读 tracked 扫描且无仓内写入；但其中 0字节垃圾那条如果必须看见新冒出来文件，则不能用早先 snapshot。也许给“先改 4 个非空 census；其余 8 个不要动”。但 Q1 问“12 个测试文件里有几个能改用同一个 snapshot？” 可能期望回答：不是 12 个，最多 4 个 census 类可共享一个 snapshot；其他 8 个取决于是否实时。让我思考。

他们提到 test_census_is_not_vacuous 出现在 4 个不同测试文件，分别 2.02/0.90/0.79/0.40。它们各自独立扫全仓跟踪文件。所以最明显可共享 snapshot 的是这 4 个 test_census_is_not_vacuous。可能每个文件其他测试也扫同一批文件。关键观察：它们都扫跟踪文件，统计某类东西，并且有下界断言。若这些测试只验证扫描器非空，可能都只需要文件列表和内容。可以共享一个 session snapshot。其他测试可能也扫跟踪文件，但名称如 test_no_ops_doc_names_a_phantom_task, test_checker_is_not_vacuous_on_known_bad_line, test_no_new_readers_beyond_allowlist, test_allowlist_entries_still_exist 等也扫。实际上 12 个文件可能大部分都扫。但用户说 test_census_is_not_vacuous 形状出现在 4 个文件，每个各自扫全仓。其他最慢 8 条也可能扫。所以可共享 snapshot 的可能不止 4 个，而是所有“只读扫 tracked”的测试。但他们担心 0 字节垃圾要能看见新冒出来文件。哪个测试是 0字节垃圾？可能是 census? 如果 test_census_is_not_vacuous 统计 0 字节垃圾，它要看见新冒出来的文件？ 这取决于：如果测试只是验证扫描器能发现已知坏文件，它可能创建一个临时坏文件，然后调用扫描器，要求看见。如果是 session snapshot 在早先，临时文件不在 snapshot，就漏扫。所以不能用早先 snapshot。但可以为每个测试提供“新鲜快照”但复用昂贵部分？ 比如 snapshot 缓存 git ls-files 列表？如果临时文件不在 tracked，则不影响。若创建在 tracked? 新冒出来的文件可能 untracked。若扫描器只扫 tracked，则新文件本来不该看见。但用户说“0 字节垃圾那条要能看见新冒出来的文件”，暗示扫描器可能扫工作树所有文件？ 或者测试故意创建文件在 repo 里以验证能发现。如果是这样，共享 session snapshot 会破坏。

需要给出可执行形状：两种 fixture：
- `repo_snapshot` session-scoped: 只读，取一次 `tracked_files` 和 `file_bytes`，用于只读测试。
- `fresh_repo_snapshot` function-scoped: 用于需要观察运行中新建文件的测试，或提供 `snapshot(force_refresh=True)`。
- `repo_unchanged` session-scoped autouse teardown: 比较 session 开始和结束的 tracked file 列表+内容哈希，排除 cache；若变化则 fail，防止测试写仓污染快照，也防止静默漏扫。
- `snapshot_stamp`: 在 snapshot 时记录 `git rev-parse HEAD`, `git status --porcelain=v1 -z --untracked-files=all`, `git ls-files -z`, file hashes. But if untracked changes? Need.

如何判定规则：
- 列每个测试的“输入面”：repo root? tracked only? untracked? 工作树? 文件内容? 环境变量? 时间?
- 如果输入面 = tracked 文件集合+内容，且测试不写仓，且断言不依赖本次 run 新文件 -> 可共享 session snapshot。
- 如果输入面包含 untracked/ignored 或测试自己创建文件 -> 不可共享早先 snapshot；用 function-scoped fresh 或让 scanner 直接读实时。
- 如果输入面是“检查已知坏行”之类，它可能不需要全仓快照，只需读取一个固定文件；不要用全仓 snapshot。
- 如果测试有 `visited >= 3000` 下界，快照缩小/为空必须失败；所以 snapshot fixture 要有 `min_visited` 检查：`assert len(snapshot.files) >= 3000` 或调用测试自己的下界。若快照坏，立刻红，不静默。

快照什么时候取：
- session 开始，第一个测试前，`pytest_collection_modifyitems` 之后? Actually fixture session-scoped 在第一次被请求时创建。最好在 `pytest_sessionstart` 或 autouse session fixture in conftest: `@pytest.fixture(scope="session", autouse=True) def repo_snapshot_session():` 在 collection 后、任何测试运行前取。因为 collection 不写仓；但如果 collection 插件写 `.pytest_cache`，排除。
- 不能取更早（pytest 进程外）除非你愿意处理测试期间变化。
- 如果测试会创建仓内文件，取 snapshot 的那个测试不能使用旧快照；要么将它标记为 `needs_fresh_repo`，要么在它之前不取？ 更简单：所有会写仓的测试必须用 `tmp_path` 或 monkeypatch repo root 到临时目录，绝不写真实仓。这样 session snapshot 安全。
- 若确实要观察“跑测试期间被创建的东西”，不能用 session snapshot；用 function-scoped snapshot 在测试内创建后取，或直接实时扫描。session 结束 `repo_unchanged` 只保证没污染，不保证可见性。

喂靶清单：
需要设计故意破坏来验证。靶子：
1. 干净绿：正常跑全绿。
2. 快照漏文件：在 session snapshot 取后创建/修改一个 tracked 文件？但仓内写会被 repo_unchanged 抓。更受控：monkeypatch snapshot 的 files 去掉一个已知文件，期望测试红（census 下界或特定命中失败）。表现：若静默漏扫，测试绿且 visited 仍 >= 下界。所以必须给 `snapshot.digest` 或 `len(files)` 下界。喂靶：人为把 snapshot 中某类目标文件删除（例如 0 字节文件），期望对应 census 失败。若仍绿 => 扫描器或断言没覆盖，坏。
3. 快照内容错：把某文件内容替换为空/截断，期望依赖内容测试红。
4. 快照过期：测试内创建新的目标文件，若该测试声明“必须看见新文件”，使用 session snapshot 应红；若绿 => 静默漏扫。然后改 fresh snapshot 应绿。
5. repo_unchanged 坏：在测试里写真实仓中一个 tracked 文件（或 touch），期望 session teardown 红。若绿 => 污染未被抓。
6. 下界坏：使 snapshot 为空，期望所有 census 红。若某个绿 => 下界断言坏了。
7. 扩展名/文件名坑：探针文件名不要带扩展名 ASCII 字母导致恒不命中？ 需给命名规则：探针名要用能被扫描器正则匹配的真实后缀/模式，且先单独跑 scanner 打印候选；不要用 `.probe` 这种可能被忽略。喂靶文件应像真实坏样本，例如 `zz_probe_zero_byte_task` 无扩展名? 如果扫描器匹配任务名，文件内容要含精确 phantom 名。对于 0 字节：创建 0 字节文件且路径/扩展名符合扫描器。对于悬空引用：内容引用不存在的任务名。对于幽灵任务：文档名/代码名。对于死读者：allowlist 中新增假读者。对于账本标记歧义：内容含冲突标记。
8. 已知红且指名：每个探针应让特定测试失败，且失败信息包含探针路径/符号。如果失败但不指名，仪器错。
9. fail closed：把 snapshot 机制本身坏掉（例如返回 None、空 dict、异常）期望整个 session 红，而不是跳过。

快照改坏了怎么表现：
- 静默漏扫：测试仍绿，但 visited 数下降/不变? 必须有 `visited >= 3000` 硬下界和 `snapshot.file_count == git ls-files count` 一致性检查。若快照只包含部分文件，`visited` 会低于下界 -> 红；若下界低于实际损失，可能绿。所以再加 `snapshot.manifest_hash` 和与实时 `git ls-files` 数量比对（session 开始时）以及每个使用 snapshot 的测试记录 `visited` 与 `len(snapshot.files)`。若 `visited < min_visited` 红。若 `len(snapshot.files)==0` 红。
- 快照过期：测试期间新建目标文件但测试绿 => 漏扫。喂靶要覆盖。
- 快照污染：repo_unchanged 失败。
- 快照不一致：文件列表有但内容缺失 -> 异常，fail closed，不返回空字符串。不要 `get(path, "")` 默认空，这是静默降级。要 `snapshot.read(path)` 不存在抛错。

Q3 排序：下一个大头。当前账：提交前钩子 17.2s/次，其中测试本身 16.3s。会话启动链 3.46s/次。自动加载 28KB。记忆索引 recall@5 0.25。机制类提交 49/76。用户问“大幅减少机制拖累的下一个大头在哪？给排序”。需要根据影响和频次。提交前钩子 17.2s/次，本会话 76 笔 ≈22分钟；测试本身 16.3s。会话启动 3.46s/次，假设每会话? 不知道次数。自动加载 28KB 每会话。记忆索引匹配弱 recall@5 0.25，影响搜索/注意力。机制类提交 49/76 是代理量。排序可能：
1. 测试本身 16.3s：下一步优化不是 collection（已解决），而是减少全仓扫描重复/慢测试。具体：把 4 个 census 等只读全仓扫描改用 session snapshot，可能省 2.02+0.90+0.79+0.40 = 4.11s，若还有更多可省 5-8s。但需喂靶。最高 ROI：对全仓扫描测试做 snapshot/缓存并合并同形状断言。目标从 17.2s -> 9-11s。
2. 记忆索引匹配弱：recall@5 0.25。虽然不直接耗时，但导致重复找、注意力/机制提交。影响可能大于启动几秒。排序第二，因为单人系统注意力稀缺；改善检索减少机制类提交和上下文加载。
3. 机制类提交 49/76：这是结果指标，不是根因。通过减少测试钩子等待、提高索引召回、模板化提交检查来降。
4. 会话启动链 3.46s/次：若每会话多次，总耗时；优化空间中等。可缓存/懒加载，但别静默降级。排第三或第四。
5. 自动加载 28KB：已从 52.3 降；token 成本可能显著。排第四/五，先估 token 再砍。
但用户问“大幅减少机制拖累的下一个大头在哪？” 应该给排序：第一是测试本身 16.3s 里的重复全仓扫描（尤其 4 个 census 和慢测试），不是 collection；第二是记忆索引匹配弱；第三是提交前钩子策略（何时必须跑哪些测试，分层：pre-commit 只跑受影响/快速，pre-push 跑全量）；第四是会话启动链；第五自动加载 KB。

也可能“提交前钩子 17.2s/次”是大头，但已落地合并后 18.3%。下一步：把 pre-commit 分成 fast/affected 和 slow/full。如果 76 笔，每笔 17.2s=22min。若 pre-commit 只跑 3-5s 快速，全量在 pre-push/夜间/手动，省 15min。但这可能违反“不许静默降级”？只要明确阶段和 fail closed。排序：1) 测试分层 + snapshot；2) 记忆索引；3) 启动链；4) 自动加载。机制类提交是症状。

Q4 token 估法：无外部工具，估 token。需要同口径可比，不精确。可执行形状：
- 用字符数/字节数近似：对中英混合，token ≈ 字节/4? 但中文 UTF-8 3 bytes per char, GPT token 对中文约 1 token/字? 对于英语 ~4 chars/token. 对中英混合，最稳定：用“字节数 / 4”作为英语保守，但中文会低估？ 中文 UTF-8 3 bytes，OpenAI cl100k 中文约 1-2 tokens per Chinese char，字节/3 左右。可作为同口径。
- 更简单：定义 `tok_est = ceil(utf8_bytes / 4) + ceil(non_ascii_chars / 2)`? Hmm.
- 无外部工具：用 Python 标准库。可执行：
```python
import re, pathlib
def est_tokens(text: str) -> int:
    # 同口径：ASCII 按 4 chars/token，非 ASCII 按 1 token/字，标点/空白按 4 chars/token? 
    ascii_chars = sum(1 for c in text if ord(c) < 128)
    non_ascii = len(text) - ascii_chars
    return round(ascii_chars/4 + non_ascii*1.0)
```
对中文，每个汉字约 1 token（cl100k 约 0.7-1.5），这样较接近。对英文 4 chars/token。混合可。若怕过度，用 `ascii_chars/3.6 + non_ascii*1.3`? 但要求同口径，不需要精确。定义并固定。
- 字节口径：`tokens ≈ utf8_bytes / 4` 对中文低估（中文 3 bytes/字，实际 ~1 token/字 => 3 bytes/token? 所以 /3 更接近）。若 28KB 中文多，用 /3 得 ~9.3k tokens；用 /4 得 7k。需要说明不能把 KB 当 token。可执行形状：每次记录 `bytes, ascii_chars, non_ascii_chars, est_tokens`，固定公式。用 `wc -c` 和 Python。阈值：`est_tokens > 8000` 等。同口径比较，不跨公式。
- 还可以用 tiktoken? 无外部工具不行。标准库没有 tokenizer。所以用字符类别公式。
- 给一个命令：`python - <<'PY' ...` 输出。要求不要长篇推理，形状即可。

Q5 漏了什么：主动列。可能漏：
- pytest 自身写 `.pytest_cache`、`__pycache__`，导致 repo_unchanged 误报；需 ignore。
- 快照内存占用/序列化：12 文件全仓内容可能很大，session snapshot 可能增加内存和启动时间；需只缓存必要列/内容，或 lazy per-file。
- 测试顺序/随机化：pytest-randomly? 快照在 session 开始，若测试修改环境/仓，顺序影响。需禁止仓内写，或标记。
- 并行 xdist：session-scoped fixture 每个 worker 一份，repo_unchanged 每 worker 会误报；要么禁用 xdist，要么用 worker 隔离。用户单人可能未用。
- 子进程：测试调用 git/subprocess，可能受环境/cwd 影响。Snapshot 不能替代子进程行为。
- 缓存失效：如果测试依赖 git index 状态、mtime、权限、符号链接、大小写、CRLF，snapshot 需保留元数据；只缓存内容不够。
- 只扫 tracked 但 `git ls-files` 受 `.gitignore` 影响；untracked 0 字节测试可能需 `--others`。
- 下界 `visited >= 3000` 是防真空但不是防漏扫：如果 snapshot 包含 3001 文件但漏掉目标文件，仍绿。需增加“目标类别非空”或 manifest 哈希。
- 喂靶扩展名坑：探针必须通过 scanner 自己的过滤器；先跑 scanner 打印候选，再断言命中。
- 时间/资源：snapshot 复制全仓内容可能 I/O 昂贵，可能比重复扫描更慢，除非扫描分析 CPU 重。需先量 snapshot 构建时间 vs 节省。
- 测试本身 16.3s 可能不是 I/O 而是扫描算法/正则/解析；快照只省重复读，不省计算。若每个测试计算不同统计，共享原始文件内容省 I/O，但 CPU 仍重复。可缓存解析结果 per file? 需小心语义。
- 提交前钩子 17.2s 每次，可能可用差分测试：只跑受影响文件，但需正确依赖图；否则漏。需 fail closed。
- 记忆索引 recall 0.25 可能因为查询生成和嵌入模型；无外部工具难。

Q6 为假条件：什么观察会证明方案错？
- 若 session snapshot 后，`repo_unchanged` 在干净跑也失败（因 pytest cache/__pycache__），方案不可用或需排除。
- 若共享 snapshot 后总时间未下降或反而上升（snapshot 构建 > 节省），则 ROI 错。
- 若喂靶“创建新目标文件”在 session snapshot 下仍绿（漏扫），则这些测试不能用早先 snapshot，判定规则错。
- 若删除 snapshot 中一个目标文件，测试仍绿，则下界/断言不足，快照方案不安全。
- 若 token 估法在同一批文本上与真实 token 相关性差到无法排序？ 但无真实工具。为假：两种同口径比较结果反转，比如字节多但 token 少，公式不可比。
- 若记忆索引 recall@5 提升到 0.5 但机制类提交不降，则索引不是大头。
- 若 pre-commit 分层后，故意红靶在 fast 阶段漏过，则方案错。
- 若 12 文件中实际会写仓的测试比例高，session snapshot 覆盖面小，不是大头。

需要直接给结论与可执行形状。不要长篇推理。可以按 Q1-Q6 分节。尽量简洁但具体。需要包含代码骨架。 final 回答中文。

需要决定具体数字：Q1 几个能用？ 我可以说：从你给的数，**先只把 4 个 `test_census_is_not_vacuous` 视为可共享候选**；其他 8 个按规则逐个判，若它们也是“只读 tracked 全仓”则也可，否则不可。若必须给保守落地：**4/12 可直接改；剩余 8 个不要一起上**。但用户可能希望“有几个能改用同一个 snapshot”。可回答“最多 4 个可先共享；不是 12 个。判定后若其他 8 个满足只读 tracked 且无运行中新建可见性，才可加入。” 这样安全。

需要给判定规则简表：
- 用同一 snapshot 的条件全部满足：
  1. 只读真实仓？ 实际上不写仓。
  2. 输入只看 tracked 文件列表+内容（或可序列化元数据），不看 untracked/ignored/mtime/git index/环境。
  3. 不要求观察 pytest 运行期间新建/修改的文件。
  4. 有下界/非空断言，且 snapshot 有 manifest 与实时启动时一致校验。
  5. 失败信息能指名路径/符号。
- 任一不满足：用 function-scoped fresh snapshot 或实时扫描；写仓测试必须 tmp_path/monkeypatch。

快照取时：在 pytest session start 后、任何测试前；用 autouse session fixture。若某测试需 fresh，不用旧 fixture。session teardown 做 repo_unchanged。若 xdist，每 worker 单独，不能跨 worker。

代码骨架：
```python
# conftest.py
import subprocess, pathlib, hashlib, pytest, os

ROOT = pathlib.Path.cwd()
IGNORE = {".pytest_cache", "__pycache__", ".mypy_cache", ".ruff_cache"}

def _git_ls_files():
    out = subprocess.check_output(["git","ls-files","-z"], cwd=ROOT)
    return [ROOT / p for p in out.decode().split("\0") if p]

def _digest(paths):
    h = hashlib.sha256()
    for p in sorted(paths):
        rel = p.relative_to(ROOT).as_posix()
        st = p.stat()
        h.update(rel.encode()); h.update(str(st.st_size).encode())
        if not p.is_dir():
            h.update(p.read_bytes())
    return h.hexdigest()

class RepoSnapshot:
    def __init__(self):
        self.root = ROOT
        self.files = _git_ls_files()
        self.manifest = {f.relative_to(ROOT).as_posix(): f.read_bytes() for f in self.files if f.is_file()}
        self.count = len(self.files)
        self.digest = _digest(self.files)
        if self.count < 3000:
            raise RuntimeError(f"snapshot too small: {self.count}")
    def read(self, rel):
        if rel not in self.manifest:
            raise FileNotFoundError(rel)  # fail closed, no default ""
        return self.manifest[rel]

@pytest.fixture(scope="session")
def repo_snapshot():
    return RepoSnapshot()

@pytest.fixture(scope="session", autouse=True)
def repo_unchanged(repo_snapshot):
    start = repo_snapshot.digest
    yield
    end = _digest(repo_snapshot.files)
    if end != start:
        raise AssertionError("repo changed during session")
```
但 `repo_unchanged` 依赖 repo_snapshot，会强制取 snapshot。如果有些测试不想要 snapshot 也会取。可以 autouse 但只在需要时？ 要 fail closed，可 autouse session 取。但取 snapshot 读全仓内容可能昂贵。可以只存路径和哈希，不存内容；测试需要内容时再读，但内容可能变。若 repo_unchanged 在结束检查，若变则 fail。但测试期间读内容可能变。更好存内容。内存可能大。需要权衡。

`_digest` 读取全仓内容一次，可能耗时。但只取一次。若全仓很大，可能不划算。可以只对 tracked 文件存路径+size+mtime？ 不行，内容变化可能漏。但 repo_unchanged 要防污染。可以哈希内容。若太大，只哈希使用到的文件？ 但漏污染。用户要便宜。可以只对 tracked 文件列表和每个文件 size+mtime_ns 哈希，不读内容。但 mtime 可伪造。但对于单人系统足够？ 但“不许静默降级”。最好内容哈希，若太慢则量。可能全仓 3000+ 文件，读内容一次 ~? 可能 0.5-2s。可接受？ 需要量。可以 lazy: snapshot 只存文件列表和每个文件 `lstat` 元数据；内容按需缓存。repo_unchanged 用元数据+按需访问内容哈希？ 不完整。为了 fail closed，要完整内容哈希。也许可以 `git diff --exit-code` + `git status --porcelain` 在 teardown，比读全部快。因为测试写仓会出现在 git status/diff。用 git 命令：
- start: `git rev-parse HEAD`, `git status --porcelain=v1 -z --untracked-files=all`, `git diff --exit-code`, maybe `git diff --cached`.
- end: 比较。这能捕捉 tracked 修改/新增/删除和 untracked（除 ignored）。但 pytest cache 是 ignored? .pytest_cache 通常在 .gitignore，`--untracked-files=all` 不显示 ignored。好。这比内容哈希快。但若 ignored 文件变化，不影响 tracked 扫描？ 可能影响工作树扫描，若扫描包括 ignored，则需包含。对于 tracked 文件，git status/diff 足够。可用 `git status --porcelain=v1 -z --untracked-files=all` 和 `git diff --exit-code`。start/end 比较字符串。这样更便宜。snapshot 内容可以只在测试需要时读，但为了确保一致，snapshot 取后若 repo 变，repo_unchanged 结束会 fail。但测试可能读到变化后的内容，导致 flaky；不过若变，结束 fail，不静默。可以。

代码：
```python
def _repo_state():
    status = subprocess.check_output(["git","status","--porcelain=v1","-z","--untracked-files=all"], cwd=ROOT)
    head = subprocess.check_output(["git","rev-parse","HEAD"], cwd=ROOT)
    ls = subprocess.check_output(["git","ls-files","-z"], cwd=ROOT)
    return head + b"\0" + status + b"\0" + ls
```
但 `git status` 会包含测试期间修改的文件。若测试只写 tmp_path 不影响。若测试写仓，结束 fail。start 时如果已有未提交改动（工作区脏），status 不为空。比较 start/end 字符串，允许已有脏，只要没变。好。

snapshot 文件内容：可以存 `git show HEAD:path`? 但测试要扫工作树当前状态，不是 HEAD。若工作区脏，应扫当前。取 snapshot 时读取文件内容。若之后变，结束 fail。可以。

但用户说“扫跟踪文件”，可能用 `git ls-files` 和读工作区。所以 snapshot 存：
- `files = git ls-files -z` 当前索引中的 tracked 路径
- `content[rel] = (ROOT/rel).read_bytes()` 当前工作区内容
- `state = git status...` 当前状态
- `count`, `digest` of rel+content? 可以。

下界：`if count < 3000: raise`。但用户示例 visited >= 3000，也许实际文件数不同。应该用测试自己的 min_visited。可以在每个测试中 `assert len(snapshot.files) >= 3000` 或 `visited >= 3000`。fixture 不能硬编码。

Q1 快照什么时候取：`pytest_sessionstart` 后第一件事，但在 `repo_unchanged` fixture setup 时。若 collection 会导入模块可能创建 `__pycache__`，属于 ignored，不影响。若 collection 会写仓（不该），则会被 end 检查捕捉。若用 `--collect-only` 时不应取？ 只在 run 阶段。autouse session fixture 在第一个测试前执行，collection 已完成。这符合“取早了会看不见跑测试期间创建的东西”：对于需要看见的测试不要用旧 snapshot；对于只读快照，取早不是问题，因为 repo_unchanged 会 fail 如果期间变化。但若测试期间创建文件在 ignored/untracked，且该测试用旧 snapshot 就会漏；所以判定规则排除。

Q2 喂靶清单需要具体。可以列表：
- 绿靶：正常全跑，期望 54 passed/1 xfailed。
- 快照计数靶：临时把 `repo_snapshot.files` 截断到 0/少一个，期望所有依赖 snapshot 的测试红，且 `visited` 下界失败。
- 目标文件删除靶：从 snapshot 删掉一个已知 0 字节/幽灵任务文件，期望对应 census 红并指名。
- 内容截断靶：把某文件内容替换为 `""`，期望内容相关测试红。
- 新鲜可见靶：在测试内创建真实目标文件后调用 session snapshot 的扫描，期望**红**（证明旧 snapshot 不能看见新文件）；再用 fresh 扫描期望绿。
- 污染靶：测试中 `touch`/写真实仓 tracked 文件，期望 `repo_unchanged` teardown 红。
- 过滤靶：探针文件名必须匹配 scanner 模式。先跑 `scanner.list_candidates()` 打印探针在列；否则探针本身无效。不要用 `.probe` 扩展名。用真实模式，如 `zz_probe_zero_byte` 无扩展名 / `zz_probe_phantom_task.md` 中含精确 phantom 名。
- 指名靶：每个探针导致特定测试失败，stderr 包含探针相对路径 + 类别名。
- fail closed 靶：让 snapshot 抛异常/返回空，期望整个 session 红，不是 skip/xfail。
- 快照改坏表现：静默漏扫 = 测试绿且 visited 只比下界高一点但目标类别为空；所以必须有“目标类别命中数 >=1”或 manifest hash。若只保留下界，删除目标文件仍可能绿。

Q3 排序：需要给“下一个大头”。可以给排序表：1. 测试本身 16.3s 中的重复全仓扫描（4 个 census 优先 + 其他慢扫），预计省 4-8s/次。2. pre-commit 策略分层：fast affected <5s，full 只在 pre-push/手动；省 10+ min/会话。但注意 fail closed。3. 记忆索引 recall@5 0.25：影响机制类提交和注意力，不是秒表但复利。4. 会话启动链 3.46s/次。5. 自动加载 28KB token 成本。机制类提交 49/76 是结果指标，不是直接优化对象。这个排序合理吗？ 用户问“大幅减少机制拖累的下一个大头在哪？” 我会说：第一不是启动链，也不是 28KB，而是 **pre-commit 里的全量慢测试**。但具体到测试本身 16.3s，下一步是 **只对只读全仓扫描做 session snapshot + 同形状合并**。第二是 **把 pre-commit 分层**，因为 17.2s * 76 = 22min，即使测试优化到 10s 仍 12min。但如果 pre-commit 必须全量，则不能分层。需要明确条件。

Q4 token 估法可执行形状：
```bash
python - <<'PY'
import sys, pathlib
def est(s):
    a=sum(1 for c in s if ord(c)<128)
    n=len(s)-a
    return round(a/4 + n*1.0)
for p in sys.argv[1:]:
    s=pathlib.Path(p).read_text(encoding='utf-8')
    a=sum(1 for c in s if ord(c)<128); n=len(s)-a
    print(p, len(s.encode()), a, n, round(a/4+n*1.0))
PY file1 file2
```
同口径：固定公式 `ASCII/4 + 非ASCII*1.0`，向上取整。不要混用 bytes/4。记录 `est_tokens` 排序。中文多时，28KB 若 17KB 中文？ 28KB 字节，假设一半中文一半 ASCII，est ~? 28KB=28672 bytes. 中文 3 bytes/char, 1 token/char -> ~1 token/3 bytes. ASCII 4 bytes/token. 混合约 9k tokens。但不要精确。给例子：28KB 全中文约 9.5k，全英文约 7k，所以不能叫 28k token。同口径比较。

Q5 遗漏：列 8-10 条。注意简洁。包括 pytest cache、xdist、mtime、untracked、内存、CPU vs I/O、测试顺序、git status 已有脏、subprocess、失败的指名、pre-commit 分层漏红、token 公式不可跨模型。

Q6 为假条件：列观察。包括：
- 干净跑 repo_unchanged 失败 -> 排除项不足。
- snapshot 构建耗时 > 节省 -> ROI 错。
- 删除目标文件仍绿 -> 断言不足。
- 新建目标文件在旧 snapshot 下绿 -> 不能共享。
- pre-commit 分层后已知红漏过 -> 分层错。
- 记忆 recall 提升但机制提交不降 -> 非大头。
- token 估法与真实排序矛盾 -> 公式不可比。
- 12 文件中 >8 个需 fresh/实时 -> 不是大头。

需要确保回答符合“直接给结论与可执行形状，不要长篇推理”。可以分节，使用表格和代码。避免长段落。 final 应简洁但足够。

需要再考虑 Q1 中“快照该在什么时候取（取早了会看不见跑测试期间被创建的东西）”。 回答：对于共享 snapshot，在 session 开始取；但仅用于不要求看见运行中新建的测试。要求看见新建的测试必须 function-scoped 或实时，不能用 session snapshot。若整个 session 中测试会创建仓内文件，则 session snapshot 会漏；所以最好把所有写仓测试改为 tmp_path/monkeypatch，否则不要共享。

“12 个测试文件里有几个能改用同一个 snapshot？” 可以给：按你给的最慢列表，**4 个 `test_census_is_not_vacuous` 是明确候选**；其余 8 个必须按判定规则。若它们也全部只读 tracked，则可最多 12；但你不该一次全改。建议先改 4 个，预计省 4.1s（2.02+0.90+0.79+0.40），再加其他慢扫可能到 6-8s。这个数字很有用。但 4 个 census 的总 durations 是 4.11s，如果共享 snapshot 可省多少？ 它们各自扫全仓，第一次 snapshot 构建可能 ~? 如果构建一次 0.5-1s，后续读内存，可省 3-4s。其他慢测试也可能。保守预计省 3-5s。从 15.58 -> 10-12s。加上 collection 已优化，pre-commit 17.2 -> 12-14s。可行。

但注意：如果 4 个 census 计算不同统计，共享原始文件内容只省 I/O；若它们 CPU 重，可能仍花时间。但 durations 2s 等，可能 I/O+解析。如果它们扫全仓跟踪文件，读文件内容应该耗时。共享内存内容可省重复读。但若每个测试扫描算法不同，仍需解析。但可以缓存每文件文本，解析各自做。预计省部分。

Q2 喂靶“快照改坏了会怎么表现”：需要特别指出静默漏扫表现：所有测试绿、visited 仍 >= 下界、总时间下降。这很危险。要防：`snapshot.manifest` 与实时 `git ls-files` 在 snapshot 时一致，`snapshot.count >= min_visited`，每个 census 必须有 `target_hits >= 1`，且喂靶删除目标文件必须红。若只靠 visited 下界，删除 1-2 个目标文件不会触发。

Q3 排序中“机制类提交 49/76”是代理量。可以指出不要优化这个数字本身，优化其根因：pre-commit 等待、记忆检索差、模板重复。排序：
1. 测试本身：全仓扫描重复 -> session snapshot + 同形状合并。ROI 秒表大且可测。
2. pre-commit 分层/差分：不是所有提交跑全量。ROI 会话时间最大（22min -> <5min）。但需 fail closed：fast 阶段跑受影响+关键靶，full 在 push/定时。
3. 记忆索引 recall@5 0.25：影响注意力/重复机制提交。ROI 慢但复利。
4. 会话启动链 3.46s：若每会话 N 次，总时间。
5. 自动加载 28KB：先 token 估，再砍高频无用片段。
机制类提交 49/76 是结果，不是大头。

但用户可能认为“测试本身 16.3s”已经是大头，但问“下一个大头在哪？” 也许回答：下一个大头是“pre-commit 每次都跑全量 12 文件”，而不是测试代码。优化测试省 4s，分层省 10s+。但分层有风险。排序：1) pre-commit 分层/差分（最大墙钟）；2) 全仓扫描 snapshot（降低每次全量成本）；3) 记忆索引；4) 启动链；5) 自动加载。这个排序更符合“机制拖累”。但用户问“大幅减少机制拖累的下一个大头在哪？给排序（我现在的账）”。账里提交前钩子 17.2s/次 76 笔=22min 是最大。测试本身 16.3s。会话启动 3.46s/次。自动加载 28KB。记忆索引 recall 0.25。所以排序应：
1. 提交前钩子里的“每次全量跑”而不是测试优化？ 但用户上一轮已合并调用，下一轮可做 snapshot。两者结合。
2. 记忆索引。
3. 会话启动。
4. 自动加载。
机制类提交是代理。

可以更具体：
- 第一：pre-commit 分层 + 受影响测试选择。只跑 `fast`（<5s）在 commit，`full` 在 push/手动。若 76 笔，省 ~15min。但必须保留已知红靶在 fast。
- 第二：全仓扫描 snapshot，降低 full 测试时间 16.3s -> 10-12s。即使不分层，也省 4-6s/次。
- 第三：记忆索引 recall@5 0.25。
- 第四：启动链 3.46s/次。
- 第五：28KB token。

但用户可能希望“下一个大头”不是分层因为可能已经考虑？ 我会给排序并说明依赖：如果 pre-commit 必须每次全量，则第一名是 snapshot；如果可以分层，则第一名是分层。

Q4 token 估法：可执行形状。注意“无外部工具”可用 Python 标准库。公式固定。要同口径可比。可以建议同时记录 `bytes` 和 `est_tokens`，以后只比 `est_tokens`。

Q5 遗漏：主动列。简洁列表。

Q6 为假条件：列表。

需要确保不包含长篇推理。可以用标题和短句。

可能需要给出 conftest.py 代码。要小心代码正确性。例如 `_git_ls_files` 返回相对路径字符串，`RepoSnapshot.read(rel)` 接受相对路径。`repo_unchanged` 比较 `_repo_state`。代码：
```python
import subprocess, pathlib, pytest, functools

ROOT = pathlib.Path.cwd()

def _git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)

def _tracked():
    out = _git("ls-files", "-z")
    return [p for p in out.decode().split("\0") if p]

def _state():
    return b"\0".join([
        _git("rev-parse", "HEAD"),
        _git("status", "--porcelain=v1", "-z", "--untracked-files=all"),
        _git("ls-files", "-z"),
    ])

class Snapshot:
    def __init__(self):
        self.root = ROOT
        self.rel = _tracked()
        self.state = _state()
        self.text = {}
        for rel in self.rel:
            p = ROOT / rel
            if p.is_file():
                self.text[rel] = p.read_text(encoding="utf-8", errors="surrogateescape")
        if len(self.rel) < 3000:
            raise RuntimeError(f"snapshot too small: {len(self.rel)}")
    def read(self, rel):
        if rel not in self.text:
            raise FileNotFoundError(rel)  # fail closed
        return self.text[rel]

@pytest.fixture(scope="session")
def repo_snapshot():
    return Snapshot()

@pytest.fixture(scope="session", autouse=True)
def repo_unchanged(repo_snapshot):
    start = repo_snapshot.state
    yield
    end = _state()
    if end != start:
        raise AssertionError("repo changed during pytest session")
```
但 `_state` 包括 `git status --porcelain`，如果 start 时已有未提交改动，status 相同则 ok。如果测试修改了已脏文件，status 内容可能变化，比较 end != start 捕捉。好。但 `git status` 会受 `.pytest_cache` 影响，若未 ignore 则变化。可加 `--ignored=no` 默认不显示 ignored。`__pycache__` 可能 untracked 且未 ignore，会显示。可加到 `.gitignore` 或 `_state` 过滤。简单在 conftest 过滤 `.pytest_cache`, `__pycache__`。但 `git status --porcelain -z` 输出复杂。可以先用 `git diff --exit-code` 和 `git status --porcelain` 过滤行。或者依赖项目已 ignore。最好在代码中说明：`_state` 必须排除 pytest cache；否则误报。可以不加代码细节。

注意：`repo_unchanged` autouse 依赖 `repo_snapshot`，导致每个 session 都构建 snapshot，即使没有测试用。若 snapshot 构建昂贵，可能增加时间。但 autouse 是为了取 state 和 fail closed。可以 `repo_unchanged` 只取 state 不构建内容 snapshot。但 `repo_snapshot` 可能懒构建。可以：
```python
@pytest.fixture(scope="session", autouse=True)
def repo_state_guard():
    start = _state()
    yield
    assert _state() == start
```
`repo_snapshot` 单独 session fixture。这样不强制读内容。但如果 snapshot 被请求，它取 state 并存。repo_state_guard 在 session 开始取 state。若测试期间变，结束 fail。但 snapshot 可能在测试运行时取，若之前已变，guard 结束会 fail。可以。

代码分开：
```python
@pytest.fixture(scope="session", autouse=True)
def repo_state_guard():
    start = _state()
    yield
    if _state() != start:
        raise AssertionError("repo changed during session")

@pytest.fixture(scope="session")
def repo_snapshot():
    return Snapshot()
```
`Snapshot` 自己记录 state 并在创建时检查与 guard start 一致？ 不需要。

但 `repo_state_guard` 不保证 snapshot 与 session start 一致。如果 snapshot 在某个测试修改仓后创建，guard 结束会 fail。可以。

Q1 代码形状可以给这个。

喂靶清单可以表格。需要特别指出“探针文件名带扩展名 ASCII 字母让它恒不为命中”的坑。说明：先让 scanner 打印候选；探针必须通过 scanner 的过滤条件。不要用 `.probe` 等非真实扩展名。若扫描器匹配任务名，探针内容要含精确名字；若匹配 0 字节，文件必须真的是 0 字节且路径符合扫描范围。命名探针后先断言 `probe in scanner.candidates()`，再看目标测试红。

Q3 排序表可以：
| 排名 | 项目 | 为什么 | 下一步 | 目标 |
1 pre-commit 全量/分层：22min/会话。fast <5s，full push/手动。风险：漏红。靶：已知红在 fast 必须红。
2 全仓扫描重复：4 census 4.1s + 其他慢扫。session snapshot。预计省 3-6s/次。
3 记忆索引 recall@5 0.25：注意力复利。
4 会话启动链 3.46s/次。
5 自动加载 28KB：先 token 估。
机制类提交 49/76：结果指标，不是优化对象。

Q4 token 估法：
```python
def est_tokens(s):
    ascii = sum(c < '\x80' for c in s)
    non = len(s) - ascii
    return (ascii + 3) // 4 + non  # 非 ASCII 1 token/字，ASCII 4 char/token
```
但 `c < '\x80'` 比较字符可以？ `ord(c) < 128`。向上取整。
命令：
```bash
python - <<'PY'
import pathlib, sys
def est(s):
    a=sum(1 for c in s if ord(c)<128); n=len(s)-a
    return (a+3)//4 + n
for f in sys.argv[1:]:
    s=pathlib.Path(f).read_text(encoding='utf-8')
    print(f, len(s.encode('utf-8')), est(s))
PY 项目指令 记忆索引热层
```
同口径：固定公式，不混 bytes/4。28KB 不能叫 28k token；按公式记 `est_tokens`。

Q5 漏了什么：
- `.pytest_cache`/`__pycache__` 污染 guard。
- xdist：每 worker 一份 snapshot，guard 误报；需禁用或 worker 隔离。
- 快照内存/构建时间可能反噬。
- CPU 重扫描：快照只省 I/O，不省正则/解析。
- 元数据：mtime、权限、symlink、CRLF、git index 状态。
- untracked/ignored：若扫描包含，snapshot 必须包含，否则漏。
- 测试顺序/随机化。
- 子进程和 cwd。
- 失败指名。
- pre-commit 分层漏红。
- 记忆索引 recall 可能不是提交机制类根因。

Q6 为假条件：
- 干净跑 guard 红 -> 排除不足。
- snapshot 构建 > 节省 -> ROI 错。
- 删目标文件仍绿 -> 断言不足。
- 新建目标文件在旧 snapshot 下绿 -> 不能共享。
- full 分层漏已知红 -> 分层错。
- recall 提升机制提交不降 -> 索引非大头。
- token 估法与真实 token 排序反转 -> 公式不可比。
- 12 文件中多数需 fresh -> snapshot 不是大头。

需要最终回答不要道歉，不要长篇。确保直接。

可能还需要回答“Q1 能不能用、要改哪些地方”。代码中要改哪些地方：
- 加 conftest.py 的 `repo_snapshot` fixture。
- 把测试里的 `subprocess git ls-files` + 读文件替换为 `repo_snapshot.files` 和 `repo_snapshot.read(rel)`。
- 保留每个测试自己的 `visited` 下界和 `target_hits >= 1`。
- 对需要 fresh 的测试，改参数 `snapshot` 为 function-scoped `fresh_repo_snapshot`，或直接调用实时 scanner。
- 加 `repo_state_guard` autouse。
- 给 snapshot 加 manifest 校验：`len(files) == len(git ls-files)` 在取时；`visited == len(files)`? 不一定，扫描器可能过滤。
- 失败信息带路径。

可以给“12 个文件里几个能改用同一个 snapshot”的判定规则表。例如：
| 测试输入 | 可用 |
| tracked 文件列表+内容，只读，不要求运行中新建 | 可共享 session |
| 自己创建/修改真实仓 | 不可；改 tmp_path 或 fresh |
| 看 untracked/ignored | 不可；snapshot 需含对应 git 命令，否则实时 |
| 看 mtime/权限/git index | 不可，除非 snapshot 保存元数据 |
| 只读固定文件/已知坏行 | 不需要全仓 snapshot，局部读即可 |
| 有 `visited >= 3000` | 可用但必须加 target 非空/manifest |

“先改几个”：4 个 census 候选。其他 8 个按表。若全满足，可最多 12；但落地先 4。

快照取时：
- session 开始，collection 后，第一个测试前。
- 不在 `--collect-only` 取。
- 不用外部持久缓存跨 session，否则会漏新文件。
- 若测试需看见新建，取 fresh 在创建后。

Q2 喂靶清单：
- 绿：正常。
- 快照空/截断：应红，且 `snapshot too small` 或 visited 下界。
- 目标删除：应红，指名。
- 内容截断：应红。
- 新建可见：旧 snapshot 应红，fresh 应绿。
- 污染：写真实仓 tracked 文件，teardown 应红。
- 探针过滤：先 `scanner.candidates()` 确认探针在列。
- fail closed：snapshot 读不存在抛错，不返回空。
- 快照改坏表现：静默漏扫 = 绿 + visited 仍过下界 + 总时间下降。防法：target_hits>=1。

可以。

需要确保最终回答不包含“长篇推理”。但内容多，可能仍长。但用户要求直接给结论与形状。可以紧凑。

现在写 final。使用中文。分节 Q1-Q6。代码块。表格。短句。避免过度解释。

需要提及“为假条件” Q6 是“什么观察会证明你给的方案是错的？” 列观察。

注意：Q1 中 `repo_unchanged` 如果 autouse 在每个 session 都跑，可能捕捉 pytest 自己写 `.pytest_cache`。要说明排除。

最终回答长度约 1500-2000 字？ 可以。

开始 final。
