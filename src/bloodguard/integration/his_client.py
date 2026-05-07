"""BloodGuard HIS API 客户端模块"""

from abc import ABC, abstractmethod
from datetime import datetime
from typing import Optional

import httpx

from bloodguard.models import (
    BloodType,
    BloodUnit,
    BloodUnitStatus,
    OrderStatus,
    Patient,
    StorageType,
    TransfusionOrder,
)


class HisClientInterface(ABC):
    """HIS 客户端抽象接口"""

    @abstractmethod
    def get_order(self, order_id: str) -> Optional[TransfusionOrder]:
        """获取输血医嘱"""
        pass

    @abstractmethod
    def get_patient(self, patient_id: str) -> Optional[Patient]:
        """获取患者信息"""
        pass

    @abstractmethod
    def get_blood_unit(self, unit_id: str) -> Optional[BloodUnit]:
        """获取血袋信息"""
        pass

    @abstractmethod
    def is_connected(self) -> bool:
        """检查 HIS 连接状态"""
        pass


class HisApiClient(HisClientInterface):
    """HIS REST API 客户端"""

    def __init__(self, base_url: str, auth_headers: Optional[dict] = None, timeout: float = 10.0):
        """
        初始化 HIS API 客户端

        Args:
            base_url: HIS API 基础 URL，如 http://localhost:8080/api
            auth_headers: 认证头，如 {"Authorization": "Bearer xxx"}
            timeout: 请求超时时间（秒）
        """
        self.base_url = base_url.rstrip("/")
        self.auth_headers = auth_headers or {}
        self.timeout = timeout
        self._client: Optional[httpx.Client] = None

    def _get_client(self) -> httpx.Client:
        """获取或创建 HTTP 客户端"""
        if self._client is None:
            self._client = httpx.Client(
                base_url=self.base_url,
                headers=self.auth_headers,
                timeout=self.timeout,
            )
        return self._client

    def close(self) -> None:
        """关闭 HTTP 客户端"""
        if self._client is not None:
            self._client.close()
            self._client = None

    def _make_url(self, endpoint: str) -> str:
        """构建完整 URL"""
        return f"{self.base_url}/{endpoint.lstrip('/')}"

    def _parse_blood_type(self, data: dict) -> BloodType:
        """从 API 响应数据解析血型"""
        abo_str = data.get("blood_type", "O")
        return BloodType.parse(abo_str)

    def _parse_blood_unit_status(self, status_str: str) -> BloodUnitStatus:
        """解析血袋状态"""
        status_map = {
            "IN_STOCK": BloodUnitStatus.IN_STOCK,
            "在库": BloodUnitStatus.IN_STOCK,
            "ISSUED": BloodUnitStatus.ISSUED,
            "已发出": BloodUnitStatus.ISSUED,
            "TRANSFUSED": BloodUnitStatus.TRANSFUSED,
            "已输注": BloodUnitStatus.TRANSFUSED,
            "DISCARDED": BloodUnitStatus.DISCARDED,
            "报废": BloodUnitStatus.DISCARDED,
        }
        return status_map.get(status_str, BloodUnitStatus.IN_STOCK)

    def _parse_order_status(self, status_str: str) -> OrderStatus:
        """解析医嘱状态"""
        status_map = {
            "PENDING": OrderStatus.PENDING,
            "待执行": OrderStatus.PENDING,
            "IN_PROGRESS": OrderStatus.IN_PROGRESS,
            "执行中": OrderStatus.IN_PROGRESS,
            "COMPLETED": OrderStatus.COMPLETED,
            "已完成": OrderStatus.COMPLETED,
            "CANCELLED": OrderStatus.CANCELLED,
            "取消": OrderStatus.CANCELLED,
        }
        return status_map.get(status_str, OrderStatus.PENDING)

    def get_order(self, order_id: str) -> Optional[TransfusionOrder]:
        """获取输血医嘱"""
        try:
            client = self._get_client()
            response = client.get(f"/orders/{order_id}")
            if response.status_code == 404:
                return None
            response.raise_for_status()
            data = response.json()

            return TransfusionOrder(
                order_id=data["order_id"],
                patient_id=data["patient_id"],
                doctor_id=data["doctor_id"],
                blood_unit_type=self._parse_blood_type(data),
                ordered_at=datetime.fromisoformat(data["ordered_at"].replace("Z", "+00:00")),
                status=self._parse_order_status(data.get("status", "PENDING")),
                notes=data.get("notes"),
            )
        except httpx.HTTPError:
            return None

    def get_patient(self, patient_id: str) -> Optional[Patient]:
        """获取患者信息"""
        try:
            client = self._get_client()
            response = client.get(f"/patients/{patient_id}")
            if response.status_code == 404:
                return None
            response.raise_for_status()
            data = response.json()

            return Patient(
                patient_id=data["patient_id"],
                name=data["name"],
                blood_type=self._parse_blood_type(data),
                ward=data.get("ward", ""),
                bed=data.get("bed", ""),
            )
        except httpx.HTTPError:
            return None

    def get_blood_unit(self, unit_id: str) -> Optional[BloodUnit]:
        """获取血袋信息"""
        try:
            client = self._get_client()
            response = client.get(f"/blood-units/{unit_id}")
            if response.status_code == 404:
                return None
            response.raise_for_status()
            data = response.json()

            from datetime import date
            return BloodUnit(
                unit_id=data["unit_id"],
                blood_type=self._parse_blood_type(data),
                collection_date=date.fromisoformat(data["collection_date"]),
                expiration_date=date.fromisoformat(data["expiration_date"]),
                volume_ml=data["volume_ml"],
                storage_location=data.get("storage_location", ""),
                status=self._parse_blood_unit_status(data.get("status", "IN_STOCK")),
                storage_type=StorageType(data.get("storage_type", "refrigerated")),
            )
        except httpx.HTTPError:
            return None

    def is_connected(self) -> bool:
        """检查 HIS 连接状态"""
        try:
            client = self._get_client()
            response = client.get("/health", timeout=5.0)
            return response.status_code == 200
        except httpx.HTTPError:
            return False


class MockHisClient(HisClientInterface):
    """Mock HIS 客户端，用于离线测试"""

    def __init__(self):
        self._orders: dict[str, TransfusionOrder] = {}
        self._patients: dict[str, Patient] = {}
        self._blood_units: dict[str, BloodUnit] = {}
        self._connected = True
        self._setup_mock_data()

    def _setup_mock_data(self) -> None:
        """设置模拟数据"""
        from datetime import date, timedelta

        # 模拟患者
        self._patients = {
            "P001": Patient(
                patient_id="P001", name="张三",
                blood_type=BloodType.parse("A+"), ward="心外科", bed="12-01"
            ),
            "P002": Patient(
                patient_id="P002", name="李四",
                blood_type=BloodType.parse("B+"), ward="血液科", bed="08-15"
            ),
            "P003": Patient(
                patient_id="P003", name="王五",
                blood_type=BloodType.parse("AB-"), ward="ICU", bed="03-22"
            ),
            "P004": Patient(
                patient_id="P004", name="赵六",
                blood_type=BloodType.parse("O+"), ward="肾内科", bed="15-08"
            ),
            "P005": Patient(
                patient_id="P005", name="钱七",
                blood_type=BloodType.parse("A-"), ward="肿瘤科", bed="06-12"
            ),
        }

        # 模拟血袋
        today = date.today()
        self._blood_units = {
            "BT0012345678901": BloodUnit(
                unit_id="BT0012345678901",
                blood_type=BloodType.parse("A+"),
                collection_date=today - timedelta(days=40),
                expiration_date=today - timedelta(days=5),
                volume_ml=200,
                storage_location="冷库-A1-01",
                status=BloodUnitStatus.IN_STOCK,
            ),
            "BT0012345678902": BloodUnit(
                unit_id="BT0012345678902",
                blood_type=BloodType.parse("A+"),
                collection_date=today - timedelta(days=10),
                expiration_date=today + timedelta(days=25),
                volume_ml=200,
                storage_location="冷库-A1-02",
                status=BloodUnitStatus.IN_STOCK,
            ),
            "BT0012345678903": BloodUnit(
                unit_id="BT0012345678903",
                blood_type=BloodType.parse("B+"),
                collection_date=today - timedelta(days=20),
                expiration_date=today + timedelta(days=10),
                volume_ml=300,
                storage_location="冷库-B2-03",
                status=BloodUnitStatus.ISSUED,
            ),
            "BT0012345678904": BloodUnit(
                unit_id="BT0012345678904",
                blood_type=BloodType.parse("AB-"),
                collection_date=today - timedelta(days=5),
                expiration_date=today + timedelta(days=30),
                volume_ml=150,
                storage_location="冷库-AB1-01",
                status=BloodUnitStatus.IN_STOCK,
            ),
            "BT0012345678905": BloodUnit(
                unit_id="BT0012345678905",
                blood_type=BloodType.parse("O+"),
                collection_date=today - timedelta(days=35),
                expiration_date=today,
                volume_ml=250,
                storage_location="冷库-O1-01",
                status=BloodUnitStatus.IN_STOCK,
            ),
        }

        # 模拟医嘱
        self._orders = {
            "ORD001": TransfusionOrder(
                order_id="ORD001", patient_id="P001", doctor_id="D001",
                blood_unit_type=BloodType.parse("A+"),
                ordered_at=datetime.now(), status=OrderStatus.PENDING,
            ),
            "ORD002": TransfusionOrder(
                order_id="ORD002", patient_id="P002", doctor_id="D002",
                blood_unit_type=BloodType.parse("B+"),
                ordered_at=datetime.now(), status=OrderStatus.PENDING,
            ),
            "ORD003": TransfusionOrder(
                order_id="ORD003", patient_id="P003", doctor_id="D003",
                blood_unit_type=BloodType.parse("AB-"),
                ordered_at=datetime.now(), status=OrderStatus.IN_PROGRESS,
            ),
            "ORD004": TransfusionOrder(
                order_id="ORD004", patient_id="P004", doctor_id="D004",
                blood_unit_type=BloodType.parse("O+"),
                ordered_at=datetime.now(), status=OrderStatus.COMPLETED,
            ),
            "ORD005": TransfusionOrder(
                order_id="ORD005", patient_id="P005", doctor_id="D005",
                blood_unit_type=BloodType.parse("A-"),
                ordered_at=datetime.now(), status=OrderStatus.PENDING,
            ),
        }

    def add_mock_order(self, order: TransfusionOrder) -> None:
        """添加模拟医嘱"""
        self._orders[order.order_id] = order

    def add_mock_patient(self, patient: Patient) -> None:
        """添加模拟患者"""
        self._patients[patient.patient_id] = patient

    def add_mock_blood_unit(self, blood_unit: BloodUnit) -> None:
        """添加模拟血袋"""
        self._blood_units[blood_unit.unit_id] = blood_unit

    def set_connected(self, connected: bool) -> None:
        """设置连接状态"""
        self._connected = connected

    def get_order(self, order_id: str) -> Optional[TransfusionOrder]:
        """获取输血医嘱"""
        return self._orders.get(order_id)

    def get_patient(self, patient_id: str) -> Optional[Patient]:
        """获取患者信息"""
        return self._patients.get(patient_id)

    def get_blood_unit(self, unit_id: str) -> Optional[BloodUnit]:
        """获取血袋信息"""
        return self._blood_units.get(unit_id)

    def is_connected(self) -> bool:
        """检查 HIS 连接状态"""
        return self._connected


class ClientFactory:
    """HIS 客户端工厂"""

    @staticmethod
    def create_client(
        base_url: Optional[str] = None,
        auth_headers: Optional[dict] = None,
        offline_mode: bool = True,
    ) -> HisClientInterface:
        """
        创建 HIS 客户端

        Args:
            base_url: HIS API 基础 URL
            auth_headers: 认证头
            offline_mode: 是否离线模式

        Returns:
            HisClientInterface 实例（真实客户端或 Mock 客户端）
        """
        if offline_mode or not base_url:
            return MockHisClient()
        return HisApiClient(base_url=base_url, auth_headers=auth_headers)
