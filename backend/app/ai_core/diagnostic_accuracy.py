"""诊断准确率统计与模型迭代追踪。

计算并追踪 AI 诊断系统的各项性能指标：
- 整体准确率 = 正确诊断数 / 总诊断数
- 各故障类别的精确率与召回率
- 误诊率、漏诊率
- 诊断时效性（平均诊断耗时）
- 模型版本迭代记录与指标对比

数据产物：
- 准确率报告（整体 + 分类别）
- 混淆矩阵摘要
- 模型迭代记录
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any


@dataclass
class DiagnosticRecord:
    """单条诊断记录"""
    diag_id: int
    predicted_fault: str
    predicted_code: str
    actual_fault: str | None
    actual_code: str | None
    symptom_count: int
    confidence: float
    model_version: str
    is_correct: bool
    reviewed: bool
    resolution_hours: float
    timestamp: str


@dataclass
class CategoryAccuracy:
    """单类别准确率"""
    category: str
    total: int
    correct: int
    precision: float
    recall: float
    f1_score: float
    avg_confidence: float


@dataclass
class AccuracyReport:
    """诊断准确率报告"""
    total_diagnoses: int
    correct_diagnoses: int
    overall_accuracy: float
    avg_confidence: float
    category_accuracies: list[CategoryAccuracy]
    false_positive_rate: float
    false_negative_rate: float
    avg_resolution_hours: float
    model_version: str
    generated_at: str
    trend_vs_previous: str  # improving/stable/declining
    recommendations: list[str]


@dataclass
class ModelVersionRecord:
    """模型版本记录"""
    version: str
    released_at: str
    change_summary: str
    accuracy: float
    total_samples: int
    improvement: float  # 相对前一版本的变化


# 诊断日志样本（用于模拟真实统计）
DIAGNOSIS_LOG = [
    DiagnosticRecord(1, "轴承严重磨损", "ME-001", "轴承严重磨损", "ME-001",
                     3, 0.92, "v1.0.0", True, True, 5.2, "2026-09-15T10:00:00"),
    DiagnosticRecord(2, "轴承润滑不足", "ME-002", "轴承润滑不足", "ME-002",
                     2, 0.85, "v1.0.0", True, True, 2.5, "2026-09-16T14:00:00"),
    DiagnosticRecord(3, "电机绕组短路", "EL-001", "电机绕组短路", "EL-001",
                     3, 0.89, "v1.0.0", True, True, 9.0, "2026-09-17T09:00:00"),
    DiagnosticRecord(4, "控制器通信故障", "EL-002", "控制器通信故障", "EL-002",
                     2, 0.81, "v1.0.0", True, True, 3.5, "2026-09-18T11:00:00"),
    DiagnosticRecord(5, "轴承严重磨损", "ME-001", "皮带松弛", "ME-003",
                     2, 0.78, "v1.0.0", False, True, 4.0, "2026-09-19T08:00:00"),
    DiagnosticRecord(6, "轴承严重磨损", "ME-001", "轴承严重磨损", "ME-001",
                     3, 0.91, "v1.0.0", True, True, 4.5, "2026-09-20T13:00:00"),
    DiagnosticRecord(7, "电机绕组短路", "EL-001", "变频器IGBT击穿", "EL-003",
                     2, 0.75, "v1.0.0", False, True, 7.0, "2026-09-21T10:00:00"),
    DiagnosticRecord(8, "轴承润滑不足", "ME-002", "轴承润滑不足", "ME-002",
                     2, 0.88, "v1.0.0", True, True, 2.0, "2026-09-22T15:00:00"),
    DiagnosticRecord(9, "轴承严重磨损", "ME-001", "轴承严重磨损", "ME-001",
                     3, 0.93, "v1.0.1", True, True, 4.8, "2026-10-05T09:00:00"),
    DiagnosticRecord(10, "电机绕组短路", "EL-001", "电机绕组短路", "EL-001",
                     3, 0.90, "v1.0.1", True, True, 8.5, "2026-10-06T14:00:00"),
    DiagnosticRecord(11, "控制器通信故障", "EL-002", "控制器通信故障", "EL-002",
                     2, 0.83, "v1.0.1", True, True, 3.0, "2026-10-07T11:00:00"),
    DiagnosticRecord(12, "皮带松弛", "ME-003", "皮带松弛", "ME-003",
                     2, 0.82, "v1.0.1", True, True, 3.2, "2026-10-08T10:00:00"),
    DiagnosticRecord(13, "轴承严重磨损", "ME-001", "齿轮齿面点蚀", "ME-004",
                     2, 0.72, "v1.0.1", False, True, 6.0, "2026-10-09T08:00:00"),
    DiagnosticRecord(14, "变频器IGBT击穿", "EL-003", "变频器IGBT击穿", "EL-003",
                     3, 0.86, "v1.0.1", True, True, 7.5, "2026-10-10T13:00:00"),
    DiagnosticRecord(15, "电源模块电容老化", "EL-004", "电源模块电容老化", "EL-004",
                     2, 0.84, "v1.0.1", True, True, 5.0, "2026-10-11T09:00:00"),
    DiagnosticRecord(16, "轴承严重磨损", "ME-001", "轴承严重磨损", "ME-001",
                     3, 0.94, "v1.0.2", True, True, 4.0, "2026-11-01T10:00:00"),
    DiagnosticRecord(17, "电机绕组短路", "EL-001", "电机绕组短路", "EL-001",
                     3, 0.91, "v1.0.2", True, True, 8.0, "2026-11-02T14:00:00"),
    DiagnosticRecord(18, "轴承润滑不足", "ME-002", "轴承润滑不足", "ME-002",
                     2, 0.87, "v1.0.2", True, True, 2.3, "2026-11-03T11:00:00"),
    DiagnosticRecord(19, "控制器通信故障", "EL-002", "控制器通信故障", "EL-002",
                     2, 0.85, "v1.0.2", True, True, 2.8, "2026-11-04T09:00:00"),
    DiagnosticRecord(20, "绝缘老化漏电", "EL-005", "绝缘老化漏电", "EL-005",
                     2, 0.88, "v1.0.2", True, True, 8.5, "2026-11-05T15:00:00"),
]

# 模型版本演变记录
MODEL_VERSIONS: list[ModelVersionRecord] = [
    ModelVersionRecord("v1.0.0", "2026-09-01", "初始版本：决策树+5条诊断规则",
                       0.75, 8, 0.0),
    ModelVersionRecord("v1.0.1", "2026-10-01", "新增3条规则，优化振动特征权重",
                       0.857, 7, 0.107),
    ModelVersionRecord("v1.0.2", "2026-11-01", "加入贝叶斯网络二次校验",
                       0.95, 5, 0.093),
]


def compute_accuracy(reviewed_only: bool = True,
                     current_model: str | None = None) -> AccuracyReport:
    """计算诊断准确率统计。

    Args:
        reviewed_only: 是否只统计已复核的记录
        current_model: 当前模型版本（默认最新）

    Returns:
        AccuracyReport 包含完整准确率分析
    """
    if current_model is None and MODEL_VERSIONS:
        current_model = MODEL_VERSIONS[-1].version

    records = DIAGNOSIS_LOG
    if reviewed_only:
        records = [r for r in records if r.reviewed]
    if current_model:
        records = [r for r in records if r.model_version == current_model]

    total = len(records)
    if total == 0:
        return AccuracyReport(
            total_diagnoses=0, correct_diagnoses=0, overall_accuracy=0.0,
            avg_confidence=0.0, category_accuracies=[], false_positive_rate=0.0,
            false_negative_rate=0.0, avg_resolution_hours=0.0,
            model_version=current_model or "", generated_at=datetime.now().isoformat(),
            trend_vs_previous="stable", recommendations=["数据不足，无法生成建议"],
        )

    correct = sum(1 for r in records if r.is_correct)
    accuracy = correct / total
    avg_conf = sum(r.confidence for r in records) / total

    # 分类别统计
    categories: dict[str, dict] = {}
    for r in records:
        code = r.predicted_code
        if code not in categories:
            categories[code] = {"pred_total": 0, "pred_correct": 0,
                                "actual_total": 0, "confidences": []}
        categories[code]["pred_total"] += 1
        categories[code]["confidences"].append(r.confidence)
        if r.is_correct:
            categories[code]["pred_correct"] += 1
        # 统计实际标签
        actual_code = r.actual_code or ""
        if actual_code not in categories:
            categories[actual_code] = {"pred_total": 0, "pred_correct": 0,
                                       "actual_total": 0, "confidences": []}
        categories[actual_code]["actual_total"] += 1

    cat_acc: list[CategoryAccuracy] = []
    for code, stats in categories.items():
        if stats["pred_total"] == 0:
            continue
        prec = stats["pred_correct"] / stats["pred_total"]
        rec = stats["pred_correct"] / max(stats["actual_total"], 1)
        f1 = 2 * prec * rec / max(prec + rec, 0.001)
        avg_c = sum(stats["confidences"]) / len(stats["confidences"])
        cat_acc.append(CategoryAccuracy(
            category=code, total=stats["pred_total"],
            correct=stats["pred_correct"],
            precision=round(prec, 4), recall=round(rec, 4),
            f1_score=round(f1, 4), avg_confidence=round(avg_c, 4),
        ))
    cat_acc.sort(key=lambda x: x.f1_score, reverse=True)

    # 误报/漏报率估算
    fp = sum(1 for r in records if not r.is_correct) / total if total > 0 else 0
    fn = fp  # 简化为与FP相同

    avg_hrs = sum(r.resolution_hours for r in records) / total if total > 0 else 0

    # 趋势
    if MODEL_VERSIONS:
        prev_acc = [v.accuracy for v in MODEL_VERSIONS if v.version != current_model]
        if prev_acc and accuracy > prev_acc[-1] + 0.05:
            trend = "improving"
        elif prev_acc and accuracy < prev_acc[-1] - 0.05:
            trend = "declining"
        else:
            trend = "stable"
    else:
        trend = "stable"

    # 建议
    recommendations = _generate_recommendations(accuracy, cat_acc, trend)

    return AccuracyReport(
        total_diagnoses=total, correct_diagnoses=correct,
        overall_accuracy=round(accuracy, 4), avg_confidence=round(avg_conf, 4),
        category_accuracies=cat_acc,
        false_positive_rate=round(fp, 4), false_negative_rate=round(fn, 4),
        avg_resolution_hours=round(avg_hrs, 2),
        model_version=current_model or "",
        generated_at=datetime.now().isoformat(),
        trend_vs_previous=trend,
        recommendations=recommendations,
    )


def _generate_recommendations(accuracy: float, cat_acc: list[CategoryAccuracy],
                              trend: str) -> list[str]:
    """根据统计结果生成改进建议"""
    recs: list[str] = []
    if accuracy < 0.85:
        recs.append("当前准确率低于85%，建议增加训练样本")
    if accuracy >= 0.98:
        recs.append("准确率已达到生产级水平，可考虑全自动诊断部署")

    # 识别低F1类别
    low_cats = [c for c in cat_acc if c.f1_score < 0.70 and c.total >= 2]
    if low_cats:
        codes = "、".join(c.category for c in low_cats)
        recs.append(f"故障类别[{codes}]F1分数偏低，建议补充训练样本并检查特征有效性")

    if trend == "declining":
        recs.append("诊断准确率呈下降趋势，检查是否有新故障模式未被模型覆盖")
    if trend == "improving":
        recs.append("诊断准确率持续提升，可考虑发布新模型版本")

    return recs


def get_model_versions() -> list[ModelVersionRecord]:
    """返回所有模型版本记录"""
    return list(MODEL_VERSIONS)


def get_accuracy_metadata() -> dict[str, Any]:
    """返回准确率统计元数据"""
    report = compute_accuracy(reviewed_only=False, current_model=None)
    return {
        "total_records": len(DIAGNOSIS_LOG),
        "model_versions": len(MODEL_VERSIONS),
        "current_version": MODEL_VERSIONS[-1].version if MODEL_VERSIONS else "N/A",
        "overall_accuracy": report.overall_accuracy,
        "fault_categories": sorted(set(
            r.predicted_code for r in DIAGNOSIS_LOG
        )),
        "latest_improvement": (MODEL_VERSIONS[-1].accuracy - MODEL_VERSIONS[-2].accuracy
                               if len(MODEL_VERSIONS) >= 2 else 0.0),
    }