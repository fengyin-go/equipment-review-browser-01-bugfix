"""监测数据领域服务。

管理设备运行参数的实时监测数据，支持异常检测触发和趋势分析。
集成滑动窗口异常检测引擎。
"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService
from app.store import store
from app.ai_core.anomaly_detector import MonitorRecord, detect_anomalies, METRIC_BASELINE


class MonitorService(BaseModuleService):
    MODULE = "monitor"
    ENTITY = "监测数据"
    LIST_FIELDS = ["设备编号", "监测指标", "当前数值", "单位", "采集时间", "阈值上限", "趋势", "关联故障编号"]
    REQUIRED_FIELDS = ["设备编号", "监测指标", "当前数值"]
    STATUS_ORDER = ["正常", "关注", "预警", "告警", "已恢复", "已确认"]
    ACTION_RULES = {"确认正常": "正常", "标记关注": "关注", "触发预警": "预警", "升级告警": "告警",
                    "确认恢复": "已恢复", "确认测量": "已确认"}
    NEGATIVE_ACTIONS = ["触发预警", "升级告警"]

    def run_action(self, entry_id: int, action: str) -> tuple[dict[str, Any] | None, str]:
        entry, message = super().run_action(entry_id, action)
        # 测量确认后，按最新有效依据刷新关联故障的待审维修方案（另起事务）。
        if entry is not None and action == "确认测量":
            fault_id = str(entry.get("关联故障编号") or "").strip()
            if fault_id:
                from app.services.repair_plan import RepairPlanService
                RepairPlanService().refresh_from_measurements(fault_id)
        return entry, message

    def check_thresholds(self) -> list[dict[str, Any]]:
        rows = store.rows(self.MODULE)
        alerts = []
        for r in rows:
            metric = str(r.get("监测指标", ""))
            value = float(r.get("当前数值", 0))
            baseline = METRIC_BASELINE.get(metric, {})
            if "max_threshold" in baseline and value > baseline["max_threshold"]:
                alerts.append({"device_id": r.get("设备编号"), "metric": metric,
                               "current": value, "threshold": baseline["max_threshold"], "direction": "上限越界"})
            if "min_threshold" in baseline and value < baseline["min_threshold"]:
                alerts.append({"device_id": r.get("设备编号"), "metric": metric,
                               "current": value, "threshold": baseline["min_threshold"], "direction": "下限越界"})
        return alerts

    def domain_snapshot(self) -> dict[str, Any]:
        base = super().domain_snapshot()
        rows = store.rows(self.MODULE)
        base["alert_count"] = sum(1 for r in rows if r.get("status") in ("预警", "告警"))
        base["metrics"] = list(set(r.get("监测指标") for r in rows if r.get("监测指标")))
        return base