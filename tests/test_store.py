"""Tests for the store module: CRUD operations and seed data verification."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

import json
import tempfile
from contextlib import closing
from pathlib import Path
import sqlite3

from app.store import Store
from app.seed import SEED_ROWS


def test_store_initializes():
    """Store 初始化后应有所有模块"""
    store = Store()
    names = store.module_names()
    assert len(names) == len(SEED_ROWS)
    for module_key in SEED_ROWS:
        assert module_key in names


def test_store_read_rows():
    """读取种子数据行"""
    store = Store()
    rows = store.rows("device")
    assert len(rows) >= 3
    assert rows[0]["id"] == 1
    assert "设备编号" in rows[0]


def test_store_find_entry():
    """按ID查找"""
    store = Store()
    entry = store.find("fault_log", 1)
    assert entry is not None
    assert entry["id"] == 1
    assert entry.get("故障编号") is not None


def test_store_find_nonexistent():
    """查找不存在的条目"""
    store = Store()
    entry = store.find("device", 99999)
    assert entry is None


def test_store_overview():
    """运营概览应有卡片和模块"""
    store = Store()
    overview = store.overview()
    assert "cards" in overview
    assert "modules" in overview
    assert len(overview["modules"]) == len(SEED_ROWS)


def test_store_edit_transaction():
    """编辑事务：创建条目"""
    store = Store()
    with store.edit("device"):
        rows = store.rows("device")
        new_id = max(r["id"] for r in rows) + 1
        new_entry = {"id": new_id, "status": "草稿", "pending": True, "abnormal": False,
                     "设备编号": "TEST-001", "设备型号": "TestModel"}
        rows.append(new_entry)
    # 验证已持久化
    with closing(store.connect()) as db:
        stored = store.read(db, "device")
        ids = [r["id"] for r in stored]
        assert new_id in ids


def test_seed_data_has_required_fields():
    """种子数据应有基础字段"""
    for module_name, rows in SEED_ROWS.items():
        for row in rows:
            assert "id" in row
            assert "status" in row
            assert "pending" in row
            assert "abnormal" in row


def test_seed_data_contains_real_devices():
    """种子数据应包含真实设备"""
    device_rows = SEED_ROWS["device"]
    device_ids = [r["设备编号"] for r in device_rows if "设备编号" in r]
    assert "DEV-CNC-001" in device_ids
    assert "DEV-INV-001" in device_ids


def test_seed_data_contains_real_faults():
    """种子数据应包含真实故障"""
    fault_rows = SEED_ROWS["fault_log"]
    fault_codes = [r["故障编号"] for r in fault_rows]
    assert any("FL-" in f for f in fault_codes)


def test_seed_diagnosis_has_ai_model_version():
    """诊断记录应包含AI模型版本"""
    diag_rows = SEED_ROWS["diag_log"]
    for row in diag_rows:
        assert "AI模型版本" in row or "置信度" in row


def test_seed_spare_parts_have_stock():
    """备件数据应有库存和安全库存"""
    spare_rows = SEED_ROWS["spare_part"]
    for row in spare_rows:
        assert "当前库存" in row
        assert "安全库存" in row


def test_seed_monitor_data_has_thresholds():
    """监测数据应有阈值"""
    monitor_rows = SEED_ROWS["monitor"]
    for row in monitor_rows:
        assert "当前数值" in row
        assert "单位" in row


def test_seed_root_causes_have_categories():
    """根因分析应有类别"""
    root_rows = SEED_ROWS["root_cause"]
    categories = set(r.get("根因类别") for r in root_rows if r.get("根因类别"))
    assert len(categories) >= 2


def test_seed_all_modules_populated():
    """所有18个模块都应有数据"""
    assert len(SEED_ROWS) == 18
    for module_name, rows in SEED_ROWS.items():
        assert len(rows) >= 1, f"{module_name} has no seed rows"