"""BloodGuard HIS 客户端测试"""

from datetime import date, datetime

import pytest

from bloodguard.models import (
    ABOType,
    BloodType,
    BloodUnit,
    BloodUnitStatus,
    OrderStatus,
    Patient,
    RhType,
    StorageType,
    TransfusionOrder,
)
from bloodguard.integration.his_client import (
    ClientFactory,
    HisApiClient,
    HisClientInterface,
    MockHisClient,
)


class TestMockHisClient:
    """MockHisClient 测试"""

    def test_mock_client_initialization(self):
        """测试 MockHisClient 初始化"""
        client = MockHisClient()
        assert client.is_connected() is True

    def test_get_patient(self):
        """测试获取患者"""
        client = MockHisClient()
        patient = client.get_patient("P001")
        assert patient is not None
        assert patient.patient_id == "P001"
        assert patient.name == "张三"
        assert patient.blood_type.abo == ABOType.A
        assert patient.blood_type.rh == RhType.POSITIVE
        assert patient.ward == "心外科"
        assert patient.bed == "12-01"

    def test_get_patient_not_found(self):
        """测试获取不存在的患者"""
        client = MockHisClient()
        patient = client.get_patient("NOT_EXIST")
        assert patient is None

    def test_get_order(self):
        """测试获取医嘱"""
        client = MockHisClient()
        order = client.get_order("ORD001")
        assert order is not None
        assert order.order_id == "ORD001"
        assert order.patient_id == "P001"
        assert order.blood_unit_type.abo == ABOType.A
        assert order.status == OrderStatus.PENDING

    def test_get_order_not_found(self):
        """测试获取不存在的医嘱"""
        client = MockHisClient()
        order = client.get_order("NOT_EXIST")
        assert order is None

    def test_get_blood_unit(self):
        """测试获取血袋"""
        client = MockHisClient()
        unit = client.get_blood_unit("BT0012345678902")
        assert unit is not None
        assert unit.unit_id == "BT0012345678902"
        assert unit.blood_type.abo == ABOType.A
        assert unit.status == BloodUnitStatus.IN_STOCK

    def test_get_blood_unit_not_found(self):
        """测试获取不存在的血袋"""
        client = MockHisClient()
        unit = client.get_blood_unit("NOT_EXIST")
        assert unit is None

    def test_add_mock_patient(self):
        """测试添加模拟患者"""
        client = MockHisClient()
        new_patient = Patient(
            patient_id="P999",
            name="测试患者",
            blood_type=BloodType.parse("AB+"),
            ward="测试病房",
            bed="99-99",
        )
        client.add_mock_patient(new_patient)
        retrieved = client.get_patient("P999")
        assert retrieved is not None
        assert retrieved.name == "测试患者"

    def test_add_mock_order(self):
        """测试添加模拟医嘱"""
        client = MockHisClient()
        new_order = TransfusionOrder(
            order_id="ORD999",
            patient_id="P001",
            doctor_id="D001",
            blood_unit_type=BloodType.parse("A+"),
            ordered_at=datetime.now(),
            status=OrderStatus.PENDING,
        )
        client.add_mock_order(new_order)
        retrieved = client.get_order("ORD999")
        assert retrieved is not None
        assert retrieved.order_id == "ORD999"

    def test_add_mock_blood_unit(self):
        """测试添加模拟血袋"""
        client = MockHisClient()
        new_unit = BloodUnit(
            unit_id="BT9999999999999",
            blood_type=BloodType.parse("O+"),
            collection_date=date.today(),
            expiration_date=date.today(),
            volume_ml=200,
            storage_location="测试位置",
        )
        client.add_mock_blood_unit(new_unit)
        retrieved = client.get_blood_unit("BT9999999999999")
        assert retrieved is not None
        assert retrieved.unit_id == "BT9999999999999"

    def test_set_connected(self):
        """测试设置连接状态"""
        client = MockHisClient()
        assert client.is_connected() is True
        client.set_connected(False)
        assert client.is_connected() is False
        client.set_connected(True)
        assert client.is_connected() is True

    def test_interface_inheritance(self):
        """测试 MockHisClient 实现了 HisClientInterface"""
        client = MockHisClient()
        assert isinstance(client, HisClientInterface)


class TestHisApiClient:
    """HisApiClient 测试（仅测试初始化和基本方法，不涉及真实网络请求）"""

    def test_api_client_initialization(self):
        """测试 HisApiClient 初始化"""
        client = HisApiClient(base_url="http://localhost:8080/api")
        assert client.base_url == "http://localhost:8080/api"
        assert client.timeout == 10.0

    def test_api_client_with_auth(self):
        """测试带认证头的初始化"""
        auth_headers = {"Authorization": "Bearer test_token"}
        client = HisApiClient(
            base_url="http://localhost:8080/api",
            auth_headers=auth_headers,
        )
        assert client.auth_headers == auth_headers

    def test_api_client_custom_timeout(self):
        """测试自定义超时"""
        client = HisApiClient(
            base_url="http://localhost:8080/api",
            timeout=30.0,
        )
        assert client.timeout == 30.0

    def test_api_client_close(self):
        """测试关闭客户端"""
        client = HisApiClient(base_url="http://localhost:8080/api")
        client.close()  # Should not raise

    def test_make_url(self):
        """测试 URL 构建"""
        client = HisApiClient(base_url="http://localhost:8080/api")
        assert client._make_url("/orders/123") == "http://localhost:8080/api/orders/123"
        assert client._make_url("orders/123") == "http://localhost:8080/api/orders/123"

    def test_parse_blood_type_various_formats(self):
        """测试各种血型格式解析"""
        client = HisApiClient(base_url="http://localhost:8080/api")

        bt_a_pos = client._parse_blood_type({"blood_type": "A+"})
        assert bt_a_pos.abo == ABOType.A
        assert bt_a_pos.rh == RhType.POSITIVE

        bt_ab_neg = client._parse_blood_type({"blood_type": "AB-"})
        assert bt_ab_neg.abo == ABOType.AB
        assert bt_ab_neg.rh == RhType.NEGATIVE

        bt_o_pos = client._parse_blood_type({"blood_type": "O+"})
        assert bt_o_pos.abo == ABOType.O
        assert bt_o_pos.rh == RhType.POSITIVE

    def test_parse_blood_unit_status(self):
        """测试血袋状态解析"""
        client = HisApiClient(base_url="http://localhost:8080/api")

        assert client._parse_blood_unit_status("IN_STOCK") == BloodUnitStatus.IN_STOCK
        assert client._parse_blood_unit_status("在库") == BloodUnitStatus.IN_STOCK
        assert client._parse_blood_unit_status("ISSUED") == BloodUnitStatus.ISSUED
        assert client._parse_blood_unit_status("已发出") == BloodUnitStatus.ISSUED
        assert client._parse_blood_unit_status("TRANSFUSED") == BloodUnitStatus.TRANSFUSED
        assert client._parse_blood_unit_status("已输注") == BloodUnitStatus.TRANSFUSED
        assert client._parse_blood_unit_status("DISCARDED") == BloodUnitStatus.DISCARDED
        assert client._parse_blood_unit_status("报废") == BloodUnitStatus.DISCARDED

    def test_parse_order_status(self):
        """测试医嘱状态解析"""
        client = HisApiClient(base_url="http://localhost:8080/api")

        assert client._parse_order_status("PENDING") == OrderStatus.PENDING
        assert client._parse_order_status("待执行") == OrderStatus.PENDING
        assert client._parse_order_status("IN_PROGRESS") == OrderStatus.IN_PROGRESS
        assert client._parse_order_status("执行中") == OrderStatus.IN_PROGRESS
        assert client._parse_order_status("COMPLETED") == OrderStatus.COMPLETED
        assert client._parse_order_status("已完成") == OrderStatus.COMPLETED
        assert client._parse_order_status("CANCELLED") == OrderStatus.CANCELLED
        assert client._parse_order_status("取消") == OrderStatus.CANCELLED

    def test_interface_inheritance(self):
        """测试 HisApiClient 实现了 HisClientInterface"""
        client = HisApiClient(base_url="http://localhost:8080/api")
        assert isinstance(client, HisClientInterface)


class TestClientFactory:
    """ClientFactory 测试"""

    def test_create_mock_client_offline_mode(self):
        """测试离线模式创建 MockHisClient"""
        client = ClientFactory.create_client(offline_mode=True)
        assert isinstance(client, MockHisClient)

    def test_create_mock_client_no_url(self):
        """测试无 URL 时创建 MockHisClient"""
        client = ClientFactory.create_client(base_url=None, offline_mode=False)
        assert isinstance(client, MockHisClient)

    def test_create_api_client_with_url(self):
        """测试有 URL 时创建 HisApiClient"""
        client = ClientFactory.create_client(
            base_url="http://localhost:8080/api",
            offline_mode=False,
        )
        assert isinstance(client, HisApiClient)

    def test_create_api_client_with_auth(self):
        """测试带认证创建 HisApiClient"""
        auth_headers = {"Authorization": "Bearer token"}
        client = ClientFactory.create_client(
            base_url="http://localhost:8080/api",
            auth_headers=auth_headers,
            offline_mode=False,
        )
        assert isinstance(client, HisApiClient)
        assert client.auth_headers == auth_headers
