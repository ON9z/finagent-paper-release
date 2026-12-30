# DeepSeek 咨询（2026-09-29 · 第五轮）：三项待办的解决方案（⚠ 按用户要求「依次」）

> ⚠ 提问已**抽象化**（⛔ 不含项目内部路径、⛔ 不含凭据、⛔ 不含用户数据）。
> ⚠ 用户逐字：「**相关做好记录，后面依次发给 deep seek，和结合你的深度思考，共同研发解决方案**」。

## 我的提问（全文）

> ⭐ 直接给结论与可执行形状，⛔ 不要长篇推理。三项**按序**，每项请给「怎么做 + 怎么证明它对了」。
> 
> 【背景】单人-单机长期自动化系统；一个 Agent 会话式协作多日；无外部 CI。
> 「机制」= 提交前钩子（一个 36 KB 的 shell 脚本）· 会话启动钩子 · 断言闸门 · 一本账本 · 一个记忆库。
> 
> ════ 项①：合并 pytest 调用的**落地**（⚠ 收益已量，⛔ 不是猜）════
> **现状**（我读了钩子全段）：脚本里有一条测试循环，**逐个测试文件启动一次 python+pytest**，共 **12 个文件**：
> ```sh
> for _grt in t1 t2 … t12 ; do
>     if [ -f "$root/tests/$_grt.py" ]; then
>         if ! _o=$(cd "$root" && "$PY" -X utf8 -m pytest "tests/$_grt.py" -q 2>&1); then
>             _grfail="$_grfail $_grt"          # ⭐ 逐个记谁是红的
>             _grout="$_grout
> --- $_grt ---
> $(echo "$_o" | tail -6)"                   # ⭐ 红了的才把最后 6 行贴出来
>         fi
>     fi
> done
> ```
> **实测**：逐个跑 12 个 = **20,800 ms** · 一次跑 12 个 = **16,277 ms** ⇒ **省 4,523 ms（21%）**。
> ⚠ 但**一次性跑仍然要 16.3 s** ⇒ ⭐ **那 16.3 s 是测试本身的实质工作量，进程启动只占 ~4.5 s**。
> ⚠ **硬约束**：① 失败时**必须逐条指名**（现在 `_grfail` 会列出红的文件 + 它的最后 6 行输出）；
> ② ⛔ 我**不推翻**这个钩子「不加门控、每次提交都跑」的决定（它注释里逐字给了理由：白名单闸对它之外的一切永远沉默；
> 且曾有「已知会红的样本也被放行」的实伤）；③ ⚠ 它是**安全闸**，改错会让**所有提交失败**、或更坏**闸静默失效**。
> 【Q1】⭐ 请给**具体的 shell 形状**：一次跑 12 个文件，但**仍然能逐条报出谁红了**（⚠ 怎么从 pytest 输出里可靠地解析？
>   ⚠ 注意文件名/参数化 id 里可能有空格、斜杠、中文）。⚠ 以及**失败时该不该回退到逐个跑**（为了拿到每条的上下文）？
> 【Q2】⭐ 喂靶设计：我打算 ① 干净树跑一次 ⇒ 必绿；② **故意弄红其中一个测试** ⇒ 必须**指名道姓**地拦。
>   ⚠ 够吗？**漏了什么**？（⚠ 我特别担心「静默失效」那个方向：闸还在、但它不再拦任何东西。）
> 
> ════ 项②：独立查询集暴露的**覆盖缺口**（⚠ 比热冷之别更真）════
> **背景**：我有一套记忆库（数百个 `.md`，每条一个事实）+ **两份「每会话自动加载」的索引**（散文行，指向各 `.md`）。
> 我最近把索引做了**热/冷分层**：hot 只放「指针 + 检索键」，散文进 cold。
> - 用**从旧索引行生成**的冻结查询集测：hot 大幅胜出（recall 0.47/0.53 → **0.9067**）
> - ⭐ 用**独立查询集**（源 = 各 `.md` **自己的 frontmatter `description`**，⛔ 不是索引行）重测：
>   ⭐ **旧 A 0.1579 · 旧 B 0.1625 · hot 0.2517** ⇒ **热冷仍胜，但提升从 +0.44 缩到 +0.09**
>   ⚠⚠ **而更真的是：三方在独立集上【都很差】**（0.16 / 0.16 / 0.25）
> ⇒ ⭐ 我的判断：**真问题是【覆盖面与匹配能力】，⛔ 不是热冷之别**（⚠ 独立集指向 437 个文件，而索引只指向约 400 个）。
> 【Q3】⭐ 请复核这个判断。⚠ 并给**可执行的诊断**：怎么区分「覆盖面缺」与「匹配算法弱」这两个成因？
> 【Q4】⭐ 若是**覆盖面**缺：我该不该把索引扩成**全量点名**？
>   ⚠ 硬约束：索引是**每会话自动加载**的（⚠ 现在 hot 17 KB，而全量清单 96 KB）⇒ ⚠ **扩面 = 加税** ✓
>   ⇒ 请给**形状**（⚠ 我能想到的是「热层保证召回，冷层保证完备」这种分工，⚠ 但不确定判据怎么定）。
> 
> ════ 项③：那 16.3 s 的测试本身 ════
> **背景**：12 个测试文件**一次跑**要 16.3 s ⇒ ⭐ 平均 **~1.4 s/文件**。
> ⚠ 这些测试都在**扫跟踪文件**（读全仓的 `.md`/`.py`、比对账本、检查 0 字节垃圾文件等）。
> 【Q5】⭐ 怎么**机器地**找出「这 16.3 s 花在哪」？⚠ 给可复跑的命令形状。
>   ⚠ 我想到的是 `pytest <file> -q --durations=10`，请判断够不够，并给**在多文件场景**下的做法。
> 【Q6】⭐ 若瓶颈是「**每次都要重读全仓文件**」⇒ 请给**可执行形状**（⚠ 我要的是「快」且**不牺牲正确性**的方案，
>   ⛔ 不接受「加缓存」这种没有失效判据的答案）。
> 
> ════ 共同约束 ════
> · **单人系统，注意力是唯一稀缺资源** ⇒ 便宜可维护，⛔ 不接受「要天天盯」。
> · 元规则：**先量再改**·「跑了」≠「数据变了」· ⛔ 不许静默降级。
> · ⚠ 我已付代价：**「以有限推全域」**（拿一个来源/实例/样本/代理量推出全域论断，然后当真）·
>   ⭐ **「比较」本身没被检查**（我拿 A@输入1 去比 B@输入2，两次都差点报错）·
>   **「自编尺子」**（旁边有权威判据时自己造了个未校准的版本）。

### 结论（`content`）

## 项①：合并 pytest 调用

**结论**：一次跑 12 个文件；判定不要解析 pytest 人类输出，用 `--junitxml`。失败时**判定不回退逐个跑**；展示可只对红文件回退，或直接用 XML 里的失败文本。

### 怎么做
```sh
_xml=$(mktemp)
_tests=(tests/t1.py tests/t2.py tests/t3.py tests/t4.py tests/t5.py tests/t6.py \
        tests/t7.py tests/t8.py tests/t9.py tests/t10.py tests/t11.py tests/t12.py)

# 缺预期文件必须红，不许静默跳过
for f in "${_tests[@]}"; do
  [ -f "$root/$f" ] || { _grfail="${_grfail}${_grfail:+
}$f(missing)"; }
done

if [ -z "$_grfail" ]; then
  if ! _o=$(cd "$root" && "$PY" -X utf8 -m pytest "${_tests[@]}" \
        -q --tb=short --junitxml="$_xml" 2>&1); then
    _grfail=$("$PY" -X utf8 - "$_xml" <<'PY'
import sys, xml.etree.ElementTree as ET
try:
    root = ET.parse(sys.argv[1]).getroot()
except Exception:
    print("__XML_PARSE_FAILED__")
    raise SystemExit
bad = []
for tc in root.iter("testcase"):
    if tc.find("failure") is None and tc.find("error") is None:
        continue
    # pytest junit 通常有 file 属性；没有时退回 classname
    f = tc.get("file") or (tc.get("classname", "").replace(".", "/") + ".py")
    if f not in bad:
        bad.append(f)
print("\n".join(bad))
PY
)
    if [ -z "$_grfail" ] || [ "$_grfail" = "__XML_PARSE_FAILED__" ]; then
      # fail closed：pytest 非零但解析不出红文件，按全量失败处理
      _grfail="__GATE_PARSE_FAILED__
${_tests[*]}"
      _grout="pytest 非零但 XML 缺失/不可解析/无失败节点；按全量失败处理"
    else
      # 展示：从 XML 抽每个红文件的 failure/error 尾部；也可只对这些文件回退逐个跑
      _grout=$("$PY" -X utf8 - "$_xml" <<'PY'
import sys, xml.etree.ElementTree as ET
from collections import OrderedDict
root = ET.parse(sys.argv[1]).getroot()
bad = OrderedDict()
for tc in root.iter("testcase"):
    node = tc.find("failure") or tc.find("error")
    if node is None:
        continue
    f = tc.get("file") or (tc.get("classname", "").replace(".", "/") + ".py")
    txt = (node.get("message") or "") + "\n" + (node.text or "")
    bad.setdefault(f, []).append(txt)
for f, texts in bad.items():
    print(f"--- {f} ---")
    for t in texts:
        print("\n".join(t.splitlines()[-6:]))
PY
)
    fi
  else
    _grfail=""
    _grout=""
  fi
fi
```

关键点：
- `_grfail` 用**换行分隔**，不要空格拼；文件名有空格也不会裂。
- 参数化 id 里的空格/斜杠/中文不影响判定，因为你按 **testcase 的 `file` 属性**分组，不解析 `::id`。
- 判定只信 XML；stdout 只给人看。
- 若真要旧式“每个红文件最后 6 行 stdout”，只对 `_grfail` 里的文件逐个跑，且**只用于展示，不参与判定**。

### 怎么证明它对了
靶必须覆盖这些：
1. 干净树：绿。
2. 单文件断言红：`_grfail` 精确包含该文件。
3. 两个文件同时红：两个都出现。
4. 收集错误/import 错误/语法错误：也红，且指名。
5. 参数化 id 含 `空格 / 中文`：仍按文件精确列出。
6. 删除一个预期测试文件：红，报 `missing`，不许跳过。
7. 测试全部 skip / collected 数低于基线：红或显式告警，不许绿。
8. `pytest` 非零但 XML 缺失/损坏：fail closed，按全量失败。
9. stdout 里伪造 `FAILED tests/foo.py` 但实际全绿：不得误判，也不得靠 stdout 判定。

---

## 项②：独立查询集暴露的覆盖缺口

### Q3 复核判断
**判断基本对，但要拆开：不是热冷分层问题；覆盖是天花板，匹配才是主缺口。**

算术：
- 独立集指向 437 个文件，索引约 400 个 ⇒ 覆盖上限约 `400/437 ≈ 0.915`。
- hot 独立集 recall `0.2517` ⇒ 即使只算“已覆盖”的 gold，命中率约 `0.2517/0.915 ≈ 0.275`。
- 也就是说：已覆盖文件里约 **72.5%** 仍没被召回。
- 旧 A/B 约 `0.16`，更差。

所以：  
- **热冷分层不是主因**。  
- **覆盖面缺最多解释约 8.5 个百分点**。  
- **真正大头是匹配/表示/排序能力弱**。

### 可执行诊断：区分覆盖缺 vs 匹配弱
建一个评估脚本，每条 query 有 `gold_path`：
```text
query, gold_path
```
再抽每个索引版本的 `pointer_set`：索引里实际指向的文件路径集合。

分类：
```text
coverage_miss: gold_path 不在 pointer_set
match_miss:    gold_path 在 pointer_set，但没进 top-k
hit:           gold_path 在 top-k
```

指标：
```text
coverage_ceiling = |gold ∩ pointer_set| / N
total_recall@k   = hit / N
covered_recall@k = hit / |gold ∩ pointer_set|
```

判据：
- `coverage_ceiling` 低，且加回缺失指针后总 recall 明显上升 ⇒ 覆盖面缺。
- `coverage_ceiling` 高，但 `covered_recall@k` 低 ⇒ 匹配弱。
- 若 `recall@100` 高但 `recall@5` 低 ⇒ 排序/加权弱。
- 若 `recall@100` 也低 ⇒ 表示/词面/同义/中文分词弱。
- 抽样 20 个 `match_miss`：看 query 与索引行有没有词面重叠。无重叠 ⇒ 索引行缺 description/同义键；有重叠但排后 ⇒ 排序弱。

### Q4 该不该把索引扩成全量点名？
**不要把 96 KB 全量清单塞进每会话 hot。**  
形状应是：**hot 做路由，cold 做全量完备，机器清单做检索后端。**

```text
memory/
  hot.md                 # 每会话自动加载，<=17KB
  cold/
    manifest.jsonl       # 全量，机器可 grep/检索，不自动加载
    shard_<topic>.md
```

hot 条目只放：
```text
- shard: ledger-check | keys: 账本, ledger, 对账 | paths: ...
- shard: tests | keys: pytest, 闸门, 提交前 | paths: ...
```

cold manifest 每行：
```json
{"path":"x.md","title":"...","desc":"...","shard":"ledger-check"}
```

检索流程：
```text
query -> hot 选 shard -> cold/manifest 或 shard 内检索 -> 返回文件
```

判据：
- 构建时：`manifest_count == 所有记忆 .md 数`，否则构建失败。
- hot KPI：`routing_recall@shard`，即 gold 所在 shard 被 hot 选中的比例，目标 ≥0.95。
- cold KPI：`within_shard_recall@k`，正确 shard 内找到 gold，目标 ≥0.8。
- 总 recall ≈ `routing_recall * within_shard_recall`。
- hot 超 17 KB 就移到 cold；全量 96 KB 只在 cold manifest/grep 层，不自动加载。
- 不静默：孤儿文件、重复路径、hot 指向不存在 shard，全部红。

---

## 项③：16.3 s 的测试本身

### Q5 机器找 16.3 s 花在哪
`pytest <file> -q --durations=10` **不够**：它主要看 setup/call/teardown，不解决 collection/import/全仓读取。

多文件场景先总跑：
```sh
mapfile -t T < <(printf 'tests/t%s.py\n' {1..12})
/usr/bin/time -f 'TOTAL %e s' "$PY" -X utf8 -m pytest "${T[@]}" \
  -q --durations=30 --durations-min=0.01
```

再看 import/collection：
```sh
"$PY" -X importtime -m pytest "${T[@]}" --collect-only -q 2> /tmp/importtime.log
sort -t'|' -k2 -nr /tmp/importtime.log | head -40
```

再看函数级热点：
```sh
"$PY" -m cProfile -o /tmp/pytest.prof -m pytest "${T[@]}" -q
"$PY" - <<'PY'
import pstats
pstats.Stats('/tmp/pytest.prof').strip_dirs().sort_stats('cumtime').print_stats(40)
PY
```

分离每个文件的 collection vs run：
```sh
for f in "${T[@]}"; do
  /usr/bin/time -f "collect %e $f" "$PY" -m pytest "$f" --collect-only -q >/dev/null
  /usr/bin/time -f "run     %e $f" "$PY" -m pytest "$f" -q >/dev/null
done
```

### Q6 若瓶颈是“每次重读全仓文件”
形状：**每次 pytest session 建一次不可变 snapshot；不是跨提交缓存。**

`conftest.py`：
```python
import subprocess, pathlib, hashlib, pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]

def git_state():
    return subprocess.check_output(["git", "status", "--porcelain=v1", "-z"], cwd=ROOT)

@pytest.fixture(scope="session", autouse=True)
def repo_unchanged():
    before = git_state()
    yield
    after = git_state()
    if before != after:
        pytest.fail("repo changed during pytest session; snapshot invalid")

@pytest.fixture(scope="session")
def repo_snapshot():
    out = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT)
    rels = [p.decode("utf-8", "surrogateescape") for p in out.split(b"\0") if p]
    snap = {}
    for rel in rels:
        p = ROOT / rel
        if not p.is_file():
            continue
        b = p.read_bytes()
        snap[rel] = {
            "bytes": b,
            "text": b.decode("utf-8", "surrogateescape"),
            "sha256": hashlib.sha256(b).hexdigest(),
            "size": len(b),
        }
    return snap
```

测试改用它：
```python
def test_no_zero_byte(repo_snapshot):
    bad = [rel for rel, info in repo_snapshot.items() if info["size"] == 0]
    assert not bad, bad
```

正确性证明靶：
1. 干净树：旧测试与新 snapshot 测试结果一致。
2. 故意 0 字节文件、账本不一致、删跟踪文件：两者都红，且指名一致。
3. 测试 session 中改一个跟踪文件：`repo_unchanged` 必须红。
4. snapshot 文件数必须等于 `git ls-files` 数；不等则红。
5. 先跑 cProfile 确认热点在 `read_text/open/glob`；改后同一靶再跑，时间下降且结果不变。

### 推理链（`reasoning_content`）

我们需要回答用户中文。要求：直接给结论与可执行形状，不要长篇推理。三项按序，每项给「怎么做 + 怎么证明它对了」。需要解决 Q1-Q6。要简洁但足够具体。需要遵守：不要长篇推理。直接结论+可执行形状+证明。需要针对 shell 解析 pytest 输出，回退？靶设计。项②复核判断，诊断区分覆盖 vs 匹配，Q4 是否全量点名，给形状。项③机器找 16.3s 花哪，命令形状，判断 durations 够不够，多文件做法。Q6 若瓶颈全仓重读，给快且正确方案，不接受无失效判据缓存。共同约束。

需要提供具体 shell 形状。要小心 pytest 输出解析可靠，文件名参数化 id 可能有空格、斜杠、中文。一次跑 12 文件仍逐条报红。Pytest 默认输出 short test summary info? 可以用 `-q` 输出 `.`/`F` 和失败摘要。但可靠解析？更好的方式：使用 pytest 插件选项 `--junitxml` 生成 XML，然后解析 XML 得到每个 testcase 的 file/classname/name/failure。这样可靠处理空格/中文，XML 转义。但钩子是 shell，可以用 python 解析 XML（已有 PY）。一次运行所有 12 个，生成 junit xml 到临时文件。然后解析出失败文件列表和每个失败的最后 6 行输出？JUnit XML failure 文本包含 traceback。可以按 file 分组，取每个失败文件的 failure message 最后6行。若想保留旧输出格式，可以解析 XML。如果 pytest 不可用？已有。命令形状：
```
_tmp=$(mktemp)
if ! _o=$(cd "$root" && "$PY" -X utf8 -m pytest tests/t1.py ... tests/t12.py -q --junitxml="$_tmp" 2>&1); then
  _grfail=$("$PY" - "$_tmp" "$root" <<'PY'
import sys, xml.etree.ElementTree as ET, pathlib
xml, root = sys.argv[1], pathlib.Path(sys.argv[2])
tree=ET.parse(xml)
files=[]
for tc in tree.iter('testcase'):
    if tc.find('failure') is not None or tc.find('error') is not None:
        f=tc.get('file') or tc.get('classname','').split('.')[0].replace('.', '/')+'.py'
        # junit jest? pytest file attr usually present? In pytest junitxml testcase has file and line attributes? Yes recent pytest includes file. Maybe classname too.
        rel=...
        if rel not in files: files.append(rel)
...
print(' '.join(files))
PY
)
  # output per failed file last 6 lines? Parse failure text grouped. Could do Python outputs full block:
```
But user asked "具体 shell 形状：一次跑 12 个文件，但仍然能逐条报出谁红了（怎么从 pytest 输出里可靠地解析？注意文件名/参数化 id 里可能有空格、斜杠、中文）。以及失败时该不该回退到逐个跑？"

We can answer: 不要解析人类 stdout；用 `--junitxml`，机器可读。一次跑。失败时不必回退逐个跑，除非你需要每个失败文件独立 stdout 上下文；但 junit 已含 traceback。若确实要原样最后6行，可对失败文件集合逐个跑一次 `pytest --tb=short -q` 仅为了展示，不用于判定。判定用 junit。这样不会静默。但回退逐个跑额外时间仅在红时，可接受。或者一次跑 + junit，然后从 XML 抽 failure text 尾部。更简单。需要给 shell 形状。要处理文件列表动态存在。注意 12 个文件可能 t1..t12。命令替换变量。 `set +e`? 钩子中 if ! _o=$(...); then.

Need consider pytest-junit XML file attr? In pytest, testcase has `classname`, `name`, `file`, `line`, `time`. For file path, `file` attribute is relative to rootdir? Let's verify. pytest junitxml: `<testcase classname="tests.test_foo" name="test_bar" file="tests/test_foo.py" line="1" time="0.001">`. Yes.

Need parse failure. Example Python:
```
"$PY" -X utf8 - "$_tmp" <<'PY'
import sys, xml.etree.ElementTree as ET
from collections import OrderedDict
tree=ET.parse(sys.argv[1])
bad=OrderedDict()
for tc in tree.iter('testcase'):
    fail = tc.find('failure') or tc.find('error')
    if fail is None: continue
    f = tc.get('file') or tc.get('classname','').replace('.', '/') + '.py'
    text = (fail.text or '') + (fail.get('message') or '')
    bad.setdefault(f, []).append(text)
for f, texts in bad.items():
    print(f"FAIL {f}")
    for t in texts:
        print('\n'.join(t.splitlines()[-6:]))
PY
```
But `_grfail` needs list. We can output two things: fail list to stdout, details to stderr? In shell capture. Simpler:
```
_grfail=$("$PY" ...)
_grout=$("$PY" ... details)
```
But parse twice. Could have Python output shell variables? Maybe not necessary. Provide shape:
```
_tmp=$(mktemp)
_tmp2=$(mktemp)
trap 'rm -f "$_tmp" "$_tmp2"' EXIT
if ! _o=$(cd "$root" && "$PY" -X utf8 -m pytest ... -q --junitxml="$_tmp" 2>&1); then
  "$PY" -X utf8 - "$_tmp" >"$_tmp2" <<'PY'
...
PY
  _grfail=$(sed -n 's/^FAIL //p' "$_tmp2")
  _grout=$(cat "$_tmp2")
else
  _grfail=""
  _grout=""
fi
```
But we need command shape not full production.

Should mention if junit xml not available? pytest has built-in. Good.

Do we need fallback? "失败时该不该回退到逐个跑（为了拿到每条的上下文）？" Answer: 判定不回退；展示可回退但只对 `_grfail` 中的文件，且不改变判定。若 XML 已含 traceback，通常不用。若你要旧格式最后6行且相信 stdout 顺序，可回退。But "硬约束失败时必须逐条指名 + 最后6行输出". JUnit gives traceback. It may not be exactly last 6 lines of pytest stdout but per failure. Better than stdout. If they require last 6 lines of each file's pytest output, fallback only on red. But then if multiple red, extra time. It's okay only red. For proof: 干净树一次绿；单个红必红且 `_grfail` 包含；两个红包含两者；带空格/中文测试 id 用 XML 不靠 split；故意让 pytest 收集错误? Need handle collection errors. JUnit testcase? Collection errors appear as testcase? Pytest junit xml includes errors with classname? For collection errors, `<testcase classname="" name="tests/foo.py" file="tests/foo.py"...><error>`. Could handle errors too. Also if pytest itself crashes before XML? Then `_grfail`? Need fallback: if XML missing/unparsable, must fail closed and list all target files? Important "静默失效". So shell should if pytest command fails but XML parse yields empty, then set `_grfail` to all attempted files or "UNKNOWN". This prevents silent gate. Good.

Need Q2靶设计. They plan clean tree green; intentionally red one named. Is it enough? Missing silent failure directions. Need add negative controls:
- 红一个但故意让测试名/id包含空格/中文/斜杠? Maybe test file name? File names probably fixed. Add parameterized id weird chars to ensure parser.
- 红两个在同一文件? 跨两个文件? Ensure reports both.
- 收集错误/import error/语法错误（不是断言失败）也能指名并拦截。
- pytest 自身失败（例如 --junitxml 路径不可写? plugin error） fail closed: 应拦提交并报 "pytest did not produce parseable XML; files=all" not pass.
- 空测试集/0 selected? If all 12 missing? Should not silently pass. Add `--strict-markers`? maybe not.
- 删除/重命名一个测试文件: gate should not assume 12 list exists? If loop only if file exists, missing file silent. Need assert expected files exist. Current loop only runs if exists, so missing file silently skipped. This is a silent failure direction. Need Q2 include: 预期测试文件集合必须显式，缺一个即红或告警? Since safety gate, fail if expected missing. But maybe test files can be removed legitimately. In single system, if removed, update gate. But to prevent silent coverage shrink, assert count/list. Use manifest? Could hash? Maybe.
- 测试变成不收集任何测试? pytest exit code 5 (no tests collected) considered failure? In if !, exit 5 triggers failure. Good.
- 测试全跳过? pytest returns 0 if all skipped? Actually skipped tests exit 0. If test body becomes skip, gate passes. Need detect skipped? For safety gate, if tests unexpectedly skipped maybe red? But maybe skips allowed? Need warning. At least count tests and fail if collected count < expected baseline. JUnit has tests count. Add threshold: `tests >= baseline` or exact expected? That catches skip? If skipped tests still counted as testcase with `<skipped>`; no failure. Need check skipped count? If safety tests should never skip, fail on any skipped for tracked gate files. Or compare collected tests baseline. Good.
- 覆盖文件清单缺失: expected file list. Use explicit list; if file missing, fail. If loop only if exists, silent shrink.
- 输出解析器本身失效: test parser with synthetic XML? Could self-test? Maybe not every commit but after changing hook. Add a tiny known-bad XML parse in hook? Overkill. But prove with靶: feed fake junit XML with failures and ensure parser lists. But hook uses real pytest.
- 故意让测试进程退出非 0 但 stdout 空? E.g. import error. JUnit includes error. Test.
- 故意让 pytest 输出到 stdout 包含 "FAIL" 但 XML 无失败? Parser uses XML, not stdout.

Need Q3/Q4. Need复核判断. They have independent queries from frontmatter descriptions. Old A/B/hot all poor. Independent set points to 437 files, index points ~400. Need decide true problem coverage & matching. Need diagnostic to distinguish coverage vs matching. Need design.

We can think: Independent query set source = each .md frontmatter description. That's one query per file. Index only points ~400, so 37 files maybe not in index. But recall 0.25 means even among indexed files matching fails. Need compute:
- Coverage ceiling: For each query file, is target file (source .md) reachable via any index pointer? If index has pointer to file. If query describes file X, and index contains pointer to X, coverage. The maximum possible recall if matching perfect is coverage fraction. They say independent set points to 437, index only ~400. So coverage ceiling ~400/437=0.915. Hot recall 0.2517 far below 0.915. So matching/ranking is weak too. But old A/B maybe coverage ceiling? Old A/B maybe index points to? If old indexes point to ~400 too, ceiling similar. The huge drop from 0.9067 on old queries to 0.2517 on independent indicates overfitting to index lines, not solely coverage. So their judgment "真问题是覆盖面与匹配能力，不是热冷" is correct: coverage is not the main gap for hot? Actually coverage gap exists 37/437 ~8.5% recall. Matching gap is ~66% absolute (0.915 - 0.251). So matching is dominant. Coverage also present but smaller. Need say复核: 判断一半对：不是热冷分层问题；但“覆盖面”只解释≤~8.5%，剩下 ~66% 是匹配/召回排序。所以主因是匹配能力/表示，覆盖是次要上限。 Need maybe compute: If index covers 400/437, max recall 0.915. Hot 0.2517 => matching achieves 0.2517/0.915=27.5% of covered. So 72.5% of covered missed. Old~0.16 => 0.16/0.915=17.5%. So matching weak.

Need diagnostic executable:
1. 建立评估脚本：每 query 的 gold 文件 = frontmatter 所在 .md。对每个索引版本，先算 reachability: index lines pointers to files. 如果 gold 不在任何索引指针 -> coverage miss. 如果 gold 在索引但未 top-k -> matching miss. 分类。
2. 计算 coverage ceiling = |gold ∩ pointer set| / |queries|.
3. 对 covered queries，计算 recall@k (or MRR). 如果 covered recall 高但总 recall 低 -> coverage. 如果 covered recall 也低 -> matching.
4. 消融：将索引扩成全量点名（或给所有 gold 文件加指针）跑同一独立集。如果 recall 大幅升到接近 1? Wait if全量点名 but matching still picks? If retriever uses index lines to match query, adding all pointers as lines may not help unless those lines have good text. Full listing just names; query description may match filename poorly. Better test: oracle coverage: 强注入 gold 指针到候选，但匹配器仍需排序? Need separate. If "索引只指向约400" and query for missing file, even perfect matcher cannot retrieve. Add missing 37 files pointers, if recall rises by ~8.5 points max. If remains low, matching.
5. 匹配弱点诊断: 对 covered queries，看排名分布：gold 是否被检索到但排太后；是否同义词/中文/空格/斜杠问题；embedding vs BM25? They didn't specify retrieval algorithm. We can give generic: 对 covered set，计算 Recall@1, @5, @10, MRR；如果 @100 高但 @5 低 => ranking weak; 如果 @100 也低 => matching/representation weak. Also人工抽样 20 个 miss：gold 是否在索引 pointer set? 若在但没被选中，看 query 与索引行的词面重叠。
6. 用文件名/路径作 baseline: 用 frontmatter description 查文件名/path/标题/正文第一段。如果文件名 baseline 高于 hot，说明索引行文本没包含可匹配信号。

Q4: 若是覆盖面缺：该不该把索引扩成全量点名？ Hard constraint per-session auto load hot 17KB, full 96KB. Need shape. Answer: 不要每会话全量加载 96KB。分工：hot 保召回，cold 保完备；但 hot 不能只是指针+检索键，要能路由到 cold。全量点名不必每会话加载；可作为冷层/文件系统清单/按需查询。 If retrieval is from auto-loaded index only, then missing files unreachable. Need shape:
- 三层：
  1. Hot 索引：每会话加载，容量预算 e.g. 17KB。不是全量，而是“高价值 + 高歧义 + 入口/路由”指针。每个条目有 ID, title/synonyms, path, cold shard id.
  2. Cold 索引：不全量每会话加载；分成 shards by topic/prefix，每 shard 有 manifest (path, title, description, 检索键). Agent 先 hot 选 shard，再按需 grep/read cold shard 或调用本地检索。
  3. 全量 manifest：机器生成，96KB，不自动加载；作为 grep/检索后端。每个 .md 必须在 manifest 中，否则 lint 红。
- 判据：
  - Coverage: 全量 manifest 覆盖所有 .md；hot 只负责路由，不要求覆盖所有 gold，但必须能路由到包含 gold 的 cold shard。Recall ceiling = P(gold shard reachable from hot) * cold shard recall.
  - Hot 条目选择：用独立查询集评估。对每个 query，若 gold 在 hot 直接命中则好；否则 hot 必须命中 gold 所在 shard/簇。Hot 预算下最大化 shard routing recall，而不是直接文件 recall。
  - 冷 shard 大小：按检索延迟/上下文预算。每个 shard 可被加载/grep 的 token 预算。shard 内全量点名或含 description。
  - 不静默降级：每次构建 manifest 时断言 `manifest_count == find .md count`，hot 中每个 shard id 存在，cold shard 覆盖所有文件，重复/孤儿文件报错。
- If choose全量点名 in hot? Only if 96KB acceptable. Given 17KB now, 96KB likely too much. Maybe compress full manifest? 96KB ~24k tokens? Maybe too high. So no.
- "热层保证召回，冷层保证完备" 判据怎么定：Hot 的 KPI 不是直接 recall@file，而是 `routing_recall@shard`：独立查询集中，gold 文件所在 shard 被 hot 选中的比例；目标接近 1。Cold 的 KPI 是 `within_shard_recall@k`：在正确 shard 内找到 gold 的比例。总 recall = routing_recall * within_shard_recall。预算：hot ≤17KB，cold shard ≤ e.g. 20KB 每步加载。用独立集测量，若总 recall 不升，不扩容 hot。Need maybe mention "全量点名" can be in cold manifest, not auto-loaded. If agent has tool `grep` over memory, then full manifest can be queried. But if only auto-loaded index, missing files unreachable. Need route.

Need Q5/Q6. Q5: machine find where 16.3s. `pytest <file> -q --durations=10` not enough: gives slow tests/fixtures? `--durations=10` reports test call/setup/teardown durations but not collection/import time? It includes? Pytest `--durations` shows setup/call/teardown for tests, not collection? It includes setup/call/teardown, maybe not import. Need profile all 12 at once: `pytest tests/t1.py ... -q --durations=20 --durations-min=0.05`. But if bottleneck is collection/import, use `--collect-only` timing? Also `pytest --trace-config`? For multi-file, use `-vv --durations=0` and `PYTEST_ADDOPTS`? Actually `--durations=0` show all. Need identify per test and fixture. Also use `pytest --setup-show`? Too verbose. Use `-p no:cacheprovider`? Hmm.
Need machine commands:
```
cd $root
time "$PY" -m pytest tests/t1.py ... tests/t12.py -q --durations=30 --durations-min=0.01
```
But to see collection/import:
```
"$PY" -X importtime -m pytest tests/... --collect-only -q 2> importtime.log
```
`-X importtime` shows import times. Also `pytest --collect-only -q --durations=0`? Collection time per file not in durations? There is `--collect-only` and `time`. Pytest has `--durations` includes collection? Let's recall: `--durations` lists slowest test durations from setup/call/teardown. It may include collection? I think no. There is `--durations=0` includes "setup", "call", "teardown". Collection not. Use `pytest --collect-only -q --durations=...`? Not sure. There is `--collect-only` with `--durations` might show collection? Not sure. Better use `--profile`? pytest-profiling? Not installed maybe. Use `cProfile`:
```
"$PY" -m cProfile -o /tmp/pytest.prof -m pytest tests/... -q
"$PY" -c "import pstats; p=pstats.Stats('/tmp/pytest.prof'); p.sort_stats('cumtime').print_stats(40)"
```
This profiles all pytest process including collection/import/test code. Good. But cProfile overhead may distort, but identifies hotspots. Also use `py-spy`? Not guaranteed. Use `-X importtime`.
Need multi-file: run all at once with cProfile, then filter by file? For per-file:
```
for f in tests/t1.py ...; do /usr/bin/time -f "$f %e" "$PY" -m pytest "$f" -q --durations=5; done
```
But to find where inside tests, cProfile. Use `pytest --durations=20` first cheap. If slow in call, durations enough. If slow in collection/import, `-X importtime` and cProfile.
Need command shapes:
1. 总时间分解：
```
/usr/bin/time -v "$PY" -X importtime -m pytest $(printf "tests/t%s.py " {1..12}) -q --durations=30 --durations-min=0.01 2> /tmp/pytest.err | tee /tmp/pytest.out
```
But `-X importtime` writes to stderr; mixing with time. Better separate.
2. cProfile:
```
"$PY" -m cProfile -o /tmp/pytest.prof -m pytest tests/t1.py ... -q
"$PY" - <<'PY'
import pstats
pstats.Stats('/tmp/pytest.prof').sort_stats('cumtime').print_stats(50)
PY
```
3. Per-file collection:
```
for f in tests/t*.py; do
  /usr/bin/time -f "%e $f" "$PY" -m pytest "$f" --collect-only -q >/dev/null
  /usr/bin/time -f "%e $f run" "$PY" -m pytest "$f" -q --durations=5 >/dev/null
done
```
This separates collection vs run. Need maybe note `--durations` enough only for test call/setup/teardown, not import/collection/global fixture.

Q6: If bottleneck is rereading whole repo files. Need fast and correct, no unvalidated cache. Ideas:
- Centralize repo snapshot: At start of test session, build an in-memory manifest of tracked files once. Use pytest session fixture `repo_snapshot` to read all files once, compute needed facts, then tests query it. But if tests mutate files? Tests likely read-only. Need correctness with invalidation: snapshot built at session start from current working tree; if tests need to check no writes? For commit hook, working tree fixed. But tests may create files? If tests create/delete? Need decide.
- Use `git ls-files` + read once. Since tests scan tracked files, they can use Git index. But need ensure current worktree content, not HEAD. `git ls-files -z` lists tracked paths; read files from worktree. This is exact set. If untracked files matter? They check 0-byte junk maybe includes? Current tests scan tracked files maybe. Need preserve.
- Build snapshot fixture:
```
@pytest.fixture(scope="session")
def repo_texts(repo_root):
    paths = subprocess.check_output(["git","ls-files","-z"], cwd=repo_root).split(b"\0")
    return {rel: (repo_root/rel).read_text(encoding="utf-8", errors="surrogateescape") for rel in paths if file}
```
But reading all files once vs tests each re-read. If multiple tests each read all, big win. Need invalidation criteria: Snapshot key = `(git rev-parse HEAD, git diff-index --quiet HEAD --? hash of index? mtimes?)`. For commit hook, the snapshot is valid for the duration of the pytest run only. Tests must not mutate files before reading? If a test writes and another reads, snapshot stale. To be safe, make snapshot immutable and fail if tests mutate? Or scope per test? But goal fast. Need no silent cache. The "cache" is per pytest session, not persistent. Invalidation: built after hook gathers? There is no external mutation during test run except tests themselves. If tests mutate, then they must invalidate or not use snapshot. Add guard: at session start compute `git status --porcelain=v1 -z` and `git diff --binary`? Actually worktree can have uncommitted changes (pre-commit hook runs before commit, so changes staged? Pre-commit hooks usually run on staged files? The script likely runs tests on working tree. Need exact. Worktree may have unstaged modifications? Pre-commit hook runs before commit; working tree may have staged and unstaged. Tests should scan current worktree. Snapshot at start is exact for current worktree at that moment. During test run, if no test mutates, valid. If tests mutate, no.
- Use `git status --porcelain=v1 -z` to invalidate? Not needed within run.
- To prove correctness: Run baseline tests and snapshot tests on same tree; assert same pass/fail. Mutate a file during run? Not typical. Add test that snapshot's file set equals `git ls-files` and content hashes equal reading live for a random sample? But that's circular. For proof: 靶：干净树、单文件改内容、新增/删除跟踪文件、0字节文件、账本不一致。Both old and new must produce identical gate result. Additionally, if snapshot is stale, fail: compare snapshot manifest hash with on-disk recheck at end; if changed during run, fail the gate (prevents silent stale).
- More robust: Build snapshot once per pytest session and compute file metadata/content hashes. At end of session, re-run `git status --porcelain` and compare? If changed during test, fail. But tests may create temporary files? They can ignore. For tracked files, compare mtimes/hashes? Expensive but at end only for files read? Could check `git diff --quiet`? If tests modify tracked files, fail. If tests modify untracked, maybe tests do. But gate should not silently pass if working tree changed under it. Add end-of-session verification: compute `git status --porcelain=v1 -z` before and after; if tracked changes differ, fail. But pre-commit may have staged changes, status includes staged. Hmm.

Alternative: Use `git grep` / `git ls-files` to avoid reading all files for simple scans. For checks like "0-byte garbage file", use `git ls-files -z | xargs -0 stat`. For content scans, use `git grep -z`. But tests are Python. Could use ripgrep. But need general.
- If bottleneck is Python per-test re-reading all files, refactor tests to use shared session fixture. That's not "cache without invalidation"; it's snapshot. Invalidation: session-scoped, built from `git ls-files -z` and worktree content at test session start; if worktree changes during session, end-of-session guard fails. No persistent cache across commits. That's acceptable.
- Another shape: Precompute one "repo inventory" JSON at start via a Python script, then tests read that JSON. But same.

Need answer "可执行形状" likely include code snippet for fixture and end guard.

Need also address "共同约束": 先量再改, 跑了 != 数据变了, 不许静默降级. We can mention in each proof.

Need keep not too long. Desired oververbosity 5. User says "⛔ 不要长篇推理". We need direct. But questions complex. We can use bullets and code shapes. Avoid lengthy reasoning. Provide conclusions first.

Need structure:
- 项①
  - 结论：一次跑，用 `--junitxml` 做判定；stdout 不做解析。失败只对 `_grfail` 回退展示，判定不回退。
  - shell 形状 (code)
  - 证明/靶
- 项②
  - Q3 复核：判断：不是热冷；主因是匹配，覆盖是上限。给出算术。
  - 诊断命令/脚本形状。
  - Q4 结论：不全量进 hot；hot 路由 + cold 全量 manifest。判据。
- 项③
  - Q5 命令形状。
  - Q6 形状。

Need ensure shell code is correct and not too long. Let's design shell snippet. We need include dynamic list of test files? User has t1..t12. Use array:
```
_tests=()
for _grt in t1 t2 t3 t4 t5 t6 t7 t8 t9 t10 t11 t12; do
  _f="$root/tests/$_grt.py"
  [ -f "$_f" ] && _tests+=("tests/$_grt.py")
done
```
But if missing file, silent. Better expected list and fail if missing? In Q1 maybe keep same existence? But Q2 mention missing expected file. For Q1 snippet, can build list and check count? We can include:
```
_missing=false
for _grt in ...; do
  if [ -f "$root/tests/$_grt.py" ]; then _tests+=("tests/$_grt.py"); else _missing=true; _grfail="$_grfail $_grt(missing)"; fi
done
```
But if missing, should fail? We'll mention. For once run, need pass files to pytest. If no files? fail.

Snippet:
```
_xml=$(mktemp)
trap 'rm -f "$_xml"' EXIT
_tests=(tests/t1.py ... tests/t12.py)
if ! _o=$(cd "$root" && "$PY" -X utf8 -m pytest "${_tests[@]}" -q --junitxml="$_xml" 2>&1); then
    _grfail=$("$PY" -X utf8 - "$_xml" <<'PY'
import sys, xml.etree.ElementTree as ET
try:
    root=ET.parse(sys.argv[1]).getroot()
except Exception:
    print("__XML_PARSE_FAILED__")
    raise SystemExit
bad=[]
for tc in root.iter('testcase'):
    if tc.find('failure') is None and tc.find('error') is None:
        continue
    f=tc.get('file') or tc.get('classname','').replace('.','/') + '.py'
    if f not in bad: bad.append(f)
print(' '.join(bad))
PY
)
    if [ -z "$_grfail" ] || [ "$_grfail" = "__XML_PARSE_FAILED__" ]; then
        _grfail=" __GATE_PARSE_FAILED__ ${_tests[*]}"
        _grout="pytest 非零但 XML 无失败/不可解析；按全量失败处理"
    else
        # optional: per failed file last 6 lines from XML
        _grout=$("$PY" -X utf8 - "$_xml" <<'PY'
import sys, xml.etree.ElementTree as ET
from collections import OrderedDict
try:
    root=ET.parse(sys.argv[1]).getroot()
except Exception:
    raise SystemExit
bad=OrderedDict()
for tc in root.iter('testcase'):
    node=tc.find('failure') or tc.find('error')
    if node is None: continue
    f=tc.get('file') or tc.get('classname','').replace('.','/') + '.py'
    txt=(node.get('message') or '') + '\n' + (node.text or '')
    bad.setdefault(f, []).append(txt)
for f, texts in bad.items():
    print(f"--- {f} ---")
    for t in texts:
        print('\n'.join(t.splitlines()[-6:]))
PY
)
    fi
else
    _grfail=""
    _grout=""
fi
```
Need note `pytest` exit code 0 but XML missing? If pytest success, no failure. But if XML missing due to option ignored? Then no failure. However `--junitxml` should produce. If no failure, no need. But for silent gate, even success should verify XML exists and tests count > baseline? Maybe yes. In Q2. We can mention in proof: add postcondition: `_xml` exists, parsed, `tests` count >= expected, skipped count == 0 (or allowed list). If not, fail closed. This prevents silent. Good.

But in shell snippet, if pytest exits 0 but XML parse not run. To catch silent, parse always:
```
"$PY" - "$_xml" expected_count <<'PY' || _grfail="__XML_BAD__"
...
```
Maybe too complex. We can state: 无论红绿都解析 XML，检查 `tests` 数 >= 基线；否则红并全量拦。 If not in code, mention.

Need "失败时该不该回退到逐个跑" answer: 判定：不。展示：可选，仅对 `_grfail` 文件跑 `pytest "$f" -q --tb=short` 取最后6行；若 XML 已提供 traceback，通常不用。因为回退逐个跑只解决展示，不解决判定，且会掩盖 XML 解析 bug if判定依赖回退. 

Need Q2靶设计. Provide checklist:
- 干净树绿 (already)
- 单文件红 (already)
- 两个红跨文件：必须列出两个
- 参数化 id 含空格/中文/斜杠：必须列出所属文件，不丢
- 收集错误/import error/语法错误：必须红且指名
- 预期测试文件缺失：必须红，不许跳过
- 测试被 skip 或 collected count 低于基线：必须红（或按白名单）
- pytest 非零但 XML 缺失/解析失败：fail closed，全量拦
- XML 有失败但 stdout 无 "FAIL"：仍拦
- 故意在 stdout 打印 `FAIL tests/foo.py` 但实际全绿：不得因解析 stdout 误拦/放行（如果用 XML 不会）
- 静默失效方向：删一个测试文件、把测试改成 `def test_x(): pass`? Actually pass test still green. If safety test replaced by pass, collected count same but no assertions. Hard to detect unless hash tests. Could add test file checksum? Hmm. In single system, if you edit a test to pass, gate won't know. But target design can include "测试文件内容 hash 复核" maybe too much. They worry "闸还在、但它不再拦任何东西". This could happen if parser returns empty on failure; covered. Also if test file missing; covered. If test all skipped; covered. If test body weakened, not detectable unless you have expected test count or assertions. Could compare collected test IDs to baseline manifest. If someone changes test to pass but same ID, not caught. But not part of hook change? Maybe mention: 防止“闸静默失效”需要基线：预期测试文件集合 + 预期测试节点数/ID 集合；如果节点数少/多，红。但若测试体内部删除断言，仍无法机器发现，除非代码审查/哈希。 Maybe add hook self-test: after modifying hook, run靶 once; not daily.

Need Q3 diagnostic details. Let's formulate.

Given independent queries from descriptions. Let G = 437 gold files. Index pointer set P. Coverage ceiling C = |G ∩ P| / |G|. If C ≈ 400/437 = 0.915. Hot recall = 0.2517. Therefore even with perfect matching among covered, matching misses ~66.3% absolute. Coverage miss at most ~8.5%. So conclusion: 热冷不是主因；覆盖是次要天花板；主因是匹配/检索表示。 Need maybe old A/B: if old indexes pointer set also ~? If old P less? But their independent set points to 437, index ~400. If old A/B maybe 400 too. So old A/B 0.16. Hot 0.25. All far below 0.915.

Diagnostic:
- Build `eval_set.jsonl`: `{query, gold_path}` from frontmatter.
- Build `index_pointers.txt`: all file paths mentioned in index (hot/cold/A/B). Need parser robust: regex markdown links/paths? Maybe use explicit. Then classify:
  - coverage_miss = gold not in pointers.
  - match_miss = gold in pointers but not retrieved top-k.
- Metrics:
  ```
  ceiling = coverage / N
  covered_recall@k = hits_and_covered / covered
  total_recall@k = hits / N
  ```
- If total low but covered_recall high => coverage.
- If covered_recall low => matching.
- For matching, compute rank distribution: Recall@1/@5/@10/@50/@100, MRR. If @100 high but @5 low => ranking. If @100 low => representation/term mismatch.
- Sample 20 match_miss, check if query tokens overlap index line. If no overlap, index line lacks description/synonyms. If overlap but wrong rank, ranking/weighting.
- Ablation: Add gold pointer to index (oracle coverage) without changing query; if total recall not improve to near ceiling, matching. If it improves by ~8.5 points max, coverage. Actually adding gold pointer as a line might help matching for that file. If retrieval simply scans lines and query matches path, adding path may or may not. But oracle coverage test: For each query, restrict candidate set to include gold and see if retriever can rank it? Hard. Better: "人工把缺失 gold 的 37 个文件加入索引指针，重跑独立集；若总 recall 上升 ≤ 覆盖缺口上限，说明覆盖不是主因；若大幅升，则覆盖是主因之一." But if added lines have only path, matching may not improve. Could add frontmatter description to those pointers; then if improves, matching can work but index lacked text. That's actually coverage+representation.

Q4 shape:
- Don't expand hot to full 96KB. Use hot as router.
- Cold全量 manifest. Structure:
```
memory/
  hot.md            # auto-load, <=17KB
  cold/
    manifest.jsonl  # all files, machine searchable
    shard_<topic>.md
```
- hot entry: `- shard: <id> | keys: ... | paths: ...`
- cold manifest: each line `{"path":..., "title":..., "desc":..., "shard":...}`
- Retrieval: query -> hot picks shard(s) -> read/grep cold manifest or shard -> return files.
- 判据:
  - `manifest_count == git ls-files '*.md' | wc -l` (or memory files count)
  - `routing_recall@shard` on independent set: gold's shard selected by hot. Target ≥0.95.
  - `within_shard_recall@k`: correct shard内找到 gold. Target ≥0.8.
  - Total recall = product; if not, fix matching not hot size.
  - Hot budget enforced: `wc -c hot.md <= 17KB`; if over, move to cold.
  - No silent: build script fails if orphan/duplicate/missing shard.
- If full manifest 96KB can be used by grep tool without auto-load. That's fine.

Q5 commands:
Need give exact command shapes. Let's craft:
```
cd "$root"
_tests=$(printf 'tests/t%s.py ' {1..12})
/usr/bin/time -f 'TOTAL %e s' "$PY" -X utf8 -m pytest $_tests -q --durations=30 --durations-min=0.01
```
But `{1..12}` in sh works. Need handle spaces in filenames? Test files no spaces. For robust:
```
mapfile -t T < <(printf 'tests/t%s.py\n' {1..12})
```
Then:
```
/usr/bin/time -v "$PY" -m pytest "${T[@]}" -q --durations=30 --durations-min=0.01
```
`--durations` sufficient? It shows slow tests/fixtures, not collection/import. Add:
```
"$PY" -X importtime -m pytest "${T[@]}" --collect-only -q 2> /tmp/importtime.log
sort -t'|' -k2 -nr /tmp/importtime.log | head -50
```
`-X importtime` output format `import time: self [us] | cumulative | imported package`. Sort by cumulative? Actually columns: `import time: self [us] | cumulative | imported package`. Use `sort -t'|' -k2 -nr`? The cumulative is second field? Let's check: line: `import time:       123 |       456 | package`. Fields separated by |: field1 "import time: 123", field2 "456", field3 "package". `sort -t'|' -k2 -nr`. Good.
cProfile:
```
"$PY" -m cProfile -o /tmp/pytest.prof -m pytest "${T[@]}" -q
"$PY" - <<'PY'
import pstats
pstats.Stats('/tmp/pytest.prof').strip_dirs().sort_stats('cumtime').print_stats(40)
PY
```
This finds function hotspots. Also per-file collection vs run:
```
for f in "${T[@]}"; do
  /usr/bin/time -f "collect %e $f" "$PY" -m pytest "$f" --collect-only -q >/dev/null
  /usr/bin/time -f "run     %e $f" "$PY" -m pytest "$f" -q >/dev/null
done
```
This separates collection/import vs test execution. If collection time high => import/collection. If run high => test bodies/fixtures.
Need mention `--durations=10` enough? 不够：它不含 collection/import，且多文件时只按测试节点排序，不能告诉你哪个文件/哪次全仓读。 Use above.

Q6 code shape:
Use session-scoped fixture. Need provide Python snippet:
```
# conftest.py
import subprocess, pathlib, pytest, hashlib, os

@pytest.fixture(scope="session")
def repo_snapshot():
    root = pathlib.Path(__file__).resolve().parents[1]
    out = subprocess.check_output(["git","ls-files","-z"], cwd=root)
    rels = [p.decode('utf-8','surrogateescape') for p in out.split(b'\0') if p]
    files = {}
    for rel in rels:
        p = root / rel
        if p.is_file():
            b = p.read_bytes()
            files[rel] = {
                "bytes": b,
                "text": b.decode('utf-8', 'surrogateescape'),
                "sha256": hashlib.sha256(b).hexdigest(),
                "size": len(b),
            }
    return files
```
But reading all bytes into memory may be large. Hundreds md, okay. For .py etc. If repo large, maybe lazy with memoization. But tests scan all files. Could store text. Need no persistent cache. 
End guard:
```
@pytest.fixture(scope="session", autouse=True)
def snapshot_guard(repo_snapshot):
    yield
    # recheck tracked files changed during session
    out = subprocess.check_output(["git","status","--porcelain=v1","-z"], cwd=root)
    # if changed? But pre-commit has staged changes, status not empty. Need compare before/after.
```
Better before/after: Compute `git diff --name-only -z`? Pre-commit may have staged changes, but during test run, staged changes remain. We need detect changes during run, not preexisting. Compute hash of worktree + index at start and end. Use `git status --porcelain=v1 -z` before and after; if differs, fail. But if tests create temp untracked files, status differs. Tests should clean. Or restrict to tracked files: `git diff --name-only -z` shows unstaged changes; `git diff --cached --name-only -z` staged. During pre-commit, staged changes exist at start. Compare start/end. 
Implementation:
```
def git_state(root):
    return subprocess.check_output(["git","status","--porcelain=v1","-z"], cwd=root)
```
At start store. At end compare. If differ, pytest.fail("repo changed during test session; snapshot invalid")
```
@pytest.fixture(scope="session", autouse=True)
def guard():
    start = git_state(root)
    yield
    if git_state(root) != start:
        pytest.fail("repo changed during test session; snapshot invalid")
```
But if tests intentionally modify files, then they should not use snapshot or must opt out. For safety gate, tests shouldn't mutate repo. If they do, fail is correct: no silent stale.

Then refactor tests:
```
def test_no_zero_byte(repo_snapshot):
    bad = [rel for rel, info in repo_snapshot.items() if info["size"] == 0]
    assert not bad, bad
```
For ledger checks, pass snapshot.

Proof:
- 先量：跑 cProfile 确认 `read_text`/`glob`/`open` 占 cumtime.
- 等价靶：同一组红/绿样本下，旧测试 vs snapshot 测试结果完全一致：干净树、0字节文件、账本不一致、新增/删除跟踪文件、中文/空格文件。
- 静默失效：若测试运行中改跟踪文件，end guard 必须让闸红；若 snapshot 缺失文件，构建 fixture 时 assert `len(files)==git ls-files count` 并红。

Need also mention "不接受加缓存无失效判据": This is not persistent cache; invalidation = 每次 pytest session 重建 + session 内仓库变更检测。If need across runs, don't. 

Need consider Q1 shell parsing. Could use `--junitxml` and parse XML. Need mention `-q` may suppress traceback? JUnit has traceback. Good.

Potential issue: `if ! _o=$(cd "$root" && "$PY" ...); then` with `--junitxml="$_xml"`: `_xml` is absolute? mktemp returns /tmp/... absolute. Good. `_o` captures stdout/stderr. But if `pytest` fails, `_o` has output. We ignore. In code, `_grout` from XML. Good.

Need maybe include `--tb=short`? JUnit failure text includes full traceback? It includes long? Actually pytest junitxml failure text includes repr of failure with traceback depending on `--tb`? It uses long? It may include full. We can add `--tb=short` to keep shorter. But JUnit XML still includes generated message? Let's check: pytest junitxml sets failure message and text; text is longrepr. `--tb=short` may affect. Add `--tb=short` to command. But if need last 6 lines, XML text may have ANSI? no. Use `--tb=short -q`. Good.

Need mention parsing filenames: JUnit XML `file` attr is XML-escaped; parser handles spaces/中文/斜杠. Parameterized id in `name`; we group by `file`, so id weird doesn't matter. If a testcase lacks `file`, fallback `classname` replace dots. But classname may include package and class. For pytest, file attr present. 

Need maybe mention "不要用 `grep -E '^FAILED '` because pytest -q output can wrap, color, spaces, Chinese; parameterized id may contain `::` and spaces; stdout interleaving." Good.

Need Q2 "够吗？漏了什么？" We'll list. Maybe "不够，只测了正例和单点红，没测静默失效。". Include "闸不拦任何东西" directions:
- 测试文件消失/未收集
- 测试全 skip
- XML 解析失败却当作无失败
- 预期测试数下降
- 收集错误被当 0? Actually exit non-zero. But if `pytest` command not found? `if !` catches? `_o` command not found, xml missing, parse fail; if code treats empty as fail? Need fail closed.
- stdout 解析误判
- 两个失败只报第一个
- 文件名特殊字符导致 parser 丢
- 测试文件集合变化

Need maybe give target matrix in table. Could be concise.

Need Q3 "复核判断". We can state:
- 判断成立：热/冷不是主因。
- 但准确说：覆盖是天花板，匹配是主缺口。
- 算数：437 gold, ~400 pointer => ceiling 0.915. hot 0.2517 => covered recall 0.275. So 72.5% of reachable missed.
- Old 0.16 => covered recall 0.175. So all bad.
- Therefore "覆盖面与匹配能力" both true, but priority = 匹配；覆盖最多 +8.5 个百分点。

Need Q4 "若是覆盖面缺：该不该把索引扩成全量点名？" If diagnostic says coverage is main? But from their data, not main. Still answer shape. "不全量进 hot；全量进 cold manifest，hot 只放路由。" 
Need判据. We'll include:
- Hot KPI: `P(gold 所在 shard ∈ hot(query))` ≥0.95.
- Cold KPI: `P(gold 在正确 shard top-k)` ≥0.8.
- Total recall = product.
- Coverage invariant: all .md in manifest; hot only pointers to shards/keys; no orphan.
- Budget: hot ≤17KB; cold shard ≤ e.g. 20KB/step. Full manifest 96KB not auto-load; accessed by grep/search tool.

Need Q5/Q6 maybe combine? User separated. We'll answer.

Need final answer in Chinese. Direct. Use sections.

Let's craft final. Need not be too long but detailed. We can include code blocks. Ensure "怎么做 + 怎么证明". We'll label each item.

Let's draft.

Item ①:
Conclusion: 一次跑 + JUnit XML 判定；stdout 不解析。失败判定不回退；展示可选回退。
Shell shape:
```
_xml=$(mktemp)
_tests=(tests/t1.py ... tests/t12.py)
if ! _o=$(cd "$root" && "$PY" -X utf8 -m pytest "${_tests[@]}" -q --tb=short --junitxml="$_xml" 2>&1); then
  _grfail=$("$PY" -X utf8 - "$_xml" <<'PY'
...
PY
)
  if [ -z "$_grfail" ] || [ "$_grfail" = "__XML_PARSE_FAILED__" ]; then
     _grfail="__GATE_PARSE_FAILED__ ${_tests[*]}"
     _grout="pytest 非零但 XML 不可解析/无失败；按全量失败"
  else
     _grout=$("$PY" ... details ...)
  fi
else
  _grfail=""
  _grout=""
fi
```
Need maybe include expected count check always. We can add after pytest:
```
# 无论红绿，检查 XML 存在且 tests 数 >= baseline；否则 _grfail=...
```
Maybe not full code. We can mention.

Proof: 靶 list.

Item ②:
Q3 etc.

Item ③:
Commands.

Need ensure final answer not too huge. Desired oververbosity 5. But complex. We can be concise.

Let's write final with code snippets. Need avoid "长篇推理". Use bullets.

Potential code issue: In shell, `if ! _o=$(cd "$root" && "$PY" ...); then` captures stdout/stderr. If pytest returns 0, `_o` has output. If failure, `_grout` from XML. Good.

Maybe in shell snippet, if `_grfail` contains multiple files separated by spaces, if file has spaces? File paths could have spaces. JUnit file attr could have spaces. Then `_grfail` as space-separated breaks. Hard constraint says file names/参数化 id may have spaces. Test file names maybe not, but they warn. Better use newline-separated `_grfail`. Existing `_grfail` space-separated. We can output newline and preserve. In shell, `_grfail` with newlines is okay. Use `printf '%s\n'`. But existing code maybe expects spaces. To be robust, use newline. Need mention: `_grfail` 用换行分隔，不要用空格拼。 For display, fine. Shell:
```
_grfail=$("$PY" ... print('\n'.join(bad)))
```
Then later if using `for f in $_grfail` word splitting breaks on spaces. Use `while IFS= read -r f; do ... done <<< "$_grfail"`. Good. Mention.

In Python parser, output only files one per line. For details, output blocks. Use newline. Good.

Need include fallback display:
```
while IFS= read -r f; do
  [ -n "$f" ] || continue
  _grout="$_grout
--- $f ---
$(cd "$root" && "$PY" -m pytest "$f" -q --tb=short 2>&1 | tail -6)"
done <<EOF
$_grfail
EOF
```
But if `_grfail` contains `__GATE_PARSE_FAILED__` and all files, fallback may run all? Maybe skip. Not necessary.

Need mention JUnit XML handles XML escaping, so filenames with `&`, `<`, quotes okay. Parser decodes. Parameterized id not used for file grouping. Good.

Q2靶: include "预期测试文件集合" check. Maybe mention in shell: `_tests` must be explicit; missing file => fail, not skip.

Need Q3 diagnostic command shapes. Could provide Python pseudo:
```
for q in queries:
  gold=q.gold
  if gold not in index_pointers: coverage_miss += 1
  elif gold not in topk: match_miss += 1
```
Need maybe no code, just shape.

Q4 shape:
```
hot.md <=17KB: - shard: repo-check | keys: ...
cold/manifest.jsonl: {"path":..., "desc":..., "shard":...}
```
Retrieval: hot -> shard -> cold manifest.

Q5 commands:
```
mapfile -t T < <(printf 'tests/t%s.py\n' {1..12})
/usr/bin/time -f 'TOTAL %e' "$PY" -m pytest "${T[@]}" -q --durations=30 --durations-min=0.01
"$PY" -X importtime -m pytest "${T[@]}" --collect-only -q 2> /tmp/importtime.log
sort -t'|' -k2 -nr /tmp/importtime.log | head -30
"$PY" -m cProfile -o /tmp/pytest.prof -m pytest "${T[@]}" -q
"$PY" - <<'PY'
import pstats; pstats.Stats('/tmp/pytest.prof').strip_dirs().sort_stats('cumtime').print_stats(40)
PY
```
Per-file:
```
for f in "${T[@]}"; do
  /usr/bin/time -f "collect %e $f" "$PY" -m pytest "$f" --collect-only -q >/dev/null
  /usr/bin/time -f "run %e $f" "$PY" -m pytest "$f" -q >/dev/null
done
```
Need note `--durations` not enough alone.

Q6 code:
```
@pytest.fixture(scope="session")
def repo_snapshot():
    root = ...
    rels = subprocess.check_output(["git","ls-files","-z"], cwd=root).split(b"\0")
    ...
```
End guard:
```
@pytest.fixture(scope="session", autouse=True)
def repo_unchanged():
    before = subprocess.check_output(["git","status","--porcelain=v1","-z"], cwd=root)
    yield
    after = ...
    if before != after: pytest.fail(...)
```
Proof: cProfile before/after; equivalence靶; mutation guard red.

Need final. Let's compose in Chinese. Keep direct. Ensure "怎么做 + 怎么证明它对了" per item. Use headings.

Let's final.
