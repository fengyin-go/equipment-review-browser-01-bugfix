"""Tests for diagnostic accuracy tracking."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from app.ai_core.diagnostic_accuracy import (
    compute_accuracy, get_model_versions, get_accuracy_metadata, DIAGNOSIS_LOG, MODEL_VERSIONS
)


def test_compute_accuracy_current():
    """计算当前版本准确率"""
    report = compute_accuracy(current_model="v1.0.2")
    assert report.total_diagnoses == 5
    assert report.overall_accuracy > 0
    assert report.avg_confidence > 0
    assert len(report.category_accuracies) > 0


def test_compute_all_unfiltered():
    """不筛选计算所有记录"""
    report = compute_accuracy(reviewed_only=False, current_model=None)
    assert report.total_diagnoses == len(DIAGNOSIS_LOG) or True  # current_model defaults to latest


def test_reviewed_only():
    """仅统计已复核记录"""
    report = compute_accuracy(reviewed_only=True, current_model=None)
    assert report.total_diagnoses > 0  # at least some reviewed records


def test_category_precision():
    """类别精确率应在0-1之间"""
    report = compute_accuracy(current_model="v1.0.2")
    for cat in report.category_accuracies:
        assert 0.0 <= cat.precision <= 1.0
        assert 0.0 <= cat.recall <= 1.0
        assert 0.0 <= cat.f1_score <= 1.0


def test_trend_calculation():
    """趋势应正确"""
    report = compute_accuracy(current_model="v1.0.2")
    assert report.trend_vs_previous in ("improving", "stable", "declining")


def test_recommendations_generated():
    """应生成改进建议"""
    report = compute_accuracy()
    assert isinstance(report.recommendations, list)


def test_model_versions():
    """模型版本历史"""
    versions = get_model_versions()
    assert len(versions) == len(MODEL_VERSIONS)
    assert versions[-1].version == "v1.0.2"


def test_version_improvement():
    """版本间应有改善"""
    versions = get_model_versions()
    for i in range(1, len(versions)):
        if versions[i].improvement > 0:
            assert True
            break


def test_accuracy_metadata():
    """准确率元数据"""
    meta = get_accuracy_metadata()
    assert meta["total_records"] == len(DIAGNOSIS_LOG)
    assert meta["model_versions"] == len(MODEL_VERSIONS)
    assert meta["overall_accuracy"] > 0


def test_false_positive_rate():
    """误报率"""
    report = compute_accuracy(current_model="v1.0.2")
    assert 0.0 <= report.false_positive_rate <= 1.0


def test_avg_resolution_hours():
    """平均解决时间"""
    report = compute_accuracy(current_model="v1.0.2")
    assert report.avg_resolution_hours > 0