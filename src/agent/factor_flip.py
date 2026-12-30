"""翻号三维度 A/B/C 的**统一实现** —— 契约见 `docs/factor-flip-abc-rules.md`(§0-§7)。

为什么单独成模块: 契约 §5 要求「`reverify_*.py` 的 `_flag()` 加 B/C」+「`factor_researcher.report()`
加两段」——**两个消费方, 一份判据**。判据若各自复制一份, 就是 `_caliber_key` 式的漂移源
(见 backlog P2-7「口径混用而不标注」)。故判据只在这里写一次。

⛔ 三条铁律(照抄契约, 违反即结论作废):
  1. **翻转 = 同一口径下旧值→新值跨阈值**(§0 / 三分类)。跨口径(成本/split/method)重测导致值跨越阈值
     叫「口径变化」, **不是**翻转。本模块只把 `same_caliber_flip()` 的返回值叫 `*_flip`;
     口径变化一律走 `gross_net_sign_change()` / `caliber_note` 等**不同名字**的字段。
  2. **B/C 不改变 verdict、不改变 registry.state**(§2 / §3 三件套第 3 条)。本模块是纯函数, 无副作用。
  3. **净额/净 t 才是判据**(§4 尾注): 「净超额」= 扣费后 net, 「t」= 扣费后 t。
     用扣费前 `excess_t` 当判据会把边际因子数从 6 误报成 8。

零对象标注: 契约 §0 明确「当前无同口径两测点 → 真翻转零对象」。故 `same_caliber_flip()` 在缺旧值时
**不返回 False**(那会被读成「测了没翻」), 而返回 `status=ZERO_NO_BASELINE` —— 区分
「测了没翻 / 数学不可能 / 零对象 / 零触发」四类(work-style-zero-four-kinds)。
"""

from __future__ import annotations

# ── 边际带(契约 §4, 写死) ────────────────────────────────────────────────────
# 只有「翻转 + 幅度出带」才升级为人审重点; 远离阈值的死因子翻转无需看。
NET_BAND = 0.005          # 净超额 ±0.5%
T_BAND = (1.5, 2.5)       # |t| ∈ [1.5, 2.5]
T_SIG = 2.0               # 显著性阈值(§3: |t| 跨 2.0)

# ── 翻转三分类(契约 §7, 写死) ────────────────────────────────────────────────
CLASS_CALIBER = "caliber_change"      # 成本/split 变 → 值变。是重测, 非翻转。
CLASS_METHOD = "method_change"        # 同口径同数据, naive t → NW t。非翻转。
CLASS_SAME = "same_caliber_flip"      # 同口径重跑(数据延伸/修 bug)值跨阈值。**唯一**可称「翻转」。

# ── 零的四类(work-style-zero-four-kinds) ──────────────────────────────────────
ZERO_NO_BASELINE = "zero_object:no_same_caliber_baseline"   # 零对象: 无旧同口径测点
ZERO_NO_NET_FIELD = "zero_object:no_net_field"              # 零对象: 行内无净额字段
NOT_APPLICABLE = "math_impossible:net_identical"            # 数学不可能: 两次比较的 net 恒同


def classify_net_marginal(net: float | None) -> str:
    """净超额是否在边际带外(契约 §4 第 1 条)。B 维度人审的唯一触发条件。

    "far"     = |净额| > 0.5% → 幅度显著, 遇符号翻转 → 人审重点
    "noise"   = |净额| <= 0.5% → 噪声过零区, 符号翻转只记录不看
    "unknown" = 无净额字段(不猜 0 —— 0 也是合法净额)
    """
    if net is None:
        return "unknown"
    return "far" if abs(float(net)) > NET_BAND else "noise"


def classify_t_marginal(t: float | None) -> str:
    """|t| 是否落在边际带内(契约 §4 第 2 条)。C 维度人审的唯一触发条件。

    "marginal" = 1.5 <= |t| <= 2.5 → 显著性翻转发生在边际带内 → 人审重点
    "far"      = |t| > 2.5        → 远离阈值, 翻转无需看
    "below"    = |t| < 1.5        → 本就不显著
    "unknown"  = 无 t 字段
    """
    if t is None:
        return "unknown"
    at = abs(float(t))
    if T_BAND[0] <= at <= T_BAND[1]:
        return "marginal"
    return "far" if at > T_BAND[1] else "below"


def same_caliber_flip(old_net: float | None, new_net: float | None,
                      old_t: float | None, new_t: float | None) -> dict:
    """B/C 两维度的**唯一合法入口**: 同口径旧值 vs 新值。

    `old_*` 必须是**同一口径**(同成本模型 + 同 split + 同数据源)的旧测点。缺旧值 ⇒ 零对象,
    返回 `status=ZERO_NO_BASELINE` 且 `sign_flip`/`significance_flip` 均为 None
    (**不是 False** —— False 的含义是「测了, 没翻」)。

    返回:
      status              — CLASS_SAME / ZERO_NO_BASELINE / ZERO_NO_NET_FIELD
      sign_flip           — B: 净额符号翻转? None=未测
      significance_flip   — C: |t| 跨 2.0? None=未测
      b_review_worthy     — B 翻转且净额出带(§4) → 升级人审重点
      c_review_worthy     — C 翻转且 |t| 在边际带(§4) → 升级人审重点
      net_marginal / t_marginal — 分类标签, 供 report 展示
      reason              — 人读的一句话
    """
    # 两种「缺」必须分开报 —— 它们指向完全不同的动作:
    #   new_net 缺 = 本次测量本身没净额字段 → 去修取数(行内问题)
    #   old_net 缺 = 没有同口径旧测点     → 契约 §0 的「真翻转零对象」, 等样本外延伸
    if new_net is None:
        return {
            "status": ZERO_NO_NET_FIELD, "sign_flip": None, "significance_flip": None,
            "b_review_worthy": False, "c_review_worthy": False,
            "net_marginal": classify_net_marginal(new_net),
            "t_marginal": classify_t_marginal(new_t),
            "reason": "本次测量行内缺净额字段 → B 无法判定(不假设 0)",
        }
    if old_net is None:
        return {
            "status": ZERO_NO_BASELINE, "sign_flip": None, "significance_flip": None,
            "b_review_worthy": False, "c_review_worthy": False,
            "net_marginal": classify_net_marginal(new_net),
            "t_marginal": classify_t_marginal(new_t),
            "reason": "无同口径旧测点 → 真翻转零对象(契约 §0), 等样本外延伸",
        }
    if old_net == new_net and old_t == new_t:
        # 两次比较的 net/t 恒同 ⇒ 符号/显著性翻转数学不可能。区分于「零对象」。
        return {
            "status": NOT_APPLICABLE, "sign_flip": False, "significance_flip": False,
            "b_review_worthy": False, "c_review_worthy": False,
            "net_marginal": classify_net_marginal(new_net),
            "t_marginal": classify_t_marginal(new_t),
            "reason": "新旧 net/t 恒同(如 naive vs NW 只改 t 不改 net) → 翻转数学不可能",
        }

    so = 1 if old_net > 0 else (-1 if old_net < 0 else 0)
    sn = 1 if new_net > 0 else (-1 if new_net < 0 else 0)
    sign_flip = bool(so and sn and so != sn)

    old_t, new_t = old_t, new_t
    if old_t is None or new_t is None:
        sig_flip = None
    else:
        sig_flip = bool((abs(float(old_t)) >= T_SIG) != (abs(float(new_t)) >= T_SIG))

    nm, tm = classify_net_marginal(new_net), classify_t_marginal(new_t)
    return {
        "status": CLASS_SAME,
        "sign_flip": sign_flip,
        "significance_flip": sig_flip,
        "b_review_worthy": bool(sign_flip and nm == "far"),
        "c_review_worthy": bool(sig_flip and tm == "marginal"),
        "net_marginal": nm, "t_marginal": tm,
        "reason": f"net {old_net:+.4%}→{new_net:+.4%}({nm}) "
                  f"|t| {(abs(old_t) if old_t is not None else float('nan')):.3f}→"
                  f"{(abs(new_t) if new_t is not None else float('nan')):.3f}({tm})",
    }


def gross_net_sign_change(gross: float | None, net: float | None) -> dict | None:
    """**口径变化**(非翻转): 同一次回测内 毛额 → 扣费净额 的符号变化。

    ⛔ 这不是 §0 的 B 维度翻转。§6 写死「决定 verdict 的是扣费后」, 故「毛额正、扣费后负」
    是**判决相关**的观测, 但它由成本模型造成(caliber change), 只可记为口径变化。
    命名与 `sign_flip` 严格区分, 防止混计(§7「两类翻转不混计」)。

    返回 None 表示字段缺失(零对象)。
    """
    if gross is None or net is None:
        return None
    so = 1 if gross > 0 else (-1 if gross < 0 else 0)
    sn = 1 if net > 0 else (-1 if net < 0 else 0)
    changed = bool(so and sn and so != sn)
    return {
        "class": CLASS_CALIBER,
        "gross_net_sign_change": changed,
        "gross": float(gross), "net": float(net),
        "note": "毛额→净额符号变化(成本口径), 非 §0 B 翻转; 不改 verdict",
    }


def method_t_flip(naive_t: float | None, nw_t: float | None,
                  net: float | None = None) -> dict:
    """**方法变化**(非翻转): naive t → NW t 的显著性跨阈值(§7)。

    §7 写死: 这类翻转**不得**与成本/split 的 A/B/C 混在同一个计数里, 且 `sign_flip` 恒 False
    —— 因为两者 `net` 是同一个数, 符号不可能变(`net_identical`)。

    返回 status=CLASS_METHOD 且把「符号不变」的原因写成 NOT_APPLICABLE, 免得下游把
    `sign_flip=False` 读成「测了没翻」。
    """
    if naive_t is None or nw_t is None:
        return {"status": ZERO_NO_NET_FIELD, "significance_flip": None,
                "sign_flip": None, "reason": "缺 naive/NW t"}
    return {
        "status": CLASS_METHOD,
        "significance_flip": bool((abs(float(naive_t)) >= T_SIG) != (abs(float(nw_t)) >= T_SIG)),
        "sign_flip": False,
        "sign_flip_status": NOT_APPLICABLE,
        "reason": "方法变化(naive→NW); net 同源 ⇒ 符号翻转数学不可能",
    }


def flag_suffix(bc: dict | None) -> str:
    """`_flag()` 尾部标记: 有翻转才显示, 且标出是否够格人审重点。

    零对象/未测一律**不显示**(不制造「看了没有」的假象); 只有真的翻转才出标记。
    """
    if not bc:
        return ""
    out = []
    if bc.get("sign_flip"):
        out.append("B(人审重点)" if bc.get("b_review_worthy") else "B(仅记录)")
    if bc.get("significance_flip"):
        out.append("C(人审重点)" if bc.get("c_review_worthy") else "C(仅记录)")
    return ("  " + " ".join(out)) if out else ""
