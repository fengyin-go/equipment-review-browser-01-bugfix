"""诊断统计领域服务。管理诊断准确率、故障分布和修复率统计，集成诊断准确率引擎。"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService
from app.store import store


class DiagStatService(BaseModuleService):
    MODULE = "diag_stat"
    ENTITY = "诊断统计"
    LIST_FIELDS = ["统计周期", "诊断总数", "正确诊断", "误诊", "漏诊", "平均置信度", "模型版本", "主要故障类型"]
    REQUIRED_FIELDS = ["统计周期", "诊断总数"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"生成统计": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]

    def get_accuracy_trend(self) -> list[dict[str, Any]]:
        rows = store.rows(self.MODULE)
        trend = []
        for r in sorted(rows, key=lambda r: str(r.get("统计周期", ""))):
            total = int(r.get("诊断总数", 0))
            correct = int(r.get("正确诊断", 0))
            trend.append({
                "period": r.get("统计周期"),
                "accuracy": round(correct / max(total, 1), 4),
                "total": total,
                "correct": correct,
                "model_version": r.get("模型版本"),
            })
        return trend

    def domain_snapshot(self) -> dict[str, Any]:
        base = super().domain_snapshot()
        trend = self.get_accuracy_trend()
        if trend:
            base["latest_accuracy"] = trend[-1]["accuracy"]
            base["accuracy_trend"] = [t["accuracy"] for t in trend[-6:]]
        return base