# DeepSeek 咨询（2026-10-06）：账本 `A115`（网络调用封顶）的**实现形状**

> ⚠ 提问已**抽象化**（⛔ 不含凭据、⛔ 不含真实路径/标识符）。
> ⚠ 触发：本仓明规「我自己定的实现形状，动手前先问」。
> ⚠ 由来：`docs/anchor/MECH-FROZEN.md` 逐字把 `A115 网络超时` 列为解冻期修复目标。
> ⚠ 喂给它的事实**逐条自核过**（见脚注「先量后问」）。

## 我的提问（全文）

> 你是资深 Python 后端工程师，请给我一个**实现形状**的裁决与理由。请先复述你从我给的事实里读到的约束，再回答。
> 
> ## 背景（一个 A 股量化系统，长期在 Windows 上跑，单进程 web 服务）
> 
> 有一处**取实时行情**的调用，形如：
> 
>     quotes = client.get_stock_quotes(symbols)     # 内部是「源链」：按序试 sina -> tencent -> mootdx
>     # 整个块被 try/except Exception: pass 包着
> 
> ## 已实测的事实（都在同一台 Windows 机器上核实过）
> 
> 1. 源链里**每一条腿都有自己的超时**：15 秒 / 10 秒 / 8 秒（分别是 urllib 的 `timeout=` 与第三方
>    客户端的构造参数）。也就是说「没有超时」这个说法**不成立**。
> 
> 2. ⚠ **但这些超时在 Windows 上会失效**：当 SSL read 卡死时，`urlopen(timeout=N)` **不生效**
>    —— 本项目实测过一次**卡死 21 分钟**。所以「单次调用」也可能无限期挂住，不是「多腿累加」的问题。
> 
> 3. 该调用点有两个消费者：
>    ① 一个 HTTP 请求处理函数（同一进程的 web 服务）；
>    ② 一个**进程内调度器**的每日事件（也是同一进程里的一个线程）。
>    ⇒ 挂住的后果不是「这个请求慢」，而是**那个线程被永久占住**（调度器线程被占住 ⇒ 后续的每日事件不再触发）。
> 
> 4. 这个仓库里**已经有一个**处理该形状的复用件：一个 daemon 方法，签名近似
>    `_bounded_fetch(fn, label, deadline=None)`。它做了三件事：
>      a. 在 **daemon 线程**里跑 `fn()`，`join(deadline)`；超时/异常/触顶都返回 `None`；
>         （注释里写明：**不能用 `ThreadPoolExecutor`**，因为它的 worker 默认非 daemon，
>          解释器退出时 atexit 会 join 它们 ⇒ 卡死的 worker 会拖住退出。）
>      b. 维护一个**在册表** `_quote_threads`，并把上限设为 **6**；
>      c. ⭐ **每次调用先回收已结束的线程、再准入**（注释原文：「否则『超时就放弃』就是
>         **只准入不回收**，源持续不可用时线程无界累积」）。
>    ⚠ **但它是一个 `TradingDaemon` 类的方法** —— 而目标调用点在**另一个模块的另一个类**里，
>    拿不到 `self`。它的调用点全部在自己那个类内（十几处）。
> 
> 5. 那个「源链」函数（`first_success`）是**所有**行情腿的汇合点，全仓一共只有 **4 个调用点**。
> 
> ## 我要你裁的问题
> 
> **这条截止该放在哪一层？** 请在这几个形状里选，并说明**为什么其他形状更差**：
> 
>   (A) 把那个复用件**从类里抽出来**成模块级函数（放在某个公共 utils 里），
>       原类改成**委托**调用它，新调用点也用它 ⇒ 全仓一处实现、多消费。
>   (B) 把截止**下沉进那个汇合点函数**（`first_success`，4 个调用点）⇒
>       **所有**源链自动获得「每条腿有上限」的性质，新调用点零成本。
>   (C) 就在目标调用点**就地**写一段线程 + join（本仓风格允许复制小段）。
>   (D) 别的形状（请给出）。
> 
> 请特别回答这几个子问题：
>   i.   (A) 与 (B) 的**爆炸半径**不同：假如 (B) 让每条腿各自有上限，会不会与「整条链的总预算」
>        冲突（例如三条腿各 5 秒 ⇒ 单次仍可能 15 秒）？总预算该在哪一层保证？
>   ii.  线程**在册表与上限**（事实 4b/4c）如果抽成公共件，它应该是**进程级全局**还是
>        **每个实例一个**？两种各自的坏法是什么？
>   iii. (B) 会让 `first_success` 从「纯函数」变成「会起线程 / 会持有状态」——
>        这个性质变化值不值？有没有更便宜的写法能拿到同样的封顶？
>   iv.  ⭐ 最后请**独立判断这值不值得做**：如果一个调用点一年只被触达几次，
>        而修它要动一个被十几处调用的复用件 —— 你会怎么权衡？（请给判据，不要给感觉。）
>   v.  请给一个「**做完长什么样**」的可复跑判据（能跑出红/绿的那种），以及一个
>        「**不做**」时应该写进台账的那一句。
> 
> ⛔ 不要给我泛泛的最佳实践清单；我要的是**在这个约束集下的一个选择 + 反例**。

### 结论（`content`）

## 1. 先从你给的事实里复述约束

我读到的硬约束是：

1. 运行环境：Windows 单进程 web 服务，HTTP 处理线程和进程内调度器线程共存。
2. 取行情走源链：`sina -> tencent -> mootdx`，汇合点是 `first_success`。
3. 每条腿“名义上”有超时：15s / 10s / 8s；所以“没超时”不成立。
4. 但 Windows 下 SSL read 卡死时，`urlopen(timeout=N)` 实测失效；单次调用可能无限期挂住，实测卡过 21 分钟。
5. 挂住的后果不是“这个请求慢”，而是调用线程被永久占住；如果调度器线程被占住，后续每日事件不再触发。
6. 仓库已有 `_bounded_fetch(fn, label, deadline=None)`：
   - daemon 线程跑 `fn()`，`join(deadline)`，超时/异常/触顶返回 `None`；
   - 不能用 `ThreadPoolExecutor`，因为 worker 非 daemon，atexit 会 join 卡死线程；
   - 有在册表 `_quote_threads`，上限 6；
   - 每次调用先回收已结束线程，再准入，否则“超时放弃”会变成线程无界累积。
7. 但它是 `TradingDaemon` 的实例方法，目标调用点在另一个模块/类，拿不到 `self`；原调用点有十几处。
8. `first_success` 是所有行情腿的汇合点，全仓只有 4 个调用点。

---

## 2. 裁决

**选 (A) 作为主形状。**

更精确地说：  
**把 `_bounded_fetch` 抽成模块级 `bounded_call`，总截止放在“必须保护的消费者边界”上；目标调用点用它包住整个 `client.get_stock_quotes(symbols)`。不要把“整条链的总截止”下沉到 `first_success`。**

如果还有第二个需求——“某条腿 SSL 卡死时，能尽快切到下一腿”——那才在 `first_success` 内部加“单腿截止”。但那是第二层，不承担总预算责任。

所以我的选择是：

> **总截止：消费者边界 / `get_stock_quotes` 公共入口。**  
> **实现：抽出模块级 `bounded_call`，原 `TradingDaemon` 方法改为委托。**  
> **`first_success` 默认不动；只有需要单腿切换延迟时，才加显式单腿 bound。**

---

## 3. 为什么不是 B / C / 其他

### 为什么 B 更差

B 说：把截止下沉进 `first_success`，所有源链自动获得“每条腿有上限”。

问题是：**每条腿有上限 ≠ 整条链有总预算。**

如果三条腿各 5 秒，单次仍可能 15 秒。对调度器线程来说，15 秒也许能忍，但如果 SLA 是 8 秒，B 直接违约。更糟的是，B 让 `first_success` 从“按序试腿”的函数，变成“会起线程、会持有在册表、会做准入”的有状态函数。它的 4 个调用点全部继承这个性质。

B 适合的是另一个需求：  
**“sina 卡死时不要拖到整体 deadline，尽快试 tencent。”**  
它不是“保护调度器线程不被永久占住”的首选层。

### 为什么 C 更差

C 是在目标调用点就地写线程 + join。短期能解决“当前调用线程不被永久占住”，但很容易漏掉：

- daemon 线程；
- 在册表；
- 上限 6；
- 先回收再准入；
- 多线程下加锁。

只写 `threading.Thread(...); t.join(deadline)`，如果源持续不可用，线程会无界累积。那就把“调用线程被占住”换成了“进程内卡死线程无界累积”。在单进程 web 服务里，这是换一种坏法。

如果一定要就地写，也必须把 `bounded_call` 的回收/准入逻辑一起复制。那不如抽公共件。

### 为什么不是只把 deadline 放进 `first_success`

因为真正需要保证的是：  
**HTTP 请求线程和调度器线程，在调 `get_stock_quotes` 后，必须在 deadline 内返回。**

这个边界在消费者侧，不在源链内部。源链内部可以优化 fallback，但不能替消费者保证总时间。

---

## 4. 子问题回答

### i. (A) 与 (B) 的爆炸半径；总预算该在哪一层？

**(A) 的爆炸半径：**
- 改的是一个复用件的实现位置；
- 原来十几处调用点仍然调 `self._bounded_fetch(...)`，签名不变；
- 但它们会开始共享模块级/进程级在册表；
- 风险集中在抽出的实现、锁、回收逻辑、测试覆盖。

**(B) 的爆炸半径：**
- 改的是 `first_success`；
- 4 个调用点全部变成“会起线程、会持状态”的路径；
- 如果外层已经有人包了 `bounded_call`，还会出现嵌套线程和在册表竞争；
- 语义变化比 (A) 大。

**总预算该在哪一层保证？**

在“拥有线程/SLA 的边界”保证：

- HTTP 请求处理函数；
- 调度器每日事件函数；
- 或者两者共同调用的公共入口 `client.get_stock_quotes`。

如果 B 给每条腿各 5 秒，总预算是 `Σ min(leg_timeout, remaining_total)`。要保证整条链不超过 8 秒，就必须在外层放一个 `deadline = 8s`，然后如果内部还要单腿 bound，就把 remaining budget 传给内部腿。  
否则 B 只是把“无限期挂住”变成“有限但可能很长”。

---

### ii. 线程在册表与上限，抽成公共件后应该是进程级全局还是每实例一个？

**应该是进程级全局，模块级单例，加 `threading.Lock`。**

原因：泄漏的是 OS 线程，这是进程级资源。不是某个 `TradingDaemon` 实例的资源。

**每实例一个的坏法：**
- 两个实例 ⇒ 2 × 6 个卡死线程上限；
- N 个实例 ⇒ N × 6；
- 目标调用点的实例不共享原 daemon 的回收表；
- 实例被 GC 后，在册表可能丢失，但线程还活着；
- 最终进程里有多少卡死线程，没有全局上限。

**进程级全局的坏法：**
- 锁竞争；
- 一个坏 label 可能耗尽全局额度，饿死其他 bounded 调用；
- 测试需要 reset 全局状态；
- 如果把这个通用件给非行情 IO 也用，需要按 label 分桶或配额。

在这个约束下，行情卡死线程应该按进程级统一封顶。要公平，再加 label 配额，而不是退回每实例一个。

---

### iii. B 让 `first_success` 从纯函数变成会起线程/持状态，值不值？有没有更便宜写法？

**只为了“消费者线程封顶”，不值。**  
更便宜的写法是：在消费者边界用抽出的 `bounded_call` 包住整个 `get_stock_quotes`。

**如果为了“单腿卡死时快速切换下一腿”，可能值，但要显式化。**  
那就不要假装 `first_success` 还是纯函数。把它改成明确的“有界源链执行器”，或者把每腿执行器注入进去：

```python
def first_success(legs, deadline=None, run_leg=bounded_call):
    ...
```

但即使这样，它仍然有状态。  
更便宜的封顶方式是外层 `bounded_call`；更便宜的 fallback 优化才是内层单腿 bound。

Windows 下没有更便宜的可靠办法。  
`urlopen(timeout=)` 已实测失效；`socket.setdefaulttimeout` 也不该被假设能解决 SSL read 卡死；`ThreadPoolExecutor` 又有 atexit join 问题。  
所以“可靠封顶”基本只能靠 daemon 线程/进程边界。但**边界放在外面，比改 `first_success` 便宜**。

---

### iv. 独立判断：值不值得做？给判据

判据不是“一年触发几次”，而是：

1. **单次挂死后的恢复代价**  
   如果挂死会永久占住调度器线程，直到人工重启，那么一年一次也足够危险。  
   年损失调度事件 ≈ `p_hang × 年调用次数 × 平均恢复天数`。  
   如果这个值超过业务可接受损失，就修。

2. **改动是否可机械验证**  
   (A) 如果只是“抽出实现 + 原方法委托 + 新增 hang 测试”，原十几处调用点签名不变，风险可控。  
   如果抽取会改签名、改异常语义、改线程模型，那就要谨慎。

3. **有没有外部 watchdog / 自动重启**  
   如果有 watchdog 能重启进程，调度器不会永久死，优先级降低。  
   如果没有，且调度器是每日事件唯一触发器，优先级高。

4. **是否有测试覆盖**  
   能加一个“模拟 SSL 卡死”的红绿测试，就值得做 (A)。  
   连测试都加不了，就不要直接动十几个调用点共享的复用件；至少先做最小补丁并写台账。

我的结论：  
在这个事实集下，**值得做 (A)**。  
因为它不是改十几个调用点，而是把已有实现抽成模块级函数，原类委托；然后目标调用点用总截止包住。  
调度器线程被永久占住这件事，一次就够严重。  
如果组织不允许动复用件，那就退到 (C)，但必须复制同样的回收/准入逻辑，否则只是把永久卡死从调用线程转移到泄漏线程。

---

### v. 做完长什么样：可复跑判据 + 不做时台账

#### 可复跑判据：红/绿测试

建议至少三个测试：

1. **`bounded_call` 能切断卡死调用**
```python
def test_bounded_call_cuts_hung_ssl():
    ev = threading.Event()

    def hung_ssl_read():
        ev.wait()  # 模拟 SSL read 永久卡死

    t0 = time.monotonic()
    assert bounded_call(hung_ssl_read, label="quote", deadline=0.5) is None
    assert time.monotonic() - t0 < 1.5
    ev.set()  # 清理，放掉残留 daemon 线程
```

2. **在册表会回收，且上限生效**
```python
def test_registry_reclaims_and_caps():
    ev = threading.Event()

    def hang():
        ev.wait()

    # 填满 cap 个卡死线程
    for _ in range(CAP):
        bounded_call(hang, label="quote", deadline=0.01)

    # 下一次应快速返回 None，而不是排队拖住调用者
    t0 = time.monotonic()
    assert bounded_call(lambda: 1, label="quote", deadline=10) is None
    assert time.monotonic() - t0 < 0.1

    ev.set()
    time.sleep(0.2)
    assert bounded_call(lambda: 42, label="quote", deadline=1) == 42
```

3. **目标调用点集成测试**
```python
def test_target_quote_call_returns_within_deadline(monkeypatch):
    ev = threading.Event()

    class HungClient:
        def get_stock_quotes(self, symbols):
            ev.wait()

    monkeypatch.setattr(target_module, "client", HungClient())

    t0 = time.monotonic()
    result = target_module.fetch_quotes(["000001"])
    elapsed = time.monotonic() - t0

    assert result is None
    assert elapsed < 1.5
    ev.set()
```

**红：** 修复前，集成测试会挂住；用 `pytest-timeout` 或子进程超时跑，会超时失败。  
**绿：** 修复后，三个测试都在 Windows 上通过，进程退出不挂，在册表大小不超过 cap，超时返回 `None`。

#### 不做时写进台账的那一句

> 未修复：目标实时行情调用在 Windows SSL read 卡死时无总截止，可能永久占住调度器线程，导致后续每日事件停触发；现有 urllib timeout 已实测无效，需重启进程恢复。

再加一条观测信号更好：

> 触发信号：调度器线程未退出 / 每日事件漏跑；复现条件：`get_stock_quotes` 内部 SSL read 卡死。

### 推理链（`reasoning_content`）

We need answer in Chinese. Need act senior Python backend. Need first restate constraints from facts. Then裁决选择 among A/B/C/D and reasons why others worse. Need address subquestions i-v with concrete judgment, criteria not feelings. Need likely choose shape? Need reason under constrained set. Need parse problem carefully.

We need decide where deadline belongs. Given:
- A-share quant system Windows long-running single-process web service.
- get_stock_quotes(symbols) internal source chain sina->tencent->mootdx, entire block wrapped try/except Exception: pass.
- Facts:
1 each leg has timeout 15/10/8 via urllib timeout and third-party params. So no-timeout false.
2 timeouts fail on Windows when SSL read stuck; urlopen(timeout=N) ineffective. Actually stuck 21 min. So single call can hang indefinitely, not multi-leg cumulative.
3 two consumers: HTTP handler same process; in-process scheduler daily event same process thread. Hang consequence thread permanently occupied; scheduler thread occupied => subsequent daily events no trigger.
4 repo already has reusable component: daemon method _bounded_fetch(fn,label,deadline=None). It does:
 a runs fn() in daemon thread, join(deadline); timeout/exception/hit returns None; comment no ThreadPoolExecutor because workers non-daemon and atexit join stuck worker blocks exit.
 b maintains registry _quote_threads and cap 6.
 c each call reclaims finished threads then admits (otherwise timeout abandon is admit-only no reclaim, threads unbounded accumulate when sources unavailable).
 But it is method of TradingDaemon class, target call point in another module/class, cannot get self. Its call sites all inside own class (dozen).
5 source chain function first_success is convergence of all quote legs, total only 4 call sites.

Question: this deadline should be at which layer? Choose shapes:
(A) Extract reusable component from class to module-level function in common utils. Original class delegates, new call point uses it => one implementation multiple consumers.
(B) Sink deadline into convergence function first_success (4 call points) => all source chains automatically get "each leg has cap", new call point zero cost.
(C) Local inline thread+join at target call point (repo style allows small duplication).
(D) other shape.

Need especially i. A vs B blast radius: if B lets each leg have cap, conflict with total budget? e.g. three legs each 5s => single call still 15s. Total budget should be guaranteed at which layer?
ii. thread registry and cap if extracted to common: process-global or per-instance? bad of each?
iii. B makes first_success from pure function to starts threads/holds state. Worth? Cheaper way same cap?
iv. independent judgment worth doing? If one call point reached few times a year, fixing requires touching reusable component called dozen places. How weigh? Criteria, no feelings.
v. Give "what done looks like" reproducible criterion (red/green), and "not do" ledger sentence.

Need determine likely裁决. Let's think deeply. We need choose a shape in this constraint set. Need account Windows SSL hang, scheduler thread. The existing _bounded_fetch solves hang by running fn in daemon thread. The issue: target call point cannot access daemon self. We need use existing logic somehow. Options:
A extract to module-level common, original TradingDaemon delegates, new call point uses it. This centralizes implementation. But need handle registry/cap global vs per-instance. Since original registry in daemon class likely for quote fetches in daemon. If extract to module utils, registry maybe process-global. Need ensure cap across all quote fetches, because any hung daemon threads accumulate. For target call point in another module/class, if use same global registry, cap applies process-wide. That seems correct: resource (daemon threads for quote source chain) is process-level, not per instance. If per client instance, multiple instances can each spawn up to 6 and unbounded across process; also if target creates its own registry, existing cap doesn't cover. But global state in utils can be okay for bounded executor. Need thread-safety? Windows single process web service multi-threaded (HTTP handler + scheduler). Need lock around registry reclamation/admission. The existing _bounded_fetch maybe not thread-safe? If used by multiple threads, registry mutation needs lock. Need consider.

B sink into first_success: if first_success wraps each leg? Wait "B. 把截止下沉进那个汇合点函数（first_success，4 个调用点）⇒ 所有源链自动获得「每条腿有上限」的性质". Hm first_success is convergence of all quote legs. It might be a generic function that tries callables? The source chain function first_success is all quote legs' convergence. If we put deadline inside first_success, then all four call sites get bounded legs. But first_success itself? If first_success internally calls each leg with bounded fetch, then total is bounded by sum of per-leg deadlines, not by overall. Also if SSL hang occurs in first_success itself? The hang is inside a leg. If first_success is wrapped? Need ensure the scheduler thread not stuck. If first_success runs each leg in daemon threads and join per leg, it can return after per-leg timeout(s), so total bounded. But if first_success does not have an overall deadline, worst-case total = sum leg caps. Need decide total budget layer. If all legs each 5, chain can 15. If caller can tolerate 15? For scheduler daily event maybe maybe can tolerate. But if need strict single-call upper bound, put overall deadline at caller/entrypoint layer (get_stock_quotes or _bounded_fetch at call point) around entire first_success. But B only per-leg. Could combine: per-leg bounded inside first_success to prevent individual SSL hang, plus overall deadline at outer call point to cap total. But question asks "这条截止该放在哪一层?" Maybe choose A? Let's explore.

Given fact 2: Windows SSL read hang means `urlopen(timeout=N)` ineffective. Existing _bounded_fetch runs fn() in daemon thread and join(deadline). If we apply _bounded_fetch around entire get_stock_quotes call at target call point, then even if SSL hangs in one leg, the calling thread returns after deadline; worker daemon thread may remain stuck forever (or until SSL ends), but registry cap/reclaim prevents unbounded accumulation. That directly addresses scheduler thread occupation. It does not require modifying first_success. It uses existing reusable component. The target call point in another module/class cannot get self, so extract _bounded_fetch to common module (A) and call it there. Original class delegates. This seems safest minimal semantic change: the deadline is at the boundary where you must protect the consumer thread. It preserves first_success pure? It may not be pure anyway due network. It doesn't alter all 4 call sites; only target one? But the problem says source chain all legs convergence has 4 call points. If only target call point is problematic? There are two consumers: HTTP and scheduler. Actually target call point? The current problematic call is get_stock_quotes(symbols) in another module/class, consumed by HTTP and scheduler. It maybe one of 4 call points? Wait fact 5: first_success is all quote legs convergence, total 4 call points. The target call point is in another module/class. Maybe it's one of 4. The existing _bounded_fetch used in TradingDaemon's own call sites. We need protect new call point. If only this new call point has scheduler thread risk, maybe A enough. But fact 5 suggests B might be attractive: if you sink into first_success, all 4 call points automatically protected. But is that semantically correct? first_success may be a generic helper for all quote legs. If you put bounded fetch inside it, every caller gets thread spawning overhead. It becomes impure and stateful. But it ensures any leg cannot hang. However, it doesn't necessarily protect caller from total chain hang? It will after each leg timeout. If deadline per leg e.g. 5s, total 15s. If scheduler can tolerate 15s, okay. But if a leg's SSL hang happens, the first_success will abandon it and try next? Wait if it abandons a leg after timeout and moves to next leg, the stuck daemon thread remains. If source chain has 3 legs, one timeout per source maybe; if all three stuck, first_success returns after 15s. The caller thread unblocks. Good. But if first_success itself calls a leg not via bounded fetch? Need implement.

But B has issue: first_success is a convergence point for all quote legs. If you make it spawn daemon threads and maintain registry, it's no longer a pure retry function. But fact 5 "all legs converge here, only 4 call points" means it is a high-leverage choke point. Could be right place for per-leg bound. But the question wording: "这条截止该放在哪一层?" "这条截止" maybe referring to bounded fetch deadline for the real-time quote call. They ask "源链里每一条腿都有自己的超时... but Windows fail. So 'single call' can hang indefinitely." They want decide where to put "截止" (deadline). The existing _bounded_fetch is a shape. They ask if should extract (A) or sink into first_success (B) or inline (C). Need choose one. We can propose D: two-layer: put bounded fetch at the consumer boundary for overall total budget (A extracted) and optionally per-leg inside first_success if you need release chain progress. But the question asks "这条截止该放在哪一层?" Could answer D (two-layer) because B's per-leg cap and total budget are different concerns. Need decide.

Let's read exact Chinese:
"有一处取实时行情的调用，形如: quotes = client.get_stock_quotes(symbols) # 内部是「源链」：按序试 sina -> tencent -> mootdx # 整个块被 try/except Exception: pass 包着"
Facts...
"这个仓库里已经有一个处理该形状的复用件：一个 daemon 方法，签名近似 _bounded_fetch(fn, label, deadline=None)..."
"⚠ 但它是一个 TradingDaemon 类的方法 —— 而目标调用点在另一个模块的另一个类里，拿不到 self。它的调用点全部在自己那个类内（十几处）。"
"5. 那个「源链」函数（first_success）是所有行情腿的汇合点，全仓一共只有 4 个调用点。"

"我要你裁的问题：这条截止该放在哪一层？请在这几个形状里选，并说明为什么其他形状更差：
(A) 把那个复用件从类里抽出来成模块级函数...
(B) 把截止下沉进那个汇合点函数（first_success，4 个调用点）⇒ 所有源链自动获得「每条腿有上限」的性质，新调用点零成本。
(C) 就在目标调用点就地写一段线程 + join...
(D) 别的形状（请给出）。"

They ask "这条截止" singular. But subquestion i distinguishes (A) vs (B): (A) vs (B) blast radius different: if (B) lets each leg have cap, conflict with total budget? So maybe they expect choose A? Because B is per-leg, not total. But maybe D: extract _bounded_fetch (A) for overall deadline at call boundary, and also use it inside first_success? Need reason.

Let's analyze all shapes.

First, constraints restate:
- Platform Windows: urllib/SSL timeouts unreliable; only thread join deadline can unblock caller.
- Single-process web service with HTTP handler and scheduler threads; hung call can occupy scheduler thread permanently, stopping daily events.
- Existing _bounded_fetch: daemon thread + join, registry cap 6, reclaim before admit. It protects caller and bounds leaked threads.
- It's class method in TradingDaemon; target in another class cannot use self.
- first_success is convergence of quote legs, 4 call sites; target call is one? It is inside get_stock_quotes maybe.
- try/except Exception: pass may swallow errors; but cannot catch hang.

Need choose layer. The "deadline" that matters to avoid scheduler thread permanent occupation is at the boundary of the consumer thread and the entire operation that can hang. That is: wrap `client.get_stock_quotes(symbols)` (or the whole source-chain attempt) in `_bounded_fetch`. If you only put per-leg caps inside first_success, the caller thread is still executing first_success, so it is not stuck? Wait if first_success itself runs each leg in bounded fetch and joins with timeout, then caller thread will eventually proceed/return. So caller thread is protected if B fully bounds each leg. But if first_success has some code outside bounded fetch that can hang? The hang is SSL read inside leg. It will be inside the bounded fetch. So B can protect caller too, with total up to sum. But B requires modifying first_success to spawn threads for each leg. It also creates state in first_success (registry). But if first_success is called from 4 places, all get protection. That might be high leverage. But fact 2 says a single call can hang indefinitely due SSL read. If first_success bounds each leg, yes no indefinite hang. But what about `get_stock_quotes` may do other processing outside first_success? Unknown. Fact 5 says first_success is all quote legs convergence. The hang occurs in legs. So B could be sufficient.

But subquestion i: "假如 (B) 让每条腿各自有上限，会不会与「整条链的总预算」冲突（例如三条腿各 5 秒 ⇒ 单次仍可能 15 秒）？总预算该在哪一层保证？" This suggests B alone does not guarantee total budget. If the requirement is "this call must not occupy scheduler thread more than X", you need total budget at the boundary. If requirement is just "not indefinitely", per-leg caps may be enough if sum finite. But if you need strict total budget, B insufficient. The question likely expects: total budget at caller boundary (A) or D two-layer; per-leg at first_success optional. Need decide.

Let's consider A: extract _bounded_fetch to module-level. Then target call point can wrap entire `get_stock_quotes(symbols)` with overall deadline. This directly protects scheduler thread with total budget. It doesn't change first_success. It uses existing registry/cap. It requires touching reusable component and its dozen internal call sites (delegate). Blast radius: changes class method to wrapper, but behavior same. Potential risk: moving global state. But if done carefully, low semantic change. It fixes target. But does it protect other 4 call sites? Only those that call _bounded_fetch. Existing TradingDaemon call sites already use it. The other call points of first_success maybe not. If they are in other modules/classes and can also hang, they remain vulnerable. But fact 3 says target call point has two consumers; maybe other 3 not problematic? Fact 5 says first_success has 4 call points; why mention if not relevant? Probably to consider B high leverage. If there are 4 call points, sinking into first_success protects all. But if only one is problematic, A is enough. Need infer from problem: They ask "这条截止该放在哪一层?" They provide fact 5 to tempt B. They ask subquestion iv: "如果一个调用点一年只被触达几次，而修它要动一个被十几处调用的复用件——你会怎么权衡？" This suggests target call point rare, fixing requires touching reusable component with dozen call sites. Wait A modifies reusable component (dozen call sites) because original class delegates. B modifies first_success (4 call points) not dozen? Actually B touches first_success, which has 4 call points. A touches _bounded_fetch, used dozen times. The subquestion says "修它要动一个被十几处调用的复用件" -> that's A: extracting _bounded_fetch affects dozen call sites. If target is rare, should we do A? Maybe not? Or maybe yes if risk containment.

They ask "如果一个调用点一年只被触达几次，而修它要动一个被十几处调用的复用件——你会怎么权衡？" This is about A. If the target call point is rarely hit, and A requires modifying a component used in a dozen places, maybe choose C (inline) to avoid blast radius? But C duplicates thread+join. Need weigh. They ask "请给判据，不要给感觉." Need provide criteria: frequency of hang? Impact when hang? Blast radius of change? Test coverage? Existing tests? We need decide.

Let's identify target call point: "有一处取实时行情的调用" maybe one call. It has two consumers: HTTP and scheduler. The scheduler daily event: if hung, scheduler thread permanently occupied => subsequent daily events no trigger. That is severe even if rare: one hang can disable scheduler indefinitely. So impact high. Frequency of call maybe daily? Fact 3 says in-process scheduler daily event. HTTP requests maybe frequent. The call point is hit by HTTP requests and daily scheduler. So could be frequent. Subquestion iv says "如果一个调用点一年只被触达几次" hypothetical. If truly rare, still one hang can kill scheduler permanently. Need criteria: not trigger frequency but (probability of hang per call × consequence duration). Scheduler thread permanent loss is high consequence. If a rare daily event hangs once, scheduler dead until process restart. So likely worth fixing if cheap and safe. But if fix A touches dozen call sites, maybe can instead do minimal D: create module-level function by moving implementation and keep a thin delegate; tests cover all existing call sites. Or C inline at target to avoid touching dozen. But C duplicates registry/cap logic? If inline just thread+join with no registry, it solves caller unblock but leaks one thread per rare call. If rare, leak bounded by frequency (few/year) not unbounded. But if HTTP consumer frequent, leak could accumulate. Actually target call point has HTTP consumer too. If HTTP requests hit it, hangs could accumulate. Need registry. Inline with cap and reclaim duplicates complex logic; risk of divergence. A centralizes. B centralizes at first_success, but changes pure function.

Let's think of ideal architecture. There are two concerns:
1. Bound a single blocking operation for caller (overall deadline): put at the caller boundary where you need to protect a thread (HTTP request or scheduler event). Use a generic `bounded_call(fn, deadline, label)`.
2. Bound resource leak due stuck threads: the bounded_call implementation must maintain a process-wide registry/cap of in-flight daemon threads, reclaim finished before admit. This is process-level because the resource is process-wide (OS threads) and multiple consumers share it.
3. Per-leg caps inside first_success are not strictly necessary if overall bounded_call wraps entire chain. But they can help reduce total latency and allow trying next source sooner. However, each leg already has intended timeouts (15/10/8) but they fail on Windows. If overall deadline is e.g. 20s, a stuck first leg will consume entire 20s and never try tencent/mootdx. B would allow first leg 5s then try next. Is that desirable? For availability of quotes, yes: if sina hangs, you want tencent. But if you only wrap whole chain with overall deadline, one stuck leg blocks all fallback. That may be bad. Wait facts: source chain tries in order. Each leg has its own timeout. If sina SSL hangs and its timeout doesn't work, the whole chain never reaches tencent. With overall deadline at caller, after deadline the caller gives up and returns None; it does not try tencent. So you lose fallback. B's per-leg cap would abandon sina and try tencent, improving success. But B alone lacks total budget. So perhaps the correct shape is D: two-layer:
- Inside `first_success`, for each leg, use bounded_call with per-leg deadline (e.g. 5s or the existing leg timeout) to skip stuck source.
- At the consumer boundary (`get_stock_quotes` call or the public quote API), use bounded_call with an overall deadline (e.g. sum or desired max) to protect the calling thread and cap total.
But the question asks "这条截止该放在哪一层?" Maybe answer D: 总预算放消费者边界（A 的模块级 bounded_call），单腿上限放 first_success（B 的汇合点），二者不是替代关系，不能只选 A 或 B. Need explain.

But the options don't include "A+B". D allows "别的形状". We can choose D: 抽出公共 bounded_call（A 的骨架），在 first_success 里用它做 per-leg，在目标调用点（或 get_stock_quotes 边界）用它做 overall. Need be careful: if first_success uses the same global registry/cap as overall, nested bounded calls? If overall wraps get_stock_quotes in a daemon thread; inside, first_success wraps each leg in another daemon thread. Then there are nested daemon threads. The outer thread is the one running get_stock_quotes; it calls first_success, which spawns inner daemon threads and joins. If overall deadline fires, caller abandons outer thread. The outer thread may be blocked in join on an inner leg. The inner leg daemon thread may also be stuck. This creates two leaked threads per hung call? Actually if inner leg stuck, inner thread remains. Outer thread is blocked in join waiting for inner leg until per-leg deadline. If outer deadline fires, outer thread remains blocked until its own join to inner leg times out (per-leg). Then it may continue? But if caller abandoned outer, the outer thread is still running (daemon), it may eventually finish after inner join timeout, then may proceed to next legs? Wait if overall caller returns None after overall deadline, the outer daemon thread is still executing get_stock_quotes/first_success. It may have per-leg deadline e.g. 5s. If overall deadline is 10s, at 10s caller returns, but outer thread may still be in first leg join until 5s? Actually if per-leg 5, by 10 it would have moved. It may continue trying next legs and eventually return. That's okay, but it consumes resources and may perform side effects after timeout. Need consider. If get_stock_quotes has no side effects, okay. But it may spawn inner threads. The registry cap must count both outer and inner? If same global cap, nested calls can deadlock? Let's analyze.

Suppose global registry cap = 6. Outer bounded_call for get_stock_quotes registers 1 thread. Inside, first_success tries per-leg bounded_call, registers another. Nested admissions count. If cap 6, and many concurrent calls, outer+inner can consume slots. If cap is too low, a call might be rejected because it's already holding a slot? But bounded_call inside first_success tries to admit; if registry full due to outer calls, it might return None immediately, causing first_success to skip legs. That could be okay but maybe unexpected. Need design: per-leg bounded calls shouldn't be subject to same cap? Or need separate cap? Or avoid nested bounded calls. If overall bounded_call wraps entire chain, per-leg caps inside first_success not strictly needed for caller protection, only for fallback. If we add B, nested registry complexity. Could implement per-leg cap without registry? Since first_success itself is already running in an outer daemon thread that is bounded by overall deadline, inner stuck threads can be bounded by process-level cap separately. But if outer is abandoned, inner threads remain. Need reclaim. So same registry maybe okay but cap must account. Could avoid nested by placing per-leg bounded_call only if first_success is called directly from non-bounded contexts? That's complicated.

Alternative: Put the bounded_call inside `first_success` only, and rely on total sum <= acceptable. If sum is e.g. 15s, scheduler can tolerate. Then no outer wrap. This is B. But if need strict total, also outer. The question asks "总预算该在哪一层保证？" Answer: at the entrypoint that has the SLA (HTTP handler/scheduler job) or at `get_stock_quotes` public boundary, not inside first_success. So D maybe.

Let's parse subquestions:
i. "(A) 与 (B) 的爆炸半径不同：假如 (B) 让每条腿各自有上限，会不会与「整条链的总预算」冲突（例如三条腿各 5 秒 ⇒ 单次仍可能 15 秒）？总预算该在哪一层保证？"
So they acknowledge B per-leg cap may not total. They ask total budget where. Answer: total budget at caller/consumer boundary (or public API boundary). Per-leg at first_success only prevents individual leg indefinitely. If you need max 15, per-leg sum is upper bound. If you need less, outer deadline. The outer deadline should wrap the whole chain at the boundary where thread occupancy matters (HTTP request handler/scheduler event). That is A's extracted bounded_call. So maybe choose A for total budget, and B optional if fallback matters. But the main question "这条截止" maybe total deadline. In that case A is correct. But then why mention first_success has 4 call points? To tempt B. Need explain B is worse because it solves per-leg not total and changes purity.

ii. "线程在册表与上限（事实 4b/4c）如果抽成公共件，它应该是进程级全局还是每个实例一个？两种各自的坏法是什么？"
If extract A, registry should be process-level global (module-level with lock) because OS thread leak is process-wide. Per-instance: each instance gets separate cap => N instances * 6 threads; target module's instance not covered by daemon's cap; reclaim not shared; if HTTP and scheduler use different instances, total unbounded. Process-global bad: contention/global lock, one bad label can exhaust cap for all quote fetches; need label/quota fairness; global state makes tests harder; process exit? But daemon threads still okay. Need maybe per-label subcap? But main answer: process-global with lock, maybe separate quotas per label if needed. Per-instance is worse for this resource.

iii. "(B) 会让 first_success 从「纯函数」变成「会起线程 / 会持有状态」——这个性质变化值不值？有没有更便宜的写法能拿到同样的封顶？"
Need answer: Not worth if only need protect caller from hang. Cheaper: wrap at caller boundary with bounded_call. If need per-leg fallback, then yes but isolate it as an explicit bounded source executor, not hidden in a function named first_success. Or use signal? On Windows signal.alarm not available. Asyncio? Same process web maybe not async. Could use `concurrent.futures`? No, non-daemon issue. Could use `multiprocessing`? Heavy. Could use socket-level timeouts? SSL read hang not fixed. Cheaper: call `urlopen` with `timeout` already; cannot fix Windows SSL. Could set `socket.setdefaulttimeout`? Not effective for SSL read hang? Usually socket timeout should work, but fact says not. Could use `requests`? Also urllib3 timeouts maybe same. Could set `SO_RCVTIMEO`? On Windows? Maybe not. Could use `urllib3.util.Timeout`? Still uses socket timeout. The only reliable is separate thread/process. So bounded_call at boundary is cheapest that actually unblocks caller. Per-leg inside first_success is more invasive; only do if fallback latency matters and you accept state.

iv. "最后请独立判断这值不值得做：如果一个调用点一年只被触达几次，而修它要动一个被十几处调用的复用件 —— 你会怎么权衡？（请给判据，不要给感觉。）"
Need give criteria. We can say compute expected downtime/ops cost vs change risk.
Criteria:
- Hang probability per call p, consequence C (scheduler dead until restart). If p > 0 and C includes permanent scheduler thread loss, any non-negligible p over process lifetime matters. Annual triggers few times but process runs 24/7; one hang can disable daily events until manual restart. If daily scheduler events are critical, expected events lost per year = p × calls/year × days_until_restart. If > tolerated, do it.
- Change risk: existing reusable component used dozen places. Can you do mechanical extraction with tests: signature unchanged, delegate only, no behavior change? If yes, blast radius is low. If not, prefer C/D minimal.
- Testability: can you write red/green test simulating a hung function with event/never-return thread? If yes, fix is verifiable.
- Operational mitigation: watchdog/process restart, scheduler job timeout at outer layer, job queue, etc. If already have watchdog, urgency lower but still fix if cheap.
- Cost of not doing: if scheduler can be restarted by watchdog, less severe. If no watchdog, permanent.
Judgment: Given scheduler thread permanent occupation, I would not leave it unaddressed. But if truly rare and no tests, I'd choose D minimal: introduce module-level `bounded_call` by moving existing implementation and keep class method as thin delegate, then call it at target. This is A. The dozen call sites don't need to change if class method delegates with same signature; only class method body changes. Wait fact says "原类改成委托调用它，新调用点也用它". That does not require modifying dozen call sites; they continue calling self._bounded_fetch. So touching reusable component does not mean editing dozen call sites, just its implementation. But risk affects them. If tests cover, acceptable. Inline C duplicates registry logic; worse long-term. B touches first_success with 4 call points and makes it stateful; not minimal.

Need decide final selection. I lean D: two-layer but primary fix is A (extract bounded_call) for total budget at consumer boundary; optionally per-leg in first_success only if fallback latency matters. But the question asks "在这几个形状里选" maybe we need pick one. We can pick (A) as the裁决, and mention B is not the place for total deadline; if per-leg fallback is required, add it as a second concern but not as substitute. Or pick (D) "A + 可选 B per-leg" with clear primary. Need see wording: "请给我一个实现形状的裁决与理由。... 我要你裁的问题：这条截止该放在哪一层？请在这几个形状里选，并说明为什么其他形状更差". They want one choice. We can say: 裁决：选 (A)，更准确说是 D1：把 `_bounded_fetch` 抽成模块级 `bounded_call`，总截止放在消费者边界；不把总截止下沉到 `first_success`。若还关心源切换延迟，才在 `first_success` 内对每腿加“单腿截止”，但那是第二层，不是总预算。 This is a nuanced answer.

Let's examine if A alone solves Windows SSL hang. Suppose target call point:
```
quotes = client.get_stock_quotes(symbols)
```
Wrap:
```
from utils.concurrency import bounded_call
quotes = bounded_call(lambda: client.get_stock_quotes(symbols), label="quotes_target", deadline=20)
if quotes is None: ...
```
This runs the entire source chain in daemon thread and joins 20s. The scheduler thread returns. If source chain hangs in sina, after 20s caller gives up. Worker thread remains stuck in sina. The registry cap/reclaim prevents >6 stuck threads. But if HTTP requests keep hitting and hanging, after 6 stuck threads, new bounded_call returns None immediately. That might cause quote failures but protects process. Existing worker threads may eventually finish if SSL unsticks. Reclaim before admit removes finished. Good.

What about `first_success` fallback? With A, if sina hangs, after overall 20s caller gets None; it never tries tencent. That is a degradation compared to intended source chain. But if the source chain's per-leg timeouts normally work, this only happens in Windows SSL hang. In that pathological case, maybe returning None is acceptable? But if tencent would work, you lose data. If availability matters, you'd want per-leg. But per-leg adds complexity. Could set overall deadline large enough to allow per-leg? But if sina hangs, it consumes all. So B would improve. But B alone doesn't cap total. D two-layer is ideal if availability matters. The problem doesn't state availability requirement, but it's a quant system; real-time quotes matter. The source chain exists to fallback. So per-leg bound is valuable to skip stuck source. But the main risk is scheduler thread. We can mention: If source fallback is required, add per-leg bound inside `first_success` using the same module-level primitive, but ensure `first_success` receives an overall deadline budget and does not start nested unbounded threads. Or better: implement source chain as a bounded source executor: each leg is attempted through `bounded_call` with its own deadline; the whole `first_success` is called through outer `bounded_call` with total deadline. Need be careful with nested bounded calls and global registry. Could design a single `bounded_call` that supports nested? Or avoid nested by making per-leg bound not use the global leak registry? Let's think.

If we choose D, need specify implementation shape to avoid nested issues. Option: The module-level `bounded_call` is generic; it manages daemon threads and registry. For per-leg inside first_success, first_success is already running inside an outer bounded_call? If yes, nested. Is that okay? Let's model.

Global cap = 6. Outer call for get_stock_quotes registers thread A. Inside thread A, first_success calls `bounded_call(leg, deadline=5)` which registers thread B and joins. At this moment, registry has A and B (2). If many concurrent outer calls, up to 3 outer + 3 inner = 6. If a new outer call arrives, reclaim then admit; if full, returns None. That's acceptable. But if all 6 are inner stuck, outer threads are blocked in join; they will time out per-leg and proceed, eventually finish. But if inner joins have deadline 5, they won't block forever. The inner threads may be stuck, but outer threads finish after trying other legs. So registry won't be permanently full by inner stuck? Wait inner stuck thread B remains in registry until it finishes. Outer thread A after joining B times out (5s) continues to next leg, tries another bounded_call for tencent. It will try to admit thread C. If registry has A + B (stuck) + maybe others. It can admit until cap. After first_success finishes, outer thread A returns and is removed. But B remains stuck. If all three legs stuck, each outer call leaves up to 3 stuck inner threads. With cap 6, after two calls with all three legs stuck, registry full of 6 stuck inner threads. Then new outer calls cannot admit (returns None). The outer calls don't run, so no new stuck threads. Good. But existing outer threads? They may have finished. So cap works. However, the outer call that couldn't admit returns None immediately, not after total deadline. That's okay to protect process. But it may starve because registry full of stuck inner threads; when they never finish, all quote fetches return None until restart. But that's better than unbounded. The cap=6 might be too low if each outer call can leak 3 inner + 1 outer. If two calls leak all three legs, cap full. Maybe need cap larger or per-leg not registered? If per-leg inner threads are bounded by outer deadline? Actually outer deadline might abandon outer thread, leaving inner thread? If outer is abandoned, it may still be blocked in inner join. The inner join has deadline 5, so outer will continue after 5 and maybe finish eventually. But if outer deadline fires earlier, caller returns, but outer thread A remains in registry until it finishes (maybe after up to sum per-leg deadlines). So if overall deadline is 10 and per-leg sum 15, outer A may remain for 15. That's okay. Registry counts both. Cap 6 may be tight. We can set process-level cap based on max concurrent calls + expected leak. Or use separate cap for nested? Hmm.

Alternative D implementation: Don't wrap entire get_stock_quotes in bounded_call if first_success already bounds each leg with total sum. Instead, ensure first_success's per-leg deadlines sum to a total budget, and the caller uses a simple `join`? No, caller still runs first_success in same thread, but first_success returns after sum. So caller protected. If sum is acceptable, B alone is enough. No nested outer. If need total less than sum, you can set per-leg deadlines so sum <= total (e.g. 5+5+5=15). Then total is guaranteed by first_success. That is B. But then first_success holds state. Could implement per-leg bound without registry? Since first_success is called from 4 places, and each call can spawn at most 3 threads; if source unavailable, threads accumulate? Need registry. Yes.

Maybe the best shape is: Move `_bounded_fetch` to module-level `bounded_call` (A) and use it at the **two consumers** (HTTP request handler and scheduler event) around the entire `get_stock_quotes` call. This is the minimal fix for thread occupation. Do not touch first_success. If you want to improve fallback, then set per-leg timeouts correctly? But they already exist; Windows issue. The source chain's per-leg timeouts are ineffective, but the outer bounded_call will return None after overall deadline. That's acceptable for safety. The cost is losing fallback during SSL hang. But if SSL hang is rare, maybe acceptable. If you need fallback, add B later with careful total budget. The question asks "这条截止该放在哪一层?" The deadline that prevents scheduler thread permanent occupation is total deadline at consumer boundary. So A.

Let's consider the existing `_bounded_fetch` already used in TradingDaemon's own call sites. If target in another class, why not just import the class and call? Fact says cannot get self. Could make a module-level function that the method delegates to. That's A. It centralizes. The registry should be process-global because existing `_quote_threads` was per daemon instance? Wait fact 4b says "维护一个在册表 _quote_threads，并把上限设为 6". It is an instance attribute of TradingDaemon. If we extract to module-level, we should make it module-level global. But then original class's dozen call sites now share global registry. Is that a behavior change? Previously each TradingDaemon instance had its own cap 6. If only one daemon instance, same. If multiple, cap becomes global (lower total). That's arguably correct. Need lock.

Could there be multiple TradingDaemon instances? Single-process web service. Usually one. But if tests create multiple, global state may leak. Need reset for tests. But okay.

What about per-instance registry bad: If target call point creates its own registry, there are at least two caps: TradingDaemon's 6 and target's 6. Total 12. If HTTP handler and scheduler use different instances, each can accumulate. If within same target class multiple instances, N*6. So process-global better.

Now subquestion ii: process-global vs per-instance. We can answer: process-global. Bad of process-global: contention, global state, one label can starve others, tests need reset. Bad of per-instance: cap does not bound process resource; multiple instances multiply cap; target cannot share reclaim with existing daemon; if instances recreated, old registry may be lost while threads continue -> unbounded. So process-global with lock and maybe per-label quotas.

Subquestion iii: B makes first_success stateful. Not worth as primary. Cheaper: wrap at boundary with extracted bounded_call. If per-leg needed, make it a separate explicit `first_success_bounded` or inject a `run_leg` executor, not hidden in a pure function. Or change `first_success` to accept a `deadline` and use the same bounded_call? That's still stateful. The cheaper way to get same "封顶" for caller is outer bounded_call. For per-leg, you need threads anyway; no cheaper reliable way on Windows. But you can avoid changing first_success by making each source function itself return a future? Not cheaper.

Subquestion v: "做完长什么样" reproducible red/green. Need propose a test/pytest or script. Since Python, can write unit test:
- Define a function `hang_forever()` that sets an event then sleeps forever or waits on event.
- Call `bounded_call(hang_forever, label="test", deadline=0.2)`.
- Assert returns None within e.g. 1 second; assert elapsed < 1s; assert registry length <= cap; after repeated calls, assert registry reclaimed for finished threads.
- Also test registry cap: monkeypatch cap=2, call hang_forever twice, third call returns None immediately. But daemon threads hang; need not join at exit? daemon threads okay. But tests may leave threads. Use an event to release hung threads at teardown to avoid resource leak. Design `hang_until_event(ev)` waits ev.wait(timeout=None); test sets ev after assertions. But if thread is daemon, okay.
- Test target integration: monkeypatch `client.get_stock_quotes` to call `hang_until_event`; call the wrapped target call; assert returns within total deadline and scheduler thread not blocked? Hard to simulate scheduler. Could test the wrapper.
- Red/green: Before fix, test with original direct call would hang > deadline; after fix returns None within deadline. To avoid hanging test forever, use a subprocess with timeout? Better: run the test in a subprocess and kill after 2s. Or use pytest-timeout. But for "可复跑判据", write a script that spawns a thread that calls the function, join with 3s, assert not alive. Before fix, thread alive -> red; after fix, thread not alive -> green. But the underlying daemon thread may still be alive. Need check caller thread.

Example:
```
# test_deadline.py
import threading, time
from utils.bounded import bounded_call

def hang():
    time.sleep(3600)

def test_bounded_call_returns_on_hang():
    t0 = time.monotonic()
    r = bounded_call(hang, label="test", deadline=0.2)
    elapsed = time.monotonic() - t0
    assert r is None
    assert elapsed < 1.0
```
But this test itself will finish; daemon thread `hang` continues until process exit. Since daemon, pytest exits. But if many, okay. To test cap:
```
def test_cap_reclaims():
    # need inspect registry
```
Maybe expose `_bounded_threads_len()` for tests.

"不做" ledger sentence: Need one sentence to write in台账. Something like: "目标调用点 `X` 仍可能在 Windows SSL read 卡死时永久占住调度器线程；不修，仅依赖 urllib timeout 与进程重启；若发生，每日事件停止直到重启。" Need include risk and owner/review trigger. They ask "应该写进台账的那一句". So: "未修复：`get_stock_quotes` 在 Windows SSL read 卡死时无总截止，可能永久占住调度器线程，导致后续每日事件不再触发；现有 urllib timeout 已证伪，需进程重启恢复；触发条件：调度器线程卡死或每日事件漏跑。"

Need also mention `try/except Exception: pass` cannot catch hang and may hide return None? Actually if bounded_call returns None, the try/except pass will swallow. The callers may treat None as no quotes. Need ensure None handled. But not central.

Let's structure final answer:
1. 复述约束 (bullet list).
2. 裁决: 选 A（更准确是 D-主形状：抽出 `bounded_call`，总截止放消费者边界；如果还要源切换延迟，才在 `first_success` 做单腿截止，但总预算仍在边界）。 State why.
3. 为什么不是 B/C/D.
   - B: 把总截止放到 first_success 是错层。它只能给每条腿封顶；总时间仍为 sum；而且把纯汇合点变成线程/状态，影响 4 个调用点；nested bounded call 复杂；若整体 deadline 在 B 内，会与每腿 deadline 冲突/需要预算分配。
   - C: 就地复制线程+join，短期可行但必须复制在册表/reclaim/cap 和 daemon 注意事项；否则只解决 caller 不卡，泄漏线程无界；长期两套实现会漂移。
   - D other: two-layer if fallback matters; but primary is A.
4. Subquestions i-v.
i. Blast radius and total budget. (A) only touches implementation, existing dozen call sites unchanged signature; target gains. (B) touches first_success, all 4 call sites change behavior. Per-leg caps sum; total budget at boundary (HTTP handler/scheduler event or public `get_stock_quotes`). If per-leg 5s x3, single call can 15s; if SLA 8s, B violates. So total deadline at caller layer.
ii. Registry: process-global. Reasons. Bad global: contention, starvation; mitigate lock, label quotas, cap. Bad per-instance: resource not bounded process-wide, N*6, lost registry when instance GC, target cannot share reclaim.
iii. B purity. Not worth as primary. Cheaper: outer bounded_call. If per-leg needed, make explicit executor/inject; don't hide in first_success. No cheaper reliable Windows fix than thread/process because socket timeout fails; but boundary wrap is cheaper than modifying all legs.
iv. Worth doing? Criteria. Give formula: expected lost scheduler events = p_hang_per_call × calls_per_year × mean_days_until_restart. If > tolerable -> do. Change risk: mechanical extraction with tests, signature unchanged, only method body delegates -> blast radius low. If no tests or component has side effects, prefer C/D minimal. Given scheduler permanent loss, I would do A if you can add one red/green test; if truly one rare call and no tests, do minimal inline C with shared locked registry? Wait C duplicates. But we can say if the only risk is rare and no scheduler critical, ledger it and add watchdog. But here scheduler critical, so do A.
v. Red/green test and ledger sentence. Provide concrete code snippet maybe.

Need be precise about "A vs B 爆炸半径". For A: extracting method to module-level and delegating. Existing dozen call sites call `self._bounded_fetch`, so they don't change; but their behavior now uses global registry/lock. Need ensure signature same. Blast radius is all existing call sites' runtime semantics if extraction bug. But with tests, manageable. B: changes first_success used by 4 call sites; every quote fetch now spawns daemon threads and uses registry; if first_success is used in tests/other contexts, they become thread-spawning. Also it doesn't protect non-leg code. So A is more contained.

Let's think of "总预算该在哪一层保证?" We can say: at the **entrypoint that owns the thread you must not lose**. For HTTP handler, that's the request handler (or a middleware wrapper) around the entire quote operation. For scheduler, that's the daily event wrapper. Since both consume `client.get_stock_quotes(symbols)`, the practical place is the public boundary `get_stock_quotes` or the two call sites. But if `get_stock_quotes` itself is a public API used only by these two, put it inside `get_stock_quotes` at the top: `return bounded_call(lambda: _get_stock_quotes_impl(symbols), deadline=...)`. That centralizes and protects all consumers. Is that A or D? It's not first_success. It's a boundary. If `get_stock_quotes` is in the client class, we can wrap there. That might be even better than target call point. But fact 5 says first_success has 4 call points. `get_stock_quotes` maybe one of them. The target call point is `client.get_stock_quotes(symbols)`. If we put deadline inside `get_stock_quotes`, then all callers of `get_stock_quotes` get protection. But the problem says target call point is in another module/class. It calls client.get_stock_quotes. If we can modify client, wrap there. But the existing reusable component is in TradingDaemon. We can extract and use in client. That is A-like: module-level bounded_call, call at client boundary. But the question options: (A) extract reusable component, original class delegates, new call point uses it. (B) sink into first_success. (C) inline at target. So A likely means use at target call point. But we can recommend wrapping at `get_stock_quotes` public boundary if that is the true boundary. Need not overcomplicate. Let's define: "总截止放在 `client.get_stock_quotes` 的入口边界（或必须保护的两个消费者外层），不要放在 `first_success`。" That is a variant of A/D.

Need also consider `try/except Exception: pass`: If bounded_call returns None on timeout, the block will pass. That means caller may continue with `quotes=None`. Is that safe? The problem says block wrapped try/except pass. Maybe they don't want to change error handling. But if `quotes` is None, later code may fail. Need mention: bounded_call returning None must be handled same as failure; if the existing block already swallows, ensure downstream handles None. But not central.

Let's formulate the red/green test more concretely.

Proposed test:
```
# tests/test_bounded_quote_deadline.py
import threading, time
from mypkg.utils.bounded import bounded_call, _registry_size

def test_bounded_call_cuts_hung_ssl(monkeypatch):
    release = threading.Event()
    started = threading.Event()

    def hung_ssl():
        started.set()
        release.wait()  # simulates SSL read stuck

    t0 = time.monotonic()
    result = bounded_call(hung_ssl, label="quote", deadline=0.5)
    elapsed = time.monotonic() - t0
    assert started.wait(1.0)
    assert result is None
    assert elapsed < 1.5
    release.set()  # cleanup
```
But this only tests bounded_call. For integration:
```
def test_target_quote_call_returns_within_deadline(monkeypatch):
    class Client:
        def get_stock_quotes(self, symbols):
            release.wait()
    monkeypatch.setattr(module, "client", Client())
    t0 = time.monotonic()
    quotes = module.fetch_quotes(["000001"])
    assert quotes is None
    assert time.monotonic() - t0 < 1.5
```
Before fix, this test hangs; run with pytest-timeout or subprocess. After fix, green.

For cap/reclaim:
```
def test_registry_reclaims_and_caps():
    cap = bounded_call._cap
    release = threading.Event()
    def hang(): release.wait()
    # start cap hung calls
    for _ in range(cap):
        bounded_call(hang, label="t", deadline=0.01)
    # next call should return None immediately or after deadline? If registry full, returns None fast.
    t0 = time.monotonic()
    assert bounded_call(lambda: 1, label="t", deadline=10) is None
    assert time.monotonic() - t0 < 0.1
    release.set()
    # wait and then a call succeeds
    time.sleep(0.1)
    assert bounded_call(lambda: 42, label="t", deadline=1) == 42
```
Need ensure thread-safety.

But if `bounded_call` returns None when cap full, it should not spawn. Good.

Ledger sentence:
"未做：目标实时行情调用点无总截止；Windows SSL read 卡死时可能永久占住调度器线程，导致后续每日事件停触发，需重启进程；现有 urllib timeout 已实测无效。"

Need maybe mention "触发条件：`get_stock_quotes` 内部 SSL read 卡死；观测信号：调度器线程不退出/每日事件漏跑；复盘日期/负责人."

Now, let's revisit if we should choose A or D. The final answer should be decisive. I think answer: 选 (A) 作为主裁决，但精确说是：抽出模块级 `bounded_call`，总截止放在必须保护的消费者边界；不把总截止下沉到 `first_success`。如果还要单腿切换，才在 `first_success` 里加第二层单腿截止。 I can call this "D：A + 可选 B（但 B 只做单腿，不做总预算）". But to avoid seeming indecisive, state: "如果只能选一个，选 A。B 不是总截止的正确层。"

Let's craft detailed reasoning.

Let's outline final:

```
先复述约束：
- Windows, single process, web + scheduler threads.
- Each leg has timeout 15/10/8, but Windows SSL read can ignore urlopen timeout; observed 21 min hang.
- Call can hang indefinitely; consequence is scheduler thread permanently occupied, not just slow request.
- Existing _bounded_fetch: daemon thread + join(deadline), returns None; no ThreadPoolExecutor due atexit join; registry cap 6 with reclaim-before-admit.
- It is instance method of TradingDaemon; target in another class cannot use self; dozen internal call sites.
- first_success is convergence of quote legs; 4 call sites total.
```

Then裁决:
```
裁决：总截止放消费者边界，实现上用 A：把 _bounded_fetch 抽成模块级 bounded_call（进程级注册表+锁），TradingDaemon 方法保留签名委托；目标调用点用 bounded_call 包住整个 get_stock_quotes。不要用 B 承担总截止。若需要“某条腿卡住后还能试下一条”，在 first_success 内再加单腿 bounded_call，且给 first_success 传入剩余总预算；否则不做 B。
```

Why A:
- The resource you must protect is the caller thread (HTTP/scheduler). Only a boundary wrapper around the whole operation guarantees it returns.
- The leak resource is OS threads. A process-global registry with cap/reclaim is the right ownership.
- Extraction preserves existing dozen call sites by delegation; blast radius controlled by tests.

Why B worse:
- B only gives per-leg cap. Total = sum. If three legs 5s => 15s. If scheduler SLA less, still occupied.
- B changes first_success from pure retry to thread-spawning stateful; all 4 call sites inherit. It may be called in contexts where threads are undesirable. Nested with outer bound complicates registry.
- B doesn't protect if hang is outside legs (though fact says legs, future code).
- B is high blast radius for a property (per-leg fallback) that may not be the main safety requirement.

Why C worse:
- Duplicates thread+join, registry, reclaim, lock, daemon choice. Easy to miss reclaim -> unbounded accumulation; easy to use ThreadPoolExecutor -> atexit join. Two implementations drift. Only acceptable if you truly cannot touch shared code and frequency/impact bounded, but here scheduler permanent loss and HTTP consumer means shared logic worthwhile.

D other: two-layer if fallback matters. We can mention.

Subquestions:

i. 
```
A blast radius: existing call sites unchanged signature; risk if extraction bug. B: 4 call sites behavior changes; all become stateful.
Total budget: B cannot guarantee total; per-leg caps sum. Total budget must be at boundary that owns SLA/thread: HTTP handler/scheduler event or get_stock_quotes public entry. If you do both, outer deadline should be <= sum; first_success should respect remaining budget, e.g. pass deadline or use time.monotonic deadline.
```

ii.
```
Registry should be process-level global, module-level singleton with threading.Lock. Because leak is process-wide. Per-instance bad: N instances => N*6, reclaim not shared, instance GC loses registry while threads still alive, target's instance not covered by daemon. Global bad: contention, one label exhausts all; mitigate with lock, label-specific quotas/priority, short critical section, expose test reset.
```

iii.
```
Not worth as primary. Cheaper: outer bounded_call. If you need per-leg, make it explicit: inject a bounded executor or wrap each leg in first_success, but then first_success is no longer pure; that's a deliberate trade for fallback latency. No cheaper reliable Windows fix than thread/process because socket timeout failed; but boundary wrap is cheaper than changing convergence function.
```

iv.
```
Criteria:
- Expected harm: p_hang * calls_per_year * mean_recovery_delay. If scheduler dead until manual restart, mean_recovery can be days; one hang can lose many daily events.
- Blast radius: can extraction be mechanical with same signature and unit test? If yes, low. If not, prefer minimal C or D.
- Observability: is there watchdog/restart? If yes, lower urgency; if no, high.
- Cost of not doing vs cost of change. If scheduler critical and no watchdog, do A. If truly rare and no tests, do minimal inline C with shared registry? Actually if no tests, touching dozen is risky; but you can add tests. I'd still do A if scheduler critical.
```

v.
```
Red/green:
- test_bounded_call_returns_on_hung_ssl: hung function waits on Event; call bounded_call(deadline=0.5); assert None and elapsed < 1.5. Before fix (direct call) test would hang; run with subprocess/pytest-timeout to red.
- test_registry_reclaim_and_cap: fill cap with hung calls, next call fast None; release, wait, next call succeeds.
- integration: monkeypatch get_stock_quotes to hang on Event; call target wrapper; assert returns None within deadline and scheduler thread not alive? At least caller thread not blocked.
Done looks like: these tests green on Windows; no process-exit hang because daemon; registry size returns to <= cap after release.
Not do ledger: "未修复：目标实时行情调用在 Windows SSL read 卡死时无总截止，可能永久占住调度器线程，导致后续每日事件停触发；现有 urllib timeout 已实测无效，需重启进程恢复。"
```

Need ensure answer doesn't become too long but desired oververbosity 5, yet user asks detailed. We can be thorough.

Let's refine some technical points:
- `urlopen(timeout=N)` not effective on Windows SSL read. Is it true? It can happen with SSL_read blocking due to socket timeout not applied? Actually Python's socket timeout should apply to SSL operations, but there are known issues with OpenSSL and non-blocking? The fact says实测. We accept.
- `ThreadPoolExecutor` workers non-daemon: In Python 3.9+, ThreadPoolExecutor threads are non-daemon? Actually ThreadPoolExecutor uses non-daemon threads and registers atexit to join. Yes.
- Daemon thread + join: If the daemon thread is stuck, process can exit because daemon, but if main exits, daemon threads are killed abruptly. That's acceptable for a stuck network thread. The registry cap prevents accumulation during process lifetime.
- Reclaim before admit: Need lock.
- If cap full, what to do? Return None immediately or wait? Existing likely returns None. For HTTP handler, returning None immediately under source outage might be okay. But if cap full due to transient stuck threads, could cause quote failures. Maybe better to block briefly? But no, to protect scheduler, immediate None. We can mention "准入门槛满则 None，不排队；否则排队会把调度器线程又拖住".
- Process-global registry and lock: The registry itself holds Thread objects. If threads finish, remove. Need avoid thread-safety issues.
- Nested bounded calls: If we do D, we need manage nested. We can recommend avoid nested by not doing per-leg in first_success if using outer. Or if doing both, use separate registry? Let's think. If we choose A only, no nested. Simpler. The question subquestions i and iii ask about B. We can say "如果必须做 B，别把同一个全局 cap 嵌套用；要么把 first_success 改成接收已 bounded 的 leg runner，要么让 first_success 自己保证 sum <= outer budget 且不嵌套 outer。" Hmm.
Maybe in final, for D we can specify: "若要做单腿，最干净的是在 `first_success` 内部调用 `bounded_call`，但 `first_success` 外层不要再套同一个 `bounded_call`；总预算通过给 `first_success` 传 `deadline`，它用 `time.monotonic()` 分配每条腿的剩余预算。这样只有一层 bounded_call（每条腿），但总时间由 first_success 的循环保证。这其实就是 B+传入总预算。但 first_success 变成 stateful. If you need outer because first_success itself might hang outside legs, then nested." This is getting complex. Maybe avoid D details.

Let's decide final stance: Choose A. B is optional but not for total. That is clear.

Need answer subquestion i: "A 与 B 的爆炸半径不同：假如 B 让每条腿各自有上限，会不会与整条链的总预算冲突？总预算该在哪一层保证？" We'll say: Yes, if B gives each leg independent 5s, total can be 15s. Total budget must be at the boundary that owns the thread/SLA: HTTP handler/scheduler event, or public `get_stock_quotes` entry. The per-leg budget is subordinate: if you do it, it should be `min(leg_timeout, remaining_total)` with a shared deadline object, not independent sums.

Subquestion ii: process-global. We'll mention "label" to prevent one label starving? Actually all quote legs same label maybe. If global cap shared with other bounded operations, one label could exhaust. Existing `label` can be used for metrics, maybe separate caps. But for quote threads, same resource. We can say "对 `_quote_threads` 这类行情线程，进程级；如果你把通用 `bounded_call` 也给其他 IO 用，则需要按 label 分桶配额外层，否则一个坏源会饿死所有 bounded 调用。" That's nuanced.

Subquestion iii: "B 会让 first_success 从纯函数变成会起线程/会持有状态——这个性质变化值不值？有没有更便宜的写法能拿到同样的封顶？" Answer: For safety封顶, not worth. Cheaper: wrap at boundary. For per-leg fallback, you might need it; but then rename/move to explicit source executor. No cheaper reliable Windows封顶 than separate thread/process. But boundary wrap is less invasive.

Subquestion iv: "如果一个调用点一年只被触达几次，而修它要动一个被十几处调用的复用件——你会怎么权衡？" We can give判据:
- 不是看触达次数，看 **单次挂死后的恢复代价**。如果挂死会永久占住调度器线程直到人工重启，触达次数少反而更危险：一次就够。
- 看修改是否可机械验证。A 的修改是提取+委托，签名不变；如果现有测试覆盖十几个调用点，且新增 hang 测试，风险可控。若没有测试，先加测试或选 C 最小补丁。
- 看是否有外部 watchdog/自动重启。如果有，且能保证每日事件恢复，优先级降低。如果没有，优先修。
- 给阈值：设 p 为单次 SSL 卡死概率，N 为年调用次数，R 为恢复延迟（天）。年丢失调度事件 ≈ p*N*R。若 > 可接受损失（例如 0.1 次/年），修。由于一次卡死 R 可能是数天，即使 N=10，p 0.001 也可能 > 0.01？ 0.001*10*3=0.03 events/year. Hmm.
- 如果修 A 需要改十几处调用点的代码（不是仅委托），则权衡。但事实说原类调用点在自己类内，A 只需改方法体为委托，不需要改十几处。所以 blast radius 比你担心的小。 This is key: "动一个被十几处调用的复用件" doesn't mean edit all call sites; it means they inherit behavior. If extraction is mechanical, okay.
- 结论: 在这个约束下，因 scheduler 永久占住，值得做 A；若组织不接受动复用件，则至少 C 并在台账记风险，但 C 必须带同样的 reclaim/cap，否则只是把永久占住从调用线程转移到泄漏线程。

Subquestion v: Provide red/green.

Let's write final in Chinese with headings. Need not be overly verbose but thorough.

Let's ensure no contradictions:
- We choose A. But say if per-leg fallback needed, add B as second layer. That is D. To avoid confusion, phrase: "主裁决是 A；B 只有在另一个需求（单腿切换延迟）成立时才加，且不加总预算责任。" This satisfies "选择 + 反例".

Let's include code snippet for `bounded_call`? Maybe not necessary, but for v test. Could include minimal.

Let's draft final:

```
先复述约束：
1. Windows...
...
```

Then裁决.

For "爆炸半径":
- A: touch `_bounded_fetch` implementation; existing dozen call sites remain same call, but behavior now uses global registry. Blast radius is all bounded fetch consumers. Need tests.
- B: touch `first_success`; all 4 call sites get thread spawning. If first_success used in non-web contexts, now they inherit. Also if any caller already wraps with bounded_call, nested threads. More invasive semantically.

For "总预算":
- Per-leg caps only give sum upper bound. If chain has 3 legs, total max = Σ min(leg_timeout, remaining_total). To guarantee total, outer deadline at entrypoint. If you want both, use a single `deadline = time.monotonic() + total`; pass remaining to each leg; outer `bounded_call` still wraps entire call to protect caller regardless of bugs. But nested bounded calls? We can say "若外层已包住整个 get_stock_quotes，单腿 bounded_call 只用于提前切换，不再负责 caller 安全。" That's clear.

For registry:
- Process-global with `threading.Lock`. Bad per-instance: multiple caps, no shared reclaim, instance GC loses registry. Bad global: contention/one label starvation; use label quotas if generalized.

For B purity:
- Not worth for total. Cheaper: outer wrapper. If per-leg, then it's a deliberate stateful executor; don't hide it in a "first_success" pure name.

For worth:
- Give formula and criteria. Conclude: Given scheduler thread permanent occupation, A is worth if extraction mechanical and tested. If truly rare and no tests, do minimal C but still need shared registry? Hmm. Let's say "如果连加一个 hang 测试都做不到，就不要动十几处复用件；写台账+看门狗。但在这个事实集下，我会做 A，因为它只改复用件实现，不改十几处调用点签名，且能同时保护 HTTP 和调度器。"

For red/green:
- Provide test names and assertions. Maybe code:

```
def test_bounded_call_cuts_hung_ssl():
    ev = threading.Event()
    def hung(): ev.wait()
    t0 = time.monotonic()
    assert bounded_call(hung, label="quote", deadline=0.5) is None
    assert time.monotonic() - t0 < 1.5
    ev.set()
```
But `ev.wait()` returns immediately if event set? Initially false, so hangs. Good.
- Integration:
```
def test_target_quote_call_deadline(monkeypatch):
    monkeypatch.setattr(target, "get_stock_quotes", lambda symbols: ev.wait())
    t0 = time.monotonic()
    assert target.fetch_quotes(...) is None
    assert time.monotonic() - t0 < 1.5
```
- Cap/reclaim:
```
assert registry_size() <= cap
```
- Before fix: test with direct call would hang; run under subprocess timeout to red. After: green.

Ledger sentence:
"未修复：目标实时行情调用在 Windows SSL read 卡死时无总截止，可能永久占住调度器线程，导致后续每日事件停触发；现有 urllib timeout 已实测无效，需重启进程恢复。"

Need mention "可复跑判据" maybe "在 Windows 上跑 pytest tests/test_bounded_quote_deadline.py -q; 红：测试超时/线程 alive；绿：全过且进程退出不挂。"

Let's also mention `try/except Exception: pass` cannot catch hang and will swallow None. Should log at least. But not central. Maybe add: "bounded_call 返回 None 必须被当成一次失败处理，不要让 `except: pass` 把可观测性也吞掉；至少打 label/deadline 日志。" Good.

Let's write final now. Ensure Chinese. Use concise but detailed.

Potential issue: The user asked "请先复述你从我给的事实里读到的约束，再回答。" We'll do that.

Let's final.
