"""监测数据滑动窗口异常检测器。

使用滑动窗口统计特性（均值、标准差）与动态阈值结合，
检测设备监测时间序列中的异常点。

支持指标：
- 振动幅度 (mm/s)
- 温度 (℃)
- 电流偏差 (%)
- 噪音 (dB)
- 转速波动
- 油液颗粒数

数据产物：
- 异常点列表（时间戳、指标、偏差倍数）
- 窗口统计汇总
- 异常趋势评分
"""

from __future__ import annotations

from dataclasses import dataclass, field
from math import sqrt
from typing import Any


@dataclass
class MonitorRecord:
    """单条监测记录"""
    timestamp: str
    device_id: str
    metric: str
    value: float

    @staticmethod
    def from_dict(d: dict) -> "MonitorRecord":
        return MonitorRecord(
            timestamp=str(d.get("timestamp", d.get("采集时间", ""))),
            device_id=str(d.get("device_id", d.get("设备编号", ""))),
            metric=str(d.get("metric", d.get("监测指标", ""))),
            value=float(d.get("value", d.get("当前数值", 0))),
        )


@dataclass
class AnomalyResult:
    """异常检测结果"""
    metric: str
    device_id: str
    total_points: int
    anomaly_points: list[dict]
    window_size: int
    threshold_multiplier: float
    baseline_mean: float
    baseline_std: float
    anomaly_rate: float
    trend_score: int  # 1-10 趋势恶化评分
    summary: str


# 各监测指标的正常范围配置
METRIC_BASELINE = {
    "振动幅度": {"mean": 4.0, "std": 1.5, "unit": "mm/s", "max_threshold": 7.1},
    "温度": {"mean": 55.0, "std": 8.0, "unit": "℃", "max_threshold": 75.0},
    "电流偏差": {"mean": 3.0, "std": 2.0, "unit": "%", "max_threshold": 15.0},
    "噪音": {"mean": 65.0, "std": 8.0, "unit": "dB", "max_threshold": 85.0},
    "转速波动": {"mean": 15.0, "std": 10.0, "unit": "rpm", "max_threshold": 50.0},
    "油液颗粒": {"mean": 50.0, "std": 25.0, "unit": "个/mL", "max_threshold": 100.0},
    "绝缘电阻": {"mean": 5.0, "std": 2.0, "unit": "MΩ", "min_threshold": 1.0},
}


def detect_anomalies(
    records: list[MonitorRecord],
    window_size: int = 10,
    threshold_multiplier: float = 2.0,
) -> AnomalyResult | None:
    """使用滑动窗口检测异常。

    算法：计算当前窗口的均值和标准差，将超出均值±N倍标准差的数据点标记为异常。
    同时检查是否超过绝对最大阈值。

    Args:
        records: 监测记录列表（按时间排序）
        window_size: 滑动窗口大小，默认10
        threshold_multiplier: 阈值倍数（σ），默认2.0

    Returns:
        AnomalyResult 包含异常点列表和统计信息
    """
    if not records:
        return None

    metric = records[0].metric
    device_id = records[0].device_id
    baseline = METRIC_BASELINE.get(metric, {"mean": 50.0, "std": 20.0, "unit": ""})
    values = [r.value for r in records]
    n = len(values)

    all_anomalies: list[dict] = []

    for i in range(n):
        start = max(0, i - window_size + 1)
        window = values[start:i + 1]
        win_mean = sum(window) / len(window)
        win_std = _compute_std(window, win_mean)

        is_anomaly = False
        reason = ""

        # 统计异常：超出滑动窗口的 mean ± N*std
        upper_bound = win_mean + threshold_multiplier * max(win_std, baseline["std"] * 0.3)
        lower_bound = win_mean - threshold_multiplier * max(win_std, baseline["std"] * 0.3)
        if values[i] > upper_bound:
            is_anomaly = True
            reason = f"超出上界({upper_bound:.1f})"
        elif values[i] < lower_bound and "min_threshold" not in baseline:
            is_anomaly = True
            reason = f"低于下界({lower_bound:.1f})"

        # 绝对阈值异常
        if "max_threshold" in baseline and values[i] > baseline["max_threshold"]:
            is_anomaly = True
            reason = f"超绝对上限({baseline['max_threshold']})"
        if "min_threshold" in baseline and values[i] < baseline["min_threshold"]:
            is_anomaly = True
            reason = f"低于绝对下限({baseline['min_threshold']})"

        if is_anomaly:
            deviation = (values[i] - win_mean) / max(win_std, 0.001)
            all_anomalies.append({
                "index": i,
                "timestamp": records[i].timestamp,
                "value": values[i],
                "window_mean": round(win_mean, 2),
                "window_std": round(win_std, 2),
                "deviation_sigma": round(deviation, 2),
                "reason": reason,
            })

    # 计算趋势评分
    trend_score = _compute_trend_score(values)
    anomaly_rate = len(all_anomalies) / n if n > 0 else 0

    # 生成摘要
    sev = "严重" if anomaly_rate > 0.2 else ("关注" if anomaly_rate > 0.1 else "正常")
    summary = f"{metric}: {sev}异常(异常率{anomaly_rate:.0%},趋势评分{trend_score}/10)"

    return AnomalyResult(
        metric=metric,
        device_id=device_id,
        total_points=n,
        anomaly_points=all_anomalies,
        window_size=window_size,
        threshold_multiplier=threshold_multiplier,
        baseline_mean=baseline["mean"],
        baseline_std=baseline["std"],
        anomaly_rate=round(anomaly_rate, 4),
        trend_score=trend_score,
        summary=summary,
    )


def _compute_std(values: list[float], mean: float) -> float:
    """计算标准差"""
    if len(values) < 2:
        return 0.0
    variance = sum((v - mean) ** 2 for v in values) / (len(values) - 1)
    return sqrt(max(variance, 0))


def _compute_trend_score(values: list[float]) -> int:
    """计算趋势评分(1-10)，值越大表示恶化趋势越明显"""
    n = len(values)
    if n < 3:
        return 5

    # 简单线性回归趋势
    xs = list(range(n))
    mean_x = sum(xs) / n
    mean_y = sum(values) / n
    cov = sum((xs[i] - mean_x) * (values[i] - mean_y) for i in range(n))
    var_x = sum((x - mean_x) ** 2 for x in xs)
    slope = cov / max(var_x, 0.001)

    # 最近30%点的变化
    recent_n = max(3, n // 3)
    recent = values[-recent_n:]
    recent_change = (recent[-1] - recent[0]) / max(abs(recent[0]), 0.01)

    # 综合评分
    slope_score = min(5, max(0, int(slope * 5))) if slope > 0 else 0
    recent_score = min(5, max(0, int(recent_change * 5))) if recent_change > 0 else 0
    return slope_score + recent_score + 1  # 1-10


def batch_detect(
    devices_data: dict[str, list[MonitorRecord]],
    **kwargs,
) -> list[AnomalyResult]:
    """批量检测多设备的数据"""
    results: list[AnomalyResult] = []
    for device_id, records in devices_data.items():
        if records:
            result = detect_anomalies(records, **kwargs)
            if result:
                results.append(result)
    return results


def get_metric_baselines() -> dict[str, Any]:
    """返回各指标基线配置"""
    return METRIC_BASELINE