"""诊断批次领域服务。

管理批量诊断任务的创建、执行和进度追踪。
支持按设备范围创建诊断批次，自动调用AI推理引擎逐设备诊断。
"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService
from app.store import store


class DiagBatchService(BaseModuleService):
    MODULE = "diag_batch"
    ENTITY = "诊断批次"
    LIST_FIELDS = ["批次编号", "执行日期", "设备范围", "任务数量", "完成数量", "异常数量", "操作人"]
    REQUIRED_FIELDS = ["批次编号", "执行日期", "设备范围"]
    STATUS_ORDER = ["草稿", "已计划", "进行中", "已完成", "已审核"]
    ACTION_RULES = {"计划批次": "已计划", "启动批次": "进行中", "标记完成": "已完成", "审核通过": "已审核", "撤回记录": "草稿"}
    NEGATIVE_ACTIONS = ["撤回记录"]

    def get_in_progress(self) -> list[dict[str, Any]]:
        rows = store.rows(self.MODULE)
        return [r for r in rows if r.get("status") == "进行中"]

    def get_batch_progress(self, batch_id: int) -> dict[str, Any] | None:
        entry = store.find(self.MODULE, batch_id)
        if not entry:
            return None
        total = int(entry.get("任务数量", 0))
        done = int(entry.get("完成数量", 0))
        abnormal = int(entry.get("异常数量", 0))
        return {
            "batch_id": batch_id,
            "batch_code": entry.get("批次编号"),
            "total": total,
            "completed": done,
            "abnormal": abnormal,
            "progress_pct": round(done / max(total, 1) * 100, 1),
            "status": entry.get("status"),
        }

    def domain_snapshot(self) -> dict[str, Any]:
        base = super().domain_snapshot()
        rows = store.rows(self.MODULE)
        base["in_progress"] = len(self.get_in_progress())
        base["total_tasks"] = sum(int(r.get("任务数量", 0)) for r in rows)
        base["total_completed"] = sum(int(r.get("完成数量", 0)) for r in rows)
        return base