"""维修方案领域服务。

管理维修方案的制定、执行和效果评估，与历史案例相似度引擎集成实现智能推荐。
维修方案关联故障记录，包含维修步骤、备件清单和工时预估。

诊断确认后会把结论回写到本模块的待审清单：按原诊断编号幂等登记或更新方案，
并依据同一故障的已确认测量计算采用依据与实际建议。本次只有唯一工位，
低速测量支持先检查轴承、高速测量支持先检查联轴器，两项检查不能同时占用工位，
工位检查优先级（高速测量优先）会改变实际建议；仅凭单次测量不能批准更换部件。
"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService
from app.store import store

# 测量类型 -> 首项检查。两项检查争抢本次唯一工位时按列表倒序优先，
# 即高速测量（联轴器检查）优先占用工位，低速测量（轴承检查）留待复核。
MEASUREMENT_CHECKS: list[tuple[str, str]] = [("低速", "轴承检查"), ("高速", "联轴器检查")]
WORKSTATION = "本次唯一工位"
PENDING_STATUSES = ("草稿", "待审核", "待执行")


def confirmed_measurements(fault_id: str) -> list[dict[str, Any]]:
    """同一故障下已确认的测量（监测数据模块）。"""
    if not fault_id:
        return []
    return [
        row for row in store.rows("monitor")
        if str(row.get("关联故障编号") or "").strip() == fault_id
        and row.get("status") == "已确认"
        and str(row.get("监测指标") or "").strip()
    ]


def measurement_check(metric: str) -> str | None:
    for key, check in MEASUREMENT_CHECKS:
        if key in metric:
            return check
    return None


def prioritized_checks(measurements: list[dict[str, Any]]) -> list[str]:
    """按工位优先级排列检查项：高速测量（联轴器检查）优先占用本次唯一工位。"""
    checks: list[str] = []
    for row in measurements:
        check = measurement_check(str(row.get("监测指标") or ""))
        if check and check not in checks:
            checks.append(check)
    priority = {check: index for index, (_, check) in enumerate(MEASUREMENT_CHECKS)}
    checks.sort(key=lambda check: priority.get(check, len(priority)), reverse=True)
    return checks


def build_repair_advice(fault_id: str, conclusion: str = "") -> tuple[str, str, str]:
    """根据同一故障的已确认测量计算 (采用依据, 实际建议, 维修步骤)。

    采用的证据和另一份有效证据都随原号保存；只有一份有效测量时，
    实际建议只能先排一项检查，不能直接批准更换部件。
    """
    measurements = confirmed_measurements(fault_id)
    evidence_items = [f"{row.get('监测指标')}(已确认)" for row in measurements]
    if conclusion:
        evidence_items.append(f"诊断结论:{conclusion}")
    evidence = "；".join(evidence_items) if evidence_items else "暂无已确认测量"

    checks = prioritized_checks(measurements)
    if not measurements:
        advice = "暂无已确认测量支撑，两项检查均留待复核，先安排一次复测"
        steps = "安排复测→补录测量→复核后确定首项检查"
    elif len(checks) < 2:
        first = checks[0] if checks else "复测"
        advice = (f"首项检查：{first}（占用{WORKSTATION}）；另一项检查留待复核，"
                  f"仅凭单次测量不能批准更换部件")
        steps = f"{first}→复核另一项检查→评估是否更换部件"
    else:
        first = checks[0]
        rest = "、".join(checks[1:])
        advice = (f"首项检查：{first}（按工位优先级占用{WORKSTATION}）；{rest}留待复核，"
                  f"也可将两项检查都留待复核并先安排一次复测；更换部件须两份已确认测量共同复核")
        steps = f"{first}→{rest}(留待复核)→复核后评估更换部件"
    return evidence, advice, steps


class RepairPlanService(BaseModuleService):
    MODULE = "repair_plan"
    ENTITY = "维修方案"
    LIST_FIELDS = ["关联故障", "原诊断编号", "维修内容", "维修步骤", "所需备件",
                   "采用依据", "实际建议", "预计工时", "实际工时", "维修人"]
    REQUIRED_FIELDS = ["关联故障", "维修内容"]
    STATUS_ORDER = ["草稿", "待审核", "待执行", "执行中", "已执行", "已验证"]
    ACTION_RULES = {"提交审核": "待审核", "批准执行": "待执行", "办理首项检查": "执行中",
                    "安排复测": "待执行", "开始维修": "执行中", "完成维修": "已执行",
                    "验证通过": "已验证", "拒绝方案": "草稿"}
    NEGATIVE_ACTIONS = ["拒绝方案"]
    FIELD_ALIASES = {"故障编号": "关联故障"}

    def get_plans_by_fault(self, fault_id: str) -> list[dict[str, Any]]:
        rows = store.rows(self.MODULE)
        return [r for r in rows if str(r.get("关联故障")) == fault_id]

    def get_pending_plans(self) -> list[dict[str, Any]]:
        rows = store.rows(self.MODULE)
        return [r for r in rows if r.get("status") in ("待审核", "待执行")]

    def get_executed_plans(self) -> list[dict[str, Any]]:
        rows = store.rows(self.MODULE)
        return [r for r in rows if r.get("status") in ("已执行", "已验证")]

    def calculate_total_hours(self, period: str | None = None) -> float:
        plans = self.get_executed_plans()
        return sum(float(p.get("实际工时", 0) or 0) for p in plans)

    @staticmethod
    def _needs_part_replacement(entry: dict[str, Any]) -> bool:
        return ("更换" in str(entry.get("维修内容") or "")
                or bool(str(entry.get("所需备件") or "").strip()))

    def _run_action(self, entry_id: int, action: str) -> tuple[dict[str, Any] | None, str]:
        if action == "批准执行":
            entry = store.find(self.MODULE, entry_id)
            if entry is not None and self._needs_part_replacement(entry):
                fault_id = str(entry.get("关联故障") or "").strip()
                if len(confirmed_measurements(fault_id)) < 2:
                    return None, "不能直接以单次测量批准更换部件，需两份已确认测量共同复核"
        return super()._run_action(entry_id, action)

    def sync_from_diagnosis(self, diag: dict[str, Any]) -> dict[str, Any] | None:
        """诊断实际确认后回写待审清单。

        按原诊断编号幂等：相同原请求只记一次，重复确认只更新同一条方案。
        无方案时登记一条待审核方案；已有待审方案时把采用依据与实际建议回写进去。
        """
        fault_id = str(diag.get("关联故障编号") or "").strip()
        diag_no = str(diag.get("诊断编号") or "").strip()
        conclusion = str(diag.get("诊断结论") or "").strip()
        if not fault_id and not diag_no:
            return None
        evidence, advice, steps = build_repair_advice(fault_id, conclusion)
        with store.edit(self.MODULE):
            rows = store.rows(self.MODULE)
            plan = None
            if diag_no:
                plan = next((r for r in rows if str(r.get("原诊断编号") or "") == diag_no), None)
            if plan is None and fault_id:
                plan = next((r for r in rows
                             if str(r.get("关联故障") or "") == fault_id
                             and r.get("status") in PENDING_STATUSES), None)
            if plan is None:
                plan = {
                    "id": max((int(r.get("id", 0)) for r in rows), default=0) + 1,
                    "status": "待审核", "pending": True, "abnormal": False,
                    "关联故障": fault_id, "原诊断编号": diag_no,
                    "维修内容": f"诊断确认：{conclusion}" if conclusion else "待制定",
                    "维修步骤": steps, "所需备件": "",
                    "预计工时": "", "实际工时": "", "维修人": "",
                }
                rows.append(plan)
            if diag_no:
                plan["原诊断编号"] = diag_no
            if fault_id:
                plan["关联故障"] = fault_id
            plan["采用依据"] = evidence
            plan["实际建议"] = advice
            if plan.get("status") == "草稿":
                plan["status"] = "待审核"
                plan["pending"] = True
            return dict(plan)

    def refresh_from_measurements(self, fault_id: str) -> int:
        """测量确认后按当前工位优先级刷新待审方案的采用依据与实际建议。"""
        if not fault_id:
            return 0
        diag_rows = store.rows("diag_log")
        refreshed = 0
        with store.edit(self.MODULE):
            for plan in store.rows(self.MODULE):
                if str(plan.get("关联故障") or "").strip() != fault_id:
                    continue
                if plan.get("status") not in PENDING_STATUSES:
                    continue
                conclusion = ""
                diag_no = str(plan.get("原诊断编号") or "").strip()
                if diag_no:
                    diag = next((r for r in diag_rows if str(r.get("诊断编号") or "") == diag_no), None)
                    conclusion = str(diag.get("诊断结论") or "") if diag else ""
                evidence, advice, steps = build_repair_advice(fault_id, conclusion)
                plan["采用依据"] = evidence
                plan["实际建议"] = advice
                if diag_no:
                    plan["维修步骤"] = steps
                refreshed += 1
        return refreshed

    def domain_snapshot(self) -> dict[str, Any]:
        base = super().domain_snapshot()
        base["pending"] = len(self.get_pending_plans())
        base["executed"] = len(self.get_executed_plans())
        base["total_repair_hours"] = round(self.calculate_total_hours(), 1)
        return base
