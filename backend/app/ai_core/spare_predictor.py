"""备件需求时间序列预测。

基于历史消耗数据和故障预测，使用移动平均和季节性分解
预测未来周期的备件需求量。

算法：
1. 计算历史N周期的移动平均消耗
2. 估计周期性波动因子（季节性）
3. 预测下一周期需求量 = 趋势项 + 季节性项
4. 计算安全库存建议（覆盖预测上限）

数据产物：
- 各备件的预测需求量
- 安全库存建议量
- 消耗趋势分析
- 低库存预警
"""

from __future__ import annotations

from dataclasses import dataclass, field
from math import sqrt
from typing import Any


@dataclass
class SparePartProfile:
    """备件档案"""
    part_id: str
    part_name: str
    current_stock: int
    min_stock: int
    unit_price: float
    lead_time_days: int  # 采购前置时间
    category: str
    consumption_history: list[int]  # 过去N周期的消耗记录


@dataclass
class SparePrediction:
    """备件需求预测结果"""
    part_id: str
    part_name: str
    current_stock: int
    predicted_demand: int
    safety_stock: int
    recommended_order: int
    stock_status: str  # 充足/关注/告急
    confidence_interval: tuple[int, int]
    trend: str  # rising/stable/falling
    avg_monthly_consumption: float
    days_until_empty: int
    cost_estimate: float


# 已有备件的档案
SPARE_PARTS = {
    "SP001": SparePartProfile(
        part_id="SP001", part_name="6208深沟球轴承",
        current_stock=25, min_stock=10, unit_price=85.0, lead_time_days=7,
        category="轴承", consumption_history=[8, 6, 9, 7, 10, 11, 8, 6, 9, 10, 7, 8],
    ),
    "SP002": SparePartProfile(
        part_id="SP002", part_name="极压锂基脂2kg",
        current_stock=15, min_stock=5, unit_price=45.0, lead_time_days=3,
        category="润滑", consumption_history=[4, 3, 5, 4, 6, 3, 4, 5, 3, 4, 5, 4],
    ),
    "SP003": SparePartProfile(
        part_id="SP003", part_name="IGBT模块7MBR50SA120",
        current_stock=5, min_stock=3, unit_price=1200.0, lead_time_days=14,
        category="功率模块", consumption_history=[1, 0, 2, 1, 0, 1, 1, 0, 1, 2, 0, 1],
    ),
    "SP004": SparePartProfile(
        part_id="SP004", part_name="SPA2120V型带",
        current_stock=30, min_stock=10, unit_price=120.0, lead_time_days=5,
        category="传动带", consumption_history=[6, 5, 7, 8, 5, 6, 7, 6, 5, 7, 8, 6],
    ),
    "SP005": SparePartProfile(
        part_id="SP005", part_name="4700μF/63V电解电容",
        current_stock=8, min_stock=4, unit_price=35.0, lead_time_days=5,
        category="电子元件", consumption_history=[3, 2, 3, 4, 2, 3, 3, 2, 3, 4, 3, 3],
    ),
    "SP006": SparePartProfile(
        part_id="SP006", part_name="机械密封BIA-35",
        current_stock=12, min_stock=5, unit_price=280.0, lead_time_days=7,
        category="密封件", consumption_history=[3, 2, 4, 3, 2, 3, 3, 4, 2, 3, 3, 4],
    ),
    "SP007": SparePartProfile(
        part_id="SP007", part_name="F级绝缘漆3L",
        current_stock=6, min_stock=3, unit_price=150.0, lead_time_days=4,
        category="材料", consumption_history=[1, 2, 1, 1, 2, 1, 1, 2, 1, 1, 1, 2],
    ),
    "SP008": SparePartProfile(
        part_id="SP008", part_name="RS485通信模块",
        current_stock=4, min_stock=2, unit_price=450.0, lead_time_days=10,
        category="通信模块", consumption_history=[1, 0, 1, 0, 1, 0, 1, 0, 1, 0, 1, 0],
    ),
    "SP009": SparePartProfile(
        part_id="SP009", part_name="斜齿轮组M3Z24",
        current_stock=3, min_stock=2, unit_price=1800.0, lead_time_days=21,
        category="齿轮", consumption_history=[0, 1, 0, 1, 0, 0, 1, 0, 0, 1, 0, 0],
    ),
    "SP010": SparePartProfile(
        part_id="SP010", part_name="O型密封圈组",
        current_stock=50, min_stock=15, unit_price=8.0, lead_time_days=3,
        category="密封件", consumption_history=[10, 12, 8, 11, 9, 13, 10, 8, 11, 12, 9, 10],
    ),
    "SP011": SparePartProfile(
        part_id="SP011", part_name="导热硅脂100g",
        current_stock=20, min_stock=5, unit_price=25.0, lead_time_days=3,
        category="材料", consumption_history=[3, 4, 3, 5, 4, 3, 5, 3, 4, 5, 3, 4],
    ),
    "SP012": SparePartProfile(
        part_id="SP012", part_name="整流桥KBPC3510",
        current_stock=7, min_stock=3, unit_price=110.0, lead_time_days=5,
        category="电子元件", consumption_history=[2, 1, 2, 3, 1, 2, 2, 1, 2, 2, 3, 2],
    ),
}


def _moving_average(data: list[int], window: int = 3) -> float:
    """计算移动平均"""
    if not data:
        return 0.0
    w = min(window, len(data))
    return sum(data[-w:]) / w


def _seasonal_factor(history: list[int], period: int = 3) -> float:
    """估算季节性波动因子"""
    if len(history) < period * 2:
        return 1.0
    overall_avg = sum(history) / len(history)
    if overall_avg < 0.5:
        return 1.0
    # 取最近一个完整周期的平均值比值
    recent_period = history[-period:]
    period_avg = sum(recent_period) / period
    return period_avg / overall_avg


def _predict_demand(history: list[int], periods_ahead: int = 1,
                    window: int = 3, period: int = 3) -> tuple[int, tuple[int, int]]:
    """预测未来需求。

    Returns:
        (预测值, (下限, 上限))
    """
    if not history:
        return (0, (0, 0))
    ma = _moving_average(history, window)
    sf = _seasonal_factor(history, period)

    # 趋势斜率（最近window vs 前一window）
    if len(history) >= window * 2:
        recent_avg = sum(history[-window:]) / window
        prev_avg = sum(history[-(window * 2):-window]) / window if len(history) >= window * 2 else recent_avg
        trend = max(-ma * 0.3, min(ma * 0.3, recent_avg - prev_avg))
    else:
        trend = 0

    predicted = ma + trend
    predicted *= sf
    predicted = max(0, int(round(predicted)))

    # 置信区间
    if len(history) >= 2:
        diffs = [abs(history[i] - history[i - 1]) for i in range(1, len(history))]
        avg_diff = sum(diffs) / len(diffs)
        margin = int(max(1, avg_diff * 2))
    else:
        margin = max(1, predicted // 2)

    lower = max(0, predicted - margin)
    upper = predicted + margin
    return (predicted, (lower, upper))


def predict_spare_demand(part_id: str | None = None) -> list[SparePrediction]:
    """预测备件需求。

    Args:
        part_id: 可选，指定备件编号。为空则预测全部。

    Returns:
        预测结果列表
    """
    results: list[SparePrediction] = []
    if part_id:
        if part_id not in SPARE_PARTS:
            return results  # 未知备件ID，返回空列表
        profiles = [SPARE_PARTS[part_id]]
    else:
        profiles = list(SPARE_PARTS.values())

    for sp in profiles:
        demand, (lo, hi) = _predict_demand(sp.consumption_history)
        avg_consume = sum(sp.consumption_history[-3:]) / max(len(sp.consumption_history[-3:]), 1)

        # 安全库存 = 预测上界 × 补货窗口系数
        safety = int(hi * (1 + sp.lead_time_days / 30.0))

        # 建议订购量
        on_hand = sp.current_stock
        rec_order = max(0, safety - on_hand)

        # 库存状态判定
        if on_hand <= sp.min_stock:
            status = "告急"
        elif on_hand <= safety:
            status = "关注"
        else:
            status = "充足"

        # 耗尽天数
        days_empty = int(on_hand / max(avg_consume, 0.01) * 30)

        # 趋势判定
        trend = "stable"
        if len(sp.consumption_history) >= 4:
            recent = sp.consumption_history[-4:]
            if sum(recent[-2:]) > sum(recent[:2]) * 1.2:
                trend = "rising"
            elif sum(recent[-2:]) < sum(recent[:2]) * 0.8:
                trend = "falling"

        results.append(SparePrediction(
            part_id=sp.part_id, part_name=sp.part_name,
            current_stock=on_hand, predicted_demand=demand,
            safety_stock=safety, recommended_order=rec_order,
            stock_status=status, confidence_interval=(lo, hi),
            trend=trend, avg_monthly_consumption=round(avg_consume, 1),
            days_until_empty=days_empty,
            cost_estimate=round(rec_order * sp.unit_price, 2),
        ))

    # 按库存状态排序：告急在前
    status_order = {"告急": 0, "关注": 1, "充足": 2}
    results.sort(key=lambda x: status_order.get(x.stock_status, 99))
    return results


def get_low_stock_alerts() -> list[dict[str, Any]]:
    """返回库存告急的备件列表"""
    alerts: list[dict[str, Any]] = []
    for part_id, sp in SPARE_PARTS.items():
        if sp.current_stock <= sp.min_stock:
            alerts.append({
                "part_id": part_id, "name": sp.part_name,
                "current": sp.current_stock, "min": sp.min_stock,
                "urgency": "严重" if sp.current_stock == 0 else "警告",
                "lead_time_days": sp.lead_time_days,
            })
    return alerts


def get_spare_metadata() -> dict[str, Any]:
    """返回备件管理元数据"""
    return {
        "total_parts": len(SPARE_PARTS),
        "categories": sorted(set(sp.category for sp in SPARE_PARTS.values())),
        "total_stock_value": round(
            sum(sp.current_stock * sp.unit_price for sp in SPARE_PARTS.values()), 2),
        "low_stock_count": len(get_low_stock_alerts()),
    }