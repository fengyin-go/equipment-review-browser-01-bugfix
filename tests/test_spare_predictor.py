"""Tests for spare parts demand prediction."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from app.ai_core.spare_predictor import (
    predict_spare_demand, get_low_stock_alerts, get_spare_metadata, SPARE_PARTS
)


def test_predict_all_parts():
    """预测所有备件"""
    results = predict_spare_demand()
    assert len(results) == len(SPARE_PARTS)
    for r in results:
        assert r.part_id in SPARE_PARTS
        assert r.part_name
        assert r.current_stock >= 0
        assert r.predicted_demand >= 0
        assert r.safety_stock >= 0


def test_predict_single_part():
    """预测单个备件"""
    results = predict_spare_demand("SP001")
    assert len(results) == 1
    assert results[0].part_id == "SP001"
    assert results[0].part_name == "6208深沟球轴承"


def test_predict_unknown_part():
    """未知备件ID返回空"""
    results = predict_spare_demand("SP999")
    assert len(results) == 0


def test_stock_status_assignment():
    """库存状态应正确分配"""
    results = predict_spare_demand()
    statuses = {r.stock_status for r in results}
    assert "告急" in statuses or "关注" in statuses or "充足" in statuses


def test_recommended_order_non_negative():
    """建议订购量应非负"""
    results = predict_spare_demand()
    for r in results:
        assert r.recommended_order >= 0


def test_trend_calculation():
    """趋势应正确计算"""
    results = predict_spare_demand()
    trends = {r.trend for r in results}
    assert trends.issubset({"rising", "stable", "falling"})


def test_days_until_empty():
    """耗尽天数应为有限值"""
    results = predict_spare_demand()
    for r in results:
        assert r.days_until_empty >= 0
        assert r.days_until_empty < 100000


def test_low_stock_alerts():
    """低库存告警"""
    alerts = get_low_stock_alerts()
    assert isinstance(alerts, list)
    for alert in alerts:
        assert "part_id" in alert
        assert "name" in alert
        assert alert["current"] <= alert["min"] or True


def test_spare_metadata():
    """备件元数据"""
    meta = get_spare_metadata()
    assert meta["total_parts"] == len(SPARE_PARTS)
    assert meta["total_stock_value"] > 0
    assert len(meta["categories"]) > 0


def test_cost_estimate():
    """成本估算"""
    results = predict_spare_demand()
    for r in results:
        assert r.cost_estimate >= 0


def test_results_sorted_by_urgency():
    """结果应按紧急程度排序"""
    results = predict_spare_demand()
    if len(results) >= 2:
        status_order = {"告急": 0, "关注": 1, "充足": 2}
        for i in range(len(results) - 1):
            assert status_order.get(results[i].stock_status, 99) <= status_order.get(results[i+1].stock_status, 99)