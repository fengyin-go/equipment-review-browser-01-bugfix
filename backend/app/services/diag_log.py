"""诊断记录领域服务。

管理AI诊断结果的记录和复核流程，关联故障记录与AI推理引擎输出。
提供诊断复核工作流：AI初诊 → 人工复核确认/修正 → 记录入训练样本。
"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService
from app.store import store


class DiagLogService(BaseModuleService):
    MODULE = "diag_log"
    ENTITY = "诊断记录"
    LIST_FIELDS = ["诊断编号", "关联故障编号", "诊断结论", "故障编码", "置信度", "决策路径", "AI模型版本", "复核人员", "复核结果"]
    REQUIRED_FIELDS = ["诊断编号", "关联故障编号", "诊断结论"]
    STATUS_ORDER = ["草稿", "AI初诊", "待复核", "已确认", "已撤回"]
    ACTION_RULES = {"AI推理": "AI初诊", "提交复核": "待复核", "确认诊断": "已确认", "修正诊断": "已确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录", "修正诊断"]

    def get_diagnosis_by_fault(self, fault_id: str) -> list[dict[str, Any]]:
        rows = store.rows(self.MODULE)
        return [r for r in rows if str(r.get("关联故障编号")) == fault_id]

    def get_unreviewed(self) -> list[dict[str, Any]]:
        rows = store.rows(self.MODULE)
        return [r for r in rows if r.get("status") in ("AI初诊", "待复核")]

    def get_low_confidence(self, threshold: float = 0.80) -> list[dict[str, Any]]:
        rows = store.rows(self.MODULE)
        return [r for r in rows if float(r.get("置信度", 1.0)) < threshold]

    def domain_snapshot(self) -> dict[str, Any]:
        base = super().domain_snapshot()
        base["unreviewed"] = len(self.get_unreviewed())
        base["low_confidence"] = len(self.get_low_confidence())
        confs = [float(r.get("置信度", 0)) for r in store.rows(self.MODULE) if r.get("置信度")]
        base["avg_confidence"] = round(sum(confs) / len(confs), 3) if confs else 0
        return base