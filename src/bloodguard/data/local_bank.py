"""BloodGuard 本地血库缓存模块"""

import csv
import json
from pathlib import Path
from typing import Optional

from bloodguard.models import (
    BloodType,
    BloodUnit,
    BloodUnitStatus,
    Patient,
    StorageType,
)


class LocalBloodBank:
    """本地血库缓存

    从 JSON/CSV 文件加载血袋数据，提供查询方法，支持离线使用。
    """

    def __init__(self):
        self._units: dict[str, BloodUnit] = {}
        self._patients: dict[str, Patient] = {}

    def load_from_json(self, filepath: str) -> None:
        """从 JSON 文件加载血袋数据

        Args:
            filepath: JSON 文件路径
        """
        path = Path(filepath)
        if not path.exists():
            raise FileNotFoundError(f"文件不存在: {filepath}")

        with open(path, encoding="utf-8") as f:
            data = json.load(f)

        self._units.clear()
        for item in data:
            unit = self._parse_blood_unit(item)
            self._units[unit.unit_id] = unit

    def load_from_csv(self, filepath: str) -> None:
        """从 CSV 文件加载血袋数据

        Args:
            filepath: CSV 文件路径
        """
        path = Path(filepath)
        if not path.exists():
            raise FileNotFoundError(f"文件不存在: {filepath}")

        self._units.clear()
        with open(path, newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                unit = self._parse_blood_unit_csv(row)
                self._units[unit.unit_id] = unit

    def _parse_blood_unit(self, data: dict) -> BloodUnit:
        """解析 JSON 血袋数据"""
        from datetime import date as date_type

        blood_type = BloodType.parse(data["blood_type"])
        collection = data.get("collection_date", data.get("collected_at"))
        expiration = data.get("expiration_date", data.get("expires_at"))

        if isinstance(collection, str):
            collection = date_type.fromisoformat(collection)
        if isinstance(expiration, str):
            expiration = date_type.fromisoformat(expiration)

        status_str = data.get("status", "在库")
        status = BloodUnitStatus.IN_STOCK
        for s in BloodUnitStatus:
            if s.value == status_str:
                status = s
                break

        storage_type_str = data.get("storage_type", "refrigerated")
        storage_type = StorageType.REFRIGERATED
        if storage_type_str in ("frozen", "冷冻"):
            storage_type = StorageType.FROZEN

        return BloodUnit(
            unit_id=data["unit_id"],
            blood_type=blood_type,
            collection_date=collection,
            expiration_date=expiration,
            volume_ml=int(data["volume_ml"]),
            storage_location=data.get("storage_location", data.get("location", "")),
            status=status,
            storage_type=storage_type,
        )

    def _parse_blood_unit_csv(self, row: dict) -> BloodUnit:
        """解析 CSV 血袋数据"""
        from datetime import date as date_type

        blood_type = BloodType.parse(row["blood_type"])
        collection = date_type.fromisoformat(row["collection_date"])
        expiration = date_type.fromisoformat(row["expiration_date"])

        status_str = row.get("status", "在库")
        status = BloodUnitStatus.IN_STOCK
        for s in BloodUnitStatus:
            if s.value == status_str:
                status = s
                break

        storage_type_str = row.get("storage_type", "refrigerated")
        storage_type = StorageType.REFRIGERATED
        if storage_type_str in ("frozen", "冷冻"):
            storage_type = StorageType.FROZEN

        return BloodUnit(
            unit_id=row["unit_id"],
            blood_type=blood_type,
            collection_date=collection,
            expiration_date=expiration,
            volume_ml=int(row["volume_ml"]),
            storage_location=row.get("storage_location", row.get("location", "")),
            status=status,
            storage_type=storage_type,
        )

    def find_by_barcode(self, barcode: str) -> Optional[BloodUnit]:
        """根据条码查询血袋

        Args:
            barcode: ISBT-128 条码

        Returns:
            BloodUnit 或 None
        """
        return self._units.get(barcode)

    def find_by_patient(self, patient_id: str) -> list[BloodUnit]:
        """查找某患者的所有血袋

        Args:
            patient_id: 患者ID

        Returns:
            血袋列表
        """
        # 注意：这里简化实现，实际需要关联患者和血袋
        return []

    @property
    def units(self) -> list[BloodUnit]:
        """返回所有血袋"""
        return list(self._units.values())

    def __len__(self) -> int:
        return len(self._units)