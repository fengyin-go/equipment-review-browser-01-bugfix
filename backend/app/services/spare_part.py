"""备件管理领域服务。

管理设备维修所需备件的库存、采购和消耗追踪。
集成备件需求预测引擎，提供库存告急预警和采购建议。
"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService
from app.store import store


class SparePartService(BaseModuleService):
    MODULE = "spare_part"
    ENTITY = "备件"
    LIST_FIELDS = ["备件编号", "备件名称", "规格型号", "适用设备", "当前库存", "安全库存", "单位", "单价", "供应商", "采购周期"]
    REQUIRED_FIELDS = ["备件编号", "备件名称", "当前库存"]
    STATUS_ORDER = ["正常", "低库存", "告急", "缺货"]
    ACTION_RULES = {"补充库存": "正常", "标记低库存": "低库存", "告急通知": "告急", "标记缺货": "缺货"}
    NEGATIVE_ACTIONS = ["标记低库存", "告急通知", "标记缺货"]

    def get_low_stock_parts(self) -> list[dict[str, Any]]:
        rows = store.rows(self.MODULE)
        return [r for r in rows if r.get("status") in ("低库存", "告急", "缺货")]

    def get_parts_by_device(self, device_model: str) -> list[dict[str, Any]]:
        rows = store.rows(self.MODULE)
        return [r for r in rows if device_model in str(r.get("适用设备", ""))]

    def calculate_inventory_value(self) -> float:
        rows = store.rows(self.MODULE)
        return sum(
            int(r.get("当前库存", 0)) * float(r.get("单价", 0)) for r in rows
        )

    def check_reorder(self) -> list[dict[str, Any]]:
        rows = store.rows(self.MODULE)
        reorder: list[dict[str, Any]] = []
        for r in rows:
            current = int(r.get("当前库存", 0))
            safe = int(r.get("安全库存", 9999))
            if current <= safe:
                reorder.append({
                    "part_id": r.get("备件编号"),
                    "name": r.get("备件名称"),
                    "current": current,
                    "safety": safe,
                    "gap": safe - current,
                    "supplier": r.get("供应商"),
                    "lead_time": r.get("采购周期"),
                })
        return reorder

    def domain_snapshot(self) -> dict[str, Any]:
        base = super().domain_snapshot()
        base["low_stock"] = len(self.get_low_stock_parts())
        base["reorder_count"] = len(self.check_reorder())
        base["total_value"] = round(self.calculate_inventory_value(), 2)
        return base