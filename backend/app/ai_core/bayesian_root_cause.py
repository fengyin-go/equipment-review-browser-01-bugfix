"""贝叶斯网络故障根因推理引擎。

构建简化的两层贝叶斯网络：
- 父节点：故障根因（设计缺陷、材料老化、操作不当、环境因素、维护不足、外部损伤）
- 子节点：可观察症候（振动、温度、噪音、电流、绝缘、油液）

使用条件概率表(CPT)存储 P(症候|根因)，给定观察到的症候集合，
计算每个根因的后验概率 P(根因|症候)，按后验概率排序输出。

数据产物：
- 根因后验概率分布
- 最可能根因与其解释
- 证据链（哪些症候支持或不支持该根因）
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class RootCauseEvidence:
    """单个根因的证据"""
    cause_name: str
    cause_code: str
    posterior_probability: float
    prior_probability: float
    supporting_symptoms: list[str]  # 支持该根因的症候
    opposing_symptoms: list[str]    # 不支持该根因的症候
    likelihood_ratio: float
    normal_range: str


@dataclass
class RootCauseResult:
    """根因推理结果"""
    top_causes: list[RootCauseEvidence]
    observed_symptoms: list[str]
    unobserved_symptoms: list[str]
    analysis_confidence: float
    primary_cause: RootCauseEvidence | None
    chain_explanation: str


# 根因先验概率（基于行业统计）
ROOT_CAUSE_PRIORS = {
    "设计缺陷": 0.10,
    "材料老化": 0.25,
    "操作不当": 0.20,
    "环境因素": 0.15,
    "维护不足": 0.20,
    "外部损伤": 0.10,
}

ROOT_CAUSE_CODES = {
    "设计缺陷": "RC-001",
    "材料老化": "RC-002",
    "操作不当": "RC-003",
    "环境因素": "RC-004",
    "维护不足": "RC-005",
    "外部损伤": "RC-006",
}

# 条件概率表 P(症候|根因)
# 症候列表: 异常振动, 温度过高, 异常噪音, 电流异常, 绝缘下降, 油液污染, 转速波动, 压力异常
CPT: dict[str, dict[str, float]] = {
    "设计缺陷": {
        "异常振动": 0.40, "温度过高": 0.30, "异常噪音": 0.35,
        "电流异常": 0.25, "绝缘下降": 0.20, "油液污染": 0.05,
        "转速波动": 0.30, "压力异常": 0.20,
    },
    "材料老化": {
        "异常振动": 0.60, "温度过高": 0.45, "异常噪音": 0.50,
        "电流异常": 0.35, "绝缘下降": 0.50, "油液污染": 0.15,
        "转速波动": 0.20, "压力异常": 0.30,
    },
    "操作不当": {
        "异常振动": 0.30, "温度过高": 0.50, "异常噪音": 0.40,
        "电流异常": 0.45, "绝缘下降": 0.10, "油液污染": 0.10,
        "转速波动": 0.55, "压力异常": 0.50,
    },
    "环境因素": {
        "异常振动": 0.20, "温度过高": 0.55, "异常噪音": 0.25,
        "电流异常": 0.30, "绝缘下降": 0.55, "油液污染": 0.20,
        "转速波动": 0.15, "压力异常": 0.15,
    },
    "维护不足": {
        "异常振动": 0.55, "温度过高": 0.35, "异常噪音": 0.45,
        "电流异常": 0.20, "绝缘下降": 0.35, "油液污染": 0.40,
        "转速波动": 0.25, "压力异常": 0.25,
    },
    "外部损伤": {
        "异常振动": 0.70, "温度过高": 0.15, "异常噪音": 0.60,
        "电流异常": 0.25, "绝缘下降": 0.30, "油液污染": 0.10,
        "转速波动": 0.35, "压力异常": 0.40,
    },
}

# P(症候|非根因) — 简化假设为低概率
GENERAL_SYMPTOM_PROB = 0.05

ALL_SYMPTOMS = ["异常振动", "温度过高", "异常噪音", "电流异常",
                "绝缘下降", "油液污染", "转速波动", "压力异常"]

NORMAL_RANGE_MAP = {
    "设计缺陷": "产品生命周期内早期出现，通常与设计指标相关",
    "材料老化": "运行超过5年或超过设计寿命后逐步显现",
    "操作不当": "与操作规程偏离相关，具有偶发性特征",
    "环境因素": "与温湿度、粉尘、腐蚀性环境强相关",
    "维护不足": "维护周期间隔过长时逐步出现",
    "外部损伤": "突发性、常伴随外力事件",
}


def infer_root_causes(
    observed_symptoms: list[str],
    verbose: bool = True,
) -> RootCauseResult:
    """基于贝叶斯网络推理故障根因。

    P(根因|症候集) ∝ P(根因) * ∏ P(症候_i|根因) * ∏ (1 - P(症候_j|根因))
    其中症候_i ∈ 观察到的症候，症候_j ∈ 未观察到的症候。

    Args:
        observed_symptoms: 观察到的症候名称列表
        verbose: 是否生成详细解释

    Returns:
        RootCauseResult 包含根因排序、证据和支持信息
    """
    observed = set(observed_symptoms) & set(ALL_SYMPTOMS)
    unobserved = set(ALL_SYMPTOMS) - observed

    posteriors: dict[str, float] = {}
    evidence_map: dict[str, dict[str, Any]] = {}

    for cause, prior in ROOT_CAUSE_PRIORS.items():
        # 计算似然值
        cpt_row = CPT.get(cause, {})
        likelihood = 1.0

        # P(观察到的症候|根因)
        supporting: list[str] = []
        opposing: list[str] = []
        for sym in observed:
            p = cpt_row.get(sym, GENERAL_SYMPTOM_PROB)
            likelihood *= p
            if p > 0.30:
                supporting.append(sym)
            else:
                opposing.append(sym)

        # P(未观察到的症候|¬根因) 简化
        for sym in unobserved:
            p_missing = 1.0 - cpt_row.get(sym, GENERAL_SYMPTOM_PROB)
            likelihood *= max(p_missing, 0.01)

        posterior_unnorm = prior * likelihood
        posteriors[cause] = posterior_unnorm

        ev = {
            "cause_name": cause,
            "cause_code": ROOT_CAUSE_CODES.get(cause, "RC-000"),
            "prior_probability": prior,
            "likelihood": likelihood,
            "supporting": supporting,
            "opposing": opposing,
            "normal_range": NORMAL_RANGE_MAP.get(cause, ""),
        }
        evidence_map[cause] = ev

    # 归一化后验概率
    total = sum(posteriors.values())
    normalized = {c: v / max(total, 0.0001) for c, v in posteriors.items()}

    # 构建排序结果
    sorted_causes = sorted(normalized.items(), key=lambda x: x[1], reverse=True)
    top_evidence: list[RootCauseEvidence] = []
    for cause, prob in sorted_causes:
        ev = evidence_map[cause]
        top_evidence.append(RootCauseEvidence(
            cause_name=cause,
            cause_code=ev["cause_code"],
            posterior_probability=round(prob, 4),
            prior_probability=round(ev["prior_probability"], 4),
            supporting_symptoms=ev["supporting"],
            opposing_symptoms=ev["opposing"],
            likelihood_ratio=round(prob / max(ev["prior_probability"], 0.001), 2),
            normal_range=ev["normal_range"],
        ))

    # 主因
    primary = top_evidence[0] if top_evidence else None
    conf = top_evidence[0].posterior_probability if top_evidence else 0.0

    # 证据链解释
    explanation = ""
    if primary and verbose:
        parts = [f"最可能根因：{primary.cause_name}({primary.cause_code})，"
                 f"后验概率 {primary.posterior_probability:.1%}"]
        if primary.supporting_symptoms:
            parts.append(f"支持证据：{'、'.join(primary.supporting_symptoms)}")
        if primary.opposing_symptoms:
            parts.append(f"弱支持证据：{'、'.join(primary.opposing_symptoms)}")
        explanation = "；".join(parts)

    return RootCauseResult(
        top_causes=top_evidence,
        observed_symptoms=list(observed),
        unobserved_symptoms=list(unobserved),
        analysis_confidence=round(conf, 4),
        primary_cause=primary,
        chain_explanation=explanation,
    )


def get_bayesian_network_metadata() -> dict[str, Any]:
    """返回贝叶斯网络元数据"""
    return {
        "root_causes": list(ROOT_CAUSE_PRIORS.keys()),
        "symptoms": ALL_SYMPTOMS,
        "network_type": "两层贝叶斯网络",
        "cpt_size": f"{len(ROOT_CAUSE_PRIORS)}根因×{len(ALL_SYMPTOMS)}症候",
        "prior_source": "行业统计与专家经验",
    }