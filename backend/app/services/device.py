"""设备登记领域服务。

管理设备全生命周期登记信息，支持运行状态跟踪、保养维护提醒和设备健康评估。
与监测数据建立关联，从监测记录回查设备当前状态。
"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService
from app.store import store


class DeviceService(BaseModuleService):
    MODULE = "device"
    ENTITY = "设备"
    LIST_FIELDS = ["设备编号", "设备型号", "设备名称", "安装日期", "所属车间", "负责人", "运行时长", "上次保养"]
    REQUIRED_FIELDS = ["设备编号", "设备型号", "设备名称", "所属车间"]
    STATUS_ORDER = ["运行中", "关注运行", "计划停机", "停机维修", "报废"]
    ACTION_RULES = {"确认正常": "运行中", "标记关注": "关注运行", "计划停机": "计划停机",
                    "停机维修": "停机维修", "报废下线": "报废"}
    NEGATIVE_ACTIONS = ["停机维修", "报废下线"]

    def get_devices_by_workshop(self, workshop: str) -> list[dict[str, Any]]:
        """按车间查询设备"""
        rows = store.rows(self.MODULE)
        return [r for r in rows if str(r.get("所属车间")) == workshop]

    def get_abnormal_devices(self) -> list[dict[str, Any]]:
        """获取所有异常状态设备"""
        rows = store.rows(self.MODULE)
        return [r for r in rows if r.get("abnormal")]

    def check_maintenance_due(self, runtime_threshold: int = 3000) -> list[dict[str, Any]]:
        """检查应保养设备（距上次保养超过指定运行时间的设备）"""
        rows = store.rows(self.MODULE)
        due: list[dict[str, Any]] = []
        for r in rows:
            runtime_str = str(r.get("运行时长", "0h")).replace("h", "")
            try:
                runtime = int(runtime_str)
                if runtime > runtime_threshold:
                    due.append({
                        "device_id": r.get("设备编号"),
                        "device_name": r.get("设备名称"),
                        "runtime_hours": runtime,
                        "last_maintenance": r.get("上次保养"),
                        "status": r.get("status"),
                    })
            except (ValueError, TypeError):
                continue
        return due

    def domain_snapshot(self) -> dict[str, Any]:
        base = super().domain_snapshot()
        rows = store.rows(self.MODULE)
        workshops = set(r.get("所属车间") for r in rows if r.get("所属车间"))
        base["workshop_count"] = len(workshops)
        base["maintenance_due"] = len(self.check_maintenance_due())
        base["abnormal_devices"] = len(self.get_abnormal_devices())
        return base