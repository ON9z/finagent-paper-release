# -*- coding: utf-8 -*-
"""反向审计：用 F7 的结论（语料差在现设计下不可识别）去扫 CLAIMS-EVIDENCE.csv。

⛔ 只读 `CLAIMS-EVIDENCE.csv`（脚本内前后各算一次 sha256 并断言未变）。
⛔ 不改任何已发布主张；本件只产出**候选降级清单**，由人裁。

两层判据（都写死在代码里，口径在 _META 行里自述）：
  C1（team-lead 指定的优先判据）= 主张文本含「语料/配方/corpus/corpora/recipe…」
      ∧ 其证据是**单 seed 两语料**对比。
  C2（设计签名，不看词）= 主张把「一次跨语料世代的成对差」当作效应/判决，
      且这一对是**同一 seed 的两个语料世代**（v2/v3/v5/v6 链上的一步）。
      ⚠ C2 存在的理由：C1 会被措辞骗过 —— 命中它的是「v5->v6 step」，不是「corpus」。

自检（准则 10：拿已知样本喂一遍）：
  正控 C188 → 必须落进 HIT-*（它就是 F7 那条结论本身）
  负控 C130 → 必须落进 CLEAR/HOMONYM（它只含「corpus face」这个面名）
  若正控不红 ⇒ 判据失效 ⇒ rc=5，且**不写产出**。
"""
from __future__ import annotations

import csv
import hashlib
import math
import pathlib
import sys

import numpy as np
from scipy.stats import binom as _binom

ROOT = pathlib.Path(r"C:/Users/<USER>/finagent")


def _load_instrument():
    """按路径加载仪器原件（它自带 `__main__` 守卫，import 无副作用）。

    ⚠ 存在的理由：A132 的分歧全部在「尾的定义」上 ⇒ 判据必须跑**它自己的函数**，
      ⛔ 不是我在本件里再写一遍同名的函数（那样对拍的是我自己的两版）。
    """
    import importlib.util
    p = ROOT / "logs/tmp/_mc4/_agentB_antiforget_20261101.py"
    spec = importlib.util.spec_from_file_location("_agentB_af_f7", p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


_INST = _load_instrument()
PAPER = ROOT / "docs" / "llm-lifecycle-paper-20261029"
LEDGER = PAPER / "CLAIMS-EVIDENCE.csv"
OUT = PAPER / "CLAIMS-AUDIT-F7.csv"

# ── C1 词表（口径：训练语料/配方这一族；⛔ 不含 v5/v6 这类臂名，那是 C2 的事）──
VOC = ("corpus", "corpora", "recipe", "语料", "配方")

# ── 人工裁决表（每一行都是我逐条读过 claim_text + source_cmd 后落的）──
# bucket 取值：HIT-DOWNGRADE / HIT-HEDGED / NEAR-MISS / HOMONYM / CLEAR
VERDICT: dict[str, tuple[str, str, str]] = {
    # claim_id: (bucket, design_hit, note)
    "C145": ("NEAR-MISS", "yes",
             "§4.6 抗遗忘面：v5(s20261019)->v6(s20261019) 是**同 seed 跨语料世代**的一对"
             "（脚本 _agentB_antiforget:37-38 逐行核过）。判决规则 = 损失率 > 两条同语料异 seed 对里的**较大者**"
             "（最坏单对 14/1015=0.01379），观测 23/1015=0.02266，报 p=0.0161，判 ANTI_FORGETTING_VIOLATED。"
             "⚠ 句内两个分母（本件单列 C145-D1 行）：claim 写「23 of 1095」，而 rate 0.02266 = 23/1015 —— "
             "1095 是面大小、1015 是合格数（n_ok_a）；读者按 1095 复算会得 0.02100 ≠ 0.02266。"
             "⭐ **2026-11-02 改判（A132）：HIT-DOWNGRADE → NEAR-MISS。原判基于一档错尾，已订正。** "
             "第一版把 `scipy.stats.binom.sf(k)`(=P(X>k)) 当成仪器的 `binom_sf(k)`(=P(X≥k))，拒绝域松一个概率原子；"
             "改正后（控制A：阈值表 vs 仪器自己的 binom_sf 逐点 200/200 一致；负控：旧口径在同一网格上 200/200 分叉）"
             "**规则级 FPR = 0.0396 / 0.0422 / 0.0416**（三个 p0 口径 pooled·最坏单对·CP95），"
             "族级 = 0.0995 / 0.1028 / 0.0984 ⇒ **都 < α=0.05**。"
             "⇒ 这条二项规则在零假设下是**保守**的（max-of-controls 抬高零假设率 ⇒ 压低拒绝率），不是偏松；"
             "⚠ **限定：这是在【已标定的 k\\*】下的 FPR**（三个口径 k\\*=14/21/19），而 k\\* 本身是从数据标出来的"
             "（= 使 P(X≥k)<α 的最小 k，p0 也是估的）⇒ ⛔ 不许读成「这条规则在任何阈值下都保守」；换 k\\* 换数。"
             "「max-of-controls 无 α、FPR≈1/(k+1)≈1/3」只对**秩规则**成立，⛔ 不适用于它实际实现的那条规则。"
             "═══ 因此 HIT-DOWNGRADE 的两条支柱里，**FPR 那条塌了**；剩下的是更窄的一条："
             "报出的 p=0.0161 是**以 max 选出的地板为条件的 p**，⛔ 不能当作无条件 p 引用。"
             "（秩级 0.2886 / 0.3004 / 0.2977 仍只是上界，⛔ 不是规则本身。）"
             "⚠ 设计层仍有保留：这一对是**单 seed 跨语料世代**，与 F7 的「不可识别」同形状；"
             "同方向在第二个 seed 上复现（v5n3->v6n3，C188：losses 27 vs 23、net -11 vs -6），"
             "但复现只支持方向、不给这**一对**的效应量。"),
    "C188": ("HIT-HEDGED", "yes",
             "§5.12 已自陈「not identifiable」：纯语料对 16 上/27 下 net -11 p=0.126，两条纯 seed 对跨 39 题。"
             "⇒ F7 的结论本身，⛔ 不需再降级。"),
    "C189": ("HIT-HEDGED", "yes",
             "§5.12 已自陈规则无 α、FPR 恰 1/3、不随 n 缩小 ⇒ 已是降级后的写法。"),
    "C141": ("NEAR-MISS", "no",
             "「The spread is not homogeneous across recipes (v6 seeds span 29 items, v5 seeds span 1)」"
             "——配方层**方差异质性**只用每配方 2 个 seed 支撑（df=1,1；F(1,1) 的 0.05 临界值 161）。"
             "它只被用在**保守方向**（说全局地板对 v5 偏保守、且明写不采用 per-arm 地板）⇒ 不是效应主张。"
             "但「29 vs 1 说明配方间 spread 不同」这句话本身未做检验。"),
    "C143": ("NEAR-MISS", "no",
             "n=1 复现对（同 seed 重训 1 次，adapter 字节相同 + 1095 条 greedy 输出相同）。"
             "句尾已把推断限定在「同 seed 重跑返回同一权重与同一输出」，但首句「The training apparatus is "
             "reproducible at the file level」是 n=1 的一般化。⚠ 与语料不可识别性无关，属措辞级。"),
    "C11": ("NEAR-MISS", "no",
             "「换语料与换训练长度是同一个旋钮」——这句**支持** F7 的不可识别性（语料步同时改了步数），"
             "⛔ 不是被审计的效应主张。列在此以免读者以为漏扫。"),
    "C42": ("CLEAR", "no",
             "明写「跨语料比较会把一个效应用两遍算」⇒ 与 F7 同向，且它本身就是禁止跨语料比较的理由。"),
    "C140": ("CLEAR", "no",
             "§5.3 显式拿 seed-noise floor（906 上 26、1095 上 29）夹逼：+12.09 未越地板、只有 r2 +42.88 越过。"
             "⇒ 这是**正确用法**的样本（地板存在且被引用）。"),
    "C101": ("CLEAR", "no", "「under the same corpus, adapter and greedy decoding」——语料被显式固定，量的是 bf16/nf4。"),
    "C117": ("CLEAR", "no", "出处类主张（哪个 corpus / 哪个 seed / 哪个目录），不含效应推断。"),
    "C152": ("CLEAR", "no", "训练语料被当作**查表域**（某谓词在 1212 行里命中 0/73），不是两个语料的对比。"),
    "C135": ("CLEAR", "no", "manifest 覆盖普查（19/129），不是效应主张。"),
    "C142": ("CLEAR", "no", "子群按 K-906 成员划分（题集属性），不是按语料划分；distractor 是工具名不是语料。"),
    "C08": ("HOMONYM", "no", "「corpus face」= 生命周期第 #13 面（数据构建面）的名字，⛔ 不是训练语料。"),
    "C51": ("HOMONYM", "no", "「语料/数据构建」是 16 个面之一的**名字**。"),
    "C59": ("HOMONYM", "no", "「the corpus」= 124 个提示块的文本集，⛔ 不是训练语料。"),
    "C130": ("HOMONYM", "no", "「6 for corpus」= 面名计数（负控行：必须不被判 hit）。"),
    "C134": ("HOMONYM", "no", "J1–J6/J2–J7 是语料面的判据键，与训练语料无关。"),
    "C137": ("HOMONYM", "no", "语料面判据 7/7 自测，与训练语料无关。"),
    "C173": ("HOMONYM", "no", "「the corpus is the binding constraint」= T7 的**新闻数据**供给，⛔ 不是训练语料。"),
    "C77": ("CLEAR", "no", "distractor 指工具（query_iwencai_stocks），不是语料。"),
    "C79": ("CLEAR", "no", "两把尺排序翻转，同一批模型/题集，无跨语料对比。"),
    "C80": ("CLEAR", "no", "同题集重打分，无跨语料对比。"),
    "C81": ("CLEAR", "no", "错误方向计数（magnet/distractor = 工具），无跨语料对比。"),
    "C83": ("CLEAR", "no", "「recorded in the corpus」= 题集里记的聚类单位。"),
    "C125": ("CLEAR", "no", "§5.7 门指标逐项对表，臂间对比是**同一 ruler 上的相邻臂**，非语料效应主张。"),
    "C147": ("CLEAR", "no", "设计期算术约束（可采纳性/功效），与语料无关。"),
    "C148": ("CLEAR", "no", "args_any 分块，题集属性。"),
    "C149": ("CLEAR", "no", "十八个分数面的题目普查。"),
    "C151": ("CLEAR", "no", "同题内删一条子句的对照（days 轴），不是跨语料。"),
    "C153": ("CLEAR", "no", "尺子自洽重打分，十臂同题集。"),
    "C155": ("CLEAR", "no", "同题加一条契约子句的对照。"),
    "C156": ("CLEAR", "no", "残差逐条裁决（教师 vs 学生）。"),
    "C157": ("CLEAR", "no", "残差逐条裁决（v5/v6/v6r2/v5n2 谁赢），不是语料效应。"),
    # ── 下面 22 行来自第三个**机械**筛（比较类标记），逐条读过，全部不是跨语料对比 ──
    "C46": ("CLEAR", "no", "四臂裁决器自测，无对比主张。"),
    "C71": ("CLEAR", "no", "同一 240 题上 base vs teacher，题级 vs 簇级；两臂同语料。"),
    "C82": ("CLEAR", "no", "decode-budget 三步 16/32/48，同一 adapter 改生成长度，⛔ 不是语料。"),
    "C84": ("CLEAR", "no", "K 集内按有无 industry 槽切子群（题集属性）。"),
    "C86": ("CLEAR", "no", "两张同形表的 +22/-18 口径差，同 240 题同臂。"),
    "C90": ("CLEAR", "no", "四臂 = 训练长度 L0/L16/L31/L48 的行序消融，⛔ 不是语料。"),
    "C99": ("CLEAR", "no", "同一底模 bf16 vs nf4，同题集。"),
    "C100": ("CLEAR", "no", "四臂工具 rc=2 的产物缺失普查。"),
    "C102": ("CLEAR", "no", "nf4 与 merge+requant 两适配器对比，同语料。"),
    "C105": ("CLEAR", "no", "retention 面四臂序列 L0/L16/L31/L48 + 6 seed 之一；⛔ 与 #13 面（面号 13）无关，也不是语料对比。"),
    "C113": ("CLEAR", "no", "同一臂的 lenient/strict 两种尺，同题集。"),
    "C114": ("CLEAR", "no", "L0 四 seed 的 sd（n=4）与阈值算术；**这是种子噪声的正确测法**，F7 的 σ̂ 同源。"),
    "C120": ("CLEAR", "no", "训练/评测时刻链，无对比主张。"),
    "C121": ("CLEAR", "no", "33 道 P 题上新臂 vs 旧臂：这是**门指标**（同 ruler 相邻臂），文本未归因到语料。"),
    "C124": ("CLEAR", "no", "C-2 门在判决时刻不可读的时刻链证据。"),
    "C126": ("CLEAR", "no", "harness 不可服务的 7 题与 4 道域外对照，两臂同错。"),
    "C128": ("CLEAR", "no", "开新臂的四条件（含 GPU 空闲判法）。"),
    "C158": ("CLEAR", "no", "金标行业名不可执行的 11 题（工具域），无跨语料对比。"),
    "C170": ("CLEAR", "no", "修正后的尺子复现 12/12 与 Wilson 下界。"),
    "C177": ("CLEAR", "no", "工具执行面没有学生臂 ⇒ 信息量为零（否定式普查）。"),
    "C180": ("CLEAR", "no", "契约阶梯同 48 题上两次打分。"),
    "C182": ("CLEAR", "no", "四臂评测面 24 格中 11 格在盘上；同语料同尺。"),
    "C64": ("CLEAR", "no", "盲读的一对一 agree/disagree 表（hit-vs-rest = 一个单元格切分），无臂间对比。"),
    "C131": ("CLEAR", "no", "某条闸缺运行前来源（代码静态普查）。"),
    "C132": ("CLEAR", "no", "four_arm_verdict 的簇数闸由 alpha 反推（C>=5），代码口径普查，非语料对比。"),
    "C146": ("CLEAR", "no", "exam_v4 的可采纳性闸（八构念里 5/8 可采纳）——设计约束，非语料对比。"),
    "C74": ("CLEAR", "no", "±11.17 题带的复算（1.96×sd×√2，四 seed）——**种子噪声带**，与 F7 同源。"),
    "C76": ("CLEAR", "no", "hard_ruler_v3 的 MDE 与「不可判」结论；已自陈 MDE 不能承重。"),
    "C89": ("CLEAR", "no", "生命周期实例化的自打印读数。"),
}

# ── 第三个筛：机械比较标记（用来给「其余行不可能含跨语料对比」下界）──
CMP = ("arm", "generation", "seed", "v5", "v6", "v3", "r2", "vs")

# ── 训练臂/世代指纹（用于 C2 的机器侧旁证，不作为判定本身）──
CHAIN = ("v2", "v3", "v5", "v6")

# ── 句级缺陷（⚠ 粒度比 claim 细：同一条 claim 里的**一句**。⛔ 不并进 61 条的桶分布）──
# team-lead 2026-11-02 复核 (i)：审计只记了 note 里换掉的分母 = 「悄悄订正」；
# 读者读 claim 句会算错、读 note 会算对，两个数在两个文件里都对、**只有合起来是错的**。
# ⚠ 本表的两个分母**在 main 里从 claim 句自己解析**，⛔ 不在这里手抄比值。


def sha256(p: pathlib.Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def cp_upper(k: int, n: int, alpha: float = 0.05) -> float:
    """Clopper–Pearson 单侧上界，口径与 `_agentB_antiforget_20261101.py:cp_upper` 逐字相同。

    ⚠ 不用 scipy 现成函数，是为了与仪器那个数**同一条通路**；下面 `verify_against_original()`
      会在原件可导入时逐点对拍，⛔ 不靠「我记得一样」。
    """
    if k >= n:
        return 1.0
    lo, hi = 0.0, 1.0
    for _ in range(200):
        mid = (lo + hi) / 2
        if (1.0 - binom_sf(k + 1, n, mid)) > alpha:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def binom_sf(k: int, n: int, p: float) -> float:
    if k <= 0:
        return 1.0
    if p <= 0:
        return 0.0
    if p >= 1:
        return 1.0
    logs = [math.lgamma(n + 1) - math.lgamma(i + 1) - math.lgamma(n - i + 1)
            + i * math.log(p) + (n - i) * math.log1p(-p) for i in range(k, n + 1)]
    m = max(logs)
    return min(1.0, math.exp(m) * sum(math.exp(x - m) for x in logs))


def verify_against_original() -> bool:
    """把本件的 binom_sf / cp_upper 与仪器原件逐点对拍（原件不在 ⇒ 显式报「未核」）。"""
    import importlib.util
    src = ROOT / "logs" / "tmp" / "_mc4" / "_agentB_antiforget_20261101.py"
    if not src.exists():
        print(f"  [对拍] ⚠ 原件不在（{src}）⇒ 本件的 binom_sf/cp_upper **未核**")
        return True
    spec = importlib.util.spec_from_file_location("_af_orig", src)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    bad = [(k, n) for k, n in ((23, 1015), (14, 1015), (2, 1009), (31, 1015), (0, 1015))
           if abs(mod.binom_sf(k, n, 0.01379) - binom_sf(k, n, 0.01379)) > 1e-12]
    bad += [(k, n) for k, n in ((16, 2024), (14, 1015), (2, 1009))
            if abs(mod.cp_upper(k, n) - cp_upper(k, n)) > 1e-12]
    print(f"  [对拍] 与仪器原件逐点一致? {'✓ 是' if not bad else f'⛔ 否 {bad}'}")
    return not bad


def rule_fpr_exact(n: int, p: float) -> float:
    """P(处理对严格大于两条对照对) —— 三条 iid Bin(n,p) 的次序统计。

    under H0（三条可交换）若连续则为 1/3；离散时因并值略低。
    逐点枚举，不近似。
    """
    pmf = [math.comb(n, k) * p ** k * (1 - p) ** (n - k) for k in range(n + 1)]
    cdf = []
    acc = 0.0
    for v in pmf:
        acc += v
        cdf.append(acc)
    return sum(pmf[k] * cdf[k - 1] ** 2 for k in range(1, n + 1))


def main() -> int:
    before = sha256(LEDGER)
    rows = list(csv.DictReader(LEDGER.open(encoding="utf-8", newline="")))
    ids = [r["claim_id"] for r in rows]
    print(f"读入 {LEDGER.name}: {len(rows)} 行 · sha256 {before[:16]}")
    if not verify_against_original():
        print("⛔ 与仪器原件对不上 ⇒ 本件的 binom_sf/cp_upper 不可用，不写产出")
        return 8

    # ── 三层筛选 ──────────────────────────────────────────────────────────
    c1 = [r["claim_id"] for r in rows if any(w in r["claim_text"].lower() for w in VOC)]
    c2_design = sorted(k for k, v in VERDICT.items() if v[1] == "yes")
    c3 = [r["claim_id"] for r in rows
          if any(w in r["claim_text"].lower() for w in CMP)]
    union = sorted(set(c1) | set(c2_design) | set(c3))
    print(f"C1（语料词表）命中 {len(c1)} 行；其中设计命中 "
          f"{len([i for i in c1 if VERDICT.get(i, ('', 'no', ''))[1] == 'yes'])} 行")
    print(f"C2（只看设计签名）命中 {len(c2_design)} 行 {c2_design}")
    print(f"C3（机械比较标记）命中 {len(c3)} 行")
    print(f"三筛并集 {len(union)} 行 · 未被任何筛触到 {len(rows) - len(union)} 行"
          f"（这批既无语料词也无任何比较标记 ⇒ 结构上不含跨语料对比；"
          f"⚠ 这是**词表下界**，不是证明 —— 准则 24/25）")

    # ── 自检：正控必须红、负控必须不红 ────────────────────────────────────
    def bucket(i: str) -> str:
        return VERDICT.get(i, ("未裁决", "no", ""))[0]

    pos, neg = "C188", "C130"
    ok_pos = bucket(pos).startswith("HIT")
    ok_neg = bucket(neg) in ("CLEAR", "HOMONYM", "NEAR-MISS")
    print(f"[正控] {pos} -> {bucket(pos)} · {'PASS' if ok_pos else 'FAIL 判据失效'}")
    print(f"[负控] {neg} -> {bucket(neg)} · {'PASS' if ok_neg else 'FAIL 判据恒真'}")
    if not (ok_pos and ok_neg):
        print("⛔ 自检未过 ⇒ 不写产出")
        return 5

    # ── 未裁决 = 漏扫，必须为 0 ───────────────────────────────────────────
    undec = [i for i in union if i not in VERDICT]
    print(f"未裁决 {len(undec)} {undec}")
    if undec:
        return 6

    # ── C145-D1：句内两个分母（⚠ 三个数全部从 claim 句自己解析，⛔ 没手抄比值）──
    import re as _re
    _t = next(r for r in rows if r["claim_id"] == "C145")["claim_text"]
    m1 = _re.search(r"loses (\d+) of (\d+) items", _t)
    m2 = _re.search(r"rate (0\.\d+)", _t)
    if not (m1 and m2):
        print(f"⛔ C145 句里解析不出 losses/面/rate ⇒ ⛔ 不写句级行：{_t[:120]}")
        return 10
    losses_, panel_, rate_ = int(m1.group(1)), int(m1.group(2)), float(m2.group(1))
    nok_ = int(round(losses_ / rate_))          # 由 rate = losses/n_ok 反解，⛔ 不是抄 1015
    r_panel, r_nok = losses_ / panel_, losses_ / nok_
    print(f"\n[C145-D1 · 分母复算（全部来自 claim 句本身）]")
    print(f"  解析：losses={losses_} · 面={panel_} · 句里印的 rate={rate_}")
    print(f"  面分母：{losses_}/{panel_} = {r_panel:.5f}")
    print(f"  反解率分母：n_ok = round({losses_}/{rate_}) = {nok_}"
          f" ⇒ {losses_}/{nok_} = {r_nok:.5f}（与句里印的 rate 差 {abs(r_nok-rate_):.2e}）")
    same_denom = abs(r_panel - rate_) < 5e-6
    print(f"  两个率相同? {same_denom} ⇒ {'⛔ 同分母，缺陷不成立' if same_denom else '✓ 分母不同 ⇒ 缺陷成立'}")
    if same_denom:
        print("⛔ 预期缺陷不成立 ⇒ 判据失效，不写句级行")
        return 11
    SENTENCE_DEFECTS = [
        ("C145-D1", "§4.6", "分母一致性(句级)", "NEAR-MISS-SENT",
         f"for retention, the v5->v6 step loses {losses_} of {panel_} items (rate {rate_})",
         f"句内两个分母（本行由脚本当场解析 claim 句得出，⛔ 不是手抄）："
         f"{losses_}/{panel_} = {r_panel:.5f}（**面**分母，{panel_} = 题集大小）"
         f"而句里印的 rate {rate_} = {losses_}/{nok_}（**合格**分母 n_ok_a，"
         f"见 _agentB_antiforget:206 `losses / n_ok_a`）。两个数各自都对，同句并列时读者复算得 "
         f"{r_panel:.5f} ≠ {rate_} ⇒ 必须在句子里把分母写明，⛔ 不许只靠本表 note 悄悄换掉。"
         f"处置：claim 正文走 ADDENDUM-C145-denominator-20261102.md（⛔ 不动 pin 的正文）。"),
    ]

    # ── max-of-controls 判据的 FPR ─────────────────────────────────────────
    # ⚠ 2026-11-02 订正（team-lead 复核 (ii)）：原文把下面两层**都**叫「规则级 FPR」，是错的。
    #   ① 秩级 = P(处理对的**计数**严格最大)。论文的规则**不是**这个。
    #   ② 规则级 = 对 binom_sf(losses, n_ok, p_floor_max) 判 p < 0.05。这才是论文干的。
    #   两者只在近似意义重合，且 ① ≥ ②（秩最大但超出量不够时 p 仍可能 ≥ 0.05）。
    #   ⇒ ① 改名「秩级 FPR · 规则 FPR 的**上界**」，并**直接模拟 ②**。
    n_items, p_floor_worst = 1015, 14 / 1015     # 取自 _agentB_antiforget 实跑（最坏单对）
    fpr_enumerated = rule_fpr_exact(n_items, p_floor_worst)
    print(f"\n[k=2 枚举 · 单一 p0={p_floor_worst:.5f}] 三条 iid Bin(1015,p) ⇒ "
          f"P(处理对严格最大) = {fpr_enumerated:.4f}（连续极限 1/3 = 0.3333）")
    # ⚠ 这一段原先硬编码「= 0.0161」把复算值当成与论文同值 —— 实测 0.016046，差 5e-5
    #   ⇒ 改成**现算 + 报差**，⛔ 不再断言相等（准则 02/08）
    p_c145_paper = 0.0161
    p_c145_re = float(_INST.binom_sf(23, n_items, p_floor_worst))
    print(f"  对照：C145 论文印 p = {p_c145_paper:.4f} · 复算 binom_sf(23, 1015, {p_floor_worst:.5f})"
          f" = {p_c145_re:.6f} ⇒ 差 {abs(p_c145_re - p_c145_paper):.1e}（四舍五入位；两者都 < α）"
          f"（该 p **以事后取的最大地板为条件**）")

    # ── 五对同零假设下：秩级 vs 规则级，且每个数都带【三个 p0 口径】──
    # ⚠ team-lead 复核 (iii)：0.2889/0.5942/0.4755 全建立在「五对共用一个 pooled p0」上，
    #   而本仪器自己声明「地板异质性最坏/最好 = 7.0× ⇒ 主判用最坏单对」。
    #   ⇒ 下面每个数都同时给三个口径，⛔ 不许裸报。
    N = {"v2v3": 884, "v3v5": 941, "v5v6": 1015, "c_v6r2": 1009, "c_v5n2": 1015}
    steps, ctrls = ["v2v3", "v3v5", "v5v6"], ["c_v6r2", "c_v5n2"]
    CAL = [("pooled 16/2024", 16 / (1009 + 1015)),
           ("最坏单对 14/1015（仪器主判口径）", 14 / 1015),
           ("CP95 上界（16/2024）", cp_upper(16, 1009 + 1015))]

    R = 500_000
    rng = np.random.default_rng(20261102)

    def rank_level(p0, rng):
        d = {k: rng.binomial(v, p0, size=R) for k, v in N.items()}
        a = ((d["v5v6"] > d["c_v6r2"]) & (d["v5v6"] > d["c_v5n2"])).mean()
        mx = np.maximum.reduce([d[k] for k in N])
        b = np.zeros(R, dtype=bool)
        for k in steps:
            b |= d[k] == mx
        c = np.zeros(R, dtype=bool)
        for k in steps:
            c |= (d[k] > d["c_v6r2"]) & (d[k] > d["c_v5n2"])
        return float(a), float(b.mean()), float(c.mean())

    # ── 仪器原件的判决函数（⛔ 不是我重写一遍） ──────────────────────────
    # A132 裁决（2026-11-02）：`scipy.stats.binom.sf(k)` = **P(X > k)**，
    #   而仪器 `_agentB_antiforget_20261101.py:89` 的 `binom_sf(k)` = **P(X ≥ k)**。
    #   第一版把两者当成同一个 ⇒ 我的拒绝域比仪器**松一个概率原子**
    #   （p≈0.014、n=1015 处一个原子值 0.08–0.17 的质量）⇒ 规则级 FPR 被抬到 0.0646。
    INSTR_SF = _INST.binom_sf
    ALPHA_INS = float(_INST.ALPHA)

    def _thr_table(n_s, up, kmax, tail):
        """「对照 max 率 → 最小拒绝计数」。tail='ge' = 仪器口径 P(X≥k)；'gt' = 旧错口径 P(X>k)。"""
        kk = np.arange(kmax + 1)
        out = np.full(len(up), kmax + 1, dtype=np.int64)
        for i, p in enumerate(up):
            sf = (_binom.sf(kk - 1, n_s, float(p)) if tail == "ge"
                  else _binom.sf(kk, n_s, float(p)))
            hit_ = np.nonzero(sf < 0.05)[0]
            if len(hit_):
                out[i] = int(hit_[0])
        return out

    def rule_level(p0, rng):
        """直接模拟论文规则：每轮用两条对照对的 max 率当 p0，对三个世代步跑 binom_sf<0.05。

        ⚠ 不逐点算 binom_sf（R×(kmax) 次太慢）：把「对照 max 率 → 拒绝阈值」预制成表。
           因为 max 率只取有限个离散值，这张表是**精确**的，不是近似。
        """
        d = {k: rng.binomial(v, p0, size=R) for k, v in N.items()}
        max_rate = np.maximum(d[ctrls[0]] / N[ctrls[0]], d[ctrls[1]] / N[ctrls[1]])
        up = np.unique(max_rate)
        kmax = int(max(int(d[s].max()) for s in steps)) + 40   # 留足余量，⛔ 不要紧贴观测最大值
        thr = np.stack([_thr_table(N[s], up, kmax, "ge") for s in steps])
        pos = np.searchsorted(up, max_rate)
        rej = np.stack([d[s] >= thr[j, pos] for j, s in enumerate(steps)])

        # ── 控制A：阈值表必须与**仪器自己的函数**逐点一致（在 thr 处必拒、在 thr−1 处必不拒）
        bad = []
        for _ in range(200):
            j = int(rng.integers(len(steps)))
            i = int(rng.integers(len(up)))
            n_s, p, k0 = N[steps[j]], float(up[i]), int(thr[j, i])
            if k0 <= kmax:
                if not INSTR_SF(k0, n_s, p) < ALPHA_INS:
                    bad.append((steps[j], k0, "表说拒、仪器不拒"))
                if k0 > 0 and INSTR_SF(k0 - 1, n_s, p) < ALPHA_INS:
                    bad.append((steps[j], k0 - 1, "表说前一点不拒、仪器拒"))
            elif INSTR_SF(kmax, n_s, p) < ALPHA_INS:
                bad.append((steps[j], kmax, "表说永不拒、仪器拒"))
        # ── 控制B（负控）：**旧错口径**必须在同一张网格上与仪器分叉 —— 否则这条控制对错尾是瞎的
        diff = 0
        for _ in range(200):
            j = int(rng.integers(len(steps)))
            i = int(rng.integers(len(up)))
            old = int(_thr_table(N[steps[j]], np.array([up[i]]), kmax, "gt")[0])
            diff += int(old != int(thr[j, i]))
        return (float(rej[-1].mean()), float(rej.any(axis=0).mean()),
                (len(bad), bad[:3]), (diff, 200))

    print(f"\n[秩级 vs 规则级 · R={R:,} · seed 20261102 · 每个数都带 p0 口径]")
    rule_a = {}
    for name, p0 in CAL:
        ra, rb, rc = rank_level(p0, rng)
        ua, ub, ctl_a, ctl_b = rule_level(p0, rng)
        rule_a[name] = ua
        print(f"  ── p0 = {p0:.5f}（{name}）")
        print(f"     秩级（**规则 FPR 的上界**）(a) P(预定对 v5v6 计数严格最大) = {ra:.4f}"
              f" · (b) P(五对最大落在某个世代步) = {rb:.4f} · (c) P(任一代步高于两对照) = {rc:.4f}")
        print(f"     规则级（**论文真正跑的规则**）(a) P(v5v6 的 binom p < 0.05) = {ua:.4f}"
              f" · (b) P(三个世代步里至少一个 p < 0.05) = {ub:.4f}")
        nbad, sample = ctl_a
        print(f"     [控制A] 阈值表 vs **仪器自己的** binom_sf 逐点对拍：{200-nbad}/200 一致"
              f"{'' if nbad == 0 else ' ⛔ 分叉样本 ' + str(sample)}")
        if nbad:
            print("     ⛔ 量具失效：我的拒绝域与仪器不一致 ⇒ 下面的规则级不得用于判决")
            return 20
        ndiff, ntot = ctl_b
        print(f"     [控制B·负控] 旧错口径 P(X>k) 在同一网格上与仪器分叉 {ndiff}/{ntot} 点"
              f" ⇒ {'✓ 这条控制对错尾是敏感的（不是恒绿）' if ndiff >= 20 else '⛔ 分叉太少，控制形同虚设'}")
        if ndiff < 20:
            return 20
        if ua > ra + 1e-9:
            print(f"     ⛔ 秩级下界被打破：规则级 {ua:.4f} > 秩级 {ra:.4f} ⇒ 我这两层的关系假设是错的")
            return 9
    print("  ✓ 三个口径下都满足「规则级 ≤ 秩级」⇒ 秩级确实是上界（不是拍脑袋说它是）")

    # ── 逐点对拍表（team-lead 要的「第几行开始分叉」）────────────────────
    # ⚠ 每一行的 p 都由**仪器自己的** binom_sf 现算，⛔ 不走我上面那张阈值表
    print("\n[逐点对拍 · 每一行独立用仪器自己的 binom_sf 现算，⛔ 不复用阈值表]")
    print(f"  {'p0 口径':<24} {'k_t':>4} {'n':>5} {'p(仪器 P(X≥k))':>15} {'仪器拒':>6} "
          f"{'我的阈值':>8} {'我拒':>5} {'旧口径拒':>8} {'一致':>5}")
    n_v56 = N["v5v6"]
    mism, old_mism = 0, 0
    for nm, p0 in CAL:
        thr_ge = int(_thr_table(n_v56, np.array([p0]), 200, "ge")[0])
        thr_gt = int(_thr_table(n_v56, np.array([p0]), 200, "gt")[0])
        # ⚠ 窗口必须**按各自边界居中** —— 固定 20..26 会漏掉两个口径的分叉点（错尾只差**一个原子**）
        for k_t in range(max(1, thr_ge - 3), thr_ge + 4):
            p_inst = INSTR_SF(k_t, n_v56, p0)
            rej_inst = p_inst < ALPHA_INS
            rej_mine = k_t >= thr_ge
            rej_old = k_t >= thr_gt
            ok = (rej_inst == rej_mine)
            mism += int(not ok)
            old_mism += int(rej_inst != rej_old)
            print(f"  {nm[:24]:<24} {k_t:>4} {n_v56:>5} {p_inst:>15.6f} {str(rej_inst):>6} "
                  f"{thr_ge:>8} {str(rej_mine):>5} {str(rej_old):>8} {'✓' if ok else '⛔':>5}")
    print(f"  ⇒ 新口径分叉 {mism}/{len(CAL)*7} 行 · 旧口径分叉 {old_mism}/{len(CAL)*7} 行"
          f"（⚠ 旧口径也不是每一行都错 —— 这正是它当初没被一眼看出来的原因）")
    if mism:
        print("  ⛔ 逐点对拍出现分叉 ⇒ 规则级不得用于判决")
        return 20

    # ── 写产出 ───────────────────────────────────────────────────────────
    cols = ["claim_id", "section", "criterion_layer", "term_hit", "design_hit",
            "bucket", "claim_text_head", "note"]
    with OUT.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(cols)
        w.writerow(["_META", "audit-f7-20261102", "criteria",
                    "C1=词表(corpus/corpora/recipe/语料/配方)", "C2=设计签名(same-seed 跨语料世代成对差)",
                    "buckets=HIT-DOWNGRADE|HIT-HEDGED|NEAR-MISS|HOMONYM|CLEAR",
                    f"source=CLAIMS-EVIDENCE.csv | rows={len(rows)} | sha256={before[:16]}",
                    f"rank_fpr_k2_enumerated={fpr_enumerated:.4f}(单一 p0=14/1015) | "
                    f"C188=positive-control | C130=negative-control | "
                    f"read-only, no claim edited"])
        w.writerow(["_META", "screen-census",
                    f"C1(语料词表)={len(c1)}", f"C2(设计签名)={len(c2_design)}",
                    f"C3(比较标记)={len(c3)}", f"并集={len(union)}",
                    f"未被触到={len(rows) - len(union)}（无任何比较标记 ⇒ 结构上不含跨语料对比；词表下界，非证明）",
                    "C145 只在 C2/C3 命中，C1 漏掉它 —— 它写的是「v5->v6 step」而不是「corpus」"])
        w.writerow(["_META", "counts",
                    f"claim_rows={len(union)}", f"sentence_rows={len(SENTENCE_DEFECTS)}",
                    f"data_rows={len(union) + len(SENTENCE_DEFECTS)}",
                    "claim 级桶分布只数 claim_rows；C145-D1 是**句级**缺陷，⛔ 不进 61 的桶",
                    "team-lead 2026-11-02 复核 (i) 指定单列：句内两个分母，⛔ 不许只靠 note 悄悄订正"])
        by = {r["claim_id"]: r for r in rows}
        for i in union:
            r = by[i]
            b, d, note = VERDICT[i]
            layer = "+".join(t for t, on in (("C1", i in c1), ("C2", d == "yes"), ("C3", i in c3)) if on)
            w.writerow([i, r["section"], layer,
                        "yes" if i in c1 else "no", d, b,
                        r["claim_text"][:160].replace("\n", " "), note])
        for cid, sec, layer, bkt, hd, note in SENTENCE_DEFECTS:
            w.writerow([cid, sec, layer, "no", "yes", bkt, hd, note])
    print(f"\nWROTE {OUT} · {OUT.stat().st_size} B"
          f" · claim 级 {len(union)} 行 + 句级 {len(SENTENCE_DEFECTS)} 行"
          f" = 数据行 {len(union) + len(SENTENCE_DEFECTS)}")

    after = sha256(LEDGER)
    print(f"账本未被改动：{before[:16]} == {after[:16]} ⇒ {'OK' if before == after else '⛔ 变了'}")
    if before != after:
        return 7

    # ── 收尾统计 ─────────────────────────────────────────────────────────
    import collections
    cnt = collections.Counter(bucket(i) for i in union)
    print("分桶：", dict(cnt))
    hit = [i for i in union if bucket(i) == "HIT-DOWNGRADE"]
    print(f"HIT-DOWNGRADE = {len(hit)} {hit}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
