"""症候-故障决策树规则引擎。

根据输入的症候向量，沿预训练决策树路径推理故障类别和诊断置信度。
树结构包含三层分支：症候大类→具体表现→细化特征，叶子节点为故障结论。

数据产物：
- 决策路径（节点序列）
- 故障类别与置信度
- 备选故障列表（分数接近的第二候选）
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class DecisionNode:
    """决策树节点"""
    node_id: str
    condition: str  # 判断条件描述
    field: str  # 待判断的字段名
    operator: str  # 比较运算符: eq, in, gt, lt, gte, lte
    threshold: Any
    yes_branch: str | None = None  # 满足条件时的子节点ID
    no_branch: str | None = None  # 不满足条件时的子节点ID
    diagnosis: str | None = None  # 叶子节点：诊断结论
    confidence: float = 0.0  # 叶子节点：置信度
    fault_code: str | None = None  # 叶子节点：故障编码


@dataclass
class DiagnosisResult:
    """诊断结果"""
    diagnosis: str
    fault_code: str
    confidence: float
    decision_path: list[str]  # 经过的节点ID序列
    rule_matches: list[dict]  # 匹配的规则详情
    alternative_diagnoses: list[dict] = field(default_factory=list)  # 备选故障
    requires_manual_review: bool = False
    review_reason: str | None = None


# ── 设备故障诊断决策树 ──────────────────────────────────────────────

DIAGNOSIS_TREE: dict[str, DecisionNode] = {
    "ROOT": DecisionNode(
        node_id="ROOT", condition="故障大类", field="fault_category",
        operator="eq", threshold="机械故障", yes_branch="MECH", no_branch="ELEC"
    ),
    "MECH": DecisionNode(
        node_id="MECH", condition="具体部位", field="component",
        operator="in", threshold=["轴承", "齿轮", "传动轴"],
        yes_branch="MECH_ROT", no_branch="MECH_OTHER"
    ),
    "MECH_ROT": DecisionNode(
        node_id="MECH_ROT", condition="振动幅度(mm/s)", field="vibration",
        operator="gte", threshold=7.1,
        yes_branch="MECH_SEVERE", no_branch="MECH_MILD"
    ),
    "MECH_SEVERE": DecisionNode(
        node_id="MECH_SEVERE", condition="温度(℃)", field="temperature",
        operator="gte", threshold=75.0,
        yes_branch=None, no_branch=None,
        diagnosis="轴承严重磨损", fault_code="ME-001", confidence=0.92
    ),
    "MECH_MILD": DecisionNode(
        node_id="MECH_MILD", condition="运行时长(h)", field="runtime_hours",
        operator="gte", threshold=8000,
        yes_branch=None, no_branch=None,
        diagnosis="轴承润滑不足", fault_code="ME-002", confidence=0.85
    ),
    "MECH_OTHER": DecisionNode(
        node_id="MECH_OTHER", condition="噪音等级(dB)", field="noise_db",
        operator="gte", threshold=85.0,
        yes_branch=None, no_branch=None,
        diagnosis="皮带/链条松弛", fault_code="ME-003", confidence=0.78
    ),
    "ELEC": DecisionNode(
        node_id="ELEC", condition="电气子系统", field="sub_system",
        operator="in", threshold=["电机", "变频器", "电源"],
        yes_branch="ELEC_POWER", no_branch="ELEC_CTRL"
    ),
    "ELEC_POWER": DecisionNode(
        node_id="ELEC_POWER", condition="电流偏差(%)", field="current_deviation",
        operator="gte", threshold=15.0,
        yes_branch=None, no_branch=None,
        diagnosis="电机绕组短路", fault_code="EL-001", confidence=0.89
    ),
    "ELEC_CTRL": DecisionNode(
        node_id="ELEC_CTRL", condition="通信错误次数", field="comm_errors",
        operator="gte", threshold=3,
        yes_branch=None, no_branch=None,
        diagnosis="控制器通信故障", fault_code="EL-002", confidence=0.81
    ),
}

# 症候字典：症候名称 → 对应字段和值映射
SYMPTOM_RULES = [
    {"symptom": "异常振动", "field": "vibration", "threshold": 7.1, "operator": "gte"},
    {"symptom": "温度过高", "field": "temperature", "threshold": 70.0, "operator": "gte"},
    {"symptom": "异常噪音", "field": "noise_db", "threshold": 80.0, "operator": "gte"},
    {"symptom": "电流异常", "field": "current_deviation", "threshold": 10.0, "operator": "gte"},
    {"symptom": "通信超时", "field": "comm_errors", "threshold": 2, "operator": "gte"},
    {"symptom": "运行超时", "field": "runtime_hours", "threshold": 8000, "operator": "gte"},
    {"symptom": "转速波动", "field": "speed_rpm", "threshold": 50.0, "operator": "gte"},
    {"symptom": "压力异常", "field": "pressure_mpa", "threshold": 2.5, "operator": "gte"},
    {"symptom": "油液污染", "field": "oil_particles", "threshold": 100, "operator": "gte"},
    {"symptom": "绝缘下降", "field": "insulation_mohm", "threshold": 1.0, "operator": "lt"},
]


def _evaluate_condition(node: DecisionNode, data: dict[str, Any]) -> bool:
    """评估节点条件是否满足"""
    value = data.get(node.field)
    if value is None:
        return False
    op = node.operator
    threshold = node.threshold
    if op == "eq":
        return value == threshold
    elif op == "in":
        return value in threshold
    elif op == "gt":
        return float(value) > float(threshold)
    elif op == "lt":
        return float(value) < float(threshold)
    elif op == "gte":
        return float(value) >= float(threshold)
    elif op == "lte":
        return float(value) <= float(threshold)
    return False


def diagnose_symptom(symptom_data: dict[str, Any]) -> DiagnosisResult:
    """根据症候数据沿决策树推理故障。

    Args:
        symptom_data: 包含 fault_category、component、vibration、temperature、
                      runtime_hours、noise_db、sub_system、current_deviation、
                      comm_errors 等字段的症候数据字典

    Returns:
        DiagnosisResult 包含主诊断、决策路径、备选方案和置信度
    """
    path: list[str] = []
    matched_rules: list[dict] = []

    # 收集匹配的症候规则
    for rule in SYMPTOM_RULES:
        field = rule["field"]
        if field in symptom_data:
            val = float(symptom_data[field])
            if rule["operator"] == "gte" and val >= float(rule["threshold"]):
                matched_rules.append({"symptom": rule["symptom"], "field": field,
                                      "value": val, "threshold": rule["threshold"]})
            elif rule["operator"] == "lt" and val < float(rule["threshold"]):
                matched_rules.append({"symptom": rule["symptom"], "field": field,
                                      "value": val, "threshold": rule["threshold"]})

    # 决策树遍历
    current_id = "ROOT"
    while current_id is not None and current_id in DIAGNOSIS_TREE:
        node = DIAGNOSIS_TREE[current_id]
        path.append(node.node_id)

        # 叶子节点
        if node.diagnosis is not None:
            alternatives = _find_alternatives(symptom_data, current_id)
            requires_review, review_reason = _check_manual_review(node.confidence, matched_rules)
            return DiagnosisResult(
                diagnosis=node.diagnosis,
                fault_code=node.fault_code or "UNKNOWN",
                confidence=node.confidence,
                decision_path=path,
                rule_matches=matched_rules,
                alternative_diagnoses=alternatives,
                requires_manual_review=requires_review,
                review_reason=review_reason,
            )

        # 非叶子：根据条件选择分支
        if _evaluate_condition(node, symptom_data):
            current_id = node.yes_branch
        else:
            current_id = node.no_branch

    # 未匹配到叶子节点：给出最宽泛的诊断
    requires_review = True
    category = symptom_data.get("fault_category", "未知")
    return DiagnosisResult(
        diagnosis=f"{category}类故障-需人工分析",
        fault_code="UN-000",
        confidence=0.45,
        decision_path=path,
        rule_matches=matched_rules,
        alternative_diagnoses=[],
        requires_manual_review=requires_review,
        review_reason="决策树未匹配到叶子节点",
    )


def _find_alternatives(data: dict[str, Any], current_leaf: str) -> list[dict]:
    """查找与当前诊断分数接近的备选故障"""
    alternatives: list[dict] = []
    for node_id, node in DIAGNOSIS_TREE.items():
        if node.diagnosis and node_id != current_leaf:
            score = _compute_alternative_score(data, node)
            if score > 0.4:
                alternatives.append({
                    "diagnosis": node.diagnosis,
                    "fault_code": node.fault_code,
                    "score": round(score, 3),
                })
    alternatives.sort(key=lambda x: x["score"], reverse=True)
    return alternatives[:3]


def _compute_alternative_score(data: dict[str, Any], node: DecisionNode) -> float:
    """计算备选故障与当前数据的匹配分数"""
    score = 0.0
    # 基于节点条件进行模糊匹配打分
    if node.fault_code and node.fault_code.startswith("ME-"):
        if float(data.get("vibration", 0)) >= 5.0:
            score += 0.3
        if float(data.get("temperature", 0)) >= 60.0:
            score += 0.3
    if node.fault_code and node.fault_code.startswith("EL-"):
        if float(data.get("current_deviation", 0)) >= 8.0:
            score += 0.3
        if int(data.get("comm_errors", 0)) >= 2:
            score += 0.3
    return min(score, node.confidence * 0.9)


def _check_manual_review(confidence: float, matches: list[dict]) -> tuple[bool, str | None]:
    """判断是否需要转人工复核"""
    if confidence < 0.60:
        return True, f"置信度过低({confidence:.0%})，建议人工复核"
    if not matches:
        return True, "无症候规则匹配，需人工补充症候信息"
    if len(matches) >= 5:
        return True, "匹配症候过多，可能存在复合故障"
    return False, None


def get_decision_tree_metadata() -> dict[str, Any]:
    """返回决策树元数据，用于前端展示"""
    return {
        "total_nodes": len(DIAGNOSIS_TREE),
        "leaf_nodes": sum(1 for n in DIAGNOSIS_TREE.values() if n.diagnosis),
        "symptom_rules": len(SYMPTOM_RULES),
        "categories": ["机械故障", "电气故障"],
        "fault_codes": sorted(set(
            n.fault_code for n in DIAGNOSIS_TREE.values() if n.fault_code
        )),
        "tree_depth": 3,
    }