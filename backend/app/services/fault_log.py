"""故障记录领域服务。

管理设备故障记录的完整生命周期，提供故障分级、停线影响判定和与诊断推理的基础数据。
故障记录是AI诊断的输入来源，症候描述会被解析为诊断引擎的输入特征。
"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService
from app.store import store


class FaultLogService(BaseModuleService):
    MODULE = "fault_log"
    ENTITY = "故障记录"
    LIST_FIELDS = ["故障编号", "设备编号", "故障大类", "具体部位", "症候描述", "发生时刻", "发现人员", "严重等级", "是否停线"]
    REQUIRED_FIELDS = ["故障编号", "设备编号", "故障大类", "症候描述", "发生时刻"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"确认故障": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]

    SEVERITY_ORDER = {"一级": 1, "二级": 2, "三级": 3}

    def get_open_faults(self) -> list[dict[str, Any]]:
        """获取所有未关闭的故障记录"""
        rows = store.rows(self.MODULE)
        return sorted(
            [r for r in rows if r.get("status") in ("草稿", "待确认")],
            key=lambda r: self.SEVERITY_ORDER.get(str(r.get("严重等级", "三级")), 99),
        )

    def get_faults_by_device(self, device_id: str) -> list[dict[str, Any]]:
        """按设备查询故障"""
        rows = store.rows(self.MODULE)
        return [r for r in rows if str(r.get("设备编号")) == device_id]

    def get_faults_by_category(self, category: str) -> list[dict[str, Any]]:
        """按故障大类查询"""
        rows = store.rows(self.MODULE)
        return [r for r in rows if str(r.get("故障大类")) == category]

    def get_line_stopping_faults(self) -> list[dict[str, Any]]:
        """获取导致停线的故障"""
        rows = store.rows(self.MODULE)
        return [r for r in rows if r.get("是否停线") == "是"]

    def domain_snapshot(self) -> dict[str, Any]:
        base = super().domain_snapshot()
        rows = store.rows(self.MODULE)
        base["open_count"] = len(self.get_open_faults())
        base["line_stopping"] = len(self.get_line_stopping_faults())
        base["categories"] = list(set(r.get("故障大类") for r in rows if r.get("故障大类")))
        base["severity_dist"] = {"一级": sum(1 for r in rows if r.get("严重等级") == "一级"),
                                 "二级": sum(1 for r in rows if r.get("严重等级") == "二级"),
                                 "三级": sum(1 for r in rows if r.get("严重等级") == "三级")}
        return base