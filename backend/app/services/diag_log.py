"""诊断记录领域服务。

管理AI诊断结果的记录和复核流程，关联故障记录与AI推理引擎输出。
提供诊断复核工作流：AI初诊 → 人工复核确认/修正 → 记录入训练样本。

「执行诊断」会读取关联故障记录的症候数据，调用决策树引擎生成诊断结论、
置信度、决策路径和候选方案；「确认诊断」把实际确认的结果按原诊断编号
回写到维修方案待审清单。相同原请求（同一诊断编号或同一关联故障）只记一次。
"""
from __future__ import annotations

import re
from typing import Any

from app.ai_core.diagnosis_engine import diagnose_symptom
from app.services.base import BaseModuleService
from app.store import store

CURRENT_MODEL_VERSION = "v1.0.2"

# 症候描述里的数值提取：同一指标出现多次时取峰值（故障复现时的最严重点）。
_METRIC_PATTERNS: list[tuple[str, str]] = [
    ("vibration", r"振动[^\d]{0,8}(\d+(?:\.\d+)?)"),
    ("temperature", r"温度[^\d]{0,8}(\d+(?:\.\d+)?)"),
    ("current_deviation", r"电流[^\d]{0,8}(\d+(?:\.\d+)?)"),
    ("noise_db", r"噪音[^\d]{0,8}(\d+(?:\.\d+)?)"),
    ("pressure_mpa", r"压力[^\d]{0,8}(\d+(?:\.\d+)?)"),
]


def _parse_symptom_metrics(text: str) -> dict[str, float]:
    data: dict[str, float] = {}
    for field, pattern in _METRIC_PATTERNS:
        matches = re.findall(pattern, text)
        if matches:
            data[field] = max(float(match) for match in matches)
    return data


class DiagLogService(BaseModuleService):
    MODULE = "diag_log"
    ENTITY = "诊断记录"
    LIST_FIELDS = ["诊断编号", "关联故障编号", "诊断结论", "故障编码", "置信度",
                   "决策路径", "候选方案", "AI模型版本", "复核人员", "复核结果"]
    REQUIRED_FIELDS = ["诊断编号", "关联故障编号", "诊断结论"]
    STATUS_ORDER = ["草稿", "AI初诊", "待复核", "已确认", "已撤回"]
    ACTION_RULES = {"执行诊断": "AI初诊", "AI推理": "AI初诊", "提交复核": "待复核",
                    "确认诊断": "已确认", "修正诊断": "已确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录", "修正诊断"]
    FIELD_ALIASES = {"故障编号": "关联故障编号"}

    def _create_entry(self, values: dict[str, Any]) -> tuple[dict[str, Any] | None, list[str]]:
        values = self._canonical_values(values)
        diag_no = str(values.get("诊断编号") or "").strip()
        fault_no = str(values.get("关联故障编号") or "").strip()
        # 相同原请求只记一次：同一诊断编号或同一关联故障的登记直接返回已有记录。
        for row in store.rows(self.MODULE):
            if diag_no and str(row.get("诊断编号") or "") == diag_no:
                return row, []
            if (fault_no and str(row.get("关联故障编号") or "") == fault_no
                    and row.get("status") != "已撤回"):
                return row, []
        return super()._create_entry(values)

    def run_action(self, entry_id: int, action: str) -> tuple[dict[str, Any] | None, str]:
        entry, message = super().run_action(entry_id, action)
        # 诊断实际确认后，把结果回写到维修方案待审清单（在诊断事务之外单独提交）。
        if entry is not None and action in ("确认诊断", "修正诊断") and entry.get("status") == "已确认":
            from app.services.repair_plan import RepairPlanService
            RepairPlanService().sync_from_diagnosis(entry)
        return entry, message

    def _run_action(self, entry_id: int, action: str) -> tuple[dict[str, Any] | None, str]:
        if action in ("执行诊断", "AI推理"):
            entry = store.find(self.MODULE, entry_id)
            if entry is None:
                return None, f"{self.ENTITY} {entry_id} 不存在或已归档"
            self._perform_diagnosis(entry)
        return super()._run_action(entry_id, action)

    def _perform_diagnosis(self, entry: dict[str, Any]) -> None:
        """按关联故障的症候数据执行实际诊断，把结论与候选方案写回记录。"""
        fault_no = str(entry.get("关联故障编号") or "").strip()
        fault = next(
            (row for row in store.rows("fault_log")
             if str(row.get("故障编号") or "") == fault_no),
            None,
        )
        data: dict[str, Any] = {}
        if fault:
            if fault.get("故障大类"):
                data["fault_category"] = fault["故障大类"]
            component = str(fault.get("具体部位") or "")
            if component:
                data["component"] = component
            for key in ("电机", "变频器", "电源"):
                if key in component:
                    data["sub_system"] = key
            data.update(_parse_symptom_metrics(str(fault.get("症候描述") or "")))
        result = diagnose_symptom(data)
        entry["诊断结论"] = result.diagnosis
        entry["故障编码"] = result.fault_code
        entry["置信度"] = result.confidence
        entry["决策路径"] = "→".join(result.decision_path)
        entry["AI模型版本"] = CURRENT_MODEL_VERSION
        entry["候选方案"] = "；".join(
            f"{alt['diagnosis']}({alt['fault_code']})" for alt in result.alternative_diagnoses
        ) or "无"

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
