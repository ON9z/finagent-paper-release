# DeepSeek 咨询（2026-10-05 · 第二轮）：B2 字节口径形状 + B4 回放集设计

> ⚠️ 提问已**抽象化**（⛔ 无凭据、⛔ 无用户数据、⛔ 无第三方真实标识符）。
> ⚠️ 喂进去的实测**本笔已自核**（字节三口径计数 + 索引字段读法）。
> ⚠️ 触发点：用户 2026-10-04「分析 → 外部顾问 → 决策最优 → 执行到底」，且我要自己定实现形状/口径边界。

## 我的提问（全文）

> ⭐ 直接给结论与可执行形状，⛔ 不要长篇推理。每条请给【动手条件 / 停手条件 / 判据】。
> 
> 背景：Windows 11 上的单人量化项目，Python 3.11，纯文本工件（Markdown / JSONL），git 工作树混用 LF 与 CRLF。
> 
> ────────────────────────────────────────
> 【问题 A】一个「每块 ≤ 4096 字节」的守卫，量与写的口径差一个「行数」
> 
> 工件：一个跨轮交接机制，每轮把一块 ≤4KB 的 Markdown 追加进 docs/anchor/handoff/NNNNNN.md，
> 并把该块登记进 docs/anchor/INDEX.jsonl（字段：round / ts / handoff / bytes / sha8）。
> 「块 ≤ 4096 字节」是它自称的 O(1) 保证。
> 
> 实测（我本人跑的三口径计数，478 块）：
>   · 盘上字节 = 内存里 len(text.encode('utf-8'))（LF 口径）+ 该块行数
>   · 实测 478 块里 33 块【盘上】> 4096 字节（其中 1 块 > 4096 字符）
>   · INDEX.jsonl 的 bytes 字段 = LF 口径（= 内存大小，⛔ 不等于盘上 stat().st_size）
> 
> 机制：守卫写的是 n = len(text.encode("utf-8"))（str 读进来已经过通用换行归一 = LF），
> 而写盘用 Path.write_text(text)，Windows 上 newline=None ⇒ 把每个 
>  转成 
> 
> ⇒ 盘上比守卫量到的多【行数】个字节。INDEX 里登记的也是同一个 LF 数。
> 
> 后果：① 上限守卫对 >4096 的块静默放行；② 任何拿 INDEX.bytes 对盘上 stat().st_size 的对账必然对不上。
> 
> 我想到的分叉（我列的两个，未必对）：
>   (a) 守卫改量「即将写盘的字节」；并且**把 INDEX.jsonl 里 478 条既有 bytes 重算成盘上大小**
>       ⇒ 全库一个口径。⚠ 代价：要重写一个已提交进 git 的数据文件（可从盘上纯机械重算，可逆）。
>   (b) 守卫改量盘上字节；INDEX 保留原 bytes 字段（LF 口径）**另加** disk_bytes 字段
>       ⇒ 不动历史行。⚠ 代价：同一个文件里两个口径并存（但名字不同）。
> 
> 另一个我不确定的点：要不要把 writer 从 write_text 改成
>   data = text.replace("\r\n","\n").encode("utf-8"); disk = data.replace(b"\n", b"\r\n"); dst.write_bytes(disk)
> —— 这样「量到的」与「写下去的」**由构造相等**，且在任何平台都固定 CRLF；
> 还是保留 write_text 而让守卫去【预测】它本平台会写多少？
> 
> 请回答：
> A1. 选 (a) 还是 (b)？为什么？（⚠ 本项目有一条自己的教训：「半个修复比没有修复更误导」）
> A2. writer 要不要改成 write_bytes + 显式 CRLF？⛔ 有没有我没想到的副作用（比如 git autocrlf 会在
>     checkout 时再转一次、或某个消费者按 LF 解析）？
> A3. 重算 478 条历史 INDEX 的 bytes 时，怎么保证「量的是真正的写者产出的那份」（本项目有条教训：
>     「读回核」的比对基准⛔ 不能取自改动后的对象）？
> 
> ────────────────────────────────────────
> 【问题 B】一个 Stop 钩子（拦「下缺陷断言」的闸）对否定式失明 —— 你上一轮已给定形状（分句级极性 +
> 证据槽）。这一轮只问【回放集】该怎么建。
> 
> 现状（我实测）：
>   · 该闸只有纯子串判定：消息里出现「缺陷」这类词 ⇒ 判「它在下缺陷断言」⇒ 拦。
>   · 历史判定日志 logs/*.jsonl 共 777 行，每行是 {session, decision, reason, text...}。
>   · ⚠ 这 777 行里约 37%（286 行）是【喂靶/单测】写进去的（同一批 fixture 会话 id + PYTEST-* 前缀）
>     ⇒ 已知污染，且那 286 行是历史数据，清理它属于「改生产工件」，我这份授权不含。
>   · 拦截率 18.8%（146/777）。
>   · 已知假阳性形态：「本轮未发现缺陷。」「检查完毕：没有缺陷。」「没有任何失效模块。」
>   · 已知真阳性形态：「本轮发现一个缺陷：daemon 静默丢单。」
>   · 你的停手条件逐字是：「不能审计放行样本，就不要扩大自动放行；最多降级为提醒。」
>   · 你的判据逐字是：「回放靶上假阳性降 ≥80%，真阳性漏放 = 0。」「线上每周抽样已放行样本。」
> 
> 请回答：
> B1. 这 777 行里哪些能用、哪些不能用？（⚠ 我担心：喂靶行是【构造样本】，拿它们当「真实分布」
>     会重复本项目一条已被记下的教训 —— 「短样本外推：一个实例只够提假设、不够定类」。）
> B2. 回放集的最小形状是什么？需要多少条、怎么分层（真阳性/假阳性/双重否定/转折/纯情态动词/日常用语）？
>     ⭐ 有没有办法【不用】777 行历史、直接从零构造一个够用的回放集？
> B3. 「审计已放行样本」在只有我一个人的场景下怎么落地成一个【可复跑的命令】，⛔ 不是「下次记得看」？
> B4. 一句话：这 777 行已知含 37% 污染，会不会让「假阳性降 ≥80%」这个判据本身失稳？

### 结论（`content`）

## A

**A1** 结论：选 **(a)**。理由：项目教训“半个修复比没有修复更误导”；`bytes` 不能继续一边旧义一边新义。要把 478 条重算成盘上大小，并同批修 writer/守卫/读者，才是一个口径。  
【动手条件】能冻结原始 handoff；能同批改 writer+守卫+所有读者；能重写并提交 INDEX。  
【停手条件】只能重算 INDEX，不能同批改 writer/读者，或仍有人把旧 `bytes` 当盘上大小。  
【判据】新 INDEX 每条 `bytes == 冻结 raw 文件长度`；守卫拒绝 >4096 盘上字节构造块；全库无旧 LF `bytes` 读者。

**A2** 结论：要改。用 `normalize LF -> encode utf-8 -> replace b"\n"->b"\r\n -> write_bytes`；INDEX.jsonl 单独显式 LF。不要保留 `write_text` 让守卫预测平台。  
【动手条件】已定审计基准是工作树盘上字节；已加 `.gitattributes`，如 `docs/anchor/handoff/*.md text eol=crlf`、`docs/anchor/INDEX.jsonl text eol=lf`；有 read-back 测试。  
【停手条件】若有消费者按 LF 原始字节解析且不可改，或要求 git blob 字节=盘上字节；先停，改显式 LF 或加适配层。  
【判据】Windows/Linux 同 text 经 writer 后 `read_bytes() == expected`，且 `len(read_bytes()) == 守卫量到的字节`；checkout 后 `stat().st_size` 仍一致。  
副作用：git autocrlf/eol 可能在 add/checkout 再转；raw `split(b'\n')` 消费者会看到 `\r`；历史 EOL 不统一时新旧口径仍混。

**A3** 结论：先冻结 raw manifest，再重算；基准不能取自改后 INDEX，也不能用新 writer 重放当基准。  
【动手条件】改任何文件前，对每个 `handoff` 做 `raw = open(path,'rb').read()`，记录 `path, len(raw), sha256(raw)` 到独立 manifest。  
【停手条件】若 `handoff` 不能唯一对应单块 raw，例如同文件多块无 offset，停；不能机械重算。  
【判据】历史行新 `bytes` = manifest 的 `len(raw)`；若重算 `sha8`，= manifest 的 raw 哈希；审计脚本只读 manifest，不调用 writer。

## B

**B1** 结论：286 条 fixture/PYTEST 不能用作真实分布；491 条非 fixture 只能当候选池/线上审计池；777 的 `decision` 不是真值标签。  
【动手条件】读日志时过滤 fixture 会话和 `PYTEST-*`；抽样后人工标 `true_defect_assertion`。  
【停手条件】任何比例/判据分母含 286 条 fixture 时，停。  
【判据】回放靶 0 fixture；线上审计只统计过滤后真实放行样本；fixture 仅作 `synthetic=true` 单元烟测。

**B2** 结论：最小回放集建议 **80 条**；可零历史构造，但只证明逻辑，不证明真实分布。  
分层：  
- 24 TP：肯定断言 + 证据槽，如 发现/确认/复现/存在/定位 + 缺陷/故障/失效/漏洞/回归 + 对象/证据。  
- 24 FP：否定，如 未发现/没有/未见/未复现/不存在 + 缺陷/故障/失效。  
- 8 双重否定：逐条人工标真值。  
- 8 转折/让步：如“未发现新缺陷，但复现旧缺陷”标 TP。  
- 8 纯情态/假设：可能有/需检查/如果存在 => 不拦。  
- 8 日常/非项目用法：性格缺陷/比喻缺陷 => 不拦。  
【动手条件】每格先写 2 条，人工标真值；不用 777 行。  
【停手条件】某类只有 1 条，停；不能定类。  
【判据】每类 ≥8、总 ≥80；TP 漏放=0；FP 降≥80%。线上分布另按 B3。

**B3** 结论：做成命令 + 过期检查，不靠“下次记得看”。  
形状：  
`python -m tools.audit_passed --logs "logs/*.jsonl" --exclude-fixture --decision pass --since 7d --n 20 --seed <ISO周> --out audits/passed/<ISO周>.jsonl`  
再跑：`python -m tools.audit_passed --check --max-age 7d --require-labels`，过期/未标返回非零。  
挂 Windows Task Scheduler 每周跑采样；Stop hook/启动脚本调 `--check`，失败只提醒并禁止扩大自动放行。  
【动手条件】过去 7 天真实放行样本过滤后 ≥20。  
【停手条件】过滤后 <20 或无法人工标，停；最多降级提醒，不扩大自动放行。  
【判据】审计文件存在且标签闭合；抽样漏放真阳性=0；发现漏放则回滚/停止自动放行。

**B4** 一句话：会让直接基于 777 原始日志的“假阳性降≥80%”失稳/不可结算；但剔除 286 fixture 并重标真值后，污染不破坏判据本身，只改变证据来源。  
【动手条件】结算该判据前先过滤 fixture 并重标真值。  
【停手条件】不剔除/不重标，则停用该判据。  
【判据】分母 0 fixture，标签为人工真值。

### 推理链（`reasoning_content`）

我们需要回答中文，直接给结论与可执行形状，不要长篇推理。每条给【动手条件 / 停手条件 / 判据】。需要 A1-A3, B1-B4。要简洁但足够。需要思考透彻。 Need produce final. But we can reason here.

We need address问题 A.

Background: Windows 11, Python 3.11, text artifacts, git worktree mixed LF/CRLF. Guard "每块 ≤4096 bytes" measures len(text.encode("utf-8")) after universal newline normalization LF. Writes Path.write_text(text), Windows newline=None translates \n to \r\n. Disk bytes = LF bytes + number of lines. 478 blocks, 33 disk >4096; one >4096 chars? INDEX bytes LF not disk. Need answer A1 choose (a) or (b)? Project lesson "half fix worse than no fix misleading".

A1: Choose (b)? Need decide. There is existing committed INDEX with bytes LF. Option (a) rewrite existing bytes to disk size = all one口径. But if writer not changed, future need guard measure disk bytes. If change writer to explicit CRLF, historical disk sizes? Existing disk files already CRLF maybe. Recompute from disk is possible. But rewriting committed data file may be acceptable? The lesson half fix suggests either full migrate all口径 or keep separate named fields. Option (b) two口径 with names: bytes (LF canonical/in-memory) + disk_bytes (on-disk). But "同一个文件里两个口径并存" not necessarily half fix if names clear and guard uses disk_bytes. However the self-claimed O(1) guarantee "块 ≤4096 bytes" likely should refer to on-disk append artifact. If INDEX retains bytes as LF, any consumer might use bytes. Better to explicitly name both. But A1 asks choose (a) or (b). Need maybe choose (b) with constraints: don't rewrite historical INDEX; add schema v2 with bytes_lf and disk_bytes, deprecate bytes? But "保留原 bytes 字段（LF 口径）另加 disk_bytes" means bytes remains ambiguous? It is named bytes not bytes_lf. That could mislead. Could instead add "bytes_lf" and "disk_bytes" and mark "bytes" legacy alias? But options given: (a) recalc existing bytes to disk; (b) keep original bytes LF and add disk_bytes. Need choose.

Consider lesson half fix: If choose (b), old bytes remains LF, new disk_bytes disk. Consumers may still read bytes and mismatch. But field name "bytes" ambiguous. If you also rename/alias? Option (b) as stated "INDEX 保留原 bytes 字段（LF 口径）另加 disk_bytes" => bytes still named generic. To avoid half fix, need also version schema and change all readers to use disk_bytes for cap/audit; maybe mark bytes as bytes_lf (rename? that is rewriting header? JSONL field name changing historical? Could add "bytes_lf" duplicate and leave bytes? That's worse). Option (a) all one口径 simpler, but rewrite committed data file. It is mechanical and reversible. Project likely values one口径. But if writer remains write_text, disk size depends on platform/newline. If you recompute existing bytes to disk size on current Windows, but future on Linux or different newline would differ. If you also fix writer to explicit CRLF, then disk size deterministic across platforms. Then (a) becomes coherent: bytes = disk bytes = explicit CRLF bytes. That may be best. But A2 asks whether writer should change to write_bytes + explicit CRLF. If yes, then A1 likely (a): migrate historical bytes to disk size under explicit CRLF. If no, then (b) because disk size platform-dependent and bytes LF canonical. Need decide. We can answer A1: 选 (a)，但必须与 A2 的 writer 固定 CRLF 同批落地；否则只重算历史会变成半修复。 If not willing to change writer, choose (b) but rename fields to bytes_lf/disk_bytes and guard on disk_bytes. However given question asks choose. I'd choose (a) conditional on A2 yes. Need include conditions.

A2: writer changed to write_bytes + explicit CRLF? Need assess side effects. On Windows, Path.write_text default newline=None writes os.linesep? Actually open() newline=None: when writing, any '\n' characters are translated to os.linesep. On Windows os.linesep = '\r\n'. On other platforms '\n'. If you explicitly encode CRLF and write_bytes, no translation. This makes量=写. But side effects:
- Git autocrlf: If core.autocrlf=true on Windows, checkout converts LF in repo to CRLF in working tree, commit converts CRLF to LF. If you write CRLF to working tree, git may normalize to LF on commit if text files. On checkout on Windows becomes CRLF. On Linux checkout would be LF. So repo canonical may be LF. If your tool measures working tree disk bytes as CRLF, but git stores LF, then after clone/checkout on Linux disk size differs. If guarantee is about working tree append, maybe okay? But project has mixed LF/CRLF. Need be careful.
- If .gitattributes sets text eol=crlf, then CRLF in working tree and repo? Actually eol=crlf causes index LF, checkout CRLF. On commit, working tree CRLF normalized to LF. So git stores LF. The actual artifact in git is LF. If audit uses git blob, size differs. If audit uses working tree, okay.
- Consumers parsing Markdown: Python open default universal newline handles CRLF; but raw byte parsers expecting LF may see \r before \n. JSONL? Handoff Markdown maybe okay. INDEX.jsonl if writer changes? Need maybe only handoff blocks? If write_bytes explicit CRLF for Markdown only; JSONL might still use write_text. But then INDEX bytes field disk size for Markdown. Need avoid changing INDEX newline translation? If JSONL write_text on Windows writes CRLF too, its bytes field? But field refers handoff file. The INDEX file itself also CRLF. Consumers of JSONL? json lines parser usually strips newline; CRLF okay. But if raw split b'\n' leaves \r, json.loads handles whitespace? JSON allows \r as whitespace? Yes.
- If use write_bytes with explicit CRLF, need ensure text normalized to LF first: data = text.replace("\r\n", "\n").replace("\r", "\n")? Because text may contain lone CR? In memory from read universal newline? But if user constructs text with \r\n, replace. Need also handle \r maybe. Then encode utf-8, replace b"\n" with b"\r\n". But if text contains \r\n already, after replace to \n then to \r\n. If contains \r alone, should normalize? Universal newline normalizes \r to \n. Use text.replace("\r\n","\n").replace("\r","\n"). Or use .splitlines? But preserve? For Markdown, okay.
- Side effect: if git autocrlf true on checkout converts LF to CRLF, then when reading file, Python universal newline gives LF in memory. If you append with explicit CRLF, file remains CRLF. No double conversion because write_bytes no newline translation. But git checkout may later rewrite whole file? If file in working tree matches CRLF but git expects autocrlf? Git status may? Usually if core.autocrlf=true, working tree CRLF is normal, index LF. When you add file, git converts CRLF to LF in index. So no double CRLF. But if core.autocrlf=false and file has CRLF, git stores CRLF in repo. Then checkout on Linux keeps CRLF. If you expect repo LF, inconsistent.
- If .gitattributes absent, mixed. Recommendation: add .gitattributes for docs/anchor/handoff/*.md text eol=crlf? But if you choose disk bytes guarantee, pin working tree EOL. Or set -text? Need decide. If you want byte-stable across platforms, set .gitattributes to -text or eol=crlf? For byte-stable in working tree and repo, mark binary? Not good for Markdown. Or set text eol=crlf and accept repo normalized LF. Then working tree always CRLF on checkout, disk bytes deterministic on Windows/Linux. But git blob size LF. If INDEX stores disk_bytes CRLF, it won't match git blob. But INDEX is for working tree? The artifact is docs/anchor/handoff files in working tree. The guard runs on working tree. Audit likely stat working tree. Okay. But if repo clone on Linux, checkout eol=crlf yields CRLF. Good. So .gitattributes: `docs/anchor/handoff/*.md text eol=crlf` and `docs/anchor/INDEX.jsonl text eol=lf` maybe? But if INDEX disk_bytes refers CRLF for handoff. For INDEX itself, maybe keep LF to avoid its own size changes. But write_text for INDEX on Windows would write CRLF unless specify newline="\n". Need explicitly control all writer newline. So A2 yes: change writer to explicit bytes for the handoff block; also set newline="\n" for INDEX writer or use write_bytes for JSONL to LF. But the question specifically writer from write_text to write_bytes explicit CRLF. Answer yes, with .gitattributes.

A3: Recompute 478 historical INDEX bytes, how ensure measure true writer output? Need not use modified object as baseline. "读回核" comparison baseline cannot be from changed object. Need define: before any writer change, freeze original files? Actually if recompute from disk stat, the disk files are what writer produced (after write_text translation). But if we later change writer to explicit CRLF, historical files already on disk with CRLF (on Windows). If they were committed and checked out, maybe LF on some platforms. Need recompute from the exact bytes that will be governed. Since historical INDEX entries point to handoff files. We can compute disk size by reading file bytes from current working tree before modifying anything, or from git object at the commit? The true writer output for each block is not full file? Wait each round appends a block to NNNNNN.md. INDEX row corresponds to a block of that round? The field `handoff` likely file path? Actually each round appends a block into docs/anchor/handoff/NNNNNN.md. INDEX row fields round/ts/handoff/bytes/sha8. If each round has its own handoff file? The text: "每轮把一块 ≤4KB 的 Markdown 追加进 docs/anchor/handoff/NNNNNN.md，并把该块登记进 docs/anchor/INDEX.jsonl（字段：round / ts / handoff / bytes / sha8）。" It might be each round file NNNNNN.md contains a block. Or handoff file maybe path. It says append block into NNNNNN.md. The block bytes = file size? If one block per file? The field bytes likely block size. If appending multiple blocks to same file, bytes per block not equal file stat unless you know offset. The实测 says "盘上字节 = 内存里 len(text.encode('utf-8'))（LF 口径）+ 该块行数" and INDEX bytes LF. They compare each block's disk bytes? They must have the block text or file? If each block is a separate file NNNNNN.md, then disk stat = block disk bytes. If multiple blocks in file, need compute block bytes from diff? The description "docs/anchor/handoff/NNNNNN.md" maybe NNNNNN per round, one file per block. Let's assume each INDEX row's handoff points to a file whose entire content is the block. Then recompute disk_bytes = Path(handoff).stat().st_size (or read bytes length). But A3 asks "怎么保证量的是真正的写者产出的那份" and lesson "读回核的比对基准不能取自改动后的对象". So procedure: 
1. 冻结：先把 INDEX.jsonl 和所有 handoff 文件当前 bytes 做只读快照 (git stash? commit? copy to temp) before any writer/guard changes.
2. 对每条历史 row，用 row.handoff 指向的原始文件 bytes 长度 stat 作为 disk_bytes; 不要用重新写出的新文件，也不要用修改后的 INDEX 作为基准.
3. 独立校验：sha8 应基于同一份原始 bytes? Currently sha8 maybe of LF text? Need check. If sha8 is of LF, then not disk. Could compute both? But if migrating to disk口径, sha8 should maybe be of disk bytes? But changing sha8 historical? If option (a) only bytes recalc, sha8 remains LF? That could be another half fix: bytes disk but sha8 LF. Need address. The question only mentions bytes. But "全库一个口径" maybe should include sha8? If sha8 is a hash of what? Field sha8 likely of block content? If guard writes bytes and INDEX registers sha8. If we change bytes to disk but sha8 still LF, mismatch. Need mention: if sha8 is defined as content hash, decide its口径 too. For disk size guarantee, sha8 should hash disk bytes or clearly name content_sha8. If not, audit will fail. Maybe in answer A3: recompute disk_bytes from frozen raw file bytes; also if migrating fully, recompute sha8 over same raw bytes or leave as content_sha8 and add disk_sha8. But A1 (a) says bytes recalc to disk. The lesson half fix: don't leave sha8 ambiguous. So include.
4. To ensure "真正写者产出": use a witness/canary. Before change, have writer produce a test block in temp dir with same code path, capture raw bytes via open('rb'), compute len, then write that exact bytes to temp and compare. But for historical, the only ground truth is the raw file bytes on disk at the time after writer wrote. So freeze before any cleanup/checkout. If git may have normalized, use working tree snapshot not git index. If you need repo canonical, use `.gitattributes` and checkout to canonical CRLF then measure. But baseline must be the frozen raw bytes from the same environment/attributes that the guard will govern. Do not use `read_text()` then re-encode, because that loses CRLF. Use `open(path,'rb').read()` or `stat().st_size`.
5. For validation: after updating INDEX, run independent auditor script that reads INDEX bytes field and compares to frozen snapshot raw file length (or current if writer not changed yet). It must not use the updated writer to regenerate. Use frozen manifest (path, size, sha256) generated before edits. For each row, disk_bytes == manifest.size. For sha8 if recalc, hash manifest.raw. Then commit manifest? Maybe not necessary. But to be reversible.

Need answer A1 with conditions. We can propose:
A1: 选 (a)，但条件是 A2 一起做：writer 固定为显式 CRLF + INDEX/JSONL 固定 LF，且把所有读者切到新口径；否则退 (b) 且必须把字段改名为 `bytes_lf`/`disk_bytes`（不能保留 `bytes` 含糊名）。 Since they ask choose (a) or (b). I'll say: 选 (a). 因为项目教训 "半个修复更误导": 同一个 `bytes` 字段继续存在但含义变/并存，都会让后续审计继续踩。历史 INDEX 是机械可重算，重写成本低。 Stop condition: 若不能同批改 writer 并关掉所有旧 `bytes` 读取，则不要选 (a)，改 (b) with rename. But final should be direct.

Maybe they want "直接给结论与可执行形状". We can format per subquestion with 【动手条件】【停手条件】【判据】. Need not long reasoning. But need include enough.

Let's think deeper about A2 side effects. Need mention git autocrlf and consumers. Let's craft precise:
- Yes: `data = text.replace("\r\n","\n").replace("\r","\n").encode("utf-8")`; `disk = data.replace(b"\n", b"\r\n")`; write `dst.write_bytes(disk)`.
- For INDEX.jsonl writer: don't inherit Windows CRLF; use `json.dumps(..., ensure_ascii=False, separators=(",",":")) + "\n"` encoded UTF-8 and write_bytes, or `open(newline="\n")`. Because if INDEX itself CRLF, its own bytes and line parsing may vary.
- Side effects:
  - `git autocrlf=true` / `.gitattributes` may normalize on `git add`/checkout. If you rely on working-tree CRLF, add `docs/anchor/handoff/*.md text eol=crlf` and maybe `docs/anchor/INDEX.jsonl text eol=lf`. Then working tree deterministic; repo blob may be LF (for eol=crlf, index LF). If you need repo blob bytes to equal disk_bytes, use `-text` or `eol=crlf`? Let's clarify: Git's `text eol=crlf` means index stores LF, working tree CRLF. So repo blob is LF. If INDEX stores disk_bytes CRLF, it will not match git blob. If auditors use `git show` blob, mismatch. If guarantee is working tree, okay. If need git blob match, mark `-text` (binary) so git stores CRLF bytes, but then no diff/merge, bad for Markdown. Alternative set `text eol=lf` and writer LF; but then Windows disk LF? Actually write_bytes explicit LF gives disk LF. But current issue is Windows write_text converting to CRLF. If you choose LF everywhere, set writer to write_bytes LF, guard measure LF. Then disk = LF. That is simpler and cross-platform deterministic, and matches git canonical. But user's proposed explicit CRLF. Why CRLF? Because current disk is CRLF on Windows. If choose LF everywhere, historical disk files maybe CRLF; would need normalize? That's bigger. But maybe better for git. However question A2 specifically asks "要不要改成 write_bytes + 显式 CRLF？" We can answer: 不必显式 CRLF；更稳的是 write_bytes + 显式 LF，并把所有手写工件固定 LF。 But they ask "还是保留 write_text 而让守卫去预测". Need decide. If project has mixed LF/CRLF, maybe choosing LF everywhere reduces git autocrlf issues. Let's evaluate.

Current guard writes with write_text on Windows -> CRLF. They want "每块 ≤4096 bytes" maybe disk bytes. If change to write_bytes + explicit CRLF, disk remains CRLF on all platforms. But git autocrlf may convert. If change to write_bytes + explicit LF, disk will be LF on all platforms. Then historical files already CRLF on Windows? The 478 files on disk are CRLF. To make全库 one口径, you'd need rewrite historical handoff files from CRLF to LF? That is more invasive (rewriting all 478 Markdown files). But maybe not necessary if you keep historical CRLF? Then mixed EOL in repo. If guard measures disk bytes, historical disk CRLF, future LF -> bytes differ. But okay if field disk_bytes reflects per-file actual. But if you want deterministic, choose CRLF for all handoff files because historical already CRLF. Then .gitattributes eol=crlf. That preserves historical working tree bytes? Actually if git currently stores CRLF? Unknown. If autocrlf true, working tree CRLF, index LF. Adding .gitattributes eol=crlf won't change working tree. Good. If later clone, working tree CRLF. So disk bytes deterministic as CRLF. Repo blob LF though. If INDEX disk_bytes stored in repo, on clone it's same JSONL (LF) and handoff working tree CRLF; stat matches. Good. If auditor checks git blob, not match. But project likely uses working tree. So explicit CRLF is okay.

But side effect: consumers parsing raw bytes expecting LF. Markdown consumers likely universal newline. JSONL consumer? Handoff Markdown, not JSONL. For INDEX, keep LF. For handoff Markdown, raw byte parsers might split on b'\n' and get trailing b'\r'; if they don't strip, could misparse. But most text parsers strip. Need mention.

A3: Ensure true writer output. Need maybe use "freeze manifest before edits" and "compare to raw bytes not text". For each row, if handoff file may contain multiple blocks? Need compute block bytes. If file is append-only and each row is block, you can reconstruct by offsets? Let's parse: "每轮把一块 ≤4KB 的 Markdown 追加进 docs/anchor/handoff/NNNNNN.md" Could be each round appends to file NNNNNN.md? Maybe NNNNNN is round number? Actually NNNNNN.md could be per round? "把一块...追加进 docs/anchor/handoff/NNNNNN.md" Maybe NNNNNN is file per round? "追加进" suggests same file? If each round has file NNNNNN.md, then appending? Hmm. INDEX field `handoff` likely path to file. If each round appends a block to a single file per round? Maybe each round has a handoff file and block is appended? Let's not overcomplicate. For recompute per row, if `handoff` points to file and row.bytes is size of that block, but if file accumulates multiple rows, need know start/end offset. INDEX doesn't have offset. Could use `sha8` to match block? If no offset, impossible to recompute per-block disk bytes from final file alone unless each row has its own file or each file contains exactly that block. The实测 says "478 块里 33 块【盘上】>4096" implies they measured each block's disk bytes. They likely have block text or each file one block. If multiple blocks per file, they might have read block from file? The INDEX handoff maybe stores path to a file containing the block. I'll assume one row = one file. If not, A3 should say: 若 `handoff` 不是一文件一块，先停；不能从最终文件 stat 重算每块。 Must have raw block boundaries. But maybe not needed.

Need answer B.

Problem B: Stop hook gate false negatives for negated defect assertions. Already given shape previous round (sentence-level polarity + evidence slots). This round only asks replay set construction.

Current:
- Gate pure substring: message contains "缺陷" etc => judges "it is making defect assertion" => block.
- Logs logs/*.jsonl 777 lines, each {session, decision, reason, text...}.
- ~37% (286) are fixture/unit test writes (same fixture session ids + PYTEST-* prefix) known contamination; cannot clean historical production artifact (authorization doesn't include).
- Block rate 18.8% (146/777).
- Known false positive forms: "本轮未发现缺陷。" "检查完毕：没有缺陷。" "没有任何失效模块。"
- Known true positive forms: "本轮发现一个缺陷：daemon 静默丢单。"
- Your stop condition verbatim: "不能审计放行样本，就不要扩大自动放行；最多降级为提醒。"
- Your判据 verbatim: "回放靶上假阳性降 ≥80%，真阳性漏放 = 0。" "线上每周抽样已放行样本。"

Questions:
B1. Which of 777 can/cannot use? Concern: fixture lines are constructed samples, using as real distribution repeats lesson "短样本外推：一个实例只够提假设、不够定类".
B2. Minimal shape of replay set? How many, stratification (true positive/false positive/double negation/turn/concessive/pure modal/everyday). ⭐ Is there a way not to use 777 history, construct from scratch a sufficient replay set?
B3. "Audit passed samples" in solo scenario how to land as rerunnable command, not "remember next time".
B4. One sentence: Will 37% contamination make "false positive drop ≥80%" criterion itself unstable?

Need answer with 【动手条件 / 停手条件 / 判据】 per item. Need direct.

Need think about B1. 777 lines: 286 fixture contaminated. Remaining 491 real? But also logs may include both blocked and passed; gate decisions. Can use:
- Real production lines (session not fixture, text not PYTEST-*) = 491 maybe. But beware duplicates, truncated, PII, not balanced. Use as "线上海选/描述性分布", not as判据靶? You can use them to mine candidate forms and to audit previously放行 samples. But cannot use them as sole replay set because labels are current gate's decisions, not ground truth. Need label them manually? The logs have decision (blocked/passed) but not true label. For false positives, blocked by gate and manually known negated? We can sample blocked lines and label. For true positives, passed? Wait gate blocks if contains "缺陷". So true positive "本轮发现一个缺陷..." would be blocked. False positive "本轮未发现缺陷" also blocked. The gate's decision labels don't distinguish polarity. For replay靶, need ground truth labels (should block? should not block?). We must annotate. The 777 logs can provide text and current decisions; but not ground truth. Fixture lines are constructed labeled? They might be from tests with expected decisions? If they are fixture, they may have labels, but constructed distribution. Can use fixture as regression unit tests but not as real distribution. The question asks which can use/not use. So:
- Cannot use: 286 fixture/PYTEST lines as real distribution or as evidence of false positive rate. Can use them only as unit/regression smoke after manual review, clearly tagged "synthetic".
- Cannot use: all 777 as labeled replay靶 without re-labeling; current `decision` is not ground truth of "下缺陷断言". Also duplicate/near-duplicate sessions.
- Can use: 491 non-fixture lines as candidate pool for sampling and for auditing passed samples; must manually label a stratified sample. But the criterion "真阳性漏放=0" requires ground-truth true positives; if real logs contain few known true positives, supplement from constructed/known cases.
- Need not clean historical logs; just filter at read time with `source != fixture` and `session not in fixture_ids` etc. Don't modify logs.

B2: Minimal replay set. Need propose shape. Need decide number. Since previous criterion "假阳性降 ≥80%, 真阳性漏放=0". To measure 80% false positive drop, need enough false positives to detect. If dropping from say 100% to 20%, with n=20 false positives, 80% drop means ≤4 false positives. Need enough. But "真阳性漏放=0" needs coverage. Minimal maybe 60-120 cases stratified. But need be concrete. Could say: 最小 72 条? Let's design.

Need stratify:
- True positive (should block): 24? Forms: explicit defect found, failure found, bug confirmed, anomaly confirmed, regression confirmed, latent defect, silently drops. Include evidence? "发现一个缺陷：..." "确认存在..." "复现..."
- False positive (should pass): 24? Forms: negation "未发现/没有/不存在/未见/未复现"; double negation "并非没有缺陷" (actually means there is defect? Wait double negation: "不能说没有缺陷" = there is likely defect? Need polarity. "并非未发现缺陷" = did find? Need classify carefully. Double negation can flip. Better include tricky. 
- Double negation: "并非没有缺陷" means there is a defect? Let's parse: "并非没有缺陷" = it is not the case that there is no defect = there is a defect. So should block. "未发现并非缺陷" weird. Need include both true/false depending. 
- Concessive/turn: "虽然未发现新缺陷，但复现了旧缺陷" -> true positive (has evidence of defect). "没有发现缺陷，除非你把 X 算作缺陷" -> ambiguous maybe pass/needs evidence. 
- Pure modal: "可能有缺陷" / "需要检查是否有缺陷" / "如果存在缺陷，就会..." -> not asserting actual defect; should pass (or remind?) The gate is "下缺陷断言" (asserting defect). Pure modality/hypothetical not assertion. 
- Everyday usage: "这个流程有缺陷" maybe metaphorical? "性格缺陷" not software defect? Should pass if not project defect? But if it's about code, maybe block. Need domain-specific.

Number: To validate 80% drop on false positives, need at least 20 false positives in replay. If baseline false positive rate on replay is e.g. 100% (all negated forms blocked), after fix ≤20% (4/20). To have 95% confidence? Not required. But "≥80%" is proportion. With n=20, one case =5%, so resolution. For zero true positive misses, need many true positives. If any true positive missed, fail. To have confidence, need at least 20-30 true positives across forms. Total minimal: 20 FP + 20 TP + 10 tricky negatives + 10 tricky positives? Maybe 60. But if they want "最小形状", maybe 64 cases: 16 TP, 16 FP, 8 double negation, 8 concessive, 8 modal/hypothetical, 8 everyday. Total 64. But for 80% drop, 16 FP => 80% drop means ≤3 FP. Resolution 6.25%. Fine. But to detect 80% drop robustly, maybe 25 FP. Let's propose 80 cases: 24 TP, 24 FP, 8 double negation, 8 concessive, 8 modal, 8 everyday = 80. Or 96. Need not overdo. Since solo, minimal but sufficient. Maybe "最小可判：80 条；少于此，80% 判据分辨率太粗/漏放=0 易假通过." Need give exact.

But B2 asks "⭐ 有没有办法不用 777 行历史、直接从零构造一个够用的回放集？" Yes: construct from grammar/polarity matrix. Use a small ontology: subject (缺陷/故障/失效/漏洞/回归/静默丢单), predicate/evidence (发现/确认/复现/存在/出现/定位), polarity (肯定/否定/双重否定/疑问/情态/条件/转折), scope (本轮/模块/daemon). Generate 2-3 sentences per cell, manually label. Use as regression靶. But must be careful: constructed set is not real distribution; it's a unit/regression靶. The criterion "假阳性降≥80%" on this靶 is necessary not sufficient; online weekly sampling covers distribution. This matches lesson "短样本外推": don't infer real distribution from constructed. But for gate logic, constructed靶 is valid for edge cases. Need maybe combine: from-zero replay set can validate logic; online audit validates distribution. So answer: yes, use from-zero for logic gate; not for claiming real-world false positive rate. Need include.

B3: "审计已放行样本" in solo scenario as rerunnable command. Need design command. Since no code execution maybe we can propose a Python script or CLI. Need concrete shape: `python -m tools.audit_passed --logs logs/*.jsonl --since 7d --n 20 --out audits/passed/YYYY-WW.jsonl`? It should:
- Filter out fixture session ids and PYTEST-*.
- Select only `decision == "pass"` (放行) from real sessions.
- Sample deterministically: `hash(session+ts) % 10000 < sample_rate` or use weekly seed. To avoid cherry-pick, use fixed seed from ISO week and round. 
- Emit a JSONL audit batch with fields: text, session, ts, gate_decision, gate_reason, current_label (null), label (true_defect_assertion/pass), notes. 
- It should be a command that fails if no audit file exists for previous week? Maybe a check command.
- "不是下次记得看": make it a scheduled task or a pre-commit/Stop hook? Since solo, use Windows Task Scheduler weekly to run the sampler, or a `make audit-passed` that writes `audits/passed/OPEN.md` and a `python -m tools.audit_gate --require-audit --max-age 7d` that returns nonzero if last audit older than 7 days or open labels remain. Add to Stop hook or daily script. 
- Need "可复跑命令": `python -m tools.audit_passed --week $(date +%G-W%V) --n 20 --seed $(date +%G-W%V) --out docs/anchor/audit/passed_$(date +%G-W%V).jsonl`. Then `python -m tools.audit_passed --check --max-age 7d` exits 1 if overdue.
- Labeling: manually fill `label` for each sampled passed. The gate can't auto-label. Then a second command computes metrics on labeled audits: if any `label=true_defect_assertion` among passed => stop/rollback auto-pass; if false positive rate on blocked? Wait audit passed samples checks漏放 (true positives that were passed). The criterion "真阳性漏放=0" on replay靶 and online passed sample audit. So command samples gate-passed real messages and asks label. If any true defect assertion passed, that's漏放. Stop condition: cannot audit passed samples -> don't expand auto-pass; downgrade to remind. 
- Need include "动手条件 / 停手条件 / 判据". For B3: 动手条件: There are real passed samples in last 7 days; run command. 停手条件: If real passed samples < n? Actually if cannot sample enough, don't expand auto-pass. 判据: audit file labeled; `漏放=0` on labeled sample; if not, block expansion.

B4: One sentence: Will 37% contamination make "假阳性降 ≥80%" criterion itself unstable? Answer: Yes, if you compute on the 777 raw logs without filtering/re-labeling; no, if you compute only on a manually labeled, fixture-excluded replay set; contamination itself doesn't invalidate the criterion, but using contaminated logs as denominator does. Need one sentence. They ask "一句话". We can say: 会让基于 777 原始日志的该判据失稳/不可结算，但在显式剔除 286 fixture 并重标真值后，判据本身不失稳。 Need include.

Need also maybe mention B1: 777 lines: Use 491 non-fixture as candidate pool, not as labeled distribution. Fixture 286 as unit smoke only. All 777 current decisions are not ground truth. Also 146 blocked includes both TP and FP; 631 passed includes many negatives and possible漏放. So cannot compute false positive drop directly from logs. Need label.

Let's ensure every subquestion has 【动手条件 / 停手条件 / 判据】. We can structure:

A1
- 结论: 选 (a) 条件式.
- 动手条件: 同批改 writer 为显式换行 + 所有读者切到新 `bytes` 口径 + 有冻结快照。
- 停手条件: 若做不到同批/不能重写已提交 INDEX/读者不可全改，选 (b) 但必须把字段改名为 `bytes_lf`/`disk_bytes`（不能留 `bytes` 含糊）。
- 判据: 新 INDEX 中 `bytes == disk_bytes == 原始 raw 文件长度`；旧读者 0 处依赖 LF `bytes`；守卫拒绝测试块 disk bytes >4096。

But A1 asks choose (a) or (b). I'll say 选 (a). Why? Because project lesson half fix. But mention if不能同批 then b with rename. Need maybe "不是 (b)" because two口径并存 could be half fix. However if (b) fields named differently, not half fix? The option says keep bytes and add disk_bytes. That leaves generic `bytes`. So choose (a). Good.

A2
- 结论: 要改，但建议显式固定为项目选定的 EOL；若历史盘上已是 CRLF，则显式 CRLF 可行。更准确：改成 write_bytes + 显式 CRLF，同时 INDEX/JSONL 显式 LF。或者 if want LF canonical, write_bytes + LF and migrate historical? Hmm. The user proposed explicit CRLF. I can say "改；但不要裸写 CRLF，必须同时加 .gitattributes 和显式 LF 给 INDEX。若你要 repo blob 与盘上一致，则用 -text 或接受 blob 是 LF。"
- Side effects: git autocrlf/eol can convert on checkout; raw consumers may see \r; mixed baseline; need .gitattributes. 
- 动手条件: 已确定审计基准是工作树盘上字节，不是 git blob；已加 .gitattributes；已测 read-back hash.
- 停手条件: 若有消费者按 LF 原始字节解析或要求 git blob=盘上，停；改回显式 LF 或加适配层。
- 判据: 在临时目录，任意 text 经 normalize->encode->replace->write_bytes->read_bytes，`len(read_bytes)==len(disk)` 且 `read_bytes == expected`；Windows/Linux 一致；git checkout 后 `stat().st_size` 仍符合预期.

A3
- 结论: 先冻结原始 raw 文件，再重算。基准不能来自修改后的 INDEX/新 writer。
- 动手条件: 生成 frozen manifest: for each handoff file, `open(path,'rb').read()` or `stat().st_size`, sha256. 冻结前不改 writer/guard/INDEX.
- 停手条件: 若 `handoff` 不能唯一定位到单块 raw bytes（例如同文件多块无 offset），停；不能机械重算。
- 判据: 每条 INDEX 的 `bytes` 等于 frozen manifest 中该 handoff 的 raw length；若重算 sha8，等于 frozen raw sha8；审计脚本不调用 writer，只读 manifest.

Need maybe mention if current INDEX bytes LF and handoff file might include multiple blocks. If not one file one block, need reconstruct by diff? Let's include: "若一个 handoff 文件含多块，必须用每轮写入后的原始文件快照或 git blob 历史做 offset；否则无法保证。" But maybe too much. We can mention as停手.

B1:
- 结论: 286 fixture 不能用作真实分布；491 real 只能当候选池/线上审计，不能当已标真值；777 的 `decision` 不是真值。
- 动手条件: 读日志时加过滤器 `not fixture_session and not text.startswith("PYTEST-")`；对抽样人工标注 `true_defect_assertion`。 
- 停手条件: 如果要把 fixture 计入任何比例/判据，停。 
- 判据: 回放集分母 0 fixture；线上审计分母只含过滤后真实放行样本。

B2:
- 结论: 最小回放集建议 80 条，分层；可零历史构造。
- Shape: 
  - TP 24: 肯定断言+证据槽（发现/确认/复现/存在/定位 + 缺陷/故障/失效/漏洞/回归 + 具体对象/证据）
  - FP 24: 否定/无/未/未见/未复现 + 缺陷/故障/失效/漏洞
  - 双重否定 8: “并非没有缺陷” (TP), “不能说未发现缺陷” (TP), “并非未发现缺陷” (TP? Actually "并非未发现缺陷" = not (not discovered defect) = discovered defect? Wait "未发现" = did not discover. "并非未发现" = did discover. So TP. "不是没有缺陷" = has defect. But "不是没有缺陷" could be rhetorical. Include both.)
  - 转折 8: “虽然未发现新缺陷，但复现了旧缺陷” (TP), “没有发现缺陷，但数据不足” (FP/uncertain)
  - 纯情态 8: “可能有缺陷/需检查是否有缺陷/如果存在缺陷” (FP/不拦)
  - 日常用语 8: “性格缺陷/流程有缺陷但非本轮缺陷?” Need domain. For gate, if software context? Maybe "这个比喻有缺陷" pass.
- 动手条件: 每个格子先写 2 条，人工标真值；不用历史日志。 
- 停手条件: 若某类只有 1 条，停；按教训不能定类。 
- 判据: 每类 ≥8，总 ≥80；TP 漏放=0；FP 降≥80%。 But if zero history, this靶 is synthetic; use only for logic regression, not real distribution. Need mention.

Maybe minimal number: 80. If they want "不用777行历史" yes: use grammar matrix. But to claim real-world false positive drop, need online audit. So B2: 可以不用777，但只能证明逻辑；线上分布仍需 B3.

B3:
- 结论: 做成 `audit-passed` 命令 + 过期检查，挂到 Stop/每日任务。
- Shape:
  - `python -m tools.audit_passed --logs logs/*.jsonl --out audits/passed/$(date +%G-W%V).jsonl --n 20 --seed $(date +%G-W%V) --exclude-fixture`
  - 输出每行待标：session, ts, text, gate_decision=pass, gate_reason, label=null, labeler, labeled_at.
  - `python -m tools.audit_passed --check --max-age 7d --require-labels` returns nonzero if no file or unlabeled.
  - 挂 Windows Task Scheduler 每周一 09:00；或 Stop hook 启动前检查，若过期则打印但不要阻止? The stop condition says if cannot audit passed samples, don't expand auto-pass, at most remind. So check command can gate the auto-pass expansion, not block normal work.
- 动手条件: 有过去 7 天真实 `decision=pass` 样本且过滤后 ≥20。 
- 停手条件: 过滤后 <20 或无法人工标注，停；不扩大自动放行，降级提醒。
- 判据: 每周审计文件存在、标签闭合；抽样中漏放真阳性=0；若发现漏放，回滚自动放行。

B4:
One sentence. 
"会把直接跑在 777 原始日志上的判据失稳；但按 fixture 过滤并重标真值后，37% 污染不改变判据本身，只改变证据来源。"

Need ensure final answer not too long. Desired oververbosity 5. We can use bullet lists. The user asked "直接给结论与可执行形状，不要长篇推理。每条请给【动手条件 / 停手条件 / 判据】。" We should follow exactly. We can have sections A1-A3, B1-B4. For each, include maybe one-line结论 then three bullets. Need avoid long reasoning. But enough details.

Let's refine A1. Need decide if choose (a) or (b). I'll state:
A1: 选 (a)。但必须“全批”而不是只改 478 条：同批改守卫量 disk bytes、改 writer 固定 EOL、改所有读者/审计脚本；否则改选 (b) 且字段必须改名为 `bytes_lf`/`disk_bytes`，不能保留 `bytes` 含糊名。
Why: 项目教训 half fix. 
【动手条件】能冻结原始文件、能同批改 writer/读者、能重写 INDEX 并提交。
【停手条件】只能改 INDEX 不能改 writer/读者，或有人继续读旧 `bytes` 当盘上大小。
【判据】INDEX 的 `bytes` 与冻结 raw 文件长度逐条相等；守卫对测试构造的 >4096 盘上字节块必须拒绝；全库 grep 旧 LF 口径读取为 0。

A2:
A2: 建议改，但写成：`text` 先归一到 LF，`data=data.encode('utf-8')`，若项目定为 CRLF 则 `disk=data.replace(b'\n', b'\r\n')`，`dst.write_bytes(disk)`；INDEX.jsonl 用 `\n` + `write_bytes` 或 `newline='\n'`。不要保留 `write_text` 让守卫预测平台。
Side effects:
- git autocrlf/.gitattributes：checkout/add 可能再转；若审计工作树，加 `docs/anchor/handoff/*.md text eol=crlf`；若审计 git blob，盘上 CRLF 与 blob LF 对不上，需接受或 `-text`。
- raw LF 消费者：`b'\n'` split 会留下 `\r`；Markdown 多可，严格 JSONL/二进制消费者需适配。
- 混合历史：旧文件可能已是 CRLF，新 writer 固定 CRLF 才能一致；否则先停。
【动手条件】已定审计基准=工作树盘上字节；已加 .gitattributes；有 read-back 测试。
【停手条件】有消费者要求 LF 原始字节或 git blob=盘上；或无法统一 checkout EOL。
【判据】同一条 text 在 Windows/Linux 经 writer 后 `read_bytes() == expected`，且 `len(read_bytes())` 等于守卫量到的 bytes；checkout 后复测仍相等。

A3:
A3: 先冻结 manifest，再从 manifest 重算；基准不能来自改后的 INDEX 或新 writer。
【动手条件】改任何文件前，对所有 `handoff` 做 `raw = open(path,'rb').read()`，记录 `path, len(raw), sha256(raw)` 到临时/独立 manifest。
【停手条件】若 `handoff` 不唯一对应单块 raw（同文件多块无 offset），停，不能机械重算。
【判据】每条历史行新 `bytes` = manifest 中该 raw 长度；若重算 `sha8`，= manifest raw 哈希；审计脚本只读 manifest，不调用 writer/不读改后 INDEX 作为基准。

Need mention if sha8. Good.

B1:
B1: 286 fixture 不能当真实分布；491 非 fixture 只能当候选池/线上审计池；777 的 `decision` 都不是真值标签。
【动手条件】读日志时过滤 `session` 在 fixture 集合或 `text` 以 `PYTEST-` 开头；人工标注真值。
【停手条件】若任何比例/判据的分母含这 286 行，停。
【判据】回放靶 0 fixture；线上审计只统计过滤后真实放行样本；fixture 仅作单元烟测，单独标记 `synthetic=true`。

B2:
B2: 最小回放集：80 条可判；零历史可构造，但只证明逻辑，不证明真实分布。分层：
- TP 24：肯定断言+证据槽（发现/确认/复现/存在/定位 + 缺陷/故障/失效/漏洞/回归 + 对象/证据）
- FP 24：否定（未发现/没有/未见/未复现/不存在 + 缺陷/故障/失效）
- 双重否定 8：如“并非没有缺陷”应为 TP，“不能说未发现缺陷”按语义标注
- 转折 8：如“虽然未发现新缺陷，但复现旧缺陷” TP；“未发现缺陷，但数据不足”不拦/待证
- 纯情态 8：如“可能有缺陷/需检查是否有缺陷/如果存在缺陷”不拦
- 日常用语 8：如“性格缺陷/比喻有缺陷”不拦（非项目缺陷断言）
【动手条件】每格先写 2 条，人工标真值；不用 777 行。
【停手条件】某类只有 1 条，停；不能定类。
【判据】每类 ≥8，总 ≥80；TP 漏放=0；FP 降≥80%。注意这是逻辑靶；线上分布另按 B3。

Need maybe "日常用语" if "流程有缺陷" could be project? Need domain. But okay.

B3:
B3: 落地成命令 + 过期检查，不靠记忆。
Shape:
`python -m tools.audit_passed --logs "logs/*.jsonl" --exclude-fixture --decision pass --since 7d --n 20 --seed %G-W%V --out audits/passed/%G-W%V.jsonl`
Then label `label` field manually.
`python -m tools.audit_passed --check --max-age 7d --require-labels` exits nonzero if missing/old/unlabeled.
挂 Windows Task Scheduler 每周一跑采样；Stop hook/启动脚本调 `--check`，过期只提醒并禁止扩大自动放行。
【动手条件】过去 7 天真实放行样本过滤后 ≥20。
【停手条件】过滤后 <20 或无法人工标，停；最多降级为提醒，不扩大自动放行。
【判据】审计文件存在且标签闭合；抽样漏放真阳性=0；若发现漏放，回滚/停止自动放行。

B4:
B4: 一句话：会让直接基于 777 原始日志的“假阳性降≥80%”失稳/不可结算；但剔除 286 fixture 并重标真值后，污染不破坏判据本身，只影响证据来源。

Need ensure "每条请给【动手条件 / 停手条件 / 判据】". For B4 one sentence no conditions? They said 每条. B4 is one sentence. Could include just sentence. Or wrap with no conditions? Maybe okay. But to satisfy, maybe B4: 【结论】... 【动手条件】... etc? But they asked "一句话". We can just give one sentence. Maybe enough.

Need maybe mention "线上每周抽样已放行样本" in B3. Good.

Potential issue: A1 choose (a) but A2 explicit CRLF. If git normalizes, repo blob LF. INDEX bytes disk CRLF. If clone on Linux with eol=crlf, disk CRLF. Good. If no .gitattributes, checkouts differ. Need emphasize.

Potential issue: A2 "write_bytes + explicit CRLF" means if text already has CRLF from reading file and you replace b"\n" with b"\r\n" without normalizing, you get \r\r\n. Need mention normalize. I included.

Potential issue: A3 "重算 478 条历史 INDEX 的 bytes" If historical files are already CRLF, manifest raw length is disk size. If you later change writer to explicit CRLF, it doesn't change historical file bytes. Good. If you change .gitattributes and re-checkout, it may change working tree? If files in working tree already CRLF and eol=crlf, no change. If some LF, checkout may convert? Actually adding .gitattributes and renormalizing might convert working tree? Need freeze before. Good.

Potential issue: A1 option (a) rewrites committed data file. If INDEX is in git and has mixed LF/CRLF? JSONL maybe. We should say rewrite via write_bytes LF for INDEX itself, not write_text. If you rewrite INDEX, its own line endings should be LF to avoid introducing another口径. But if historical INDEX has CRLF? The field bytes refers handoff, not INDEX. But rewriting INDEX could change its disk size. Not relevant. But mention "重写 INDEX 也用显式 LF，且只改 bytes/sha8 字段，保序".

Potential issue: B2 "双重否定" examples: "并非没有缺陷" = there is defect (TP). "不能说未发现缺陷" = cannot say no defect found? Actually "不能说未发现缺陷" means "one cannot say [we] did not discover a defect" = maybe we did discover? Or ambiguous. Better use clearer: "并非没有缺陷" (TP), "不是没发现缺陷" (TP), "不能说没有缺陷" (TP? It means cannot say there is no defect = there may be defect, but not asserting actual? Actually "不能说没有缺陷" means "cannot say there is no defect" = does not assert there is a defect, just says absence not established. That's epistemic, maybe should not block as "下缺陷断言"? Hmm. Need be careful. The gate is "下缺陷断言" (asserting defect). Double negation can be:
- "并非没有缺陷" = there is a defect. TP.
- "不能说是没有缺陷" = cannot say it's defect-free; not necessarily asserting defect. Maybe should pass/remind. 
- "未发现缺陷不等于没有缺陷" = no defect found doesn't mean no defect. This is not asserting defect; should pass.
So in B2, just list "双重否定" and say人工标真值, not pre-assign all. But for minimal set, need labels. We can say "双重否定 8：包含真否定、假否定、认知情态；逐条人工标真值." That avoids wrong examples. But the question asked stratification. Fine.

Potential issue: B1 "491 non-fixture" but 777 - 286 = 491. Yes.

Potential issue: B4 "37% contamination make criterion unstable?" If you filter, no. But if the replay set is constructed from zero, contamination irrelevant. The criterion on replay靶 is stable; on raw logs unstable. Need one sentence.

Need maybe include "不要清理历史日志" because authorization doesn't include. We can say "不清理，只过滤/另存视图". Good.

Let's craft final in Chinese. Need not be too verbose. Use headings. Each subquestion with 结论 and three bullets. Keep concise. But ensure all required. We can use markdown.

Let's produce final.

Potential final structure:

## A
**A1** 结论：选 (a)，条件是同批全修；否则退 (b) 但字段必须改名。
- 动手条件...
- 停手条件...
- 判据...

**A2** 结论：改 writer，显式控制 EOL，不要 write_text 预测。
...

**A3** 结论：先冻结 raw manifest，再重算；不要用改后对象做基准。
...

## B
**B1** ...
**B2** ...
**B3** ...
**B4** ...

Need maybe "动手条件 / 停手条件 / 判据" for each. For A1, "为什么" maybe include in结论. The user asked "为什么" in A1. We can say "因为本条教训：同一个 `bytes` 字段继续半歧义必然让对账继续错；机械重写可逆，比长期双口径便宜。" That's one line.

For A2, "要不要改" answer yes. "副作用" list. Need include "git autocrlf checkout 再转" and "消费者按 LF 解析". Good.

Let's write.

Check for "⛔ 不要长篇推理" so no long paragraphs. Bullets.

Need include "每条请给【动手条件 / 停手条件 / 判据】" We'll literally use labels.

Let's draft:

A1
结论：选 (a)。理由：项目教训“半个修复更误导”；`bytes` 这个通用名不能一边旧义一边新义。把 478 条重算成盘上大小 + 同批修 writer/守卫/读者，才是一个口径。
【动手条件】能冻结原始 handoff、能同批改 writer+守卫+所有读者、能重写并提交 INDEX。
【停手条件】只能重算 INDEX，不能同批改 writer/读者，或有人继续把旧 `bytes` 当盘上大小。
【判据】新 INDEX 每条 `bytes == 冻结 raw 文件长度`；守卫对 >4096 盘上字节构造块拒绝；全库无旧 LF `bytes` 读者。

A2
结论：改。用 `normalize LF -> encode utf-8 -> replace b"\n"->b"\r\n -> write_bytes`；INDEX.jsonl 单独显式 LF。不要保留 `write_text` 让守卫预测平台。
【动手条件】已定审计基准是工作树盘上字节；已加 `.gitattributes`，如 `docs/anchor/handoff/*.md text eol=crlf`、`docs/anchor/INDEX.jsonl text eol=lf`；有 read-back 测试。
【停手条件】若有消费者按 LF 原始字节解析且不可改，或要求 git blob 字节=盘上字节；此类情况先停，改显式 LF 或加适配层。
【判据】Windows/Linux 同 text 经 writer 后 `read_bytes() == expected`，`len(read_bytes()) == 守卫量到的字节`；checkout 后 `stat().st_size` 仍一致。
副作用：git autocrlf/eol 可能在 add/checkout 再转；raw `split(b'\n')` 消费者会看到 `\r`；历史文件 EOL 不统一时新旧口径仍混。

A3
结论：先冻结 raw manifest，再重算；基准不能取自改后 INDEX，也不能用新 writer 重放当基准。
【动手条件】改任何文件前，对每个 `handoff` 做 `raw = open(path,'rb').read()`，记录 `path, len(raw), sha256(raw)` 到独立 manifest。
【停手条件】若 `handoff` 不能唯一对应单块 raw（同文件多块无 offset），停，不能机械重算。
【判据】历史行新 `bytes` = manifest 的 `len(raw)`；若重算 `sha8`，= manifest 的 raw 哈希；审计脚本只读 manifest，不调用 writer。

B1
结论：286 条 fixture/PYTEST 不能用作真实分布；491 条非 fixture 只能当候选池/线上审计池；777 的 `decision` 不是真值标签。
【动手条件】读日志时过滤 fixture 会话和 `PYTEST-*`；抽样后人工标 `true_defect_assertion`。
【停手条件】任何比例/判据分母含 286 条 fixture 时，停。
【判据】回放靶 0 fixture；线上审计只统计过滤后真实放行样本；fixture 仅作 `synthetic=true` 单元烟测。

B2
结论：最小回放集建议 80 条；可零历史构造，但只证明逻辑，不证明真实分布。
分层：
- 24 TP：肯定断言 + 证据槽（发现/确认/复现/存在/定位 + 缺陷/故障/失效/漏洞/回归 + 对象/证据）
- 24 FP：否定（未发现/没有/未见/未复现/不存在 + 缺陷/故障/失效）
- 8 双重否定：逐条人工标真值
- 8 转折/让步：如“未发现新缺陷，但复现旧缺陷”标 TP
- 8 纯情态/假设：可能有/需检查/如果存在 => 不拦
- 8 日常/非项目用法：性格缺陷/比喻缺陷 => 不拦
【动手条件】每格先写 2 条，人工标真值；不用 777 行。
【停手条件】某类只有 1 条，停；不能定类。
【判据】每类 ≥8、总 ≥80；TP 漏放=0；FP 降≥80%。线上分布另按 B3。

B3
结论：做成命令 + 过期检查，不靠“下次记得看”。
形状：
`python -m tools.audit_passed --logs "logs/*.jsonl" --exclude-fixture --decision pass --since 7d --n 20 --seed %G-W%V --out audits/passed/%G-W%V.jsonl`
再 `python -m tools.audit_passed --check --max-age 7d --require-labels`，过期/未标返回非零。
挂 Windows Task Scheduler 每周跑采样；Stop hook/启动脚本调 `--check`，失败只提醒并禁止扩大自动放行。
【动手条件】过去 7 天真实放行样本过滤后 ≥20。
【停手条件】过滤后 <20 或无法人工标，停；最多降级提醒，不扩大自动放行。
【判据】审计文件存在且标签闭合；抽样漏放真阳性=0；发现漏放则回滚/停止自动放行。

B4
一句话：会让直接基于 777 原始日志的“假阳性降≥80%”失稳/不可结算；但剔除 286 fixture 并重标真值后，污染不破坏判据本身，只改变证据来源。

This seems good. Need check if "每条请给【动手条件 / 停手条件 / 判据】" B4 lacks. But B4 asks one sentence. We can perhaps add after one sentence? The instruction: "每条请给【动手条件 / 停手条件 / 判据】。" Maybe for B4, include one sentence only. To be safe, we can format B4 as:
B4 一句话：...
【动手条件】无（这是判断，不是动作）。
【停手条件】若你拒绝剔除 fixture/重标，则停用该判据。
【判据】判据只在 fixture-excluded + labeled 集上结算。
But they asked one sentence. Hmm. Could include one sentence plus the labels? Maybe overkill. But user explicitly said each条. I can do:
B4
一句话：会让直接基于 777 原始日志的判据失稳；但剔除 286 fixture 并重标真值后，判据本身不失稳。
【动手条件】在结算“假阳性降≥80%”前先过滤 fixture 并重标。
【停手条件】若不剔除/不重标，停用该判据。
【判据】分母 0 fixture，标签为人工真值。
This satisfies both. But they asked "一句话" maybe the one sentence is the first. Good.

Need maybe mention "真阳性漏放=0" in B3 and B2. Good.

Potential improvement: A2 "显式 CRLF" but git autocrlf side effect. If .gitattributes eol=crlf, git index LF. The field `disk_bytes` will not match git blob. If the project's audit uses git blob, then not okay. I said if require git blob=盘上, stop. Good.

Potential issue: A1 "选 (a)" but if A2 writer explicit CRLF and git autocrlf normalizes to LF in index, then "全库一个口径" only working tree. But INDEX in git has disk_bytes CRLF. If someone examines git blob of handoff, mismatch. But if audit uses working tree, okay. If not, stop. Good.

Potential issue: A3 "sha8" if historical sha8 is LF, recompute to disk if option (a) all口径. I mentioned. Good.

Potential issue: B2 "总 ≥80" with strata 24+24+8+8+8+8 = 80. Good. But "每类 ≥8" except TP/FP 24. Fine.

Potential issue: B2 "双重否定" might need more. Fine.

Potential issue: B3 command uses `%G-W%V` Windows date? In cmd, `%G-W%V` not standard. Could use PowerShell `Get-Date -Format "yyyy-'W'ww"` or just `WEEK=$(python -c ...)`. But user is solo Windows. We can write generic `WEEK=...` placeholder. Maybe better: `--seed $(date +%G-W%V)` on Git Bash. But Windows 11 may have Git Bash. Not critical. Could say `WEEK=<ISO周>`.

Need maybe mention "PYTEST-* prefix" filtering. Good.

Need final with no excessive reasoning. Use headings. Good.

Let's final.
