"""AI 诊断推理 API 路由。

提供六个核心 AI 能力的 HTTP 接口：
- POST /api/ai/diagnose       症候→故障推理
- POST /api/ai/anomaly-detect 监测数据异常检测
- POST /api/ai/root-cause     贝叶斯网络根因推理
- POST /api/ai/case-match     历史案例相似度匹配
- POST /api/ai/spare-predict  备件需求预测
- GET  /api/ai/accuracy-report 诊断准确率统计
- GET  /api/ai/metadata       AI引擎元数据
"""
from fastapi import APIRouter

from app.schemas import (
    AnomalyDetectionPayload,
    CaseMatchPayload,
    RootCausePayload,
    SparePredictPayload,
    SymptomDiagnosisPayload,
)
from app.ai_core.diagnosis_engine import (
    diagnose_symptom,
    get_decision_tree_metadata,
)
from app.ai_core.anomaly_detector import (
    MonitorRecord,
    detect_anomalies,
    get_metric_baselines,
)
from app.ai_core.bayesian_root_cause import (
    infer_root_causes,
    get_bayesian_network_metadata,
)
from app.ai_core.case_similarity import (
    find_similar_cases,
    get_case_library_metadata,
)
from app.ai_core.spare_predictor import (
    predict_spare_demand,
    get_low_stock_alerts,
    get_spare_metadata,
)
from app.ai_core.diagnostic_accuracy import (
    compute_accuracy,
    get_model_versions,
    get_accuracy_metadata,
)

router = APIRouter(prefix="/api/ai", tags=["AI 诊断推理"])


@router.post("/diagnose")
def ai_diagnose(payload: SymptomDiagnosisPayload):
    """根据症候数据推理故障类别。
    
    输入：设备症候数据（故障大类、部件、运行参数等）
    输出：诊断结论、置信度、决策路径和备选故障
    """
    data = payload.model_dump(exclude_none=True)
    result = diagnose_symptom(data)
    return {
        "diagnosis": result.diagnosis,
        "fault_code": result.fault_code,
        "confidence": result.confidence,
        "decision_path": result.decision_path,
        "rule_matches": result.rule_matches,
        "alternative_diagnoses": result.alternative_diagnoses,
        "requires_manual_review": result.requires_manual_review,
        "review_reason": result.review_reason,
    }


@router.post("/anomaly-detect")
def ai_anomaly_detect(payload: AnomalyDetectionPayload):
    """对监测时间序列执行滑动窗口异常检测。
    
    输入：设备编号、监测指标、时间序列数值
    输出：异常点列表、偏差程度、趋势评分
    """
    timestamps = payload.timestamps or [f"t{i}" for i in range(len(payload.values))]
    records = [
        MonitorRecord(
            timestamp=timestamps[i] if i < len(timestamps) else f"t{i}",
            device_id=payload.device_id,
            metric=payload.metric,
            value=v,
        )
        for i, v in enumerate(payload.values)
    ]
    result = detect_anomalies(
        records,
        window_size=payload.window_size,
        threshold_multiplier=payload.threshold_multiplier,
    )
    if not result:
        return {"error": "无有效监测数据"}
    return {
        "metric": result.metric,
        "device_id": result.device_id,
        "total_points": result.total_points,
        "anomaly_points": result.anomaly_points,
        "anomaly_count": len(result.anomaly_points),
        "anomaly_rate": result.anomaly_rate,
        "trend_score": result.trend_score,
        "baseline_mean": result.baseline_mean,
        "baseline_std": result.baseline_std,
        "summary": result.summary,
    }


@router.post("/root-cause")
def ai_root_cause(payload: RootCausePayload):
    """基于贝叶斯网络推理故障根因。
    
    输入：观察到的症候列表
    输出：根因后验概率排序、证据链解释
    """
    result = infer_root_causes(payload.symptoms)
    return {
        "primary_cause": {
            "name": result.primary_cause.cause_name,
            "code": result.primary_cause.cause_code,
            "probability": result.primary_cause.posterior_probability,
            "likelihood_ratio": result.primary_cause.likelihood_ratio,
            "supporting_symptoms": result.primary_cause.supporting_symptoms,
            "opposing_symptoms": result.primary_cause.opposing_symptoms,
            "normal_range": result.primary_cause.normal_range,
        } if result.primary_cause else None,
        "all_causes": [
            {
                "name": c.cause_name,
                "code": c.cause_code,
                "posterior": c.posterior_probability,
                "prior": c.prior_probability,
                "supporting": c.supporting_symptoms,
                "opposing": c.opposing_symptoms,
            }
            for c in result.top_causes
        ],
        "observed_symptoms": result.observed_symptoms,
        "unobserved_symptoms": result.unobserved_symptoms,
        "confidence": result.analysis_confidence,
        "explanation": result.chain_explanation,
    }


@router.post("/case-match")
def ai_case_match(payload: CaseMatchPayload):
    """匹配历史案例并推荐维修方案。
    
    输入：当前故障特征数据
    输出：相似案例排序、聚合维修方案、备件清单
    """
    data = payload.model_dump(exclude_none=True)
    result = find_similar_cases(data)
    return {
        "matches": [
            {
                "diagnosis": m.case.diagnosis,
                "fault_code": m.case.fault_code,
                "device_model": m.case.device_model,
                "similarity": m.similarity,
                "repair_steps": m.case.repair_steps,
                "spare_parts": m.case.spare_parts,
                "repair_hours": m.case.repair_hours,
                "match_reasons": m.match_reasons,
            }
            for m in result.match_results
        ],
        "recommended_plan": result.top_recommendation.diagnosis if result.top_recommendation else None,
        "aggregated_steps": result.aggregated_steps,
        "aggregated_parts": result.aggregated_parts,
        "estimated_hours": result.estimated_hours,
        "confidence": result.confidence,
        "summary": result.summary,
    }


@router.get("/spare-predict")
def ai_spare_predict(part_id: str | None = None):
    """预测备件需求。
    
    输入：可选备件编号
    输出：各备件的需求预测、库存状态、采购建议
    """
    results = predict_spare_demand(part_id)
    return {
        "predictions": [
            {
                "part_id": r.part_id,
                "part_name": r.part_name,
                "current_stock": r.current_stock,
                "predicted_demand": r.predicted_demand,
                "safety_stock": r.safety_stock,
                "recommended_order": r.recommended_order,
                "stock_status": r.stock_status,
                "trend": r.trend,
                "avg_monthly": r.avg_monthly_consumption,
                "days_until_empty": r.days_until_empty,
                "cost_estimate": r.cost_estimate,
            }
            for r in results
        ],
        "alerts": get_low_stock_alerts(),
    }


@router.get("/accuracy-report")
def ai_accuracy_report(reviewed_only: bool = True, model_version: str | None = None):
    """生成诊断准确率统计报告。
    
    输入：可选过滤条件
    输出：准确率分析、类别分布、趋势和建议
    """
    report = compute_accuracy(reviewed_only=reviewed_only, current_model=model_version)
    return {
        "total_diagnoses": report.total_diagnoses,
        "correct_diagnoses": report.correct_diagnoses,
        "overall_accuracy": report.overall_accuracy,
        "avg_confidence": report.avg_confidence,
        "category_accuracies": [
            {
                "category": c.category,
                "total": c.total,
                "correct": c.correct,
                "precision": c.precision,
                "recall": c.recall,
                "f1_score": c.f1_score,
            }
            for c in report.category_accuracies
        ],
        "false_positive_rate": report.false_positive_rate,
        "avg_resolution_hours": report.avg_resolution_hours,
        "model_version": report.model_version,
        "trend": report.trend_vs_previous,
        "recommendations": report.recommendations,
    }


@router.get("/model-versions")
def ai_model_versions():
    """查询AI模型版本演变历史"""
    versions = get_model_versions()
    return {
        "versions": [
            {
                "version": v.version,
                "released_at": v.released_at,
                "changes": v.change_summary,
                "accuracy": v.accuracy,
                "samples": v.total_samples,
                "improvement": v.improvement,
            }
            for v in versions
        ],
    }


@router.get("/metadata")
def ai_metadata():
    """返回所有AI引擎的元数据"""
    return {
        "diagnosis_engine": get_decision_tree_metadata(),
        "anomaly_detector": {
            "metrics": list(get_metric_baselines().keys()),
        },
        "bayesian_network": get_bayesian_network_metadata(),
        "case_library": get_case_library_metadata(),
        "spare_predictor": get_spare_metadata(),
        "accuracy_tracker": get_accuracy_metadata(),
    }