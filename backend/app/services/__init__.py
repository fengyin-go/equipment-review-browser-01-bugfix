"""领域服务注册表：通用资源路由按模块 key 分派到独立业务服务。"""
from __future__ import annotations

from app.services.base import BaseModuleService
from app.services.device import DeviceService
from app.services.symptom_dict import SymptomDictService
from app.services.diag_rule import DiagRuleService
from app.services.fault_log import FaultLogService
from app.services.diag_log import DiagLogService
from app.services.diag_batch import DiagBatchService
from app.services.repair_plan import RepairPlanService
from app.services.spare_part import SparePartService
from app.services.root_cause import RootCauseService
from app.services.diag_stat import DiagStatService
from app.services.monitor import MonitorService
from app.services.alert_rule import AlertRuleService
from app.services.archive4 import Archive4Service
from app.services.notify_tmpl4 import NotifyTmpl4Service
from app.services.perm_cfg4 import PermCfg4Service
from app.services.dd_op_log import DdOpLogService
from app.services.rule_ver4 import RuleVer4Service
from app.services.release_ok import ReleaseOkService

SERVICES: dict[str, BaseModuleService] = {
    "device": DeviceService(),
    "symptom_dict": SymptomDictService(),
    "diag_rule": DiagRuleService(),
    "fault_log": FaultLogService(),
    "diag_log": DiagLogService(),
    "diag_batch": DiagBatchService(),
    "repair_plan": RepairPlanService(),
    "spare_part": SparePartService(),
    "root_cause": RootCauseService(),
    "diag_stat": DiagStatService(),
    "monitor": MonitorService(),
    "alert_rule": AlertRuleService(),
    "archive4": Archive4Service(),
    "notify_tmpl4": NotifyTmpl4Service(),
    "perm_cfg4": PermCfg4Service(),
    "dd_op_log": DdOpLogService(),
    "rule_ver4": RuleVer4Service(),
    "release_ok": ReleaseOkService(),
}


def service_for(module: str) -> BaseModuleService | None:
    return SERVICES.get(module)
