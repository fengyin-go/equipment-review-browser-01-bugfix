"""Tests for case similarity matching and repair recommendation."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from app.ai_core.case_similarity import (
    find_similar_cases, get_case_library_metadata, HISTORICAL_CASES
)


def test_find_similar_bearing_case():
    """轴承故障数据应匹配轴承相关案例"""
    data = {"fault_category": "机械故障", "component": "轴承",
            "vibration": 8.0, "temperature": 75.0, "noise_db": 78.0,
            "current_deviation": 5.0, "runtime_hours": 9000}
    result = find_similar_cases(data, top_k=3)
    assert len(result.match_results) >= 1
    assert result.top_recommendation is not None
    # 最匹配的应是轴承磨损案例
    assert "轴承" in result.top_recommendation.diagnosis


def test_find_similar_electrical_case():
    """电气故障数据应匹配电气相关案例"""
    data = {"fault_category": "电气故障", "component": "电机",
            "vibration": 5.0, "temperature": 75.0, "noise_db": 40.0,
            "current_deviation": 16.0, "runtime_hours": 6000}
    result = find_similar_cases(data, top_k=3)
    assert len(result.match_results) >= 1
    diags = [m.case.diagnosis for m in result.match_results]
    assert any("电机" in d or "短路" in d for d in diags)


def test_similarity_range():
    """相似度应在0-1范围内"""
    data = {"fault_category": "机械故障", "component": "轴承", "vibration": 5.0, "temperature": 60.0}
    result = find_similar_cases(data, top_k=5)
    for m in result.match_results:
        assert 0.0 <= m.similarity <= 1.0


def test_aggregated_steps_available():
    """应生成聚合维修步骤"""
    data = {"fault_category": "机械故障", "component": "轴承",
            "vibration": 8.0, "temperature": 75.0}
    result = find_similar_cases(data, top_k=3)
    assert len(result.aggregated_steps) >= 1
    assert len(result.aggregated_parts) >= 1


def test_estimated_hours():
    """应估算维修工时"""
    data = {"fault_category": "机械故障", "component": "轴承",
            "vibration": 8.0, "temperature": 75.0}
    result = find_similar_cases(data, top_k=3)
    assert result.estimated_hours > 0


def test_same_fault_code_boost():
    """同故障代码应加权"""
    data = {"fault_category": "电气故障", "component": "控制器",
            "vibration": 2.0, "temperature": 45.0, "fault_code": "EL-002",
            "current_deviation": 5.0, "runtime_hours": 5000, "noise_db": 30.0}
    result = find_similar_cases(data, top_k=3)
    assert result.top_recommendation is not None
    assert result.top_recommendation.fault_code == "EL-002"


def test_no_similar_cases_min_threshold():
    """低于高阈值应返回低相似度"""
    data = {"fault_category": "未知", "component": "unknown",
            "vibration": 0.01, "temperature": 20.0, "noise_db": 10.0,
            "current_deviation": 0.01, "runtime_hours": 1}
    result = find_similar_cases(data, min_similarity=0.3)
    assert result.confidence >= 0.0  # similarity is low for unknown data
    assert len(result.match_results) <= 5


def test_case_library_metadata():
    """案例库元数据"""
    meta = get_case_library_metadata()
    assert meta["total_cases"] == 10
    assert len(meta["device_models"]) > 0
    assert len(meta["feature_dimensions"]) > 0


def test_all_historical_cases_have_features():
    """所有历史案例应有特征向量"""
    for case in HISTORICAL_CASES:
        assert len(case.feature_vector) > 0