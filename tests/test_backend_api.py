"""Tests for backend API endpoints."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_check():
    """健康检查端点"""
    response = client.get("/api/health")
    assert response.status_code == 200
    data = response.json()
    assert data["ok"] is True
    assert "app" in data
    assert data["modules"] == 18


def test_overview():
    """运营概览端点"""
    response = client.get("/api/overview")
    assert response.status_code == 200
    data = response.json()
    assert "cards" in data
    assert "modules" in data
    assert len(data["cards"]) > 0
    assert len(data["modules"]) == 18


def test_list_device_entries():
    """获取设备列表"""
    response = client.get("/api/device")
    assert response.status_code == 200
    data = response.json()
    assert "items" in data
    assert "total" in data
    assert data["total"] >= 3


def test_get_device_entry():
    """获取单个设备"""
    response = client.get("/api/device/1")
    assert response.status_code == 200
    data = response.json()
    assert data["id"] == 1


def test_get_nonexistent_entry():
    """获取不存在的条目"""
    response = client.get("/api/device/99999")
    assert response.status_code == 404


def test_list_fault_entries():
    """获取故障列表"""
    response = client.get("/api/fault_log")
    assert response.status_code == 200
    data = response.json()
    assert data["total"] >= 3


def test_list_diag_entries():
    """获取诊断列表"""
    response = client.get("/api/diag_log")
    assert response.status_code == 200
    data = response.json()
    assert data["total"] >= 3


def test_create_entry_missing_fields():
    """创建缺少必填字段"""
    response = client.post("/api/device", json={"values": {}})
    assert response.status_code == 200
    data = response.json()
    assert data["ok"] is False
    assert "缺少必填字段" in data["message"]


def test_create_entry_success():
    """创建新条目"""
    response = client.post("/api/device", json={
        "values": {"设备编号": "TEST-001", "设备型号": "TEST-MODEL",
                   "设备名称": "测试设备", "所属车间": "测试车间"}
    })
    assert response.status_code == 200
    data = response.json()
    assert data["ok"] is True


def test_run_action():
    """执行动作"""
    response = client.post("/api/device/1/actions", json={"action": "确认正常"})
    assert response.status_code == 200
    data = response.json()
    assert data["ok"] is True


def test_run_invalid_action():
    """无效动作"""
    response = client.post("/api/device/1/actions", json={"action": "无效动作"})
    assert response.status_code == 200
    data = response.json()
    assert data["ok"] is False


def test_export():
    """导出CSV"""
    response = client.get("/api/device/export")
    assert response.status_code == 200
    assert "text/csv" in response.headers.get("content-type", "")


def test_invalid_module():
    """未知模块"""
    response = client.get("/api/unknown_module")
    assert response.status_code == 404


def test_ai_diagnose():
    """AI诊断接口"""
    response = client.post("/api/ai/diagnose", json={
        "fault_category": "机械故障", "component": "轴承",
        "vibration": 8.5, "temperature": 78.0, "runtime_hours": 9000,
        "noise_db": 65, "current_deviation": 5.0, "comm_errors": 0
    })
    assert response.status_code == 200
    data = response.json()
    assert "diagnosis" in data
    assert "confidence" in data
    assert data["diagnosis"] == "轴承严重磨损"


def test_ai_anomaly_detect():
    """AI异常检测接口"""
    response = client.post("/api/ai/anomaly-detect", json={
        "device_id": "DEV-001", "metric": "振动幅度",
        "values": [4.0, 4.1, 4.2, 8.5, 4.0, 4.1],
        "window_size": 5, "threshold_multiplier": 2.0
    })
    assert response.status_code == 200
    data = response.json()
    assert "anomaly_count" in data
    assert "trend_score" in data


def test_ai_root_cause():
    """AI根因推理接口"""
    response = client.post("/api/ai/root-cause", json={
        "symptoms": ["异常振动", "温度过高", "异常噪音"]
    })
    assert response.status_code == 200
    data = response.json()
    assert "primary_cause" in data
    assert "all_causes" in data
    assert data["primary_cause"] is not None


def test_ai_case_match():
    """AI案例匹配接口"""
    response = client.post("/api/ai/case-match", json={
        "fault_category": "机械故障", "component": "轴承",
        "vibration": 8.0, "temperature": 75.0, "noise_db": 78.0
    })
    assert response.status_code == 200
    data = response.json()
    assert "matches" in data
    assert "aggregated_steps" in data
    assert len(data["matches"]) >= 1


def test_ai_spare_predict():
    """AI备件预测接口"""
    response = client.get("/api/ai/spare-predict")
    assert response.status_code == 200
    data = response.json()
    assert "predictions" in data
    assert len(data["predictions"]) >= 1


def test_ai_accuracy_report():
    """AI准确率报告接口"""
    response = client.get("/api/ai/accuracy-report")
    assert response.status_code == 200
    data = response.json()
    assert "overall_accuracy" in data
    assert "recommendations" in data


def test_ai_model_versions():
    """AI模型版本接口"""
    response = client.get("/api/ai/model-versions")
    assert response.status_code == 200
    data = response.json()
    assert "versions" in data
    assert len(data["versions"]) == 3


def test_ai_metadata():
    """AI元数据接口"""
    response = client.get("/api/ai/metadata")
    assert response.status_code == 200
    data = response.json()
    assert "diagnosis_engine" in data
    assert "anomaly_detector" in data
    assert "bayesian_network" in data