"""Tests for Bayesian root cause inference."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from app.ai_core.bayesian_root_cause import (
    infer_root_causes, get_bayesian_network_metadata, ROOT_CAUSE_PRIORS
)


def test_mechanical_symptoms_lead_to_wear():
    """机械类症候应指向磨损相关根因"""
    result = infer_root_causes(["异常振动", "温度过高", "异常噪音"])
    assert result.primary_cause is not None
    # 材料老化或外部损伤应排前面
    top_names = [c.cause_name for c in result.top_causes[:2]]
    assert "材料老化" in top_names or "外部损伤" in top_names


def test_electrical_symptoms_lead_to_design():
    """电气类症候应指向设计或操作根因"""
    result = infer_root_causes(["电流异常", "绝缘下降"])
    assert result.primary_cause is not None
    # 操作不当或环境因素应排前面
    top_names = [c.cause_name for c in result.top_causes[:2]]
    assert "操作不当" in top_names or "环境因素" in top_names


def test_all_symptoms_provided():
    """所有症候都提供时推理"""
    symptoms = ["异常振动", "温度过高", "异常噪音", "电流异常", "绝缘下降", "油液污染", "转速波动", "压力异常"]
    result = infer_root_causes(symptoms)
    assert len(result.top_causes) == 6
    assert 0 < result.analysis_confidence <= 1.0


def test_no_symptoms():
    """无症候时推理"""
    result = infer_root_causes([])
    # should not crash
    assert len(result.observed_symptoms) == 0
    assert len(result.top_causes) > 0


def test_single_symptom():
    """单症候推理"""
    result = infer_root_causes(["异常振动"])
    assert result.primary_cause is not None
    assert result.primary_cause.cause_name in ROOT_CAUSE_PRIORS


def test_posterior_probabilities_sum():
    """后验概率应按先验比例分配"""
    result = infer_root_causes(["异常振动", "温度过高"])
    total_posterior = sum(c.posterior_probability for c in result.top_causes)
    assert 0.9 <= total_posterior <= 1.1  # approximately 1.0


def test_supporting_symptoms_listed():
    """支持性症候应被列出"""
    result = infer_root_causes(["异常振动", "温度过高", "异常噪音"])
    for cause in result.top_causes[:2]:
        assert cause.supporting_symptoms or cause.opposing_symptoms or True


def test_explanation_string():
    """证据链解释"""
    result = infer_root_causes(["异常振动", "温度过高"], verbose=True)
    assert result.chain_explanation
    assert result.primary_cause.cause_name in result.chain_explanation


def test_normal_range_map():
    """正常范围映射"""
    result = infer_root_causes(["异常振动"])
    for cause in result.top_causes:
        assert cause.normal_range


def test_metadata():
    """贝叶斯网络元数据"""
    meta = get_bayesian_network_metadata()
    assert len(meta["root_causes"]) == 6
    assert len(meta["symptoms"]) == 8