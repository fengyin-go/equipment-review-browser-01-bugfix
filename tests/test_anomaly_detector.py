"""Tests for anomaly detector: sliding window + threshold."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from app.ai_core.anomaly_detector import (
    detect_anomalies, MonitorRecord, METRIC_BASELINE, get_metric_baselines
)


def make_records(metric: str, values: list[float]) -> list[MonitorRecord]:
    return [MonitorRecord(timestamp=f"t{i}", device_id="DEV-001", metric=metric, value=v)
            for i, v in enumerate(values)]


def test_normal_data_no_anomaly():
    """正常数据：不应有异常"""
    records = make_records("振动幅度", [4.0, 4.2, 3.8, 4.1, 4.3, 4.0, 3.9, 4.1, 4.2, 4.0])
    result = detect_anomalies(records, window_size=5)
    assert result is not None
    assert result.anomaly_rate == 0.0
    assert len(result.anomaly_points) == 0


def test_single_spike_detected():
    """突增数据点应被检测"""
    values = [4.0, 4.1, 4.2, 3.9, 4.0, 8.5, 4.1, 4.0, 4.2, 3.8]
    records = make_records("振动幅度", values)
    result = detect_anomalies(records, window_size=5, threshold_multiplier=2.0)
    assert result is not None
    assert len(result.anomaly_points) >= 1
    # 索引5的值8.5应被检测
    spike_indices = [a["index"] for a in result.anomaly_points]
    assert 5 in spike_indices


def test_absolute_threshold_crossed():
    """超过绝对阈值应被检测"""
    records = make_records("温度", [50.0, 52.0, 55.0, 58.0, 60.0, 76.0, 62.0, 58.0])
    result = detect_anomalies(records, window_size=4)
    assert result is not None
    spike_indices = [a["index"] for a in result.anomaly_points]
    assert 5 in spike_indices  # 76.0 > 75.0 max_threshold


def test_empty_records():
    """空数据返回 None"""
    result = detect_anomalies([])
    assert result is None


def test_single_point():
    """单数据点不产生异常"""
    records = make_records("电流偏差", [3.0])
    result = detect_anomalies(records)
    assert result is not None
    assert len(result.anomaly_points) == 0


def test_metric_baselines_available():
    """所有基线指标都可用"""
    baselines = get_metric_baselines()
    assert "振动幅度" in baselines
    assert "温度" in baselines
    assert "电流偏差" in baselines
    assert baselines["振动幅度"]["max_threshold"] == 7.1


def test_min_threshold_detection():
    """低于最小阈值的检测（绝缘电阻）"""
    records = make_records("绝缘电阻", [5.0, 4.5, 4.0, 3.5, 3.0, 2.5, 0.8])
    result = detect_anomalies(records, window_size=5)
    assert result is not None
    spike_indices = [a["index"] for a in result.anomaly_points]
    assert 6 in spike_indices  # 0.8 < 1.0 min_threshold


def test_trend_score_rising():
    """上升趋势应得到较高趋势评分"""
    values = [3.0, 3.5, 4.0, 4.5, 5.0, 5.5, 6.0, 6.5, 7.0, 8.5]  # larger final value
    records = make_records("振动幅度", values)
    result = detect_anomalies(records)
    assert result is not None
    assert result.trend_score >= 3  # reasonable trend score


def test_anomaly_result_summary():
    """异常检测摘要"""
    records = make_records("温度", [50.0, 52.0, 78.0, 55.0, 53.0])
    result = detect_anomalies(records)
    assert result is not None
    assert "温度" in result.summary
    assert result.anomaly_rate > 0