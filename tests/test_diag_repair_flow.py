"""诊断记录 ↔ 维修方案联动流程的回归测试。

覆盖任务修复点：
- 诊断记录按关联故障编号（及故障编号别名）筛选、故障编号不再缺失
- 执行诊断动作可用并生成实际结论与候选方案
- 相同原请求只记一次
- 诊断确认结果回写维修方案待审清单（按原诊断编号幂等）
- 测量确认后工位优先级改变实际建议，两份有效依据随原号保存
- 仅凭单次测量不能批准更换部件
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)

FAULT_A = "F-710"
FAULT_B = "F-711"


def _ensure_fault(fault_no, category, part, desc):
    existing = client.get("/api/fault_log", params={"故障编号": fault_no}).json()
    if existing["total"]:
        return existing["items"][0]
    res = client.post("/api/fault_log", json={"values": {
        "故障编号": fault_no, "设备编号": "DEV-CNC-001", "故障大类": category,
        "具体部位": part, "症候描述": desc, "发生时刻": "2026-12-09 10:00"}}).json()
    assert res["ok"], res
    return res["entry"]


def _ensure_diag(fault_no):
    found = client.get("/api/diag_log", params={"关联故障编号": fault_no}).json()
    if found["total"]:
        return found["items"][0]
    res = client.post("/api/diag_log", json={"values": {
        "诊断编号": f"DG-{fault_no}", "关联故障编号": fault_no, "诊断结论": "待诊断"}}).json()
    assert res["ok"], res
    return res["entry"]


def _ensure_measurement(fault_no, metric):
    found = client.get("/api/monitor", params={"关联故障编号": fault_no, "监测指标": metric}).json()
    for row in found["items"]:
        if row.get("监测指标") == metric and row.get("status") == "已确认":
            return row
    res = client.post("/api/monitor", json={"values": {
        "设备编号": "DEV-CNC-001", "监测指标": metric, "当前数值": "7.9",
        "关联故障编号": fault_no, "单位": "mm/s"}}).json()
    assert res["ok"], res
    entry = res["entry"]
    if entry["status"] != "已确认":
        res = client.post(f"/api/monitor/{entry['id']}/actions", json={"action": "确认测量"}).json()
        assert res["ok"], res
        entry = res["entry"]
    return entry


def test_diag_list_shows_fault_number():
    """故障编号不再显示成横线：关联故障编号与别名都有值"""
    data = client.get("/api/diag_log").json()
    assert data["total"] >= 3
    for item in data["items"]:
        assert item.get("关联故障编号")
        assert item.get("故障编号") == item["关联故障编号"]


def test_diag_filter_by_related_fault():
    """按关联故障编号查询只显示该故障对应的诊断记录"""
    data = client.get("/api/diag_log", params={"关联故障编号": "FL-20261003-003"}).json()
    assert data["total"] == 1
    assert data["items"][0]["关联故障编号"] == "FL-20261003-003"


def test_diag_filter_by_fault_alias():
    """故障编号别名筛选同样生效"""
    data = client.get("/api/diag_log", params={"故障编号": "FL-20261003-003"}).json()
    assert data["total"] == 1
    assert data["items"][0]["故障编号"] == "FL-20261003-003"


def test_run_diagnosis_action_accepted():
    """执行诊断不再被拒，且生成实际结论与候选方案"""
    _ensure_fault(FAULT_A, "机械故障", "轴承", "运行中振动由3.1升至7.9mm/s，温度升至76℃")
    entry = _ensure_diag(FAULT_A)
    res = client.post(f"/api/diag_log/{entry['id']}/actions", json={"action": "执行诊断"}).json()
    assert res["ok"], res
    assert res["entry"]["status"] == "AI初诊"
    assert "轴承" in res["entry"]["诊断结论"]
    assert res["entry"]["候选方案"]


def test_same_original_request_recorded_once():
    """相同原请求只记一次"""
    _ensure_fault(FAULT_A, "机械故障", "轴承", "运行中振动由3.1升至7.9mm/s，温度升至76℃")
    _ensure_diag(FAULT_A)
    res = client.post("/api/diag_log", json={"values": {
        "诊断编号": f"DG-{FAULT_A}", "关联故障编号": FAULT_A, "诊断结论": "待诊断"}}).json()
    assert res["ok"], res
    total = client.get("/api/diag_log", params={"关联故障编号": FAULT_A}).json()["total"]
    assert total == 1


def test_confirm_writes_back_to_pending_plans():
    """诊断实际确认的结果回写到维修方案待审清单，按原诊断编号可查"""
    _ensure_fault(FAULT_A, "机械故障", "轴承", "运行中振动由3.1升至7.9mm/s，温度升至76℃")
    _ensure_measurement(FAULT_A, "低速测量")
    entry = _ensure_diag(FAULT_A)
    client.post(f"/api/diag_log/{entry['id']}/actions", json={"action": "执行诊断"})
    res = client.post(f"/api/diag_log/{entry['id']}/actions", json={"action": "确认诊断"}).json()
    assert res["ok"], res
    plans = client.get("/api/repair_plan", params={"原诊断编号": f"DG-{FAULT_A}"}).json()
    assert plans["total"] == 1
    plan = plans["items"][0]
    assert plan["关联故障"] == FAULT_A
    assert plan["status"] in ("待审核", "待执行", "执行中")
    assert "低速测量" in plan["采用依据"]
    assert "首项检查" in plan["实际建议"] or "复测" in plan["实际建议"]
    # 重复确认不重复登记
    client.post(f"/api/diag_log/{entry['id']}/actions", json={"action": "确认诊断"})
    assert client.get("/api/repair_plan", params={"原诊断编号": f"DG-{FAULT_A}"}).json()["total"] == 1


def test_measurement_priority_changes_advice():
    """补录高速测量后，工位优先级改变实际建议，两份有效依据随原号保存"""
    _ensure_fault(FAULT_A, "机械故障", "轴承", "运行中振动由3.1升至7.9mm/s，温度升至76℃")
    _ensure_measurement(FAULT_A, "低速测量")
    entry = _ensure_diag(FAULT_A)
    client.post(f"/api/diag_log/{entry['id']}/actions", json={"action": "执行诊断"})
    client.post(f"/api/diag_log/{entry['id']}/actions", json={"action": "确认诊断"})
    _ensure_measurement(FAULT_A, "高速测量")
    plan = client.get("/api/repair_plan", params={"原诊断编号": f"DG-{FAULT_A}"}).json()["items"][0]
    assert "低速测量" in plan["采用依据"] and "高速测量" in plan["采用依据"]
    assert "首项检查：联轴器检查" in plan["实际建议"]
    assert "轴承检查" in plan["实际建议"]
    assert "复测" in plan["实际建议"]


def test_foreman_actions_from_original_plan():
    """工长能从原方案继续办理首项检查或复测"""
    _ensure_fault(FAULT_A, "机械故障", "轴承", "运行中振动由3.1升至7.9mm/s，温度升至76℃")
    _ensure_measurement(FAULT_A, "低速测量")
    entry = _ensure_diag(FAULT_A)
    client.post(f"/api/diag_log/{entry['id']}/actions", json={"action": "执行诊断"})
    client.post(f"/api/diag_log/{entry['id']}/actions", json={"action": "确认诊断"})
    plan = client.get("/api/repair_plan", params={"原诊断编号": f"DG-{FAULT_A}"}).json()["items"][0]
    res = client.post(f"/api/repair_plan/{plan['id']}/actions", json={"action": "办理首项检查"}).json()
    assert res["ok"] and res["entry"]["status"] == "执行中", res
    res = client.post(f"/api/repair_plan/{plan['id']}/actions", json={"action": "安排复测"}).json()
    assert res["ok"] and res["entry"]["status"] == "待执行", res


def test_single_measurement_cannot_approve_replacement():
    """不能直接以单次测量批准更换部件"""
    _ensure_fault(FAULT_B, "电气故障", "电源模块", "电流波动18%，壳体温度73℃")
    res = client.post("/api/repair_plan", json={"values": {
        "关联故障": FAULT_B, "维修内容": "更换电源模块", "所需备件": "电源模块×1"}}).json()
    assert res["ok"], res
    plan = res["entry"]
    res = client.post(f"/api/repair_plan/{plan['id']}/actions", json={"action": "批准执行"}).json()
    assert not res["ok"]
    assert "单次测量" in res["message"]


def test_other_fault_conclusion_unaffected():
    """并发流程不影响另一条故障的结论"""
    _ensure_fault(FAULT_B, "电气故障", "电源模块", "电流波动18%，壳体温度73℃")
    entry = _ensure_diag(FAULT_B)
    client.post(f"/api/diag_log/{entry['id']}/actions", json={"action": "执行诊断"})
    before = client.get(f"/api/diag_log/{entry['id']}").json()
    # 对 FAULT_A 的完整流程
    _ensure_fault(FAULT_A, "机械故障", "轴承", "运行中振动由3.1升至7.9mm/s，温度升至76℃")
    other = _ensure_diag(FAULT_A)
    client.post(f"/api/diag_log/{other['id']}/actions", json={"action": "执行诊断"})
    after = client.get(f"/api/diag_log/{entry['id']}").json()
    assert after["诊断结论"] == before["诊断结论"]
    assert "轴承" not in after["诊断结论"]
