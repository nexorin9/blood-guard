"""LocalBloodBank 单元测试"""

import json
from pathlib import Path

import pytest

from bloodguard.data.local_bank import LocalBloodBank
from bloodguard.models import (
    ABOType,
    BloodType,
    BloodUnit,
    BloodUnitStatus,
    RhType,
    StorageType,
)


class TestLocalBloodBank:
    """LocalBloodBank 测试类"""

    @pytest.fixture
    def sample_json_file(self, tmp_path):
        """创建临时 JSON 测试文件"""
        data = [
            {
                "unit_id": "BT0012345678901",
                "blood_type": "A+",
                "collection_date": "2026-04-01",
                "expiration_date": "2026-05-06",
                "volume_ml": 200,
                "storage_location": "血库-A区-01",
                "status": "在库",
                "storage_type": "refrigerated",
            },
            {
                "unit_id": "BT0012345678902",
                "blood_type": "B-",
                "collection_date": "2026-04-10",
                "expiration_date": "2026-05-15",
                "volume_ml": 200,
                "storage_location": "血库-B区-01",
                "status": "已发出",
                "storage_type": "refrigerated",
            },
            {
                "unit_id": "BT0012345678903",
                "blood_type": "O+",
                "collection_date": "2026-03-01",
                "expiration_date": "2026-04-05",
                "volume_ml": 200,
                "storage_location": "血库-O区-01",
                "status": "在库",
                "storage_type": "frozen",
            },
        ]
        file_path = tmp_path / "blood_units.json"
        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False)
        return str(file_path)

    @pytest.fixture
    def sample_csv_file(self, tmp_path):
        """创建临时 CSV 测试文件"""
        csv_content = """unit_id,blood_type,collection_date,expiration_date,volume_ml,storage_location,status,storage_type
BT0012345678901,A+,2026-04-01,2026-05-06,200,血库-A区-01,在库,refrigerated
BT0012345678902,B-,2026-04-10,2026-05-15,200,血库-B区-01,已发出,refrigerated
BT0012345678903,O+,2026-03-01,2026-04-05,200,血库-O区-01,在库,frozen
"""
        file_path = tmp_path / "blood_units.csv"
        with open(file_path, "w", encoding="utf-8") as f:
            f.write(csv_content)
        return str(file_path)

    @pytest.fixture
    def local_bank(self):
        """创建 LocalBloodBank 实例"""
        return LocalBloodBank()

    def test_load_from_json(self, local_bank, sample_json_file):
        """测试从 JSON 文件加载血袋数据"""
        local_bank.load_from_json(sample_json_file)
        assert len(local_bank) == 3
        assert "BT0012345678901" in local_bank._units
        assert "BT0012345678902" in local_bank._units
        assert "BT0012345678903" in local_bank._units

    def test_load_from_csv(self, local_bank, sample_csv_file):
        """测试从 CSV 文件加载血袋数据"""
        local_bank.load_from_csv(sample_csv_file)
        assert len(local_bank) == 3
        assert "BT0012345678901" in local_bank._units
        assert "BT0012345678902" in local_bank._units
        assert "BT0012345678903" in local_bank._units

    def test_load_from_json_file_not_found(self, local_bank):
        """测试加载不存在的 JSON 文件"""
        with pytest.raises(FileNotFoundError):
            local_bank.load_from_json("nonexistent.json")

    def test_load_from_csv_file_not_found(self, local_bank):
        """测试加载不存在的 CSV 文件"""
        with pytest.raises(FileNotFoundError):
            local_bank.load_from_csv("nonexistent.csv")

    def test_load_from_json_clears_existing(self, local_bank, sample_json_file, sample_csv_file):
        """测试加载新文件会清空旧数据"""
        local_bank.load_from_json(sample_json_file)
        assert len(local_bank) == 3
        local_bank.load_from_csv(sample_csv_file)
        assert len(local_bank) == 3

    def test_find_by_barcode(self, local_bank, sample_json_file):
        """测试根据条码查询血袋"""
        local_bank.load_from_json(sample_json_file)

        unit = local_bank.find_by_barcode("BT0012345678901")
        assert unit is not None
        assert unit.unit_id == "BT0012345678901"
        assert unit.blood_type == BloodType(ABOType.A, RhType.POSITIVE)
        assert unit.volume_ml == 200
        assert unit.status == BloodUnitStatus.IN_STOCK

    def test_find_by_barcode_not_found(self, local_bank, sample_json_file):
        """测试查询不存在的条码"""
        local_bank.load_from_json(sample_json_file)
        unit = local_bank.find_by_barcode("NONEXISTENT")
        assert unit is None

    def test_find_by_barcode_returns_correct_status(self, local_bank, sample_json_file):
        """测试查询返回正确的血袋状态"""
        local_bank.load_from_json(sample_json_file)

        unit1 = local_bank.find_by_barcode("BT0012345678901")
        assert unit1.status == BloodUnitStatus.IN_STOCK

        unit2 = local_bank.find_by_barcode("BT0012345678902")
        assert unit2.status == BloodUnitStatus.ISSUED

    def test_find_by_barcode_returns_correct_storage_type(self, local_bank, sample_json_file):
        """测试查询返回正确的存储类型"""
        local_bank.load_from_json(sample_json_file)

        unit1 = local_bank.find_by_barcode("BT0012345678901")
        assert unit1.storage_type == StorageType.REFRIGERATED

        unit2 = local_bank.find_by_barcode("BT0012345678903")
        assert unit2.storage_type == StorageType.FROZEN

    def test_units_property(self, local_bank, sample_json_file):
        """测试 units 属性返回所有血袋"""
        local_bank.load_from_json(sample_json_file)
        units = local_bank.units
        assert len(units) == 3
        assert all(isinstance(u, BloodUnit) for u in units)

    def test_len(self, local_bank, sample_json_file):
        """测试 __len__ 方法"""
        local_bank.load_from_json(sample_json_file)
        assert len(local_bank) == 3

    def test_load_sample_data(self, local_bank):
        """测试加载示例数据文件"""
        sample_path = Path(__file__).parent.parent / "data" / "sample_blood_units.json"
        if sample_path.exists():
            local_bank.load_from_json(str(sample_path))
            assert len(local_bank) == 10
            unit = local_bank.find_by_barcode("BT0012345678901")
            assert unit is not None
            assert unit.blood_type == BloodType(ABOType.A, RhType.POSITIVE)
