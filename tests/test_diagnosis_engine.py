"""Tests for diagnosis engine: symptom-to-fault decision tree."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from app.ai_core.diagnosis_engine import (
    diagnose_symptom, get_decision_tree_metadata, DIAGNOSIS_TREE
)


def test_diagnose_bearing_wear():
    """轴承严重磨损：高振动+高温"""
    data = {"fault_category": "机械故障", "component": "轴承",
            "vibration": 8.5, "temperature": 78.0, "runtime_hours": 9000,
            "noise_db": 65, "current_deviation": 5.0, "comm_errors": 0}
    result = diagnose_symptom(data)
    assert result.diagnosis == "轴承严重磨损"
    assert result.fault_code == "ME-001"
    assert result.confidence == 0.92
    assert "ROOT" in result.decision_path
    assert "MECH_SEVERE" in result.decision_path
    assert not result.requires_manual_review


def test_diagnose_bearing_lubrication():
    """轴承润滑不足：中振动+高温+高运行时"""
    data = {"fault_category": "机械故障", "component": "轴承",
            "vibration": 5.0, "temperature": 72.0, "runtime_hours": 8500,
            "noise_db": 65, "current_deviation": 4.0, "comm_errors": 0}
    result = diagnose_symptom(data)
    assert result.diagnosis == "轴承润滑不足"
    assert result.fault_code == "ME-002"
    assert result.confidence == 0.85


def test_diagnose_motor_short():
    """电机绕组短路：高电流+高温"""
    data = {"fault_category": "电气故障", "sub_system": "电机",
            "vibration": 3.0, "temperature": 73.0, "runtime_hours": 5000,
            "noise_db": 60, "current_deviation": 18.0, "comm_errors": 0}
    result = diagnose_symptom(data)
    assert result.diagnosis == "电机绕组短路"
    assert result.fault_code == "EL-001"
    assert result.confidence == 0.89


def test_diagnose_comm_fault():
    """通信故障：通信错误多"""
    data = {"fault_category": "电气故障", "sub_system": "控制器",
            "vibration": 2.0, "temperature": 55.0, "runtime_hours": 4000,
            "noise_db": 60, "current_deviation": 4.0, "comm_errors": 5}
    result = diagnose_symptom(data)
    assert result.diagnosis == "控制器通信故障"
    assert result.fault_code == "EL-002"
    assert result.confidence == 0.81


def test_diagnose_belt_loose():
    """皮带松弛：噪音+非轴承/齿轮/传动轴部件"""
    data = {"fault_category": "机械故障", "component": "皮带",
            "vibration": 3.0, "temperature": 55.0, "runtime_hours": 5000,
            "noise_db": 88.0, "current_deviation": 3.0, "comm_errors": 0}
    result = diagnose_symptom(data)
    assert result.diagnosis == "皮带/链条松弛"
    assert result.fault_code == "ME-003"


def test_diagnose_low_confidence_fallback():
    """不完整数据应触发人工复核（无匹配的叶子节点）"""
    data = {"fault_category": "未知", "component": "unknown",
            "vibration": 2.0, "temperature": 40.0, "runtime_hours": 1000,
            "sub_system": "unknown", "current_deviation": 0, "comm_errors": 0,
            "noise_db": 30}
    result = diagnose_symptom(data)
    assert result.requires_manual_review


def test_rule_matches_collected():
    """症候规则应被正确匹配"""
    data = {"fault_category": "机械故障", "component": "轴承",
            "vibration": 9.0, "temperature": 78.0, "runtime_hours": 9000,
            "noise_db": 85.0, "current_deviation": 5.0, "comm_errors": 0}
    result = diagnose_symptom(data)
    assert len(result.rule_matches) >= 3
    symptom_names = [m["symptom"] for m in result.rule_matches]
    assert "异常振动" in symptom_names
    assert "温度过高" in symptom_names


def test_decision_tree_metadata():
    """决策树元数据"""
    meta = get_decision_tree_metadata()
    assert meta["total_nodes"] > 0
    assert meta["tree_depth"] == 3
    assert len(meta["fault_codes"]) > 0


def test_tree_structure():
    """决策树结构完整性"""
    root = DIAGNOSIS_TREE["ROOT"]
    assert root.node_id == "ROOT"
    assert root.yes_branch == "MECH"
    assert root.no_branch == "ELEC"
    
    mech = DIAGNOSIS_TREE["MECH"]
    assert mech.yes_branch == "MECH_ROT"
    
    leaf = DIAGNOSIS_TREE["MECH_SEVERE"]
    assert leaf.diagnosis is not None
    assert leaf.fault_code is not None
    assert leaf.confidence > 0.5


def test_alternative_diagnoses():
    """备选诊断列表"""
    data = {"fault_category": "机械故障", "component": "轴承",
            "vibration": 7.5, "temperature": 78.0, "runtime_hours": 9000,
            "noise_db": 65, "current_deviation": 5.0, "comm_errors": 0}
    result = diagnose_symptom(data)
    assert len(result.alternative_diagnoses) >= 0  # may have alternatives
    for alt in result.alternative_diagnoses:
        assert "diagnosis" in alt
        assert "score" in alt